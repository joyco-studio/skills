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

Run this read-only check in the Blender session containing the user's scene.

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

Use the returned guide for the installed version's API and workflow. If the guide is unavailable, report the reason when the task requires Texture Sets. Avoid guessing at extension APIs.
