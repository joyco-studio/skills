# Group surfaces and budget texels

Group by shading, visibility, update frequency and first use. A cap visible
in the opening room can pull a whole story reward into startup if they
share an atlas. Retain a separate sheet when their loading phases differ.
Check the extra draw calls against the saved transfer.

## Choose the representation

- Fixed diffuse surfaces can store linear color × lighting, encoded once
  for display sampling. Reserve highlight headroom with a measured scale
  and undo it in the shader. Don't add the same ambient diffuse twice.
- Repeated patterns usually need tiled UV0 plus unique light UVs. Keep
  the tiling transform and padding when extracting crops. A repeating
  color island cannot address two different baked shadows.
- Keep live reflections for glass and polished metal. Preserve cutout
  coverage and separate opaque, masked and blended draw behavior. When a
  prop moves, check that its old location's light fades out and returns.
- If an HDR fallback dominates memory, test linear data encoding such as
  log2(1 + kL) / range. Choose constants from the bake's dark values and
  peaks. Check for clipping. Invert before varying intensity and compare
  shadows after block compression. Check EXR scanline order against the
  actual GPU upload.

## Validate density at the closest view

Run from the host project with its installed Three.js:

```sh
node <skill-dir>/scripts/glb-metrics.mjs model.glb 2048x2048
```

Use a self-contained GLB without Draco or meshopt. The tool skips images,
uses the default scene, assumes raw UVs without texture transforms and
reports a triangle range per matching primitive. Apply any runtime transforms
or repeat factors separately. The JSON reports initial-pose world area, sampled UV area, degeneracy,
tangents and texels per world unit per mesh and UV set. Supply the actual
sheet dimensions for that channel. UV triangle area counts repeats and
overlaps, so it cannot measure unique coverage. For a merged mesh,
inspect the relevant face range with the optional zero-based
`meshName firstTriangle endExclusive` arguments on the matching source
export. Never reuse face ranges after reindexing without checking them.

Compare with drawing-buffer height / (2 × distance × tan(vertical FOV / 2))
at the closest perspective view. Inspect thin axes and local island
footprints separately. A face with 75 × 151 color texels but 9 × 19 light
texels loses most of its pattern if a combined bake inherits the light
layout. Check fabrics, stitching, small signs, stripes and hard shadows.

Allocate density per island where needed. Recheck neighboring props after
repacking. A local improvement can shrink every other island. Compare a
slightly larger block-aligned atlas against a global quality increase.
Dilate borders for the actual filters and mips. Translate islands by whole
texels where possible. Rotating UVs for tangent-space normals requires
a matching change of basis. Preserve a reproducible mapping, source hashes,
encoder settings and the matching model, shader and texture revisions.
