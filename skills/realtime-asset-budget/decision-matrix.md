# Decision matrix

The reference for workflow steps 3–4 in [`SKILL.md`](./SKILL.md). Work through it per surface, in section order. Each section narrows the choices for the next.

Three.js specifics below were true as of r16x–r17x. Check exact property names (`texture.channel`, `lightMapIntensity`, KTX2 transcoder targets, HDR support) against the installed version before writing code.

---

## 1. Surface archetypes

| | Archetype | Typical examples | Default direction |
|---|---|---|---|
| **A** | Unique static surface, static light | hero prop, room shell with unique UVs, diorama | Bake all lighting into the base color. Unlit, one texture. |
| **B** | Tiling surface | floors, walls, terrain, fabric, brick | Small tiling texture, plus a lightmap on uv1 *or* a unique bake (break-even, §2) |
| **C** | Repeated prop (same mesh in many places) | chairs, trees, lamps, crates | Shared texture with object-space AO baked in. Light by realtime or probes. |
| **D** | Moves relative to the light, or the light changes | characters, vehicles, time-of-day scenes, spawned objects | Realtime lighting. Bake only object-space AO. |
| **E** | Material changes at runtime | configurator colors, hover tints, swaps | Keep base color as a uniform or a separate map. Multiply grayscale light over it. |
| **F** | Flat or stylized color | low-poly worlds, toon, solid UI-like 3D | No texture: palette texture or vertex colors, one shared material |
| **G** | View-dependent (glossy, metal, reflective) | car paint, chrome, polished floors, glass | Baked diffuse (lightmap) plus an env map for specular. Keep roughness and metalness. |
| **H** | Transparent or alpha-tested | foliage, glass, decals, hair cards | Own texture group (RGBA), own pass. Keep it small and few. |
| **I** | Screen-aligned or content plane | text, UI in 3D, video, posters | Size 1:1 to on-screen pixels. Usually no mips. MSDF for text. |
| **J** | Emissive or self-lit | screens, neon, signage | Emissive mask in a channel × a uniform color. Bloom does the rest. |

One mesh can be two archetypes (a glossy configurable car body is G + E). Then apply the stricter constraint from each.

---

## 2. Lighting strategy

### 2.1 Decision tree (per surface)

```
Does it move relative to the light, or does the light change at runtime?
├─ yes → D: realtime lights + env map. Bake object-space AO into ORM.R (light-independent, instance-safe).
└─ no
   Does its color or material change at runtime?
   ├─ yes → E: base color as a uniform or separate map; grayscale lightmap or AO on uv1 multiplies it.
   │        (Colored bounce from the old color will be wrong after a swap. Accept it or go realtime.)
   └─ no
      Is it view-dependent AND can the camera move enough to show highlights move?
      ├─ yes → G: lightmap on uv1 for diffuse + env map (PMREM) for specular. Keep roughness and metalness.
      └─ no (matte, or fixed or on-rails camera: specular can be baked too)
         Does its texture tile, or do its UVs overlap?
         ├─ yes → B: run the break-even (2.3), tile + lightmap vs unique bake.
         └─ no
            Is the same mesh placed many times?
            ├─ yes → C: shared map + baked object AO; light with realtime, probes, or a per-instance lightmap region (2.4).
            └─ no → A: bake everything into the base color. Unlit material, one texture, no normals or tangents needed.
                    Flat-color art? → F: palette + vertex AO, or a tiny lightmap.
```

### 2.2 Strategy table

| Strategy | Textures per surface | Shader cost | Keeps | Loses | Requires |
|---|---|---|---|---|---|
| Realtime PBR | albedo, ORM, normal (+env) | highest (lights × shadows) | everything dynamic | GI and soft shadows unless faked | realtime shadow budget |
| Realtime + baked AO | same, AO in ORM.R | high | dynamic light, grounded contact | real GI | nothing extra (object-space AO) |
| Lightmap (uv1) | tile or unique albedo + lightmap | low (one extra sample) | sharp tiling detail, GI | dynamic light, sharp shadows unless the lightmap is dense | unique non-overlapping uv1, bake pipeline |
| Baked into base color (unlit) | **one** | lowest | GI, soft shadows, AO, normal detail | specular, any runtime change, tiling | unique UVs, bake pipeline, static everything |
| Matcap | one small matcap (+albedo) | very low | stylized lit look, view-dependent sheen | world-consistent light | nothing; the camera-relative look must be acceptable |

