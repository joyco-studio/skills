# Report format

The output of workflow step 5 in [`SKILL.md`](./SKILL.md). Write it as Markdown in `.context/` (or wherever the user asks), and give a summary in chat. Lead with numbers, and keep the prose to decisions and trade-offs.

---

## 1. Summary

One paragraph covering the experience, the target device, what dominates the budget today, and the two or three moves that matter most.

| Metric | Before | After (est.) | Δ | How measured |
|---|---|---|---|---|
| First-view transfer | 18.4 MB | 4.1 MB | −78% | inventory `imageBytes` + geometry bytes, first-view files only |
| Returning save / first close-up | | | | New requests per trigger and reuse on repeat |
| Total transfer | | | | Unique files in one complete visit, including both tiers |
| Time to first input | | | | Cold runs, readiness gate and its last dependency |
| Texture VRAM | 212 MiB | 31 MiB | −85% | Σ w·h·bpp/8·(4/3), see §6 |
| Other GPU memory | | | | drawing buffer, MSAA, post targets, shadow maps, PMREM |
| Textures / images | | | | |
| Materials / programs | | | | `renderer.info.programs` |
| Draw calls (typical view) | | | | `renderer.info.render.calls` at camera X |
| Vertices | | | | |

Separate measured bytes, estimated residency, and timed runtime results. Report desktop and phone independently. Name the actual transcode format or show fallback estimates, peak overlap and retained memory. Label emulation and untested hardware.

## 2. Inputs

| Question | Answer | Source |
|---|---|---|
| Camera freedom | scroll rails, closest 1.2 m | user |
| Runtime lighting | static, no time of day | inferred (no light animation in `scene.ts`) |
| … | | |

**Open unknowns**: questions not answered, and the default assumed for each.

## 3. Per-surface decisions

One row per material or object group, not per file.

| Surface | Archetype | Lighting | Maps kept → texture set | Res | Format | Why |
|---|---|---|---|---|---|---|
| Room shell | A | baked into base color, unlit | `room_baked` | 2048 | UASTC | static, unique UVs, matte, camera on rails |
| Floor | B | tile + lightmap | `floor_tile` + `uv1_light.R` | 1024 + 512 | ETC1S + UASTC | 140 m²; break-even ② wins ≈40× |
| Chairs ×24 | C | realtime + object AO | `props_atlas` (ORM.R = AO) | 1024 | UASTC | instanced, AO is light-independent |
| Car body | G + E | lightmap (diffuse) + env (spec), color uniform | `car_orm`, `car_normal` | 2048 | UASTC | configurator + orbit camera |

### 3.1 PBR set per material group

One row per material group. Each cell is **tex** (with its texture set and channel), **factor** (with its value), **derived**, **folded → target**, or **—** (dropped). Give the reason for every non-obvious cell in the "Why" column or a footnote.

| Material group | Base color | Alpha | Normal | AO | Rough | Metal | Emissive | Ext. | Why |
|---|---|---|---|---|---|---|---|---|---|
| Room shell | tex `room_baked` | — | folded → bake | folded → bake | — | — | folded → bake | — | unlit bake, rails camera |
| Car body | factor (uniform) | — | tex `car_normal` | tex `car_orm.R` | tex `car_orm.G` | factor 1 | — | clearcoat factor | configurator, orbit, smudges visible |
| Lamps | tex `props_atlas` | — | — | `props_orm.R` | factor 0.4 | factor 1 | mask `props_mask.B` × uniform | — | direct light only; metal follows geometry |

## 4. Texture sets

One block per texture that will exist after the change:

```
props_atlas_orm   1024×1024  KTX2 UASTC+zstd  linear  uv0  mips
  R: object AO      ← chair_ao, table_ao, lamp_ao
  G: roughness      ← chair_rough, table_rough, lamp_rough
  B: metalness      ← lamp_metal (chair/table: 0)
  A: —
  consumers: props material (aoMap, roughnessMap, metalnessMap)
  replaces: 7 images (1024² RGBA8), 37.3 MiB → 1.3 MiB VRAM
```

Also list deleted maps and what replaced each one (a factor, a derivation, a pack).

## 5. Geometry, draw calls, materials

- Attribute removals per mesh group, with the reason.
- Merges (which groups, by which spatial chunks) and instancing (which meshes, how many).
- Material collapse: from N materials to M, and the programs expected.
- Shadow setup: casters, map size, baked or realtime, and whether the shadow map freezes (`autoUpdate = false`).
- Freeze plan: the objects in each motion class (never, on interaction, always), with node counts before and after flattening. Where `matrixAutoUpdate = false` goes, and who calls `updateMatrix()`. Whether rendering pauses when idle.

## 6. Arithmetic

Show the VRAM math in a table so it can be checked:

| Texture | Size | bpp | Mips | Layers | MiB |
|---|---|---|---|---|---|
| room_baked | 2048² | 8 | ✓ | 1 | 5.33 |

## 7. Trade-offs (design calls)

Each change that alters the look gets one line: what changes, where it is visible, and how to undo it. Examples: "specular baked into the base color, so highlights no longer move (fine on rails, visible if orbit is added)"; "lightmap at 32 px/m softens chair-leg contact shadows".

## 8. Pipeline

An ordered list of who does what, and where:

1. **Blender**: add a uv1 unwrap to the floor and walls (non-overlapping, 4 px padding at 512).
2. **Blender**: bake indirect light + AO to `uv1_light` (luminance, exposure ×0.5).
3. **Pack**: build the ORM and mask packs (channel map in §4).
4. **Encode**: KTX2 with the project's existing toolchain. Check flags with `--help`.
5. **Export**: glTF with meshopt and quantization. Drop the attributes listed in §5.
6. **Code**: KTX2Loader and meshopt decoder wiring, lightmap assignment on UV channel 1, color uniforms, material collapse.

## 9. Verification

- Link matched views of original, regrouped raw, encoded and phone variants where available. Label renderer and export revisions. Check the closest hero view, widest view and darkest corner, plus small high-frequency islands and moving highlights.
- Check deferred requests on fresh entry, return, rapid close, repeat use and failed upload. Record observed changes separately from predicted savings.
- `renderer.info` and Network transfer before and after on the same route.
- Test on the low-end target device: memory, first-interaction time, and whether the tab survives a reload.
- Re-run `scripts/inventory.py` on the new assets and attach the totals.
