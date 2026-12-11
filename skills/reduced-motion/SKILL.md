---
name: reduced-motion
description: >
  Decide what changes under `prefers-reduced-motion: reduce` and implement it
  without gutting the site. Use when adding or reviewing reduced-motion
  support, when a user says reduced motion "feels choppy", "has no smooth
  scroll", "still moves", or "removed everything", when gating WebGL/canvas
  scenes, GSAP/Motion timelines, Lenis, hovers, or scroll-driven animation, and
  before an accessibility or Awwwards checklist pass. Picks a treatment for every motion:
  remove, make instant, speed up, ease more, or keep, chosen by feel, then wires it through one live
  source of truth.
license: MIT
metadata:
  author: joyco-studio
  version: "0.0.1"
---

# Reduced Motion

**The goal: the reduced-motion version must feel calmer, less frantic, than the normal one.** That's the whole test. Everything below is a toolbox for getting there, not a formula: whether a given motion should be removed, made instant, sped up, or given a softer ease depends on how it *feels* on that page, and the same animation can need different treatment on two sites.

Reduced motion means **remove what can make someone dizzy or distracted, and keep the page feeling smooth.** It does not mean "turn every animation off". The most common agent failure is stripping everything: smooth scroll gone, damping gone, every transition a hard cut. The page then tracks the wheel notch by notch and feels broken, which is worse for everyone, including the people who asked for less motion.

Deterministic checks (raw `matchMedia` reads, Lenis' `respectReducedMotion`) live in `@joycostudio/eslint-plugin` (`joyco-studio/rules`). This skill covers the judgment calls a linter can't make.

---

## Step 1 — Inventory every motion

List every moving thing on the page before changing anything. Include the ones that are easy to miss:

- CSS transitions and keyframes, Tailwind `animate-*`, `motion-*` utilities
- GSAP / Motion timelines, scroll-triggered entrances
- WebGL/canvas: idle loops (spins, noise, shimmer, grain), pointer-follow, physics/wind, shader time uniforms
- **Canvas copies of DOM content** (text drawn in WebGL while the DOM copy is hidden): a CSS gate on the DOM copy does nothing for them
- Smooth scroll (Lenis), damping/lerp on scroll-linked values, sticky/pinned sections
- Hover and focus effects, video/autoplay, cursor followers

## Step 2 — Decide what each one needs

There is no rule that maps an animation to a treatment. Pick the tool that makes that motion calmer, try it, and judge the result by feel. These are the usual tools and where they tend to fit:

| Tool | Often fits | Under reduce | Examples |
|---|---|---|---|
| **Remove** | Decorative or idle motion the user didn't cause; large travel, zoom, spin, parallax; decorative reactions to mouse movement | Stop it. Hold a good-looking still frame | Models rotating forever, idle rip/noise, ticket swinging with the pointer or wind, CD tilting toward the cursor, cursor parallax, magnetic buttons, hero zoom-and-rise, parallax layers |
| **Make instant** | Interactions whose animation is complex or flickers | Cut straight to the end state | Window/pane hover reveals, flicker or glitch transitions, multi-stage hover choreography |
| **Speed up** | Animations that look broken when instant or removed | Keep, but faster, with travel dropped to a fade where possible. No fixed duration: as fast as it can go while still reading as continuous | Slides that become jarring cuts, state changes that need continuity to be understood. Not loops or marquees: a faster loop is busier, so slow it down, ease it more, or remove it |
| **Ease more** | Motion that has to stay but feels abrupt or snappy | Softer, longer ease-out; less overshoot; more damping | Springs that bounce, snappy state changes, a value that jumps to its target |
| **Keep** | Motion that follows the user's own input 1:1 or smooths it | Unchanged | Smooth scroll, scroll damping/lerp, framing that tracks the scroll position, dragging an object, opacity fades |

Rules of thumb (starting points, not laws; the feel overrides them):

- **Remove travel, not easing.** Distance, scale, rotation and parallax trigger vestibular discomfort. Easing, damping and short opacity fades don't. Setting a lerp to 1 or a duration to 0 keeps the travel and only makes it jerky.
- **Smooth scroll stays on.** Never let Lenis (or any smoother) disable itself under reduced motion. Programmatic glides across the page (anchor links, `scrollTo`) may jump, since a long scripted glide is travel.
- **Things the user drives stay alive.** Dragging still rotates; scrolling still advances a scroll-scrubbed scene. What goes is the extra motion layered on top.
- **Moving the mouse is not driving.** Someone moving the cursor to read or reach a button didn't ask the scene to move. Decorative mouse-move reactions (tilt, cursor parallax, look-at, magnetic pull, followers) are removed, even subtle ones; they react to every small movement and are hard to ignore. Keep only feedback that tells the user what's interactive (a hover state on the thing under the cursor), and make that instant.
- **Try, look, adjust.** If a choice reads as a glitch, a lost frame, or a jolt, it's the wrong tool for that motion, even if it matches the table. Try the next one.
- **Opacity fades are allowed** unless they flicker or loop.

Write the decisions down (a short table in the PR description) before coding. When a call is a design decision (e.g. how a signature section should look still), show it to the designer instead of guessing.

## Step 3 — One live source of truth

- Read the preference **only** through the project's motion module (e.g. `src/lib/motion.ts`), never with a fresh `matchMedia` in a component. The lint rule `joyco/no-raw-reduced-motion` enforces this.
- The module must **subscribe** to changes (`matchMedia(...).addEventListener('change', …)`) and expose a live value (a hook for React, a getter or signal for frame loops). Reading once at mount is a bug: toggling the OS or DevTools setting mid-session must take effect without a reload.
- Frame loops read the live value **every frame** (or on change), not a constant captured at init.
- CSS durations come from role tokens (`--motion-<role>`) that the `@media (prefers-reduced-motion: reduce)` block overrides: `0ms` for roles that travel, a sped-up value for roles you decided to speed up. If a project test pins "every reduced role is 0ms", update it to match your decisions instead of forcing cuts.

## Step 4 — Gate every renderer

For each motion you decided to change, apply the gate where the motion is produced:

- CSS: role token or a `motion-reduce:` variant
- JS timelines: duration/role from the motion module; drop the travel props (`y`, `scale`, `rotate`), keep `opacity`
- WebGL: freeze the clock driving idle loops (use a `motionTime` that stops while `alive`/time still advances for scroll-driven state), zero pointer/wind influence (tilt, look-at, cursor parallax), not just its easing, set entrance offsets (rise, zoom) to 0 on canvas copies too
- Scroll-linked values: keep the damping; zero only the travel amount

Then check the cost: a frozen canvas still redraws every frame. If a still scene is expensive, skipping identical frames is a separate performance task, not part of reduced motion.

## Step 5 — Verify in a browser

- Chrome DevTools → ⌘⇧P → "Emulate CSS prefers-reduced-motion: reduce" (and toggle it **without reloading** to test liveness). macOS: System Settings → Accessibility → Display → Reduce motion.
- Scroll the whole page with a wheel and a trackpad: scrolling must still glide, nothing should snap per notch.
- Walk every item in the inventory: removed items are still, instant items cut cleanly with no flicker, sped-up and eased items feel continuous, kept items behave like full motion.
- **Then compare the two modes side by side** and scroll through both. If any section feels as busy as the normal version, or more abrupt, go back to Step 2 for it.
- Test on a high-refresh screen (120/144 Hz) if available: with idle motion gone, a scene that updates on every other frame becomes visible as stutter that full motion used to hide.

## Report

End with the decisions table (item → treatment → what changed, and why it felt right), what was verified in a browser, and any design calls left open for a person.
