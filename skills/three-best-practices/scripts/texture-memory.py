"""Estimate GPU texture payloads for an explicit upload format. No decoder required."""
import argparse
import json
import struct
from pathlib import Path

# Block width and height, bytes per block. block4/8 refer to bits per pixel.
FORMATS = {"block4": (4, 8), "block8": (4, 16), "r8": (1, 1),
           "rgba8": (1, 4), "rgba16f": (1, 8), "rgba32f": (1, 16)}


def payload(w, h, depth, layers, levels, fmt):
    block, size = FORMATS[fmt]
    total = 0
    for _ in range(levels):
        total += ((w + block - 1) // block) * ((h + block - 1) // block) * depth * layers * size
        w, h, depth = max(1, w // 2), max(1, h // 2), max(1, depth // 2)
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", required=True, choices=FORMATS)
    parser.add_argument("--size", help="WxH for a single 2D image instead of KTX2 files")
    parser.add_argument("--mips", help="full or level count (default 1 for --size, header for KTX2)")
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args()
    if bool(args.files) == bool(args.size):
        parser.error("Specify either --size WxH or KTX2 paths")
    rows = []
    for path in dict.fromkeys(args.files or [None]):
        if path:
            with path.open("rb") as stream:
                header = stream.read(80)
            if len(header) < 80 or header[:12] != b"\xabKTX 20\xbb\r\n\x1a\n":
                parser.error(f"Invalid KTX2 header: {path}")
            w, h, depth, layers, faces, levels = struct.unpack_from("<6I", header, 20)
            if faces not in (1, 6):
                parser.error(f"Invalid face count: {path}")
            layers = (layers or 1) * faces
            h, depth, levels = h or 1, depth or 1, levels or 1
        else:
            try:
                w, h = map(int, args.size.lower().split("x"))
            except ValueError:
                parser.error("Expected --size WxH")
            depth = layers = levels = 1
        full = max(w, h, depth).bit_length()
        if args.mips == "full":
            levels = full
        elif args.mips is not None:
            if not args.mips.isdecimal():
                parser.error("Expected --mips full or a positive integer")
            levels = int(args.mips)
        if min(w, h, depth, levels) < 1 or levels > full:
            parser.error(f"Invalid dimensions or mip count: {path or args.size}")
        rows.append(dict(file=str(path) if path else None, file_bytes=path.stat().st_size if path else None,
                         size=[w, h, depth], layers_including_faces=layers, levels=levels,
                         gpu_bytes=payload(w, h, depth, layers, levels, args.format)))
    total = sum(row["gpu_bytes"] for row in rows)
    print(json.dumps(dict(format=args.format, textures=rows, gpu_bytes=total, gpu_mib=total / 2**20), indent=2))


if __name__ == "__main__":
    main()
