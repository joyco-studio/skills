---
name: realtime-asset-budget
description: >
  Audit real-time Three.js, WebGL/WebGPU and glTF asset budgets. Use for
  transfer size, texture VRAM, PBR map selection, atlases, UV density,
  lighting bakes, compression, progressive loading, mobile tiers, mesh
  simplification, materials and draw calls. Produce a measured plan and
  identify fidelity risks. Use three-best-practices for implementation and
  renderer bugs, and trace-audit for captured performance traces.
user-invocable: true
argument-hint: "[path to project or assets]"
license: MIT
metadata:
  author: joyco-studio
  version: "0.0.1"
---

# Real-time Asset Budget

Look at a real-time 3D project and work out, object by object and map by map, the leanest set of assets that keeps the look. Every texel, channel, vertex attribute, material and draw call has to earn its place. The result is a plan with numbers.

**Report-only by default.** If the user has requested implementation, work within that scope. Stage reproducible asset variants when inputs and tools are available. Identify missing source files or decisions for any work that still needs the art team. Keep publication separate unless requested.

## When to use

- A scene downloads too much, uses too much VRAM, crashes or reloads on mobile, or stutters while uploading textures.
- The team is about to bake or export assets and wants to decide the texture layout first.
- Someone asks whether to bake light into the base color or use a lightmap, how to pack ORM or masks, whether to atlas, or what resolution a map needs.
- Many materials or draw calls, or one material per object.

Not for: render-loop ownership, disposal, shader compile hitches or DOM sync (`three-best-practices`), or reading a Chrome trace (`trace-audit`). Once the plan is approved, implement the runtime side under `three-best-practices`.

## Mental model

**Three budgets that trade against each other.**

1. **Transfer**: bytes over the network before first interaction, then per chapter or route.
2. **VRAM**: decoded dimensions × format bpp × (1 + ⅓ for mips) × layers. A 2048² PNG is about 0.5–3 MB to download but **21.3 MiB** on the GPU. The same map as KTX2 is 5.3 MiB (8bpp) or 2.7 MiB (4bpp). Render targets, shadow maps, PMREM and the drawing buffer count too.
3. **Frame**: draw calls (primitives × passes), shader programs, texture samples per fragment, overdraw, vertex count, and per-frame CPU work spent on things that never change (matrix updates on static nodes, shadow maps re-rendered for static casters).

A fourth, unwritten budget is the **pipeline**: a plan that needs re-UVing 300 objects in Blender is worth nothing if nobody can re-bake. Ask.

**The elimination ladder.** Run it for every map, top to bottom, and stop at the first rung that holds:

1. **Delete**: never seen at the closest view, or constant, so it becomes a factor or uniform.
2. **Derive**: compute it in the shader (gradients, fresnel, noise), store it as vertex color, or fold it into another map (AO into the lightmap, normal detail into baked light).
3. **Share**: dedupe identical images, and reuse one map across materials.
4. **Pack**: put it in free channels of a map with the same UV set, color space, resolution and lifetime.
5. **Group**: atlas, texture array, trim sheet or palette, so that materials and meshes can merge.
6. **Shrink**: size it to the texel density the closest view actually resolves.
7. **Compress**: choose the format for the content (ETC1S, UASTC, WebP/AVIF).

