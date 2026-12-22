# Managed sources and exports

For local authoring use [scene.md](./scene.md). For a requested local bundle
go directly to [export and verify](#export-and-verify).

## Inspect managed sources before editing or publishing

Verify project instructions, expected bucket and key independently of the
file. Only use authorized storage reads. Inspect the enabled extension's
manifest, module path, source and signatures. Compare & Merge 0.6.1 has no
`agent_guide()`. These calls were checked in its installed source.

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
compatible add-on is available. In 0.6.1 `cloud.Client.versions()` indexes
`response["versions"]`. Workers has returned a bare list. Report the version,
operation and response shape without secrets. Stop affected work on that
mismatch. Never patch around it, upload or copy a master directly, edit stamps,
synthesize footprints or invent history folders.

## Reconcile through Compare & Merge

Use the sidebar for interactive review. Pull and merge can change the session.
Protect artist edits first. These are action boundaries, not a batch script.

1. Pull upstream through the add-on (`cm.sync.pull()` for a stamped file).
   For a confirmed existing target without a local stamp use the sidebar's
   target selection. Inspect base, incoming heads, changes and dependencies.
   Review two-way comparisons explicitly when no common base was found.
2. Review auto-picks and resolve each conflict with the artist's intent in
   mind. Stop for ambiguous destructive choices. Check `cm.api.conflicts()`.
   Apply intended changes with Merge. In 0.6.1 `cm.api.merge()` invokes
   `sync.after_merge()` and can mark automatically. Inspect the resulting stamp.
3. Only use Mark Merged (`cm.sync.mark_merged()`) if the incoming revision
   has been fully accounted for, including deliberate local wins, no conflicts
   remain and `cm.sync.can_mark_merged()` is true. Eligibility alone cannot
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
Python 3.11+ and the trusted installed Texture Sets 0.8.0 validator.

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
