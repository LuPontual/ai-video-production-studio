# ADR-003 — Motion engine

**Status.** Accepted for Remotion as the primary engine (2026-12-06). HyperFrames spike still open as a candidate.

**Options.** Remotion 4.x (mature, React, Remotion License: free for individuals and orgs ≤ 3 people), HyperFrames 0.9.x (Apache-2.0, HTML/GSAP, pre-1.0), FFmpeg/ASS (fallback).

**Decision.** Remotion **4.0.548** (exact pin, `motion/package.json`) behind the `MotionRenderer` adapter:
`studio/core/motion_render.py` (Python entry) → `motion/scripts/build-props.mjs` (brief + brand tokens → props) →
`motion/scripts/render.mjs` (bundle, schema validation, render, manifest, QA). FFmpeg/ASS stays the zero-dependency fallback.

**Verified 2026-12-06 in the cloud container (2 vCPU, no GPU):**
- `VerticalReel` 1080×1920, 30 fps, 40 s / 1,200 frames: H.264 High, yuv420p tv-range BT.709, ~54 s render, `qa.py` pass.
- Overlay mode: ProRes 4444 with alpha (1,200 frames, ~131 s), composited by FFmpeg `overlay` onto an arbitrary background.
- `npx remotion compositions` (CLI path used by the official agent skills) works with `REMOTION_BROWSER_EXECUTABLE`.

**Browser.** Remotion's bundled Chrome Headless Shell downloads from `remotion.media`, which is not on this environment's
network allowlist. `render.mjs` falls back to the local Playwright `chrome-headless-shell` (Chrome 158). Recommended:
allow `remotion.media` in the environment, then `cd motion && npx remotion browser ensure` (render.mjs prefers it automatically).

**License.** Free License applies to individuals and organizations with up to 3 people (commercial use included,
no license key required). Every producing entity (LULLIA, personal brand, Surf Pontual, Cozy Dreamy Night) must stay
≤ 3 people; above that a Company License is required **before** commercial renders. No paid Remotion service
(Lambda, Cloud Run, Remotion Pro) is enabled; `render.mjs` records `license_key: null` in every manifest.
Source: remotion.dev/docs/license (checked 2026-12-06).

**Open.** HyperFrames spike (same template, compare quality/render time/alpha); brand font loading once official font files are supplied.