**Split signals by spatial frequency.** High-frequency detail that repeats belongs in a small tiling texture. Low-frequency signal that is unique across the surface (light, AO, grime gradients) belongs in a low-res map on its own non-overlapping UV set. Merge the two into one baked texture only when they have about the same frequency or the surface is small. Tiling with a lightmap saves memory only as far as the lightmap can be coarser than the detail. If the light needs the same texel spread as the detail (hard contact shadows, small stylized props), the tiling saved nothing, so bake it all into one unique texture. The break-even math is in [`decision-matrix.md`](./decision-matrix.md#2-lighting-strategy).

## Workflow

### 1. Inventory: measure before asking

**Find what actually ships first.** The code is the source of truth, not the folder. Projects often load through an asset helper or manifest from a CDN (`asset('/textures/…')`, a Susano manifest, `*.assets.ts`), so the files in `public/` can be stale sources while the real runtime set lives elsewhere. Read the manifests, and when the runtime files are only on the CDN, get them (or their sizes from the Network panel) before estimating.

Then run the bundled inventory script on the models and textures. It reads files only:

```sh
uv run <skill-dir>/scripts/inventory.py public --src .            # models + loose textures, with code references
uv run <skill-dir>/scripts/inventory.py <dirs-or-files…> --json   # for your own analysis
```

(`python3 -I scripts/inventory.py …` works too if Pillow and NumPy are installed.) Directories are scanned for models (`.glb`, `.gltf`) and loose textures (`.png`, `.jpg`, `.webp`, `.avif`, `.gif`, `.ktx2`).

- **Model images:** size, format, transfer bytes, estimated VRAM, the material slots and UV sets that use each one, and the wrap mode.
- **Loose textures:** size, format and estimated VRAM. KTX2 files are read for format, mips and 3D depth, including uncompressed formats like R8 volumes. For Basis images, compare the assumed `vram` with `fallbackVramBytes` in JSON. The fallback replaces the compressed estimate on that device. Add both only if both allocations actually coexist.
- **Flags:** solid colors, grayscale images, unused alpha, constant channels, non-power-of-two sizes, PNG/JPG that would be 4–8× smaller in VRAM as KTX2, dead PBR maps (zero factors, unlit materials), per-primitive UV ranges (tiling shows up outside 0..1), unused tangents, separate AO + MR images, meshes referenced by many nodes (instancing candidates), and identical images in several places.
- **`--src <dir>`:** finds where each loose texture is referenced. It matches the path under the web root, then partial names for paths built at runtime (template literals, globs, directories). It labels each one as *loaded as a texture*, *page image* (`<img>`/CSS, excluded from the 3D texture total and packing hints), *referenced from code* (read it to decide), *only in tests/docs/configs*, or *not referenced*. These labels are heuristics from the referencing lines: read the line before you act on one.

Treat hints as candidates. A directory total can include mutually exclusive profiles and source copies. Measure fresh boot, a progressed save and first use separately. Track when network, decode, GPU preparation and the UI gate finish. Distinguish saved bytes from a measured change in time to interaction.

When three-best-practices is available, use its asset rules and scripts to measure per-mesh UV density, compare GPU upload formats and capture matched browser views. A source export and a regrouped raw export answer different questions.

Then read what the code does to those assets, because the GLB is not the whole story:

```sh
rg -n "TextureLoader|KTX2Loader|RGBELoader|EXRLoader|HDRLoader|CubeTextureLoader|VideoTexture|CanvasTexture|DataTexture|useTexture|useGLTF|useKTX2|Mesh(Basic|Lambert|Phong|Standard|Physical|Toon|Matcap)Material|ShaderMaterial|NodeMaterial|lightMap|aoMap|envMap|\.channel\b|repeat\.set|RepeatWrapping|colorSpace|anisotropy|castShadow|shadow\.mapSize|InstancedMesh|BatchedMesh|mergeGeometries|PMREMGenerator|matrixAutoUpdate|matrixWorldAutoUpdate|shadowMap\.autoUpdate|frameloop|invalidate\(|useFrame|setAnimationLoop" --glob '!node_modules'
```

Note textures loaded outside the GLB, materials replaced at runtime, colors set in code (configurators), shadow casters, env maps and post-processing targets. If the app runs, record the runtime baseline in the scene's normal state: `renderer.info.memory` (textures, geometries), `renderer.info.render.calls` and triangles, `renderer.info.programs?.length`, and transfer by type from the Network panel. Check the `renderer.info` shape against the installed renderer, because WebGPU differs. To look at a model by eye, use the JOYCO [GLTF inspector](https://hub.joyco.studio/toolbox/gltf). If `.blend` sources are in the repo and the Blender MCP is connected, read UV maps and bake setups there instead of guessing.

### 2. Interview: ask only what the inventory can't answer

Answer what you can from code and assets first, and mark those answers as *inferred*. Ask only unresolved questions that would change the plan, using the available question tool or chat. These answers drive the matrix:

**Experience**
- What kind of experience is it: product viewer, scroll-driven scene, explorable world, configurator, game? How long is a session?
- Target devices, and the low-end device to protect? Mobile share?
- Load budget: bytes or seconds before first interaction? Is there a loader? Can chapters or routes load later?

**Camera**
- How free is the camera: fixed, on rails or scroll, limited orbit, free? What is the closest distance per object group? Which sides are never seen?
- FOV and DPR cap? (These drive texel density.)

**Lighting**
- Does lighting change at runtime (time of day, switches, moving lights)? Do objects move relative to the light?
- Is the look built on hard shadows and contact shadows, or on soft GI and AO?
- How much do moving reflections and specular highlights matter?

**Materials**
- Which materials change at runtime (color swaps, hover states, dissolves, video)?
- Which surfaces are hero (seen up close) and which are set dressing?
- Is the art photoreal, stylized flat color, or painterly?
- Which transparency matters (glass, foliage, decals)?

**The PBR set (per material group, only what's still open after §2 and the inventory)**

Don't assume the full set is needed because the exporter wrote it. Ask in visual terms, and use the per-map questions in [`decision-matrix.md` §3](./decision-matrix.md#3-the-pbr-set-which-maps-each-material-needs):
- *Base color*: does it show pattern, print or wear up close, or is it one color?
- *Alpha*: is anything actually see-through or cut out, or does the whole object just fade?
- *Normal*: does moving light or a moving camera ever show bumps catching light?
- *Occlusion*: is most of the light ambient or env (AO shows) or direct (AO barely shows)? Is there SSAO in post?
- *Roughness*: do reflections vary across the surface (smudges, wear), or is it one finish?
- *Metalness*: does one surface mix bare metal and paint, or is each part all one or the other?
- *Emissive*: does it glow? In one color or many? Animated?
- *Clearcoat, sheen, transmission and other extensions*: is the effect visible at all from where the camera gets?

**Objects and pipeline**
- What animates, is skinned, or is spawned at runtime?
- What never moves after load (architecture, props, set dressing), and what moves only on interaction (doors, pickups)? Do the lights or shadow casters ever move?
- What repeats, and do the copies need different lighting or colors?
- Do source files exist, and who can re-UV and re-bake? How much time is there?

### 3. Classify every surface

Give each material and object group one archetype (A–J in [`decision-matrix.md`](./decision-matrix.md#1-surface-archetypes)). Do this for each surface, not each file. One GLB often holds a hero object, tiling floors and repeated props, and they get different answers.

### 4. Decide, in this order

Open [`decision-matrix.md`](./decision-matrix.md) and decide each surface in this order, because each step limits the next:

1. **Lighting strategy** (§2): realtime, realtime + baked AO, lightmap on a second UV set, everything baked into the base color, or matcap. Run the tiling break-even when a surface tiles.
2. **The PBR set** (§3): for every material group, decide whether base color, alpha, normal, occlusion, roughness, metalness, emissive, height and extension maps are each a texture, a factor, derived, folded into another map, or dropped. The lighting strategy settles many of them, the inventory settles most of the rest, and only the remaining ones become questions.
3. **Packing** (§4): channel layouts, and which surviving maps can share a texture.
4. **Grouping** (§5): atlas, array, trim sheet, palette, or keep separate. Split by loading phase.
5. **Resolution** (§6): from the closest view distance, scaled per role, with a mobile tier.
6. **Format** (§7): per content type.
7. **Geometry, draw calls and programs** (§8–9): attributes, compression, merging, instancing, material collapse, shadows.
8. **Freeze what never changes** (§10): sort objects by motion (never, on interaction, always). Freeze local matrices and shadow maps for the static set, flatten transform-only nodes, and render on demand when nothing moves.

### 5. Estimate and report

Compute before and after for transfer, VRAM, texture count, materials, programs, draw calls and vertices. Show the arithmetic so it can be checked. Write the report in the shape of [`report-format.md`](./report-format.md). Name every trade-off that changes the look, such as specular baked into a fixed camera view, colored GI lost on a configurator, or softer shadows from a coarse lightmap. Each of those is a design call for a person, not a silent optimization.

### 6. After approval

Preserve a matching renderer and export for each baseline. Compare original → regrouped raw → compressed desktop → phone tier from the same camera. Cross-test geometry and texture codecs separately on a regression. Verify the actual requests and inspect the rendered results. Record the source hashes, UV layout, bake, encoder, runtime binding and rollback as one change. Use the encoder versions the project already uses, and check CLI flags with `--help` rather than copying them from memory.

## Pitfalls

- **Don't count file size as VRAM.** JPG, PNG, WebP and AVIF all decode to RGBA8. A tiny palette PNG is fine, but ten 2K JPGs are 213 MiB on the GPU.
- **Don't put a lightmap on overlapping or tiling UVs.** The light will tile too. A lightmap needs its own non-overlapping UV set (uv1). Repeated instances share UVs, so they share light unless each gets its own atlas region.
- **Don't assume the full PBR set.** Exporters write base color, ORM and normal for everything. A dead factor (`metallicFactor` 0, a missing `emissiveFactor`, which defaults to black) makes its texture useless. In three.js, AO only darkens indirect light, so it barely shows in a scene lit by direct lights.
- **Don't keep the normal map under fully baked lighting.** If the surface is unlit and has no specular, the normal detail is already in the bake, so the normal map and the tangents are dead weight.
- **Don't pack color and data together.** sRGB color (albedo, emissive) and linear data (ORM, masks, normals) need different color spaces. Alpha in an sRGB texture is linear, so it can hold a mask. See the [color spaces log](https://hub.joyco.studio/logs/10-color-spaces-srgb-linear).
- **Don't use ETC1S for packed data, normals or smooth gradients.** Its correlated channels and blocks smear unrelated channels and band lightmaps. Use UASTC.
- **Don't atlas across loading phases or opacity.** An atlas loads all or nothing, and one transparent tile makes the whole texture RGBA.
- **Don't merge meshes past the culling granularity.** One mesh for the whole world means no frustum culling. Merge by spatial chunk.
- **Don't recommend 8K textures.** 4096 is the safe ceiling on the web, and even that needs a reason.
- **Don't count a draw call per object.** Shadow, depth, transmission and post passes multiply submissions.
- **Don't optimize what the camera never shows.** Check camera freedom before spending texels on the backs of objects.

## Checklist

- [ ] The runtime asset set came from the code and manifests (including CDN-hosted files), not just the local folder.
- [ ] Inventory ran on every runtime model and texture, and code-loaded textures and materials are accounted for.
- [ ] Every interview answer is marked *user* or *inferred*. Unknowns are listed, not assumed silently.
- [ ] Every surface has an archetype and a lighting strategy, and tiling surfaces have the break-even worked out.
- [ ] Every material group has a verdict for each map of the PBR set (texture, factor, derived, folded, drop), with its reason.
- [ ] Every surviving map has an owner texture, channel, UV set, color space, resolution and format.
- [ ] Before and after numbers show the arithmetic and include render targets, shadow maps and env maps.
- [ ] Every object is sorted by motion (never, on interaction, always), and the static set has a freeze plan (matrices, shadows, instances, render on demand).
- [ ] Every visual trade-off is listed as a design call.
- [ ] Asset-side steps are ordered and match the team's ability to re-bake.
- [ ] Changes stayed inside the requested scope. Record what remains local, published or unverified.
