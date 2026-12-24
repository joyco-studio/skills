"""JOYCO checks. Historical sources are staged only in disposable scratch space."""

import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import tempfile


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@contextmanager
def historical(scratch, sha256, *, backup=None, repo=None, revision=None, version=None):
    """Yield verified bytes from a local backup or an independently selected CM repo."""
    if not isinstance(sha256, str) or len(sha256) != 64 or set(sha256) - set("0123456789abcdef"):
        raise ValueError("Supply a trusted full SHA-256 before retrieval")
    with tempfile.TemporaryDirectory(dir=scratch) as folder:
        path = Path(folder) / "historical.blend"
        if backup is not None:
            if any(arg is not None for arg in (repo, revision, version)):
                raise ValueError("Choose one historical source")
            shutil.copyfile(backup, path)
        else:
            if repo is None or not revision or not version:
                raise ValueError("Pin the repository, revision and storage version")
            rev = repo.revisions.get(revision)
            if not rev or rev.id != revision or rev.version != version or not rev.url:
                raise ValueError("No matching downloadable revision")
            repo.download(revision, str(path))
        if not path.stat().st_size or digest(path) != sha256:
            raise ValueError("Empty historical source or SHA-256 mismatch")
        yield path


def workflow(data, upstream=None):
    """Use project configuration and local stamp presence only, never connectivity."""
    if upstream is True or any("compare_merge_sync" in s for s in data.scenes
                               if s.library is None and not s.is_runtime_data):
        return "managed"
    if upstream is False:
        return "local"
    raise ValueError("Confirm project upstream configuration before editing")


def source(cm, data, bucket, key):
    """Compare & Merge 0.11.0. Requires a freshly reopened file and storage reads."""
    if not data.filepath or data.is_dirty or cm.S.active or any(o.mode == "EDIT" for o in data.objects):
        raise ValueError("Reopen the saved file outside comparison and Edit Mode")
    path = Path(data.filepath)
    sha = digest(path)
    stamp = cm.footprint.read_stamp()
    if not stamp or (stamp["bucket"], stamp["key"]) != (bucket, key):
        raise ValueError("Missing stamp or unexpected storage target")
    if any(cm.footprint.read_stamp([s]) != stamp for s in cm.footprint.local_scenes()):
        raise ValueError("Inconsistent scene stamps")
    repo = cm.sync.repo(stamp)
    head = repo.head()
    if not head or stamp["heads"] != [head.id] or not head.footprint_url:
        raise ValueError("Expected one current remote revision with a footprint")
    # status_of loads that revision's footprint and compares it to current.
    status = cm.sync.status_of(repo, stamp, current=cm.session.snapshot_current())
    if status["state"] != "CURRENT" or status["changed"] is not False or status["behind"] != 0:
        raise ValueError(f"Unverified footprint or sync: {status}")
    if digest(path) != sha:
        raise ValueError("Source changed during verification")
    return dict(file=str(path), revision=head.id, version=head.version,
                parents=head.parents, sha256=sha, status=status)


def exports(validator, blend, sha256, manifest, optimized, variants=()):
    """Check a saved-source Texture Sets bundle independently of storage."""
    if digest(blend) != sha256:
        raise ValueError("Source differs from verified SHA-256")
    api = runpy.run_path(str(validator))
    root = manifest.parent
    bundle = json.loads(manifest.read_text(encoding="utf-8"))
    api["validate"](bundle, root, variants, blend)
    original = api["relative_file"](root, bundle["source"]["glb"])
    for group in bundle["sets"].values():
        for name in group["maps"].values():
            if not api["relative_file"](root, name).stat().st_size:
                raise ValueError(f"Empty map: {name}")
    if optimized is not None:
        if original.samefile(optimized):
            raise ValueError("Expected a separate optimized GLB")
        bundle["source"]["glb"] = optimized.resolve().relative_to(root.resolve()).as_posix()
        api["validate"](bundle, root, variants, blend)
    if digest(blend) != sha256:
        raise ValueError("Source changed during bundle validation")
    return dict(sha256=sha256, original=str(original),
                optimized=str(optimized) if optimized is not None else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=exports.__doc__)
    parser.add_argument("validator", type=Path, help="Trusted installed texture_sets/manifest.py")
    parser.add_argument("blend", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("manifest", type=Path)
    output = parser.add_mutually_exclusive_group(required=True)
    output.add_argument("optimized", type=Path, nargs="?")
    output.add_argument("--original-only", action="store_true", help="Check only the manifest GLB")
    parser.add_argument("--variant", dest="variants", action="append", default=[])
    args = parser.parse_args()
    try:
        print(json.dumps(exports(args.validator, args.blend, args.sha256, args.manifest,
                                 args.optimized, args.variants)))
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
        parser.error(str(error))
