# /// script
# requires-python = ">=3.9"
# dependencies = ["pillow", "numpy"]
# ///
"""Texture and material inventory for glTF/GLB models and loose textures.

Usage:
  uv run inventory.py <model|image|dir> [...] [--src <code-dir>] [--json]

Directories are scanned for models (.glb, .gltf) and loose textures (.png,
.jpg, .jpeg, .webp, .avif, .gif, .ktx2). Images that a scanned .gltf already
references are reported with that model, not again as loose files.

For each model it reports:
  - every image: size, mime, transfer bytes, estimated VRAM, the material
    slots and UV sets that use it, the sampler wrap, and channel stats
    (constant channels, grayscale images, unused alpha);
  - every material: its texture slots and scalar factors;
  - every mesh primitive: material, attributes, UV ranges (tiling shows as
    a range well outside 0..1), and vertex count;
  - motion and hierarchy: nodes whose transform animates or that are skin
    joints, nodes that never move (freeze candidates), transform-only empty
    nodes (flatten candidates), and hierarchy depth.

For each loose texture it reports size, format, transfer bytes, estimated
VRAM and channel stats. With --src, it also lists where the file name appears
in the code (.ts/.tsx/.js/.jsx/.glsl/.wgsl/.json/.css/.html/.md), so textures
nothing references show up as dead.

It reads files only. It never writes or re-encodes anything.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import struct
import sys
from pathlib import Path

try:
    import numpy as np
    from PIL import Image
except ImportError:  # pragma: no cover
    np = None
    Image = None

COMPONENT = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}
WRAP = {33071: "clamp", 33648: "mirror", 10497: "repeat"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".ktx2"}
SRC_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".glsl", ".wgsl", ".vert", ".frag", ".json", ".css", ".html", ".md", ".mdx", ".vue", ".svelte"}
SKIP_DIRS = {"node_modules", ".git", ".next", "dist", "build", "out", ".worktrees", ".turbo", ".vercel", ".cache", "coverage"}
# bits per pixel for uncompressed / block-compressed vkFormats seen in KTX2 files
VK_BPP = {
    9: ("R8", 8), 15: ("R8 sRGB", 8), 16: ("RG8", 16), 23: ("RGB8", 24), 29: ("RGB8 sRGB", 24),
    37: ("RGBA8", 32), 43: ("RGBA8 sRGB", 32), 76: ("R16F", 16), 83: ("RG16F", 32), 97: ("RGBA16F", 64),
    100: ("R32F", 32), 103: ("RG32F", 64), 109: ("RGBA32F", 128), 122: ("R11G11B10F", 32), 123: ("RGB9E5", 32),
    131: ("BC1", 4), 132: ("BC1 sRGB", 4), 133: ("BC1A", 4), 134: ("BC1A sRGB", 4), 137: ("BC3", 8), 138: ("BC3 sRGB", 8),
    139: ("BC4", 4), 140: ("BC4s", 4), 141: ("BC5", 8), 142: ("BC5s", 8), 143: ("BC6H", 8), 144: ("BC6Hs", 8),
    145: ("BC7", 8), 146: ("BC7 sRGB", 8), 147: ("ETC2 RGB", 4), 148: ("ETC2 RGB sRGB", 4), 149: ("ETC2 A1", 4),
    150: ("ETC2 A1 sRGB", 4), 151: ("ETC2 RGBA", 8), 152: ("ETC2 RGBA sRGB", 8), 153: ("EAC R11", 4), 154: ("EAC R11s", 4),
    155: ("EAC RG11", 8), 156: ("EAC RG11s", 8), 157: ("ASTC 4x4", 8), 158: ("ASTC 4x4 sRGB", 8),
}
SRGB_SLOTS = {"baseColorTexture", "emissiveTexture", "specularColorTexture", "sheenColorTexture"}


def load(path: Path):
    data = path.read_bytes()
    if data[:4] == b"glTF":
        _, _, total = struct.unpack_from("<III", data, 0)
        off, gltf, binchunk = 12, None, b""
        while off < total:
            clen, ctype = struct.unpack_from("<II", data, off)
            chunk = data[off + 8 : off + 8 + clen]
            if ctype == 0x4E4F534A:
                gltf = json.loads(chunk)
            elif ctype == 0x004E4942:
                binchunk = chunk
            off += 8 + clen
        return gltf, binchunk, path.parent
    return json.loads(data), b"", path.parent


def buffer_bytes(gltf, binchunk, base: Path, idx: int) -> bytes:
    buf = gltf["buffers"][idx]
    uri = buf.get("uri")
    if uri is None:
        return binchunk
    if uri.startswith("data:"):
        import base64

        return base64.b64decode(uri.split(",", 1)[1])
    return (base / uri).read_bytes()


def view_bytes(gltf, binchunk, base, view_idx, cache):
    view = gltf["bufferViews"][view_idx]
    b = view["buffer"]
    if b not in cache:
        cache[b] = buffer_bytes(gltf, binchunk, base, b)
    start = view.get("byteOffset", 0)
    return cache[b][start : start + view["byteLength"]], view.get("byteStride")


def image_bytes(gltf, binchunk, base, img, cache):
    if "bufferView" in img:
        return view_bytes(gltf, binchunk, base, img["bufferView"], cache)[0]
    uri = img.get("uri", "")
    if uri.startswith("data:"):
        import base64

        return base64.b64decode(uri.split(",", 1)[1])
    p = base / uri
    return p.read_bytes() if p.exists() else b""


def ktx2_info(data: bytes):
    if data[:12] != b"\xabKTX 20\xbb\r\n\x1a\n":
        return None
    vk, _tsize, w, h, depth, layers, faces, levels, scheme = struct.unpack_from("<IIIIIIIII", data, 12)
    dfd_off = struct.unpack_from("<I", data, 48)[0]
    model = data[dfd_off + 12] if dfd_off and len(data) > dfd_off + 12 else None
    # DFD channel count tells us if alpha is present for Basis payloads.
    if vk == 1000066000 and model == 0xA7:
        kind = "UASTC HDR"
    elif vk:
        kind = VK_BPP.get(vk, (f"vkFormat {vk}", None))[0]
    else:
        kind = {163: "ETC1S", 166: "UASTC"}.get(model, "basis?")
    samples = 0
    if dfd_off:
        block_size = struct.unpack_from("<H", data, dfd_off + 4 + 6)[0]
        samples = max(0, (block_size - 24) // 16)
    return {
        "w": w,
        "h": h,
        "depth": max(depth, 1),
        "vk": vk,
        "levels": levels or 1,
        "layers": max(layers, 1) * max(faces, 1),
        "kind": kind,
        "supercompression": {0: "none", 1: "BasisLZ", 2: "zstd", 3: "zlib"}.get(scheme, str(scheme)),
        "alpha": samples >= 2,
    }


def image_record(name, mime, data, used_by=None):
    """Size, format, VRAM estimate and channel stats for one encoded image."""
    used_by = used_by or []
    rec = {"name": name, "mime": mime, "bytes": len(data), "usedBy": used_by}
    k = ktx2_info(data)
    if k:
        depth = k["depth"]
        rec.update(w=k["w"], h=k["h"], ktx2=k)
        if depth > 1:
            rec["dims"] = f"{k['w']}x{k['h']}x{depth}"

        def payload(bpp, block=1):
            w, h, d = k["w"], k["h"], depth
            total = 0
            for _ in range(k["levels"]):
                total += ((w + block - 1) // block) * ((h + block - 1) // block) * block**2 * d
                w, h, d = max(1, w // 2), max(1, h // 2), max(1, d // 2)
            return total * k["layers"] * bpp // 8

        kind = k["kind"]
        if kind == "UASTC HDR":
            rec["vram"] = payload(8, 4)
            rec["fallbackVramBytes"] = payload(64)
            rec["vramNote"] = f"UASTC HDR: BC6H/ASTC HDR 4x4, or {mb(rec['fallbackVramBytes'])} if decoded to RGBA16F"
        elif k["vk"] in VK_BPP:
            bpp = VK_BPP[k["vk"]][1]
            rec["vram"] = payload(bpp, 4 if k["vk"] >= 131 else 1)
            rec["vramNote"] = f"{kind} {bpp}bpp if uploaded as stored ({k['supercompression']})"
        elif not k["vk"]:
            rec["vram"] = payload(8, 4)
            rec["fallbackVramBytes"] = payload(32)
            low = f"{mb(payload(4, 4))} at 4bpp or " if kind == "ETC1S" and not k["alpha"] else ""
            rec["vramNote"] = f"{kind} {k['supercompression']}: {low}8bpp, or {mb(rec['fallbackVramBytes'])} as RGBA8"
        else:
            rec["vram"] = payload(32)
            rec["vramNote"] = f"Unknown {kind}, assuming RGBA8. Verify the actual upload format."
    else:
        try:
            w, h = Image.open(io.BytesIO(data)).size if Image else (0, 0)
        except Exception:
            w = h = 0
        rec.update(w=w, h=h, vram=vram_estimate(w, h, 32), vramNote="decoded to RGBA8 + mips; KTX2 would be 4-8x less")
        rec["stats"] = channel_stats(data)
    if rec["w"] and rec["h"]:
        rec["pot"] = (rec["w"] & (rec["w"] - 1)) == 0 and (rec["h"] & (rec["h"] - 1)) == 0
    rec["sha1"] = hashlib.sha1(data).hexdigest()[:12]
    return rec


def vram_estimate(w, h, bpp, mips=True, layers=1):
    base = w * h * bpp / 8
    return base * (4 / 3 if mips else 1) * layers


def channel_stats(data: bytes):
    if Image is None:
        return None
    try:
        im = Image.open(io.BytesIO(data))
        mode = im.mode
        im.draft("RGB", (512, 512))
        im = im.convert("RGBA")
        im.thumbnail((512, 512))
    except Exception as e:  # unsupported format (e.g. AVIF without plugin)
        return {"error": str(e)}
    a = np.asarray(im, dtype=np.float32) / 255.0
    stats = {}
    for i, c in enumerate("RGBA"):
        ch = a[..., i]
        stats[c] = {"min": round(float(ch.min()), 3), "max": round(float(ch.max()), 3), "std": round(float(ch.std()), 4)}
    rgb = a[..., :3]
    gray = float(np.abs(rgb - rgb.mean(axis=2, keepdims=True)).max()) < 2 / 255
    flags = []
    if mode in ("RGBA", "LA", "PA") or "transparency" in im.info:  # file stores an alpha channel
        if stats["A"]["min"] > 0.995:
            flags.append("alpha-unused")
        elif stats["A"]["std"] < 0.002:
            flags.append("alpha-constant")
    if gray:
        flags.append("grayscale")
    for c in "RGB":
        if stats[c]["std"] < 0.004:
            flags.append(f"{c}-constant({stats[c]['min']})")
    if all(stats[c]["std"] < 0.004 for c in "RGB"):
        alpha_varies = stats["A"]["std"] >= 0.004
        flags.append("RGB-solid-alpha-only" if alpha_varies else "SOLID-COLOR")
    return {"mode": mode, "channels": stats, "flags": flags}


def read_accessor(gltf, binchunk, base, idx, cache):
    acc = gltf["accessors"][idx]
    if "bufferView" not in acc or acc.get("sparse"):
        return None
    if "EXT_meshopt_compression" in gltf["bufferViews"][acc["bufferView"]].get("extensions", {}):
        return None  # compressed payload; fall back to accessor min/max
    fmt, size = COMPONENT[acc["componentType"]]
    n = NCOMP[acc["type"]]
    raw, stride = view_bytes(gltf, binchunk, base, acc["bufferView"], cache)
    off = acc.get("byteOffset", 0)
    stride = stride or size * n
    dtype = np.dtype("<" + fmt)
    count = acc["count"]
    vals = np.ndarray((count, n), dtype=dtype, buffer=raw, offset=off, strides=(stride, size)).astype(np.float64)
    if acc.get("normalized"):
        vals = np.maximum(vals / np.iinfo(dtype).max, -1)
    return vals


def uv_range(gltf, binchunk, base, idx, cache):
    acc = gltf["accessors"][idx]
    if np is not None:
        try:
            vals = read_accessor(gltf, binchunk, base, idx, cache)
            if vals is not None:
                return [round(float(v), 2) for v in (*vals.min(axis=0), *vals.max(axis=0))]
        except Exception:
            pass
    if "min" in acc and "max" in acc:
        values = (*acc["min"], *acc["max"])
        if acc.get("normalized"):
            limit = {5120: 127, 5121: 255, 5122: 32767, 5123: 65535}[acc["componentType"]]
            values = [max(-1, v / limit) for v in values]
        return [round(v, 2) for v in values]
    return None


def inspect(path: Path):
    gltf, binchunk, base = load(path)
    cache = {}
    images = gltf.get("images", [])
    textures = gltf.get("textures", [])
    samplers = gltf.get("samplers", [])
    materials = gltf.get("materials", [])
    exts_used = gltf.get("extensionsUsed", [])

    def tex_source(t):
        e = t.get("extensions", {})
        for k in ("KHR_texture_basisu", "EXT_texture_webp", "EXT_texture_avif"):
            if k in e:
                return e[k]["source"]
        return t.get("source")

    usage = {i: [] for i in range(len(images))}
    mat_out = []

    def walk_slots(mi, m, holder, prefix):
        for key, val in holder.items():
            if isinstance(val, dict) and "index" in val and key.endswith("Texture"):
                t = textures[val["index"]]
                src = tex_source(t)
                tt = val.get("extensions", {}).get("KHR_texture_transform", {})
                smp = samplers[t["sampler"]] if "sampler" in t else {}
                entry = {
                    "material": m.get("name", f"#{mi}"),
                    "slot": prefix + key,
                    "texCoord": val.get("texCoord", 0),
                    "wrap": f"{WRAP.get(smp.get('wrapS', 10497))}/{WRAP.get(smp.get('wrapT', 10497))}",
                    "transformScale": tt.get("scale"),
                    "srgb": key in SRGB_SLOTS,
                }
                if src is not None:
                    usage[src].append(entry)
                yield key, entry

    for mi, m in enumerate(materials):
        slots = {}
        holders = [(m, ""), (m.get("pbrMetallicRoughness", {}), "")]
        for ename, ext in m.get("extensions", {}).items():
            holders.append((ext, ename.replace("KHR_materials_", "") + "."))
        for holder, prefix in holders:
            for key, entry in walk_slots(mi, m, holder, prefix):
                slots[prefix + key] = entry["texCoord"]
        pbr = m.get("pbrMetallicRoughness", {})
        mat_out.append(
            {
                "name": m.get("name", f"#{mi}"),
                "alphaMode": m.get("alphaMode", "OPAQUE"),
                "doubleSided": m.get("doubleSided", False),
                "unlit": "KHR_materials_unlit" in m.get("extensions", {}),
                "extensions": sorted(m.get("extensions", {}).keys()),
                "baseColorFactor": pbr.get("baseColorFactor"),
                "metallicFactor": pbr.get("metallicFactor", 1.0),
                "roughnessFactor": pbr.get("roughnessFactor", 1.0),
                "emissiveFactor": m.get("emissiveFactor"),
                "occlusionStrength": m.get("occlusionTexture", {}).get("strength", 1.0),
                "normalScale": m.get("normalTexture", {}).get("scale", 1.0),
                "textures": slots,
            }
        )

    img_out = []
    total_bytes = total_vram = 0
    for i, img in enumerate(images):
        data = image_bytes(gltf, binchunk, base, img, cache)
        rec = {"index": i, **image_record(img.get("name") or img.get("uri") or f"image{i}", img.get("mimeType"), data, usage[i])}
        spaces = {u["srgb"] for u in usage[i]}
        if len(spaces) > 1:
            rec.setdefault("warnings", []).append("same image used as sRGB color AND linear data")
        if not usage[i]:
            rec.setdefault("warnings", []).append("image not referenced by any material")
        total_bytes += len(data)
        total_vram += rec["vram"]
        img_out.append(rec)

    prim_out = []
    for mi, mesh in enumerate(gltf.get("meshes", [])):
        for pi, p in enumerate(mesh.get("primitives", [])):
            attrs = p.get("attributes", {})
            uvs = {k: uv_range(gltf, binchunk, base, v, cache) for k, v in attrs.items() if k.startswith("TEXCOORD")}
            mat = p.get("material")
            prim_out.append(
                {
                    "mesh": mesh.get("name", f"#{mi}"),
                    "prim": pi,
                    "material": materials[mat].get("name", f"#{mat}") if mat is not None else None,
                    "verts": gltf["accessors"][attrs["POSITION"]]["count"] if "POSITION" in attrs else 0,
                    "attributes": sorted(attrs.keys()),
                    "uvRange": uvs,
                    "compressed": sorted(k for k in p.get("extensions", {})),
                }
            )

    motion = node_motion(gltf)

    # instancing signal: how many nodes reference each mesh
    mesh_refs, gpu_inst = {}, set()
    for n in gltf.get("nodes", []):
        if "mesh" in n:
            mesh_refs[n["mesh"]] = mesh_refs.get(n["mesh"], 0) + 1
            if "EXT_mesh_gpu_instancing" in n.get("extensions", {}):
                gpu_inst.add(n["mesh"])
    mesh_refs = {k: (f"{v} (GPU-instanced)" if k in gpu_inst else v) for k, v in mesh_refs.items()}

    return {
        "file": str(path),
        "fileBytes": path.stat().st_size,
        "extensionsUsed": exts_used,
        "counts": {
            "nodes": len(gltf.get("nodes", [])),
            "meshes": len(gltf.get("meshes", [])),
            "primitives(drawCalls≈)": len(prim_out),
            "materials": len(materials),
            "textures": len(textures),
            "images": len(images),
            "animations": len(gltf.get("animations", [])),
            "skins": len(gltf.get("skins", [])),
        },
        "totals": {"imageBytes": total_bytes, "estVramBytes": int(total_vram), "verts": sum(p["verts"] for p in prim_out)},
        "images": img_out,
        "materials": mat_out,
        "primitives": prim_out,
        "meshNodeRefs": {gltf["meshes"][k].get("name", f"#{k}"): v for k, v in mesh_refs.items() if v != 1},
        "motion": motion,
        "hints": hints(img_out, mat_out, prim_out) + motion_hints(motion),
    }


def node_motion(gltf):
    """Which nodes move according to the file, and which are pure transform empties.

    Only what the file says: code can still move anything (useFrame, physics,
    tweens), so these are candidates to confirm, not facts.
    """
    nodes = gltf.get("nodes", [])
    n = len(nodes)
    parent = {}
    for i, nd in enumerate(nodes):
        for c in nd.get("children", []):
            parent[c] = i
    animated = set()  # local transform changes (translation / rotation / scale channels)
    for a in gltf.get("animations", []):
        for ch in a.get("channels", []):
            t = ch.get("target", {})
            if t.get("path") in ("translation", "rotation", "scale") and "node" in t:
                animated.add(t["node"])
    joints = {j for sk in gltf.get("skins", []) for j in sk.get("joints", [])}
    moving = animated | joints

    def ancestors(i):
        while i in parent:
            i = parent[i]
            yield i

    def depth(i):
        return sum(1 for _ in ancestors(i))

    world_moving = {i for i in range(n) if i in moving or any(a in moving for a in ancestors(i))}
    empties = [
        i
        for i, nd in enumerate(nodes)
        if not any(k in nd for k in ("mesh", "camera", "skin"))
        and "KHR_lights_punctual" not in nd.get("extensions", {})
        and i not in moving
    ]
    leaf_empties = [i for i in empties if not nodes[i].get("children")]
    return {
        "nodes": n,
        "transformAnimated": len(animated),
        "joints": len(joints),
        "localStatic": n - len(moving),  # safe for matrixAutoUpdate = false
        "worldStatic": n - len(world_moving),  # never moves at all, even through a parent
        "emptyTransforms": len(empties),
        "leafEmpties": len(leaf_empties),
        "maxDepth": max((depth(i) for i in range(n)), default=0),
        "emptyNames": [nodes[i].get("name", f"#{i}") for i in empties[:8]],
    }


def motion_hints(m):
    out = []
    if not m["nodes"]:
        return out
    if m["localStatic"] >= 10:
        out.append(
            f"{m['localStatic']} of {m['nodes']} nodes have no animated transform in the file: set matrixAutoUpdate = false and call updateMatrix() once after placement (confirm code doesn't move them; children of moving parents stay correct)"
        )
    if m["emptyTransforms"] >= 10 or (m["nodes"] and m["emptyTransforms"] / m["nodes"] > 0.25):
        out.append(
            f"{m['emptyTransforms']} transform-only nodes ({m['leafEmpties']} are leaves): flatten them at export so the per-frame traversal shrinks; check the code for getObjectByName or name lookups on them first (e.g. {', '.join(m['emptyNames'][:4])})"
        )
    if m["nodes"] >= 200 and m["worldStatic"] / m["nodes"] > 0.8:
        out.append(
            f"{m['worldStatic']} of {m['nodes']} nodes never move even through a parent: merge them into spatial chunks (§8) before freezing, since fewer nodes beats frozen nodes"
        )
    if m["maxDepth"] >= 6:
        out.append(f"hierarchy is {m['maxDepth']} levels deep: flatten static branches")
    return out


def hints(images, materials, prims):
    """Mechanical candidates only. The decision matrix decides what to do."""
    out = []
    by_hash = {}
    for im in images:
        by_hash.setdefault(im["sha1"], []).append(im["name"])
        out += image_hints(im)
    for h, names in by_hash.items():
        if len(names) > 1:
            out.append(f"identical image bytes: {', '.join(names)}, so dedupe them")
    out += material_hints(images, materials, prims)
    return out


def image_hints(im):
    out = []
    flags = (im.get("stats") or {}).get("flags", [])
    slots = {u["slot"].split(".")[-1] for u in im["usedBy"]}
    n = im["name"]
    if im.get("refKind") == "dom":
        return []  # a page image, not a GPU texture; packing advice doesn't apply
    if "SOLID-COLOR" in flags:
        out.append(f"{n}: solid color, so replace the texture with a material factor")
    elif "RGB-solid-alpha-only" in flags:
        out.append(f"{n}: RGB is one solid color and only alpha carries data, so use a color factor plus a single-channel alpha mask (or pack it into another map)")
    elif "grayscale" in flags and slots & {"baseColorTexture", "emissiveTexture"}:
        out.append(f"{n}: grayscale color map, so pack it as one channel and tint with a factor, or merge it into another map's free channel")
    elif "grayscale" in flags:
        out.append(f"{n}: grayscale, so store it as a single channel of a packed map")
    if "alpha-unused" in flags or "alpha-constant" in flags:
        out.append(f"{n}: alpha channel carries nothing, so strip it (RGBA can double VRAM on BC1/ETC2 fallbacks)")
    if "metallicRoughnessTexture" in slots:
        if "B-constant" in " ".join(flags):
            out.append(f"{n}: metalness (B) is constant, so it can be a factor")
        if "G-constant" in " ".join(flags):
            out.append(f"{n}: roughness (G) is constant, so it can be a factor")
        if "R-constant" in " ".join(flags):
            out.append(f"{n}: R is free, so put occlusion there (ORM)")
    if im["w"] * im["h"] >= 4096 * 4096:
        out.append(f"{n}: 4K or larger; justify it from the closest view distance, and expect it to fail on low-end mobile")
    tiling = [u for u in im["usedBy"] if u["transformScale"] and max(map(abs, u["transformScale"])) > 1.01]
    if tiling:
        out.append(f"{n}: tiled via KHR_texture_transform, so a lightmap or bake on this surface needs its own unique UV set")
    if im.get("refKind") in ("none", "comment", "dev"):
        why = {"none": "nothing references it", "comment": "only comments mention it", "dev": "only tests, docs or tool configs mention it"}[im["refKind"]]
        out.append(f"{n}: no runtime reference in --src ({why}, even by partial name); likely a source or stale file, so confirm it isn't loaded from a CDN manifest, then stop shipping it")
    if not im.get("ktx2") and im["w"] * im["h"] >= 512 * 512:
        data_slots = {"normalTexture", "metallicRoughnessTexture", "occlusionTexture"}
        if slots and slots <= {"baseColorTexture", "emissiveTexture"}:
            fmt = f"ETC1S, ~{mb(im['vram'] / 8)}-{mb(im['vram'] / 4)}"
        elif slots & data_slots:
            fmt = f"UASTC, ~{mb(im['vram'] / 4)}"
        else:
            fmt = f"UASTC for normals and data, ETC1S for color: ~{mb(im['vram'] / 4)} at 8bpp or less"
        out.append(f"{n}: {im['w']}x{im['h']} decodes to ~{mb(im['vram'])} as RGBA8; as KTX2 ({fmt})")
    if im.get("pot") is False and (im["w"] % 4 or im["h"] % 4):
        out.append(f"{n}: check 4x4 block alignment on the target before encoding. Preserve atlas UVs if padding.")
    k = im.get("ktx2") or {}
    if k.get("vk") and k["vk"] < 131:
        bpp = VK_BPP.get(k["vk"], ("", 32))[1]
        out.append(f"{n}: KTX2 holding uncompressed {k['kind']} ({bpp}bpp on the GPU); supercompression only shrinks the download")
    return out


def material_hints(images, materials, prims):
    out = []
    for m in materials:
        t = m["textures"]
        mr, occ = t.get("metallicRoughnessTexture"), t.get("occlusionTexture")
        if mr is not None and occ is not None:
            mr_img = next((i for i in images for u in i["usedBy"] if u["material"] == m["name"] and u["slot"] == "metallicRoughnessTexture"), None)
            occ_img = next((i for i in images for u in i["usedBy"] if u["material"] == m["name"] and u["slot"] == "occlusionTexture"), None)
            if mr_img and occ_img and mr_img["index"] != occ_img["index"]:
                if mr == occ:
                    out.append(f"{m['name']}: separate AO and MR images on the same UV set, so pack them into one ORM")
                else:
                    out.append(f"{m['name']}: AO is on uv{occ} and MR on uv{mr}; AO on its own UV set is effectively a lightmap, so consider merging it with the lightmap")
    def img_for(mat, slot):
        return next((i for i in images for u in i["usedBy"] if u["material"] == mat and u["slot"] == slot), None)

    for m in materials:  # PBR-set maps that are present but have no visible effect
        t, name = m["textures"], m["name"]
        if m["unlit"]:
            dead = [k for k in t if k in ("normalTexture", "occlusionTexture", "metallicRoughnessTexture")]
            if dead:
                out.append(f"{name}: unlit material ignores {', '.join(dead)}, so drop them")
        if "metallicRoughnessTexture" in t:
            if m["metallicFactor"] == 0:
                out.append(f"{name}: metallicFactor is 0, so the metalness channel (B) is dead")
            if m["roughnessFactor"] == 0:
                out.append(f"{name}: roughnessFactor is 0, so the roughness channel (G) is dead")
        if "emissiveTexture" in t and not any(m["emissiveFactor"] or [0, 0, 0]):
            out.append(f"{name}: emissiveTexture with a black or missing emissiveFactor (default black) contributes nothing, so drop it")
        if "occlusionTexture" in t and m["occlusionStrength"] == 0:
            out.append(f"{name}: occlusion strength is 0, so drop the AO map")
        if "normalTexture" in t and m["normalScale"] == 0:
            out.append(f"{name}: normal scale is 0, so drop the normal map (and tangents)")
        if "occlusionTexture" in t:
            out.append(f"{name}: has AO; in three.js it only darkens indirect light (env/ambient/lightmap), so confirm the scene has some, and no SSAO on top")
        base = img_for(name, "baseColorTexture")
        a = (((base or {}).get("stats") or {}).get("channels") or {}).get("A")
        has_alpha_data = bool(a) and (a["min"] < 0.995 and a["std"] >= 0.002)
        factor_alpha = (m["baseColorFactor"] or [1, 1, 1, 1])[3]
        if m["alphaMode"] != "OPAQUE" and base is not None and "stats" in base and not has_alpha_data and factor_alpha >= 0.999:
            out.append(f"{name}: alphaMode {m['alphaMode']} but neither its base color texture nor its factor carries alpha, so make it OPAQUE (no sorting, no extra pass) unless vertex-color alpha or code drives opacity")
        if m["alphaMode"] == "BLEND" and base is not None and not has_alpha_data and factor_alpha < 0.999:
            out.append(f"{name}: uniform transparency (factor alpha {factor_alpha}), so the texture needs no alpha channel; keep it RGB")
        if m["alphaMode"] == "OPAQUE" and has_alpha_data:
            out.append(f"{name}: OPAQUE but its base color carries alpha data that nothing reads, so strip it unless a custom shader uses it")

    untextured = [m["name"] for m in materials if not m["textures"] and m["alphaMode"] == "OPAQUE"]
    if len(untextured) >= 4:
        out.append(f"{len(untextured)} opaque materials have no textures in the file (check whether code swaps in shaders or maps). If they differ only by factors, a palette texture or vertex colors would merge them into one material: {', '.join(untextured[:12])}{'…' if len(untextured) > 12 else ''}")
    repeat_uv = {}  # material -> texCoords sampled with a repeat/mirror wrap
    for im in images:
        for u in im["usedBy"]:
            if "clamp" not in u["wrap"]:
                repeat_uv.setdefault(u["material"], set()).add(u["texCoord"])
    tiled = {}
    for p in prims:
        for k, r in p["uvRange"].items():
            uv = int(k.split("_")[1])
            if uv in repeat_uv.get(p["material"], ()) and r and len(r) == 4 and (r[2] - r[0] > 1.05 or r[3] - r[1] > 1.05):
                tiled.setdefault((p["material"], k), []).append(f"{p['mesh']}#{p['prim']}")
    for (mat, k), meshes in tiled.items():
        more = f" (+{len(meshes) - 3} more)" if len(meshes) > 3 else ""
        out.append(f"{mat}: {k} goes outside 0..1 with a repeat wrap on {', '.join(meshes[:3])}{more}, so it tiles; a lightmap or bake here needs its own unique UV set")
    for p in prims:
        if "TANGENT" in p["attributes"]:
            out.append(f"{p['mesh']}#{p['prim']}: has TANGENT; drop it if the normal map goes away (three derives tangents in the shader when they are missing)")
    return out


def mb(n):
    return f"{n / 1048576:.2f} MiB"


def print_report(r):
    print(f"\n=== {r['file']}  ({mb(r['fileBytes'])})")
    print("counts:", ", ".join(f"{k}={v}" for k, v in r["counts"].items()))
    print(f"images: {mb(r['totals']['imageBytes'])} transfer, ~{mb(r['totals']['estVramBytes'])} VRAM  |  verts: {r['totals']['verts']:,}")
    if r["extensionsUsed"]:
        print("extensions:", ", ".join(r["extensionsUsed"]))
    print("\n-- images")
    for im in r["images"]:
        print(f"[{im['index']}] {im['name']}  {im['w']}x{im['h']}{'' if im.get('pot', True) else ' NPOT'}  {im['mime']}  {mb(im['bytes'])} → ~{mb(im['vram'])} VRAM ({im['vramNote']})")
        for u in im["usedBy"]:
            scale = f" scale={u['transformScale']}" if u["transformScale"] else ""
            print(f"     used: {u['material']}.{u['slot']} uv{u['texCoord']} wrap={u['wrap']}{scale}")
        st = im.get("stats")
        if st and "flags" in st:
            ch = "  ".join(f"{c}[{v['min']}..{v['max']} σ{v['std']}]" for c, v in st["channels"].items())
            print(f"     {st['mode']}  {ch}")
            if st["flags"]:
                print("     flags:", ", ".join(st["flags"]))
        elif st:
            print("     stats:", st.get("error"))
        for w in im.get("warnings", []):
            print("     WARNING:", w)
    print("\n-- materials")
    for m in r["materials"]:
        bits = [m["alphaMode"]]
        if m["unlit"]:
            bits.append("unlit")
        if m["doubleSided"]:
            bits.append("doubleSided")
        f = f"base={m['baseColorFactor']} metal={m['metallicFactor']} rough={m['roughnessFactor']}"
        if m["emissiveFactor"]:
            f += f" emissive={m['emissiveFactor']}"
        tex = ", ".join(f"{k}(uv{v})" for k, v in m["textures"].items()) or "no textures"
        print(f"{m['name']}: {' '.join(bits)}  {f}\n     {tex}")
        if m["extensions"]:
            print("     ext:", ", ".join(m["extensions"]))
    print("\n-- primitives")
    for p in r["primitives"]:
        uv = "  ".join(f"{k}={v or '? (compressed, no min/max)'}" for k, v in p["uvRange"].items())
        comp = f"  [{', '.join(p['compressed'])}]" if p["compressed"] else ""
        print(f"{p['mesh']}#{p['prim']}  mat={p['material']}  verts={p['verts']:,}  attrs={','.join(p['attributes'])}{comp}\n     {uv}")
    m = r["motion"]
    if m["nodes"]:
        print("\n-- motion and hierarchy (from the file only; code can move anything)")
        print(
            f"nodes={m['nodes']}  transform-animated={m['transformAnimated']}  joints={m['joints']}  "
            f"local-static={m['localStatic']}  world-static={m['worldStatic']}  "
            f"transform-only={m['emptyTransforms']} (leaves {m['leafEmpties']})  max-depth={m['maxDepth']}"
        )
    if r["hints"]:
        print("\n-- hints (candidates, not decisions)")
        for h in r["hints"]:
            print("*", h)
    if r["meshNodeRefs"]:
        print("\n-- meshes referenced by several nodes (instancing candidates)")
        for k, v in r["meshNodeRefs"].items():
            print(f"{k}: {v}")


def walk(root: Path, exts):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            if Path(f).suffix.lower() in exts:
                yield Path(dirpath) / f


DOM_EXT = {".css", ".scss", ".html"}
WEB_ROOTS = {"public", "static", "assets", "dist"}
# what the referencing *line* looks like decides how the image is used
DOM_LINE = re.compile(r"<img|<Image|src=|srcSet|url\(|background|cursor|poster=|href=|<link")
GL_LINE = re.compile(r"[Tt]exture|KTX2|useTexture|TextureLoader|ImageBitmapLoader|noiseVolume|\.load\(|three")
DEV_PATH = re.compile(r"(__tests__|__mocks__|\.test\.|\.spec\.|(^|/)(docs?|scripts?|tests?|e2e|stories)/|\.stories\.|\.mdx?$|\.config\.)")
COMMENT_LINE = re.compile(r"^\s*(//|/?\*|#|<!--)")


def needles(path: str):
    """Path under the web root first, then a bounded file name, then partial
    needles for paths built at runtime."""
    p = Path(path)
    parts = list(p.parts)
    root = max((i for i, d in enumerate(parts) if d in WEB_ROOTS), default=-1)
    rel = "/".join(parts[root + 1 :])
    out = [("exact", re.compile(r"(?<![\w-])" + re.escape(rel)))]
    if rel != p.name and len(p.stem) >= 4 and not p.stem.isdigit():
        out.append(("exact", re.compile(r"(?<![\w-])" + re.escape(p.name))))
    prefix = re.sub(r"([-_.]?\d+(x\d+)*)+$", "", p.stem)
    if len(prefix) >= 6 and prefix != p.stem:
        out.append(("partial", re.compile(re.escape(prefix))))  # `noise-volume-${size}.ktx2`
    m = re.search(r"[-_][A-Za-z]\w{3,}$", p.stem)
    if m and m.group(0) != p.stem:
        out.append(("partial", re.compile(re.escape(m.group(0)))))  # globs like `*_noise3d.png`
    dirs = parts[root + 1 : -1]
    if len(dirs) >= 2:
        out.append(("partial", re.compile(re.escape("/".join(dirs[-2:]) + "/"))))  # `/favicon/disc/${i}.png`
    return out


def find_refs(images, src_root: Path):
    """Attach `refs` (code locations naming each image) and `refKind`.

    refKind, judged from the referencing lines (a heuristic, read the lines
    when it matters):
      gl       a line loads it as a texture (texture/KTX2/loader wording)
      dom      every line is <img>/CSS/url()/cursor, so it is a page image
      code     referenced from code that says neither; read it to decide
      comment  only mentioned in comments
      partial  only a runtime-built path matches (template literal, glob, dir)
      dev      only tests, docs, scripts or tool configs mention it
      none     nothing matches
    """
    files = []
    for f in walk(src_root, SRC_EXT | DOM_EXT):
        try:
            if f.stat().st_size <= 2_000_000:
                files.append((f.relative_to(src_root), f.suffix in DOM_EXT, f.read_text(errors="ignore").splitlines()))
        except OSError:
            continue
    for im in images:
        im["refs"], im["refKind"] = [], "none"
        for kind, rx in needles(im["name"]):
            hits = []  # (location, line kind)
            for rel, is_dom_file, lines in files:
                for i, line in enumerate(lines, 1):
                    if rx.search(line):
                        if COMMENT_LINE.match(line):
                            lk = "comment"
                        elif is_dom_file or DOM_LINE.search(line):
                            lk = "dom"
                        elif GL_LINE.search(line):
                            lk = "gl"
                        else:
                            lk = "code"
                        hits.append((f"{rel}:{i}", lk))
            if not hits:
                continue
            im["refs"] = [h for h, _ in hits]
            runtime = [(h, k) for h, k in hits if not DEV_PATH.search(h.rsplit(":", 1)[0])]
            if not runtime:
                im["refKind"] = "dev"
                break
            hits = runtime
            kinds = {k for _, k in hits}
            if kind == "partial":
                im["refKind"], im["refNeedle"] = "partial", rx.pattern.replace("\\", "")
            elif "gl" in kinds:
                im["refKind"] = "gl"
            elif "code" in kinds:
                im["refKind"] = "code"
            elif "dom" in kinds:
                im["refKind"] = "dom"
            else:
                im["refKind"] = "comment"
            break


def print_loose(images):
    tb = sum(im["bytes"] for im in images)
    gpu = [im for im in images if im.get("refKind") != "dom"]
    tv = sum(im["vram"] for im in gpu)
    dom = len(images) - len(gpu)
    extra = f" ({dom} DOM-only images excluded from VRAM)" if dom else ""
    print(f"\n=== loose textures: {len(images)} files, {mb(tb)} transfer, ~{mb(tv)} VRAM{extra}")
    for im in sorted(images, key=lambda i: (i.get("refKind") == "dom", -i["vram"])):
        dims = im.get("dims") or f"{im['w']}x{im['h']}"
        cost = "page image, no GPU texture" if im.get("refKind") == "dom" else f"~{mb(im['vram'])} VRAM ({im['vramNote']})"
        print(f"{im['name']}  {dims}{'' if im.get('pot', True) else ' NPOT'}  {mb(im['bytes'])} → {cost}")
        st = im.get("stats")
        if st and "flags" in st:
            ch = "  ".join(f"{c}[{v['min']}..{v['max']} σ{v['std']}]" for c, v in st["channels"].items())
            print(f"     {st['mode']}  {ch}")
            if st["flags"]:
                print("     flags:", ", ".join(st["flags"]))
        elif st:
            print("     stats:", st.get("error"))
        if "refs" in im:
            refs = im["refs"]
            shown = ", ".join(refs[:4]) + (f" (+{len(refs) - 4} more)" if len(refs) > 4 else "")
            label = {
                "gl": "loaded as a texture",
                "dom": "page image (<img>/CSS), not a GPU texture",
                "code": "referenced from code (read it: texture or page image?)",
                "comment": "only mentioned in comments",
                "dev": "only in tests/docs/scripts/configs",
                "partial": f"maybe built at runtime, '{im.get('refNeedle')}' found",
                "none": "referenced",
            }[im["refKind"]]
            print(f"     {label}: {shown or 'NOWHERE in --src'}")
    hints = [h for im in images for h in image_hints(im)]
    if hints:
        print("\n-- hints (candidates, not decisions)")
        for h in hints:
            print("*", h)


def main(argv):
    as_json = "--json" in argv
    src = None
    args = []
    it = iter(argv)
    for a in it:
        if a == "--json":
            continue
        if a == "--src":
            src = Path(next(it, "."))
            continue
        args.append(a)
    models, loose = [], []
    for a in args:
        p = Path(a)
        if p.is_dir():
            for f in sorted(walk(p, {".glb", ".gltf"} | IMAGE_EXT)):
                (models if f.suffix.lower() in (".glb", ".gltf") else loose).append(f)
        elif p.suffix.lower() in (".glb", ".gltf"):
            models.append(p)
        else:
            loose.append(p)
    if not models and not loose:
        print(__doc__)
        return 1
    reports = [inspect(p) for p in models]
    # images a scanned .gltf already references belong to that model, not to the loose list
    owned = set()
    for p in models:
        if p.suffix.lower() == ".gltf":
            g = json.loads(p.read_text())
            owned |= {(p.parent / i["uri"]).resolve() for i in g.get("images", []) if "uri" in i and not i["uri"].startswith("data:")}
    loose_recs = []
    for f in loose:
        if f.resolve() in owned:
            continue
        rec = image_record(str(f), None, f.read_bytes())
        loose_recs.append(rec)
    if src is not None:
        find_refs(loose_recs, src)
    if as_json:
        json.dump({"models": reports, "looseTextures": loose_recs}, sys.stdout, indent=1, default=str)
        return 0
    for r in reports:
        print_report(r)
    if loose_recs:
        print_loose(loose_recs)
    all_imgs = [(Path(r["file"]).name, im) for r in reports for im in r["images"]] + [("loose", im) for im in loose_recs]
    if len(reports) + bool(loose_recs) > 1:
        tb = sum(im["bytes"] for _, im in all_imgs)
        tv = sum(im["vram"] for _, im in all_imgs)
        print(f"\n=== ALL: {len(reports)} models + {len(loose_recs)} loose textures, images {mb(tb)} transfer, ~{mb(tv)} VRAM (before dedupe)")
    seen = {}
    for owner, im in all_imgs:
        seen.setdefault(im["sha1"], []).append((owner, im["name"], im["vram"]))
    dupes = {h: v for h, v in seen.items() if len(v) > 1 and len({(o, n) for o, n, _ in v}) > 1 and (len({o for o, _, _ in v}) > 1 or v[0][0] == "loose")}
    if dupes:
        wasted = sum(v[0][2] * (len(v) - 1) for v in dupes.values())
        print(f"identical images in several places (~{mb(wasted)} VRAM if each copy is uploaded):")
        for v in dupes.values():
            print("  *", ", ".join(f"{o}:{n}" if o != "loose" else n for o, n, _ in v))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