`MeshBasicMaterial` accepts `lightMap` and `aoMap`, so tile + lightmap can stay unlit. Ship fully baked glTF materials with `KHR_materials_unlit` (`GLTFLoader` makes them `MeshBasicMaterial`). glTF has no core lightmap slot. Load the lightmap and assign it in code with the texture's UV channel set to 1, or keep the team's existing convention.

### 2.3 Tiling vs unique bake: the break-even

Symbols, for a surface of area **A** m²:

- **Dₜ**: texel density the detail needs (px/m, from §6)
- **Dₗ**: texel density the lighting needs (px/m). Soft GI and AO: 8–32. Crisp contact shadows: 64–256.
- **T**: texels in the tiling texture (shared, paid once, e.g. 1024² ≈ 1.05 M)
- **e**: UV packing efficiency of a unique unwrap (≈ 0.6–0.75)

| Option | Unique texels | Notes |
|---|---|---|
| ① Unique bake (light in base color) | A·Dₜ² / e | 1 texture, unlit. Dies on big areas. |
| ② Tile + lightmap | T + A·Dₗ² / e | 2 samples. The lightmap can be 1 channel if light is white. |
| ③ Tile + realtime | T | No baked GI. Pays for shadows every frame. |

**① beats ② when** `A·(Dₜ² − Dₗ²)/e < T`, meaning the area is small, or Dₗ approaches Dₜ.

Worked example: a 200 m² floor, detail at 512 px/m, soft light at 32 px/m, e = 0.7.
① = 200 · 512² / 0.7 ≈ 75 M texels, more than four 4096² atlases, so it's impossible.
② = 1.05 M + 200 · 32² / 0.7 ≈ 1.05 M + 0.29 M ≈ 1.3 M texels, about 55× less.

Where ① wins: a 1 m² stylized prop whose "detail" is itself low-frequency (Dₜ ≈ 128). The tile would cost more than the unique bake, and there is one texture and one sample.

**The trap.** If the look needs hard, crisp shadows across a tiling surface, Dₗ climbs toward Dₜ and ② quietly becomes ①. Then either take the hard key light realtime (one shadow-casting light) and bake only indirect light and AO, or accept softer baked shadows. Lightmap memory is spent per square meter of world, so tiling only saves the part of the signal that actually repeats.

### 2.4 Repeated props (C)

Instances share UVs, so they share any lightmap. Options, cheapest first:

1. **Object-space AO** baked into the shared map (ORM.R or multiplied into albedo). It doesn't depend on the light, so it's correct on every instance.
2. **Probe tint per instance**: a per-instance color or SH coefficient from where it stands (an instance attribute). Gives cheap location-aware light.
3. **Blob or contact shadow decal** under each instance. Fakes grounding.
4. **Per-instance lightmap region**: an atlas slot per instance, with an offset and scale per instance in the shader. Only worth it for a few instances in very different light.
5. **Realtime** lights and shadows.

### 2.5 Lightmap encoding

- Budget HDR per actual output format. A 2048² single-level lightmap can cost 4 MiB as BC6H or 32 MiB as RGBA16F. Test dark gradients after transcoding. A log RGB bake can keep the data in LDR blocks if its range covers the emitters. Decode before multiplying by intensity or fading the light.
- Check the source row order, loader flip and final UV channel. Keep live reflections on metal and glass. During inspection, fade out lighting baked for the old location.

