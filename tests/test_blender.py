import hashlib
import json
import os
from pathlib import Path
import runpy
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock

SCRIPT = Path(__file__).resolve().parents[1] / "skills/joyco-blender/scripts/check.py"
CHECK = runpy.run_path(str(SCRIPT))
VALIDATOR = os.getenv("TS_VALIDATOR")


class Routing(unittest.TestCase):
    class Scene(dict):
        library = None
        is_runtime_data = False

    def test_local_without_compare_merge(self):
        data = NS(scenes=[self.Scene()])
        self.assertEqual(CHECK["workflow"](data, False), "local")
        with self.assertRaises(ValueError):
            CHECK["workflow"](data)

    def test_configured_without_stamp(self):
        self.assertEqual(CHECK["workflow"](NS(scenes=[self.Scene()]), True), "managed")

    def test_any_stamp_requires_managed_checks(self):
        for stamp in ['{"heads":["new"]}', "broken"]:
            data = NS(scenes=[self.Scene(), self.Scene(compare_merge_sync=stamp)])
            for upstream in (False, True, None):
                self.assertEqual(CHECK["workflow"](data, upstream), "managed")


class History(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.current = self.root / "historical.blend"
        self.current.write_bytes(b"artist work")
        self.scratch = self.root / "scratch"
        self.scratch.mkdir()
        self.good = b"known good"
        self.sha = hashlib.sha256(self.good).hexdigest()
        self.repo = NS(revisions={"old": NS(id="old", version="v1", url="fixture")},
                       download=Mock(side_effect=lambda rid, dest: Path(dest).write_bytes(self.good)))

    def tearDown(self):
        self.assertEqual(self.current.read_bytes(), b"artist work")
        self.assertEqual(list(self.scratch.iterdir()), [])

    def fetch(self, **kwargs):
        return CHECK["historical"](self.scratch, self.sha, **kwargs)

    def test_backup(self):
        backup = self.root / "scene.blend1"
        backup.write_bytes(self.good)
        with self.fetch(backup=backup) as path:
            self.assertTrue(path.is_relative_to(self.scratch))
            self.assertEqual(path.read_bytes(), self.good)
            path.write_bytes(b"scratch edit")
        self.assertEqual(backup.read_bytes(), self.good)

    def test_untrusted_backup(self):
        with self.assertRaisesRegex(ValueError, "mismatch"), self.fetch(backup=self.current):
            self.fail("Unexpected source exposed")

    def test_exact_revision(self):
        with self.fetch(repo=self.repo, revision="old", version="v1") as path:
            self.repo.download.assert_called_once_with("old", str(path))
            self.assertEqual(path.read_bytes(), self.good)

    def test_unknown_or_unpinned(self):
        for rid, vid in [("missing", "v1"), ("old", "v2"), ("old", None)]:
            with self.assertRaises(ValueError), self.fetch(repo=self.repo, revision=rid, version=vid):
                self.fail("Unexpected source exposed")
        self.sha = self.sha[:12]
        with self.assertRaises(ValueError), self.fetch(repo=self.repo, revision="old", version="v1"):
            self.fail("Short digest accepted")
        self.repo.download.assert_not_called()

    def test_failed_download(self):
        def interrupted(rid, dest):
            Path(dest + ".part").write_bytes(b"partial")
            raise ConnectionError()

        self.good = b"wrong bytes"
        with self.assertRaises(ValueError), self.fetch(repo=self.repo, revision="old", version="v1"):
            self.fail("Corrupt file exposed")
        self.repo.download.side_effect = interrupted
        with self.assertRaises(ConnectionError), self.fetch(repo=self.repo, revision="old", version="v1"):
            self.fail("Partial file exposed")


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.blend = self.root / "scene.blend"
        self.blend.write_bytes(b"saved bytes")
        self.sha = hashlib.sha256(self.blend.read_bytes()).hexdigest()
        self.stamp = dict(bucket="project", key="scene.blend", heads=["new"])
        self.head = NS(id="new", parents=("old",), version="v2", footprint_url="fixture")
        self.status = dict(state="CURRENT", changed=False, behind=0)
        self.data = NS(filepath=str(self.blend), is_dirty=False, objects=[])
        self.cm = NS(
            S=NS(active=False),
            footprint=NS(read_stamp=lambda scenes=None: self.stamp, local_scenes=lambda: [1]),
            session=NS(snapshot_current=lambda: {"mesh": "local"}),
            sync=NS(repo=lambda stamp: NS(head=lambda: self.head),
                    status_of=lambda repo, stamp, current: self.status),
        )

    def source(self):
        return CHECK["source"](self.cm, self.data, "project", "scene.blend")

    def test_synced(self):
        report = self.source()
        self.assertEqual(report["sha256"], self.sha)
        self.assertEqual(report["parents"], ("old",))

    def test_storage_failure_propagates(self):
        for error in (PermissionError, ConnectionError, RuntimeError):
            def unavailable(stamp):
                raise error()
            self.cm.sync.repo = unavailable
            with self.assertRaises(error):
                self.source()

    def test_stale_or_divergent(self):
        for heads in [["old"], ["new", "old"]]:
            self.stamp["heads"] = heads
            with self.assertRaises(ValueError):
                self.source()

    def test_missing_footprint(self):
        self.head.footprint_url = ""
        with self.assertRaises(ValueError):
            self.source()

    def test_unverified_snapshot(self):
        for changed in [None, True]:
            self.status.update(changed=changed, state="UNKNOWN" if changed is None else "AHEAD")
            with self.assertRaises(ValueError):
                self.source()

    def test_wrong_target(self):
        self.stamp["bucket"] = "other"
        with self.assertRaises(ValueError):
            self.source()

    def test_resaved(self):
        self.blend.write_bytes(b"resaved")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            CHECK["exports"](None, self.blend, self.sha, None, None)

    @unittest.skipUnless(VALIDATOR, "Set TS_VALIDATOR to installed texture_sets/manifest.py")
    def test_bundle(self):
        # Minimal GLB metadata for the installed validator, no renderer needed.
        tag = dict(schema="joyco.texture-sets", version=1, blendHash=self.sha[:12])
        doc = dict(asset=dict(version="2.0", extras=dict(joyco=tag)),
                   extensionsUsed=["KHR_materials_unlit"],
                   materials=[dict(name="metal", extensions=dict(KHR_materials_unlit={}),
                                   extras=dict(joyco=dict(uvLayers=["Atlas"])))],
                   nodes=[dict(name="Door", mesh=0)], accessors=[dict(count=3)],
                   meshes=[dict(primitives=[dict(material=0, attributes=dict(POSITION=0, TEXCOORD_0=0))])])
        raw = json.dumps(doc).encode()
        raw += b" " * (-len(raw) % 4)
        glb = struct.pack("<4sIII4s", b"glTF", 2, len(raw)+20, len(raw), b"JSON") + raw
        original, optimized = self.root / "original.glb", self.root / "optimized.glb"
        original.write_bytes(glb)
        image = self.root / "color.png"
        image.write_bytes(b"fixture")
        manifest = self.root / "manifest.json"
        bundle = dict(schema=tag["schema"], version=1,
                      source=dict(blend=self.blend.name, glb=original.name, blendHash=self.sha[:12]),
                      slots=dict(metal=dict(objects=["Door"], color=[1]*4, area=1,
                                            uvCoverage=1, uvChannels=dict(Atlas=0))),
                      sets=dict(props=dict(uv="Atlas", maps=dict(color=image.name))))
        contents = json.dumps(bundle)
        manifest.write_text(contents)

        def verify(path=optimized):
            return CHECK["exports"](VALIDATOR, self.blend, self.sha, manifest, path, ["metal/Door"])

        command = [sys.executable, "-B", SCRIPT, VALIDATOR, self.blend, self.sha, manifest]
        local = subprocess.check_output([*command, "--original-only"])
        self.assertIsNone(json.loads(local)["optimized"])
        self.blend.write_bytes(b"other saved source")
        with self.assertRaises(ValueError):
            CHECK["exports"](VALIDATOR, self.blend, CHECK["digest"](self.blend), manifest, None)
        self.blend.write_bytes(b"saved bytes")
        optimized.write_bytes(glb)
        self.assertEqual(json.loads(subprocess.check_output([*command, optimized])), verify())

        verify()
        self.assertEqual(manifest.read_text(), contents)
        for path in [original, optimized]:
            path.write_bytes(glb.replace(b"Atlas", b"Other"))
            with self.assertRaises(ValueError):
                verify()
            path.write_bytes(glb)
        image.write_bytes(b"")
        with self.assertRaises(ValueError):
            verify()
        image.unlink()
        with self.assertRaises(ValueError):
            verify(None)
