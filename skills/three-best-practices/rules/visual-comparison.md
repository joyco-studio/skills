# Compare the same scene

Confirm the running server belongs to the intended workspace. Follow
project rules for browser access. If visual checks are unavailable, report
the gap and keep numerical checks separate from visual conclusions.

For an asset pass, keep these views available when relevant:

| View | What it isolates |
| --- | --- |
| A. Original export with its matching renderer | Art reference and original material behavior |
| B. Regrouped source before compression | A → B shows baking, UV, material and pipeline changes |
| C. Same regrouped export, compressed | B → C isolates the combined codec and resize pass |
| D. Phone tier, same camera | C → D shows the tier change. Also check actual phone framing separately. |

For B → C regressions cross-test compressed geometry with source textures
and source geometry with encoded textures. Keep the layout, renderer,
camera, pose and lighting fixed. A raw flag alone does not restore an old
layout. Verify actual URLs and the exported revision for every pane.

Use matched yaw, pitch, distance, framing, DPR, lighting, exposure, tone
mapping and background. Wait for the correct object, final detail textures
and temporal convergence. Check both in-context and isolated renders,
including grazing highlights and transparent edges. Freeze animation to
the same pose for stills and review motion separately.

For many objects derive the catalog from actual interaction targets,
including indirect rewards, rigged ancestors and synthetic assemblies.
Provide direct links and synchronized orbit, zoom and reset where useful.
Missing targets must surface as errors. Check both panes for blank frames,
fallback objects, missing submeshes and failed requests.

## Reproducible captures

From a project with Playwright and Chromium, run the helper on trusted
local preview URLs. The output directory must be new. Each URL gets a
fresh context. Set `PLAYWRIGHT_PATH` to an absolute Playwright package
directory for a nonstandard install, and `CHROME_CHANNEL=chrome` to use
installed Chrome. Use a meaningful ready selector for each page and an
optional settling interval for the renderer.

```sh
node <skill-dir>/scripts/compare.mjs ./captures \
  'http://localhost:3000/view?asset=hat&raw=1' \
  'http://localhost:3000/view?asset=hat&raw=0' \
  '[data-render-ready]' 300
```

Open the generated `index.html` alongside the PNGs. Inspect `requests.json`
for failed requests, unexpected paths and boot marks. Resource Timing
may hide cross-origin byte counts. Paths omit hosts and queries, so retain
the run configuration separately. Treat zero as ambiguous. Review
screenshots yourself, since successful captures alone prove no fidelity
claim. Use separate runs for A/B, B/C and C/D. Do not publish captures
or logs containing private project data without permission.
