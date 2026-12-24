# Recovery, managed sources and exports

Local projects can use [history recovery](#recover-from-history) and
[export validation](#export-and-verify) independently of managed sync.

## Recover from history

When an output fails validation, preserve dirty work and diagnose the broken
link. Rebuild from intact verified inputs first. For a missing, stale or
corrupt input or recipe, proactively locate the last known-good build record
and retrieve its exact source within authorized read access. Never roll back
the current file. Use [check.py](./scripts/check.py) in a reviewed driver.

- **Local** — Look for project history, saved versions or backups such as
  `.blend1`. History is optional. No upstream or Compare & Merge is needed.
- **Managed** — Confirm the target and discover `cm` as below. In 0.11.0
  `cm.sync.repo(target)` loads history. Match `repo.revisions[rid]` by revision
  ID and storage version ID against the build record. The helper calls
  `repo.download(rid, destination)` for that revision. Footprints identify and
  compare tracked snapshots. They contain no recoverable source file. Never
  substitute Pull, latest, a guessed URL or a footprint for the pinned source.

```python
import runpy
historical = runpy.run_path(check_path)["historical"]
# Choose only the applicable source. Use an independently recorded full hash.
if route == "local":
    candidate = historical(scratch, expected_sha256, backup=backup_path)
elif route == "managed":
    repo = cm.sync.repo({"bucket": expected_bucket, "key": expected_key})
    candidate = historical(scratch, expected_sha256, repo=repo, revision=rid, version=vid)
else:
    raise ValueError("Resolve tracking first")
with candidate as path:
    print(path)  # Run the reviewed inspection here before the copy expires.
```

The helper checks bytes only. In an isolated offline Blender process with
`--disable-autoexec`, inspect without running recovered code. Verify scene
identity, managed target and stamped head where applicable, expected Text
and input hashes and compatibility with current dependencies. Diff the
recipe, native inputs, bindings and artist changes against current work.
Review code, imports and paths before any authorized execution.

Stage only the verified missing or damaged inputs or recipe in a scratch
copy of **current** work. Preserve newer edits, stamps and unrelated data.
[Rebuild twice](./scene.md#prove-reproducibility), validate the affected
scene and any requested bundle, then apply only the reviewed repair within
scope and recheck. Never promote the historical file wholesale. If identity,
access, dependencies or results cannot be verified, stop the affected repair,
report the exact missing link and leave current work intact.

## Inspect managed sources before editing or publishing

Verify project instructions, expected bucket and key independently of the
file. Only use authorized storage reads. Inspect the enabled extension's
manifest, module path, source and signatures. Compare & Merge 0.11.0 has no
`agent_guide()`. These calls were checked in its source. For another version
recheck them first. For saved files `blend-sync FILE status` gives the same
status from the [terminal](./cli.md).

```python
import bpy, sys
panel = getattr(bpy.types, "CM_PT_sync", None)
ui = sys.modules.get(panel.__module__) if panel else None
cm = sys.modules.get(ui.__package__) if ui else None
if cm is None:
    raise RuntimeError("Compare & Merge unavailable")
print(cm.__file__, cm.footprint.read_stamp())
```

Check every local scene for the same stamp. Its heads are ancestry, not proof
of publication. With the confirmed target and outside Edit Mode and previews,
`cm.sync.status()` compares the current snapshot with storage. Inspect
`cm.sync.repo(stamp).head()` for the served revision and parents. For unstamped
files check the confirmed target's history independently through the add-on.
Stop on a wrong target or unexplained ancestry. A direct upload can leave
a new master stamped as its predecessor.

If unavailable, inspect local scene properties (`compare_merge_sync`) and
saved file digest offline. Report unverified state and defer sync until a
compatible add-on is available. Versions before 0.6.2 can fail on paged storage
history, so update the add-on first. On an `UNKNOWN` state, unresolved legacy
ancestry or any storage error, report the version, operation and message
without secrets and stop affected work. Never patch around it, upload or copy
a master directly, edit stamps, synthesize footprints or invent history folders.

## Reconcile through Compare & Merge

Use the sidebar for interactive review. Pull and merge can change the session.
Protect artist edits first. These are action boundaries, not a batch script.
For saved files `blend-sync` and `blend-merge` cover the same steps from the
[terminal](./cli.md). The same review and authorization rules apply.

1. Pull upstream through the add-on (`cm.sync.pull()` for a stamped file).
   For a confirmed existing target without a local stamp use the sidebar's
   target selection. Each Pull brings in one independent version, newest first.
   Inspect base, incoming heads, changes and dependencies. When no common base
   was found, `cm.api.merge()` refuses to run. Select an earlier shared file with
   `cm.api.select_base(path)`, or have the artist confirm a two-way review in the
   sidebar (`--two-way` in the terminal). Never set that confirmation yourself
   to get past the error.
2. Review auto-picks and resolve each conflict with the artist's intent in
   mind. Stop for ambiguous destructive choices. Check `cm.api.conflicts()`.
   Apply intended changes with Merge. In 0.11.0 `cm.api.merge()` invokes
   `sync.after_merge()` and can mark automatically. Inspect the resulting stamp.
3. Only use Mark Merged (`cm.sync.mark_merged()`) if the incoming revision
   has been fully accounted for, including deliberate local wins, no conflicts
   remain and `cm.sync.can_mark_merged()` is true. When all compared data already
   matches, use `cm.sync.mark_merged(match=True)`. Read the returned message, since
   a refusal is returned as text and does not raise. Eligibility alone cannot
   decide intent. Repeat Pull and review for remaining heads. Recheck status.
4. With explicit source publication authorization, Push via the add-on
   (`cm.sync.push()` for a stamped file). It stamps, saves and publishes.
   For first publication confirm a new target and use the add-on UI.
   On concurrent changes return to Pull and review. On failure inspect both
   sides before retrying. Never assume an upload completed the history.

## Verify the saved revision

Reopen the exact pushed file in a clean process with Compare & Merge enabled.
Run [check.py](./scripts/check.py) in Blender with the module discovered above
and independently confirmed target values. This reads remote history and
footprint through the add-on. No saves or storage writes.

```python
import runpy
check = runpy.run_path(check_path)
print(check["source"](cm, bpy.data, expected_bucket, expected_key))
```

Require the pushed revision and expected parents on the current remote head,
a matching single local head, readable matching footprint and CURRENT with
zero behind and unchanged snapshot. Compare the returned revision and version
to the publication record. Snapshot equality covers tracked data only. For
byte identity compare full SHA-256 against a trusted remote checksum when
available. Keep the verified local SHA-256 for export.

## Export and verify

For local work identify the exact saved file. Unsaved edits are excluded.
Record its full SHA-256 before export (for example `shasum -a 256 "$SOURCE"`).
For an existing bundle use the recorded digest when available. Otherwise
compute SHA-256 from the saved file and report that only the bundle's
12-character hash links it to the current bytes.
Label local results unpublished. No Compare & Merge or storage access is needed.

For managed releases use the verified post-Push digest above. Bundle validation
alone never proves sync or authorizes publication. Use the project's exporter
and optimizer when requested, without re-saving. Check for implicit saves or
uploads before running scripts. For Texture Sets v1 bundles use
Python 3.11+ and the trusted installed Texture Sets 0.9.0 validator.

```sh
python3 -B "$CHECK" "$TS_DIR/manifest.py" "$SOURCE" "$SHA256" "$MANIFEST" "$OPTIMIZED"
```

For an original-only bundle replace `"$OPTIMIZED"` with `--original-only`.
Always check both files when optimization is part of delivery.
Here CHECK is [check.py](./scripts/check.py). Repeat `--variant slot/original-object-name`
for actual variants. This validates the manifest's original GLB and, if supplied,
substitutes the optimized relative path in memory. It checks full input SHA-256, the
12-character blendHash in manifest and GLB extras, slot and UV metadata,
objects and nonempty external maps. For separate bundles run the helper
on each manifest with `--original-only` and the same digest. For other formats use
project checks covering equivalent invariants. Report unsupported checks.

Also decode the requested GLBs and maps with project tooling. Compare bounds, counts,
attributes, extras, UVs, map dimensions and pixels against expected outputs.
For runtime delivery exercise the final build and variants per [scene.md](./scene.md).
Only deploy derived assets with separate authorization through the project
publisher. Verify served bytes, manifest paths and runtime after deployment.
