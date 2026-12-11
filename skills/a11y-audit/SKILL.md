---
name: a11y-audit
description: >
  Audit a JOYCO site for accessibility and launch readiness (Awwwards-style
  checklist: smooth animation + reduced motion, keyboard, visible focus, skip
  link, contrast, responsive, valid HTML) on production or a preview URL. Use
  when the user asks to "audit accessibility", "check a11y", "run the
  Awwwards checklist", "is this ready to submit", or before a launch. Covers
  what automated tools miss on WebGL-heavy sites: contrast over canvas and
  glass, canvas-only focus, canvas copies of text. Produces a checklist table
  where every finding is marked fix, design call, or false positive.
user-invocable: true
argument-hint: <url> [routes…]
license: MIT
metadata:
  author: joyco-studio
  version: "0.0.1"
---

# Accessibility Audit

Audit a running site and report what blocks the checklist. This skill **finds and classifies, and is report-only by default**: it changes no files. Fixing needs the user's approval after the report; even then, fix only what is unambiguous (markup, missing labels, skip link, focus fallbacks), in a branch, and mark an item fixed only after re-running its check against a build of that branch (a local production build or its preview), never against the original URL. Anything that changes how the site looks is a **design call**: report it with numbers and a suggested value, and let a person decide.

Deterministic checks belong in CI, not here: `@joycostudio/eslint-plugin` (`joyco-studio/rules`, with `withA11y` for the jsx-a11y rules) and its `templates/a11y` workflow (vnu + Playwright/axe). If the project doesn't have them, recommend adding them in the report.

For reduced motion, follow the `reduced-motion` skill; this skill only checks the result.

---

## Inputs

- The URL (production or a Vercel preview) and the routes to cover. If routes aren't given, take them from the sitemap or the app router, and always include `/` and the 404 page.
- The repo, read-only during the audit, to trace findings to source.

## Step 1 — Static pass (source)

Run these in parallel:

- `eslint` with `joyco.withA11y([...yourConfigs, ...joyco.configs.recommended])`. Record reports; don't fix style warnings.
- Grep for `outline-none` / `outline: none` without a `focus-visible` replacement, `<div onClick>`, icon-only buttons without `aria-label`, `<img>` without `alt`, decimal `width`/`height`.
- Check there is a skip link as the first focusable element on every layout, targeting `<main id>`.
- Check reduced motion is read through one motion module (`joyco/no-raw-reduced-motion`) and Lenis has `respectReducedMotion: false`.

## Step 2 — Valid HTML

Run the W3C Nu validator on each route's rendered HTML. Use the local `vnu-jar` package (needs Java) rather than validator.w3.org, which goes down: `npx --package vnu-jar vnu --errors-only <url>`.

Sort errors into:
- **Ours** (fix): nesting (`<figcaption>` outside `<figure>`, block in inline), `<img>` without `src`, invalid ARIA on an element, non-integer `width`/`height`, invalid SVG attributes on the wrong element.
- **Framework** (false positive, list once): Next.js streamed `<script>` after `</html>`, `<link as>` quirks.

## Step 3 — Browser pass

Headless Chrome with Playwright, at widths 320, 375, 768, 1024, 1440, 1920 (add 2560 for large layouts):

- **axe** with WCAG 2.1 AA tags on each route, once with `reducedMotion: 'reduce'` and once with `'no-preference'`. Elements flagged while hidden before a reveal are false positives; confirm by checking after the reveal.
- **Responsive**: `document.documentElement.scrollWidth > innerWidth` at each width means horizontal overflow. Screenshot each width and look at them.
- **Keyboard**: tab through each route from the top. Record the order. Check: skip link first, logical order, no traps, every stop has a visible indicator, menus and dialogs open/close with Enter/Escape and return focus.

## Step 4 — What axe can't see

axe reports 0 contrast issues on text drawn in WebGL, over canvas, or on translucent/blurred backgrounds. On JOYCO sites this is where the real failures are. For every text over a canvas, image, video, or glass surface:

- Screenshot at a desktop and a phone width, at the scroll positions where the text is visible (including over the brightest part of the scene behind it).
- Sample the text color and the background around the glyphs; compute the WCAG ratio. Report the **worst** ratio seen, and where.
- Thresholds: 4.5:1 normal text, 3:1 large text (≥24px, or ≥18.66px bold) and UI components/focus indicators.

Also check:
- **Canvas-only focus**: if focus is shown by the canvas (a lit pane, a shader glow), disable WebGL and confirm a CSS fallback indicator still shows.
- **Canvas copies of text**: when the DOM text is hidden and the canvas draws it, the DOM copy must still exist for screen readers (visually hidden, not `display: none`), and reduced-motion gates must apply to the canvas copy too.

## Step 5 — Reduced motion and smoothness

With reduced motion emulated (and toggled **without reloading** to test liveness), walk the page against the `reduced-motion` skill's classification: idle and decorative motion stopped, complex hovers instant, smooth scroll still on, nothing snapping per wheel notch. Smoothness itself (frame pacing, GPU cost) needs a real device and belongs to `trace-audit`; say so instead of guessing from headless.

## Report

Lead with the checklist table, one row per item, status ✅ pass / ⚠️ open (🔧 fixed only in an approved fix pass, verified on the changed build):

| Item | Status | Notes |
|---|---|---|
| Smooth animation + reduced motion | | |
| Keyboard | | |
| Visible focus | | |
| Skip link | | |
| Contrast | | |
| Responsive | | |
| Valid HTML | | |

Then the findings, each with: where (route, element, width/scroll position), measured value vs required, class (**fix** / **design call** / **false positive**), and for design calls a suggested value and what it changes visually. Contrast fixes on brand surfaces (glass pills, headlines over scenes) are almost always design calls.

Then ask which **fix** items to apply. End with what was not checked (real devices, screen readers, smoothness) and whether the project is missing the lint rules or CI template.
