---
name: joyco-blender
description: >
  Inspect, edit, bake, sync, export or publish JOYCO Blender scenes through
  Blender MCP, background bpy or the JOYCO terminal commands (blend-diff,
  blend-merge, blend-sync, texture-sets, texel, bezier-export). Use for
  .blend files, generated meshes, material finishes, local JOYCO Texture Sets and color codes, texture rebakes,
  shared UV atlases, lightmap contributors, baked GLBs and packed maps, Compare & Merge,
  Texel Coverage, GLB provenance and runtime fixes for authored assets.
  Reproduce generated outputs, refetch historical revisions and recover missing recipes or corrupt
  inputs. Skip unrelated renderer-only work.
license: MIT
metadata:
  author: joyco-studio
  version: "0.0.3"
---

# JOYCO Blender

1. Check the file path, unsaved edits, project instructions, upstream configuration
   and scene stamps per [scene.md](./scene.md). Preserve artist work.
   - **Local** — With no configured upstream and no stamp, author and validate
     Texture Sets and color codes in Blender, including repeat builds as applicable.
     No credentials, Compare & Merge, Pull, Push, footprint, export or publication required.
   - **Managed** — A configured upstream or any stamp requires the
     [managed checks](./release.md) before editing. Missing credentials,
     add-on failures or unreachable storage never imply local-only status.
     If tracking is unclear, inspect read-only and resolve it before editing.
2. Follow [scene and texture work](./scene.md) for MCP, background jobs,
   geometry, UVs, materials, baking and runtime bindings. Blender owns static
   geometry, finishes and authoring parameters. Runtime owns interaction,
   audio and dynamic shader logic. For saved files, prefer the tested
   [terminal commands](./cli.md) over custom scripts and run `--help` to
   discover them. For Texture Sets, run the discovery snippet in
   [scene.md](./scene.md) and follow the installed `ts.agent_guide()`.
3. On both routes, [prove reproducibility](./scene.md#prove-reproducibility)
   of generated outputs and custom bakes from internal Blender Texts (Register
   off) in a clean scratch reopen. For missing, stale or corrupt inputs or
   recipes, [recover from verified history](./release.md#recover-from-history).
   Preserve native data and manual edits. If evidence is missing, report the
   gap without claiming a repair.
4. For requested bundles, follow [export validation](./release.md#export-and-verify).
   Local validation is independent of sync. Push changes the hash. Export
   from the exact verified saved bytes without saving again.
   Publishing requires separate authorization for the target and action.
   Never upload or copy a master directly, invent history paths or manufacture
   stamps or footprints.
5. Report the source, recipe and input revisions, repeat-run evidence, recovered
   items, preserved edits, unresolved risks and temporary runtime fixes.
   Identify remaining rollout work and distinguish local
   results from verified published revisions.