- Lighting brighter than 1.0 clips in 8-bit. Bake with an exposure scale and multiply back (`lightMapIntensity`), or use an HDR-capable encoding. Check what the installed loaders support before choosing.
- Set the color space to match how the bake was written: sRGB for an 8-bit display-referred PNG, linear for EXR/HDR. Check by eye against the reference render.
- White light only? Store luminance in **one channel** and pack it (§4).
- AO on uv1 is just part of the light. Bake it into the lightmap instead of shipping both.
- Lightmaps are smooth gradients. Encode them with UASTC or a high-quality image, not ETC1S. Add dithering if they band.
- Pad lightmap islands (dilate at bake time) by at least the mip levels you will sample, or limit mips.

## 3. The PBR set: which maps each material needs

Every map in the PBR set (base color, alpha, normal, occlusion, roughness, metalness, emissive, plus height and the extension maps) must be justified for each material group. Don't assume a material needs the full set because the exporter wrote one. For each map, the answer is one of:

- **texture**: keep it (and pack, group, size and format it in §4–7);
- **factor**: a single number or color on the material;
- **derived**: from the shader, vertex colors, or another map;
- **folded**: baked into another map (base color bake, lightmap, ORM);
- **drop**: it has no visible effect.

Settle each map in this order: the lighting strategy (§2), then what the inventory measured, then a question for the team if it's still ambiguous. Ask in visual terms ("do the highlights on the counter show smudges?"), not in map names ("do you need a roughness map?"). Most maps are settled before any question.

### 3.1 Per-map matrix

