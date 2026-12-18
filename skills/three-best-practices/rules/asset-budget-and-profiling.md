# Measure an asset pass

Start with a reproducible route and a fixed export. Record model and texture
revision, code revision, renderer, viewport, DPR, quality profile and save
state. Check the network URLs and response sizes. A stale compressed model
can load successfully against a new atlas and put wallpaper on the desk.

## Separate four measurements

- **Transfer.** For each device profile, record the cold first view, a
  returning save, then first use and repeat use of each deferred group.
  Report bytes actually transferred separately from the sum of unique
  asset file sizes. Count an embedded image inside the GLB once. Keep 3D,
  UI, fonts, audio and code separate. Exclude unused source files and
  alternate tiers from the current scenario.
- **Readiness.** Mark request, decode, upload, shader warmup, first visible
  frame and first accepted input. Plot dependencies. Removing a 950 ms
  download that overlaps a 2.5 s warmup may save zero wall time. Check
  contention with cold cache and constrained bandwidth before claiming a
  speedup. Compare repeated runs under the same conditions.
- **Residency.** Count actual GPU formats, mip levels, array layers, faces,
  depth slices, geometry, PMREM and render targets. Include the overlap
  during upgrades and what the cache keeps afterward. Renderer object
  counts alone cannot establish bytes. Record estimates separately from
  device measurements.
- **Frame cost.** Compare typical and worst camera paths, draw submissions
  across passes, triangles and frame-time percentiles. Include the first
  interaction after a deferred load. Phone emulation can verify URL choice
  and layout. Physical hardware is needed for format fallback, memory
  pressure, sustained heat and frame timing.

## Check the texture math

Run `python3 scripts/texture-memory.py --format block8 path/to/*.ktx2`
from the skill directory on one set of files with the same **GPU target**.
Repeat with `--format rgba16f` for an HDR fallback or `--format rgba8` for
an uncompressed LDR fallback. The script reads KTX2 headers and sums
block-rounded mip payloads. It excludes driver padding and render targets.
For an individual raster use `--size 2048x2048 --mips full` instead of files.

Check the installed loader's format priority and renderer capabilities.
A 2048² one-level HDR lightmap costs 4 MiB at 8 bits per pixel and 32 MiB
at RGBA16F. Zstandard and encoder rate-distortion settings change file
size without changing those figures. A full 2D mip chain adds about one
third to uncompressed memory. Its download cost depends on the encoder.

If the separate realtime-asset-budget skill is available, use its inventory
for the broader material, hierarchy and code-reference audit. Rebaseline
after each shipped layout change. Savings estimated against the same
original files often overlap.
