# JOYCO Agent Skills

This repo contains the agent skills for JOYCO.

## Install

```sh
pnpx skills add joyco-studio/skills
```

## Curation rule

Keep a skill here when it captures a JOYCO-specific workflow, a stable
cross-project convention, or a structured analysis that an agent cannot infer
reliably on its own. Prefer the live [logs](https://hub.joyco.studio/logs) and
[toolbox](https://hub.joyco.studio/toolbox) for library APIs and evolving tool
instructions.

Do not add skills for generic engineering work already handled by modern agent
harnesses, or for static copies of fast-changing package documentation.

## Skills

| Skill | Description |
|-------|-------------|
| [joyco-app](skills/joyco-app/SKILL.md) | Carry a new JOYCO internal Next.js product app from plan to working build: lock a plan first, run the opinionated kickoff (JOYCO UI shadcn kit — theme, fonts, `@joyco/*` components from hub.joyco.studio — plus lint config and agent guidance), then build it out to the plan. User-invocable as `/joyco-app`. |
| [joyco-logs](skills/joyco-logs/SKILL.md) | Before implementing or planning a non-trivial feature, scan the JOYCO dev-team logs (`hub.joyco.studio/logs`) and toolbox (`hub.joyco.studio/toolbox`) for a relevant write-up or maintained tool and use it first. Surfaces the team's gotchas/patterns and CLIs/libraries, defers to dedicated skills on overlap, and credits the source to the user. |
| [studio-libraries](skills/studio-libraries/SKILL.md) | Before planning or implementing non-trivial work, scan the live JOYCO Studio library index for a specialized library that improves performance or supplies the preferred architecture, then read its current documentation before deciding whether to use it. |
| [figma-static-pass](skills/figma-static-pass/SKILL.md) | Build the static, production-correct version of a Figma frame before any animation — layout-system translation, semantic HTML, theme tokens, asset handling, and the `data-motion` naming contract the motion pass resolves against. Stage one of the motion-handoff pipeline. |
| [figma-motion-handoff](skills/figma-motion-handoff/SKILL.md) | Translate Figma Motion animations into production code (CSS/Tailwind, Motion for React, anime.js, or GSAP). Covers canvas-to-layout translation, node mapping, easing-token extraction, paint discipline, and when to stop and ask instead of guessing. Stage two; lands on top of `figma-static-pass`. |
| [review-motion-handoff](skills/review-motion-handoff/SKILL.md) | Audit an animation implementation against its Figma Motion source on two axes — fidelity (matches the design) and quality (performant, accessible, idiomatic). Produces a severity-sorted findings table and verdict, not a rewrite. |
| [joyco-lab](skills/joyco-lab/SKILL.md) | Automates extracting self-contained experiments from any codebase, scaffolding with JOYCO templates, deploying to Vercel, and publishing to the JOYCO Lab registry. Handles 3D, animation, and interactive code experiments. |
| [thrash-report-analyzer](skills/thrash-report-analyzer/SKILL.md) | Analyze a bye-thrash layout thrashing report array. Parses stack traces, identifies user-code functions causing forced reflows, locates the offending style-write → layout-read pairs in source files, and produces fix suggestions. |
| [trace-audit](skills/trace-audit/SKILL.md) | Analyze a Chrome DevTools Performance trace JSON file for performance anomalies, producing a structured audit report with critical issues, warnings, metrics, timeline hotspots, and actionable recommendations. |
| [skill-writer](skills/skill-writer/SKILL.md) | Author or refactor a skill in this repo. Covers frontmatter conventions, file layout, and the rule for splitting deep reference material into linked sibling docs instead of bloating `SKILL.md`. |
| [joyco-ui](skills/joyco-ui/SKILL.md) | Use the JOYCO UI kit correctly when building interfaces. A thin router that sends the agent to the live hub docs and installed source (`cluster.md`, the `@joyco` registry, the component `.tsx`) instead of restating the API, so it never goes stale. Pairs with `joyco-app`. |
| [a11y-audit](skills/a11y-audit/SKILL.md) | Audit a site for accessibility and launch readiness (reduced motion, keyboard, focus, skip link, contrast, responsive, valid HTML). Covers what axe misses on WebGL sites (contrast over canvas and glass, canvas-only focus) and marks every finding as fix, design call, or false positive. User-invocable as `/a11y-audit`. |
| [reduced-motion](skills/reduced-motion/SKILL.md) | Decide what changes under `prefers-reduced-motion` and implement it without gutting the site: make the reduced case feel calmer by choosing, by feel, to remove, make instant, speed up, ease more, or keep each motion; wire it through one live motion module; gate WebGL and canvas copies too; keep smooth scroll. Pairs with the lint rules in `joyco-studio/rules`. |
| [three-best-practices](skills/three-best-practices/SKILL.md) | Build, review, debug, and optimize production Three.js experiences across scene architecture, render loops, assets, shaders, DOM coordination, GPU lifecycle, and performance. The skill discovers its detailed guidance dynamically from `rules/`. |
| [joyco-blender](skills/joyco-blender/SKILL.md) | Reproduce generated geometry and custom bakes, recover inputs from verified history, and validate Texture Sets and bundles locally or with Compare & Merge. Points agents to the tested terminal commands for every JOYCO Blender add-on. |

## Blender adoption

After installing the skill, add this rule to a downstream `AGENTS.md` where applicable.

> Use $joyco-blender for Blender work. Keep recipes in internal Texts, verify repeat builds in scratch and recover only from trusted history. Local Texture Sets and color codes need no sync or export. Any upstream or stamp requires managed checks even if access fails. Publish only with explicit authorization. Never upload a master directly.

The description helps agents select the skill. Explicit invocation and repo
instructions guide agents that support them. Neither blocks writes. Enforce
release checks in the project pipeline and restrict storage writes at the
service boundary.

Run `python3 -B -m unittest discover -s tests` with Python 3.11+. Set
`TS_VALIDATOR` to the trusted installed Texture Sets `manifest.py` to include
bundle integration tests.
