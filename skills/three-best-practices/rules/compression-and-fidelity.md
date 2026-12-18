# Isolate loss before spending more bytes

Use the comparison states in [visual comparison](visual-comparison.md).
Pin the camera on the reported patch. Verify the mesh, material variant,
texture channel, UV transform and response actually used by that draw.

| Observation | Next controlled check |
| --- | --- |
| A seam remains with lossless maps | Hold geometry fixed and compare the imported and replacement material settings. Check normal scale, tangent presence, handedness, UV channel, side and color space. |
| Damage appears after regrouping | Check local texel footprint, edge dilation, sampling orientation, merged material slots and stale model/atlas pairings. |
| Only compressed geometry fails | Decode it. Compare triangles by position and attribute seams, accounting for vertex reordering. Locate collapsed UV triangles on the affected faces. |
| Only encoded textures fail | Decode the actual target format and compare covered texels, mip behavior and mask threshold crossings. Vary resolution, encoding and RDO independently. |
| Only a device tier fails | Check selected URLs, actual transcode format, mip completeness, memory fallback and sampler settings on that device. |

## Three.js normal maps

Inspect the installed GLTFLoader's final material assignment, including
its derivative-tangent branch. In versions that negate normalScale.y
for geometry without tangents, an external replacement must preserve
that effective scale, including authored magnitude. A default (1, 1)
can introduce triangular breaks on mirrored UV islands even with the
same pixels. Preserve the sign when tuning strength. Do not flip every
normal map or apply a second correction to meshes with authored tangents.
Check shared materials used on both kinds of mesh.

If testing explicit tangents, generate them from the original UVs before
lossy quantization. Verify a finite unit tangent, orthogonality and the
sign of cross(N,T) × w against increasing V. Preserve vertex splits.
A high degenerate-triangle count elsewhere cannot explain a local seam.

## Preserve functional data

Compare node and clip names, skins, morphs, extra UV sets, custom attributes,
interaction anchors, alpha tests and animation poses after every export.
Treat texture stripping and geometry simplification separately. Check what
the runtime samples before removing a channel. Data maps stay linear.
Renormalize resized normals and avoid premultiplying by an unrelated mask.
A codec can reduce bytes while introducing holes in thin cutouts. Keep a
per-map exception when the visual or functional comparison warrants it.
