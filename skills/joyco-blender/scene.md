# Working in Blender

## Choose the session

Use Blender MCP for the open artist session. Start with read-only inspection.
Check the real scene and view layer, including hidden and excluded collections.
A Compare & Merge preview or Texture Sets preview can hide the original data.
Check project instructions and configuration for a Blender source upstream.
Inspect all local scenes for stamp properties even without Compare & Merge.

```python
import bpy, sys
print(bpy.app.version_string, bpy.data.filepath, bpy.data.is_dirty,
      bpy.context.scene.name, bpy.context.view_layer.name, bpy.context.mode)
print("Stamped scenes", [s.name for s in bpy.data.scenes if s.library is None
                         and not s.is_runtime_data and "compare_merge_sync" in s])
for addon in bpy.context.preferences.addons:
    if addon.module.split(".")[-1] in {"compare_merge", "texture_sets"}:
        print(addon.module, getattr(sys.modules.get(addon.module), "__file__", None))
```

Treat even a malformed stamp as a reason to investigate managed history.
The optional [check.py](./scripts/check.py) function `workflow(bpy.data, upstream)`
takes True for configured, False for confirmed absent or None for unknown.
An installed add-on alone says nothing about the project's upstream.

For reproducible saved-file inspections or isolated generation, use a separate
process with the project's Blender build and a reviewed script, for example

```sh
"$BLENDER" --background --disable-autoexec "$SOURCE" --python-exit-code 1 --python "$SCRIPT"
```

Background bpy sees disk only. Recheck enabled extensions there. Avoid UI-only
operators, check polls and results, and restore mode, selection, visibility,
frame, render settings and active UVs after temporary changes. Keep experiments
in scratch outputs and preserve relative dependencies. Never save a stale
background session over a live file. Protect dirty work before any reload.

## Inspect Texture Sets before material, bake or bundle work

```python
import bpy, sys
panel = getattr(bpy.types, "TS_PT_sets", None)
ts = sys.modules.get(panel.__module__) if panel else None
if ts is None:
    print("Texture Sets is not enabled")
elif callable(getattr(ts, "agent_guide", None)):
    print(ts.agent_guide())
else:
    print("This version of Texture Sets has no agent guide")
```

Follow that guide for the running version. Report missing support and pause
dependent actions instead of guessing calls. Inspect original bindings,
unassigned meshes, validation findings, material users and custom scripts.

For local authoring, check the intended scope before and after changes. Where
the guide supports them, inspect `ts.list_slots()`, `ts.list_sets()`,
`list(ts.bindings())`, `ts.unassigned()` and `ts.validate()`. Confirm each
in-scope mesh has the intended color codes and each required map has its
receivers and UVs. A procedural slot can use zero sets. Report unresolved
issues and unsaved edits. No bundle or remote verification is needed.

- A TS color code such as `TS.brass` identifies the exported unlit slot
  `brass`. The swatch aids inspection. Preserve the artist's source material.
- A TX group such as `TX.props` owns external maps for a UV layer. Receivers
  specify bake destinations. Runtime code selects zero or more groups per
  slot or object variant. Never infer bindings by matching names or colors.
- Trace each shared image datablock across all sets, nodes, receivers and
  scripts. Include indirect lighting contributors and exclusions. A change to
  a shadow caster can invalidate other objects' lightmaps.

## Edit and regenerate

Inspect linked data and shared meshes before editing. Preserve object names,
pivots, transforms, parentage, modifiers, instances, attributes and artist UVs.
Compare evaluated meshes before and after, checking scale, bounds, winding,
normals, seams and material indices. Inspect UV ranges, degeneracy, unintended
overlap across all atlas owners, texel density and padding at target resolution.
Keep export channel order and distinguish intentional mirrored islands from
unique bake space. Coordinate a full rebake before repacking a shared atlas.

Store repeatable generation and custom bake recipes in local internal Blender
Texts with Register off. Update the owning Text. Record inputs, parameters,
dependencies, execution steps, outputs and invalidation conditions. For geometry
include coordinate space, attributes and replaceable outputs, with a custom
property on each generated object pointing back to its Text. For custom images
use the guide's script assignment and record dimensions, precision, color
space, packing, ranges and decoding. Review code before authorized execution.

Bake into a working image. For partial updates seed existing pixels, disable
clearing and verify unaffected islands. Check margins, seams, channels and
lighting against a preview before replacing any shared result. Rerun recipes
to check equivalent results without duplicate objects or cumulative changes.
Pack required inputs and outputs with their assignments when saving.
Report missing or stale recipes even if the bake script was approved earlier.

## Match the runtime

Trace the actual registry, object variants and shader inputs. Resolve the
original object-specific binding before the base slot. Use manifest
`slots[code].uvChannels[sets[name].uv]` and check optional UVs per primitive.
Check map paths relative to the manifest, color space, channel decoding and
vertical orientation. Test representative cameras and interaction states.
Move static mesh patches, finish values and alignment offsets into Blender
or exported parameters. If temporarily blocked, isolate any necessary runtime
workaround, document its reason and removal condition, then remove and retest
it when the corrected asset lands.
