---
name: joyco-blender
description: >
  Inspect, edit, bake, sync, export or publish JOYCO Blender scenes through
  Blender MCP or background bpy. Use for .blend files, generated meshes,
  material finishes, local JOYCO Texture Sets and color codes, texture rebakes,
  shared UV atlases, lightmap contributors, baked GLBs and packed maps, Compare & Merge,
  GLB provenance and runtime fixes for authored assets. Skip unrelated
  renderer-only work.
license: MIT
metadata:
  author: joyco-studio
  version: "0.0.1"
---

# JOYCO Blender

1. Check the file path, unsaved edits, project instructions, upstream configuration
   and scene stamps per [scene.md](./scene.md). Preserve artist work.
   - **Local** — With no configured upstream and no stamp, author and validate
     Texture Sets and color codes in Blender. Stop there for authoring tasks.
     No credentials, Compare & Merge, Pull, Push, footprint, export or publication required.
   - **Managed** — A configured upstream or any stamp requires the
     [managed checks](./release.md) before editing. Missing credentials,
     add-on failures or unreachable storage never imply local-only status.
     If tracking is unclear, inspect read-only and resolve it before editing.
2. Follow [scene and texture work](./scene.md) for MCP, background jobs,
   geometry, UVs, materials, baking and runtime bindings. Blender owns static
   geometry, finishes and authoring parameters. Runtime owns interaction,
   audio and dynamic shader logic. Record repeatable generators and custom
   bakes inside the file. For Texture Sets, run the discovery snippet in
   [scene.md](./scene.md) and follow the installed `ts.agent_guide()`.
3. For requested bundles, follow [export validation](./release.md#export-and-verify).
   Local validation is independent of sync. Push changes the hash. Export
   from the exact verified saved bytes without saving again.
   Publishing requires separate authorization for the target and action.
   Never upload or copy a master directly, invent history paths or manufacture
   stamps or footprints.
4. Report the source, edits and preserved work, checks and evidence, unresolved
   risks, temporary runtime fixes and remaining rollout. Distinguish local
   results from verified published revisions.