| Map | Needed when | Inventory signal it isn't | Ask (only if still open) | If not needed |
|---|---|---|---|---|
| **Base color** | color varies across the surface at the closest view | `SOLID-COLOR`; `grayscale` | Does this surface show visible pattern, print or wear up close? Does its color change at runtime? | factor; palette or vertex colors (F); grayscale channel × tint; folded into a unique bake (A) |
| **Alpha / opacity** | real cutout silhouettes (foliage, lace, decals) or real see-through (glass, fades) | `alpha-unused`, `alpha-constant`; `BLEND`/`MASK` on a texture with no alpha | Is anything here actually see-through or cut out? Does the whole object fade (uniform), or parts of it? Could the cutout be modeled in a few extra vertices instead? | opaque; `opacity` uniform for whole-object fades; geometry cutout |
| **Normal** | dynamic light or moving specular reveals bumpy detail that the silhouette doesn't | detail below a texel at the closest view (§6); surface is unlit and fully baked | Does the light or the camera move enough to see bumps catch light? Is the bump detail visible from where the camera actually gets? | drop (and drop `TANGENT`); folded into baked light or AO; shared tiling detail normal instead of a unique one; half res |
| **Occlusion** | there is indirect light to occlude (env map, ambient, hemisphere, lightmap) and no AO already applied | light fully baked (already contains AO); `strength` 0 | Is there SSAO/GTAO in post? Is most of the light direct (lamps, sun) or ambient/env? | drop; folded into lightmap or base color; vertex-color AO; ORM.R |
| **Roughness** | visible specular (env map or lights) **and** the roughness varies inside the material (smudges, wear, mixed finishes) | `G-constant`; `roughnessFactor` 0; unlit material | Do reflections or highlights show variation across this surface, or is it one finish? | factor; ORM.G; half res |
| **Metalness** | one material mixes metal and non-metal (painted metal with chips, labels on cans) | `B-constant`; `metallicFactor` 0 | Does a single surface mix bare metal and paint, or is each part all one or the other? | factor (most common); split into two materials if the boundary follows geometry (costs a draw call); ORM.B |
| **Emissive** | parts of the surface glow, with spatial variation | `emissiveFactor` black or missing (the texture is multiplied by 0); `SOLID-COLOR` | Does this glow? One color or many? Animated? | factor (whole surface glows); mask channel × uniform color; video or canvas texture for screens |
| **Height / displacement** | almost never on the web | any | Is there a close-up where parallax depth is the point? | folded into normal and AO; drop |
| **Extension maps** (clearcoat, sheen, transmission, specular, iridescence, anisotropy) | the effect is visible **and** varies across the surface | material uses the extension with factors only, or the effect is invisible at the view distance | Is the effect visible at all? Does it vary across the surface? | factor only; drop the extension (back from Physical to Standard, which saves a program and transmission's extra pass) |

### 3.2 Facts that decide maps

- **glTF multiplies factor × texture**: base color by `baseColorFactor`, roughness by `roughnessFactor × G`, metalness by `metallicFactor × B`, emissive by `emissiveFactor × RGB`. A zero factor makes the channel dead weight. `emissiveFactor` **defaults to black**, so an emissive texture without a factor contributes nothing. The inventory flags all of these.
- **In three.js, AO only darkens indirect light** (ambient, hemisphere, env map, lightmap), not direct lights. In a scene lit mostly by directional, point or spot lights, an AO map barely shows. Check before keeping it. With SSAO or GTAO in post, a baked AO map darkens twice.
- **Roughness and metalness only matter where there is specular.** Unlit (`MeshBasicMaterial`) and fully baked surfaces need neither. Matte Lambert-like surfaces need no roughness map.
- **Normal maps need light that moves relative to the surface**, either moving light or moving specular. Static light plus a static or on-rails camera means the normal detail can be baked.
- **Metalness is usually per-part, not per-pixel.** When the boundary follows the mesh, a factor per material beats a texture. Keep a metalness map only for chipped or printed mixes.
- **Alpha costs more than its texture.** `BLEND` means sorting, overdraw, no depth write and a separate pass. `MASK` (alpha test) avoids sorting but uses `discard`, which is slower on some tile-based mobile GPUs. For whole-object fades, a uniform `opacity` or a dithered/hashed alpha (check the installed version) avoids a texture. An alpha channel also forces the whole texture, or the whole atlas, to RGBA.
- **Unused alpha**: strip it. RGBA forces 8bpp on BC3 and ETC2 fallbacks where RGB would be 4bpp.
- **Extensions pull in `MeshPhysicalMaterial`**: a heavier program for every material that uses them, and transmission renders the scene an extra time.

### 3.3 Typical sets by archetype (starting points, not rules)

| Archetype | Base color | Alpha | Normal | AO | Rough | Metal | Emissive |
|---|---|---|---|---|---|---|---|
| A unique bake | texture (light baked in) | | | folded | | | folded |
| B tiling + lightmap | tiling texture | | tiling detail, if spec | in lightmap | factor or tiling | factor | |
| C repeated prop | atlas | | if dynamic light | ORM.R (object space) | ORM.G | factor or ORM.B | |
| D moving / dynamic | texture | | texture | ORM.R | ORM.G | factor or ORM.B | mask |
| E configurable | uniform (+ detail map) | | if spec | grayscale lightmap / ORM.R | ORM.G | factor | |
| F flat / stylized | palette or vertex color | | | vertex color or tiny lightmap | factor | factor | palette |
| G glossy | texture | | texture | in lightmap | texture (ORM.G) | factor or ORM.B | |
| H transparent | texture | **texture** (A) | rarely | | factor | factor | |
| I screen / UI | texture | if needed | | | | | |
| J emissive | factor or texture | | | | factor | factor | mask × uniform |

Blank means not needed (no map, default factor).

---

## 4. Channel packing

### 4.1 Rules: maps may share a texture only if they share

- the **same UV set** and transform (no packing a tiling map with a uv1 map);
- the **same color space** (linear data with linear data; alpha is the exception, see below);
- a similar **resolution need** (don't upscale AO to 2K because roughness needs 2K);
- the same **lifetime and loading phase**;
- compatible **filtering and wrap**.

Put the most important grayscale signal in **G**: BC1 and ETC give green the most bits. Prefer UASTC for any texture packing unrelated signals.

### 4.2 Recipes

| Pack | R | G | B | A | Color space | Read by |
|---|---|---|---|---|---|---|
| **ORM** (glTF standard) | occlusion | roughness | metalness | | linear | built-in: `aoMap` reads R, `roughnessMap` reads G, `metalnessMap` reads B, so assign one texture to all three |
| **Albedo + opacity** | albedo | albedo | albedo | opacity | sRGB (A is linear) | built-in |
| **Albedo + mask** (opaque) | albedo | albedo | albedo | any mask | sRGB (A is linear) | custom shader (`onBeforeCompile` or a TSL node) |
| **Mask pack** | mask 1 | mask 2 (most important) | mask 3 | mask 4 | linear | custom shader. Tint each with a uniform. Very strong for stylized or procedural looks. |
| **uv1 light pack** | lightmap luminance | AO or shadow mask | spare | spare | linear or sRGB, decide once | custom shader, or R as the lightmap |
| **Emissive mask** | (part of a mask pack) | | | | linear | uniform color × mask instead of an RGB emissive map |
| **Normal** | X | Y | Z (or reconstruct) | | linear | built-in with 3 channels. Two-channel XY needs Z reconstructed in a custom shader, and only pays off if the freed channel is used. |

---

## 5. Grouping: atlas, array, trim sheet, palette, or separate

| Group as | When | Gains | Costs and limits |
|---|---|---|---|
| **Atlas** | unique-UV (non-tiling) maps, same shader, same format and color space, same loading phase, similar texel density, all opaque | merge materials and meshes for fewer draw calls and programs; fewer requests | gutters (pad ≥ 2^mips px or cap mip levels); wasted space; loads all or nothing; can't tile. Max 4096². |
| **Texture array** (WebGL2) | tiling materials sharing one shader (terrain layers, floor variants, prop color variants) | per-layer wrap and mips with no bleeding; one material and draw call for many tiled surfaces | all layers the same size and format; a layer index per vertex or instance; custom sampling |
| **Trim sheet** | architecture, hard surface, panels | one texture covers many meshes; tiles along one axis | modeling discipline (UVs snapped to strips); pairs with a uv1 lightmap |
| **Palette** (e.g. 16×16, or 256×1 gradient) | flat-color art (F) | whole scene in one material; recolor by swapping a tiny texture; near-zero bytes | UVs collapse to swatch centers; no per-pixel detail |
| **Vertex colors** | flat color or AO on dense enough meshes | zero texture | 4 bytes per vertex (normalized uint8); detail limited by tessellation |
| **Keep separate** | different loading phase or route, opaque vs transparent, very different density, mips vs no mips (UI), streamed or swapped content | independent loading and lifetime | more materials and draw calls |

Split the scene by **loading phase** first: a lean first-view set, then later chapters streamed. Then group inside each phase. Never atlas a first-screen texture with late content. For 2D sprite or UI atlases, the JOYCO [Atlas](https://hub.joyco.studio/toolbox/atlas) cropper packs them. For text, use MSDF ([msdfgen](https://hub.joyco.studio/toolbox/msdfgen)), not raster text textures.

### 5.1 Loading phases

Trace implicit loads from material constructors, scene warmup and copied maps. Separate an unseen reward from props visible in the first frame. For a visible prop try the phone color and normal pair at boot, then swap both together on inspection. Keep fine masks at their tested resolution. Deduplicate matching URLs, handle restored progress and verify that slow or failed upgrades leave the preview visible.

For preview P, detail D and upgrade probability q, expected transfer is P + qD. Startup saves D − P, but a complete visit adds P and both tiers can stay resident. Check first-use upload cost and whether the old download actually blocked readiness.

---

## 6. Resolution from view distance

Screen pixels per world meter at the closest view distance **d**:

```
Pm = H_px / (2 · d · tan(fovY / 2))      H_px = drawing-buffer height = CSS height × capped DPR
texture side ≈ surface size (m) × Pm / e  → round down to a power of two unless that clearly blurs
```

Example: 1080 px buffer, fovY 45°, closest 1.5 m gives Pm ≈ 1080 / (2 · 1.5 · 0.414) ≈ 870 px/m. A 0.5 m prop with e = 0.7 needs ≈ 620, so **512** (or 1024 if it's hero). Anything above that is only ever seen as a mip.

Check per-island footprints at the final drawing-buffer scale. A combined bake can inherit the low density of the light UVs and destroy a fine pattern even when the atlas is large. Compare both axes, prioritize the affected islands and measure what repacking takes away from neighbors. Repeat at phone resolution.

Multipliers relative to the base color's density:

| Map | Density |
|---|---|
| base color | ×1 |
| normal | ×1 (hero) to ×½ |
| ORM / roughness | ×½ |
| object AO | ×½ to ×¼ |
| lightmap (soft) | ×⅛ to ×1/32 (use Dₗ from §2.3) |
| mask pack | ×½ unless the masks carry sharp edges |
| emissive mask | ×½ |

**Mobile tier**: ship a second set at half the side length (¼ the VRAM) and choose it at load time. For a fixed or on-rails camera, measure d per object along the actual path. Unseen faces get no texels at all.

---

## 7. Format

| Format | Download | VRAM (bpp) | Decode | Use for |
|---|---|---|---|---|
| PNG | large | 32 (+⅓ mips) | browser | tiny palettes and LUTs, lossless data where size is negligible |
| JPG / WebP / AVIF | smallest for photos | 32 (+⅓ mips) | browser (`createImageBitmap` off the main thread) | few, small textures where VRAM is not the constraint |
| KTX2 **ETC1S** (BasisLZ) | small | 4–8 (ETC1 or BC1; BC7 on some desktop targets) | transcode worker | base color, emissive, matte detail |
| KTX2 **UASTC** + zstd (RDO to shrink) | medium | 8 (BC7, ASTC 4×4, ETC2 RGBA) | transcode worker | normals, ORM and mask packs, lightmaps, hero base color, gradients |
| Half-float / HDR | huge | 64 | | env maps only, and only if PMREM from an LDR source isn't enough |

VRAM at 2048² with mips: **RGBA8 21.3 MiB · 8bpp 5.3 MiB · 4bpp 2.7 MiB**. Doubling the side quadruples it.

- More than a handful of textures, or mobile in scope, means KTX2. VRAM is usually what kills mobile tabs.
- Check block alignment, mip completeness and actual target support before rounding to a power of two. A full 2D mip chain adds about a third to GPU payload. Measure the encoded download separately.
- On material replacement compare the effective GLTFLoader normal scale and tangent path. Some versions invert Y for derivative tangents. Preserve that sign only where it applied. Check UV-covered cutout threshold crossings and the locations of collapsed triangles before attributing visible seams to compression.
- Env maps: PMREM makes a render target. Share one, and size the source to what roughness actually shows.
- Video textures are RGBA8 per frame, and so are canvas textures. Size them to the screen.

---

## 8. Geometry and draw calls

- **Compression**: meshopt (`EXT_meshopt_compression`) with quantization by default, because it decodes fast and compresses well with brotli or gzip. Draco only when the geometry bytes dominate and decode time is acceptable.
- **Drop unused attributes**: `TANGENT` if the normal map is gone (three derives a tangent frame in the shader when tangents are missing), `NORMAL` on unlit surfaces with no env map, `TEXCOORD_1` if nothing samples uv1, and `COLOR_0` if unused or stored as float (quantize it to uint8).
- **Delete hidden geometry**: faces against walls or floors, undersides, and sides a fixed camera never sees.
- **Decimate to the screen**: aim for edges of a few pixels at the closest view. Add LODs for distant groups.
- **Merge** static meshes that share a material (after atlasing), **by spatial chunk** so frustum culling still works.
- **Instance** repeated meshes with the same material (`InstancedMesh`, or `BatchedMesh` for varied geometry with one material).
- **Shadows**: bake for static scenes. If realtime, keep one shadow light, few casters, and the smallest `mapSize` that holds up. Every caster is drawn again per shadow pass.
- **Count submissions, not objects**: draw calls are primitives × passes (shadow, depth prepass, transmission, outline). Transmission and transparent materials add whole passes.

---

## 9. Materials and shader programs

- Each unique combination of material features compiles a program, which costs memory and a first-use hitch. Collapse materials that differ only in parameters into one material with uniforms or atlas offsets.
- Pick the cheapest model that holds the look: Basic (baked) < Lambert < Phong/Toon < Standard < Physical. Use Physical only when clearcoat, transmission, sheen or iridescence actually show.
- A single shared env map and a single light setup avoid variant explosions.
- Warm the programs that remain at a lifecycle boundary. See [Xyz](https://hub.joyco.studio/toolbox/xyz) and the `three-best-practices` GPU invalidation rules.

---

## 10. Freeze what never changes

Most of a scene never moves after load: architecture, set dressing, props, terrain. Three.js recomputes transforms (and, by default, shadow maps) every frame for all of it anyway. Sort every object by how it moves, then freeze what never does.

| Motion | Examples | Treatment |
|---|---|---|
| **Never** (after placement) | rooms, furniture, scenery, static instances | freeze the local matrix; merge or flatten if possible; bake its shadows |
| **On interaction** | doors, drawers, pickups, a configurator's swapped part | frozen by default; unfreeze while it animates, then freeze again |
| **Always** | characters, physics bodies, camera rigs, particles, anything in a per-frame callback | leave on auto update; keep these few and shallow |

### 10.1 Matrices

What three does each frame (true as of r18x; check the installed `Object3D.updateMatrixWorld` and `WebGLRenderer.render`):

- `renderer.render()` calls `scene.updateMatrixWorld()` while `scene.matrixWorldAutoUpdate` is true, and that visits **every node** in the graph.
- On each node with `matrixAutoUpdate = true` (the default), it recomposes the local matrix from position, quaternion and scale. That marks the world matrix dirty, so it also multiplies by the parent's world matrix. This runs every frame on every node, moving or not.
- With `matrixAutoUpdate = false`, the node skips the compose, and its world matrix only recomputes when an ancestor changed. A moving parent forces its children, so **freezing a child under a moving parent is still correct**. Freezing depends only on the node's *local* transform never changing.

How to apply it:

- Set `object.matrixAutoUpdate = false` on everything whose local transform never changes, then call `object.updateMatrix()` once, after its final placement. Without that call, the node keeps its old matrix.
- After freezing, changing `position`, `rotation` or `scale` silently does nothing until `updateMatrix()` is called. Objects that move on interaction: set it back to `true` while animating, and call `updateMatrix()` before freezing again.
- In React Three Fiber, `matrixAutoUpdate={false}` on the element, plus one `updateMatrix()` after props are applied (for example in `onUpdate`). Check the installed R3F version for exactly when props land.
- The traversal still visits frozen nodes. **Fewer nodes is the bigger win**: flatten transform-only empties at export, apply transforms into the geometry of merged static meshes, and merge static chunks (§8). A glTF with 700 nodes, mostly static, is a flatten-and-merge candidate before it is a freeze candidate.
- Advanced, only when a profile shows `updateMatrixWorld` taking real frame time with thousands of nodes: set `scene.matrixWorldAutoUpdate = false` and update only the moving subtrees yourself. It is easy to break (new objects, a camera parented in the scene, helpers), so it needs one clear owner.

### 10.2 Everything else that can freeze

- **Shadow maps**: with static lights and static casters, set `renderer.shadowMap.autoUpdate = false`, and set `renderer.shadowMap.needsUpdate = true` after load and whenever a caster or light changes. Per light, `light.shadow.autoUpdate` and `needsUpdate` do the same. If a few casters move, bake the static shadows and give the movers a contact or blob shadow, instead of re-rendering every caster every frame.
- **Instance buffers**: static instances get their matrices once. Keep the default static draw usage, and set `instanceMatrix.needsUpdate` only when they change. Compute the bounding sphere once so culling stays correct.
- **Reflections and environment**: PMREM once at load. Render reflection probes and cube cameras once for a static scene, not per frame.
- **Bounding volumes**: compute once for merged static geometry. Never recompute them per frame.
- **Rendering itself**: if neither the camera nor anything else moves, don't render. R3F has `frameloop="demand"` with `invalidate()`; vanilla renders on change. That frees the whole frame budget on idle screens and saves battery.
- **Per-frame code**: look for callbacks that write the same position, material value or uniform every frame. Write it once. See the `three-best-practices` GPU invalidation rules.

Find the movers before freezing: animation channels and skins in the glTF (the inventory reports them), plus code that writes transforms (`useFrame`, tick loops, physics sync, GSAP tweens on `position`, `rotation`, `scale` or `matrix`).
