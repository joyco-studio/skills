---
name: blender-texture-sets
description: >
  Inspect Blender scenes for JOYCO Texture Sets when baking or rebaking
  textures, editing shared UV atlases, changing lightmap contributors, or
  exporting baked GLBs and packed maps through Blender Python or MCP.
license: MIT
metadata:
  author: joyco-studio
  version: "0.0.1"
---

# Blender Texture Sets

Start with a read-only check in the Blender session containing the user's scene. Resolve the enabled extension from its registered panel so this works across extension repositories.

```python
import bpy, sys
panel = getattr(bpy.types, "TS_PT_sets", None)
ts = sys.modules.get(panel.__module__) if panel else None
print(bpy.data.filepath, bpy.context.scene.name)
if ts is None:
    print("Texture Sets is not enabled")
elif hasattr(ts, "agent_guide"):
    print(ts.agent_guide())
else:
    print(ts.__doc__, getattr(getattr(ts, "prepare", None), "__doc__", None))
```

Use the installed guide for version-specific instructions. When the extension exposes `bindings`, inspect `list(ts.bindings())` before editing. Match the requested asset to its source materials, destination images, UVs and other receivers. If the scene has no relevant sets, use ordinary Blender tools. If the task explicitly requires missing extension features, identify the gap before modifying the asset.

Use native Blender operations for the requested procedure. Preserve unrelated atlas regions and artist data. Review any embedded scripts before considering execution. Report what was baked, how it was checked, and whether results were packed or saved.
