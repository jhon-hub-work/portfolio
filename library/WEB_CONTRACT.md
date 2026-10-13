# Library front page: build contract (2026-10-12)

The portfolio's front page (`D:\Work\Claude\portfolio\index.html`) becomes the 3D firelit library. Read PLAN.md
first (brief, design lock, weight budget, handoff). Two helpers work in parallel against this contract.

## Shared interface (both sides must match exactly)
All web assets go in `D:\Work\Claude\portfolio\assets\library\` (published at `/assets/library/...`).
NOTHING from `library\blender\`, `library\assets_src\` or `library\renders\` is used by the site (they are not deployed).

| File | Made by | What |
|---|---|---|
| `scene.glb` | Export | Whole scene: shelf, wall, fireplace geometry (no sim), books, props, hand rig + mesh + nails + cuff. Draco (or Meshopt) geometry, KTX2/Basis textures (WebP acceptable fallback if KTX2 tooling fails), lighting baked into the static materials. Target <= 3 MB, hard cap 5 MB. |
| clips inside `scene.glb` | Export | Animations named exactly `grab_red`, `grab_blue`, `grab_green` (24 fps). Each clip animates every object it moves: `HandRig` (+ skinned hand), the grabbed book, and for `grab_blue` also `Book3_Untold` (red slides into the gap). Put-backs are NOT exported: the site plays each clip in reverse from its end to frame 78, then 56 -> 1 (skip the think beat), at 2.5x. Export `clips.json` with per-clip: end frame, grip frame 132, the "book in hand / ready to open" frame, and red landing frame for blue (thud sound). |
| node names in `scene.glb` | Export | `Book1_Code` (blue, middle, coding), `Book2_Moving` (green, right, editing), `Book3_Untold` (red, leaning, being rewritten), `HandRig`, `Hand`, `Camera` (hero camera with its lens), `FireAnchor` (empty at the flame centre), `FireCard` (plane in the hearth where the fire loop plays). Click targets = the three book nodes. |
| `fire_loop.webm` + `fire_loop.mp4` | Export | Seamless 3-4 s fire loop rendered from the real sim, flames on black (used with additive blending on `FireCard`), ~512 px tall, each <= 2 MB. |
| `fire_light.json` | Export | Per-frame flicker intensity for the loop (normalised 0..1), so the site's point light at `FireAnchor` flickers in sync. |
| `poster.webp` | Export | Hero-camera still of the scene at rest (first paint), 1600 px wide, <= 180 KB. Also `poster_mobile.webp` (portrait crop, 900 px wide). |
| `hotspots.json` | Export | Screen-space (0..1) bounding boxes of the three books in `poster.webp` and `poster_mobile.webp` (for the 2D phone fallback). |
| `music.mp3` | Site | "Calm Piano - leberch" from `D:\Work\Claude\videos\_publish\music\` (approved), mono/stereo ~96 kbps, loop-friendly. |
| `pages/*.webp` | Site | Rendered book pages (see Book contents). |

## Experience (site side)
1. First paint: `poster.webp` full-bleed, title overlay "Jhon Buerano" + small cursor/play logo, button "Enter the library". Below the fold or in a corner: plain links "Builds" (/build) and "Video editing" (/edit) for people who want to skip.
2. Enter: start music (low), fire crackle, load the 3D scene in the background (poster stays until ready, then crossfade). Sound toggle always visible.
3. Idle: fire loop + flickering warm light, a few rising sparks (particles), slow mouse parallax (camera moves a few cm, never more than ~2 deg), books glow faintly on hover with the cursor turning into a hand.
4. Click a book: play its grab clip (thinking grab is in the clip). Woosh on the pull (start of the pull = grip frame 132 + ~6). For blue, thud when red lands. Clicks are ignored while a clip plays.
5. Open: once the book is in hand, the camera eases toward it and the book opens with REAL 3D page turns (bending pages, not flat flips): page meshes with a curl deformation, drag or arrow keys/buttons to turn, page-turn sound (soft paper, synthesized or CC0). Content is on the pages (below). Links on pages are clickable (raycast to page UV regions).
6. Close: "Put it back" -> book closes, camera returns, the put-back plays (reverse, fast), red returns for blue.
7. Phones / no WebGL2 / low power: no 3D download. `poster_mobile.webp` with tappable hotspots from `hotspots.json`; tapping opens the same book content as a 2D swipeable book (CSS page turns), plus links to /build and /edit.
8. Accessibility: keyboard focus on books (Tab), Enter opens, Escape closes; reduced-motion users get the 2D book directly; all content also reachable as text on /build and /edit.

## Book contents (Jhon's order; best work only)
- Blue "CODE & AUTOMATION" (coding): 1 Wave3 Collective (wave3collectiveph.com), 2 Salo (saloph.com), 3 "Website for a dermatology clinic client" (dryoungedit.com): screenshots with the clinic name, logo, doctor's name and any handle BLURRED, NO link, never name the brand, 4 YTAutomationbyJhon (ytautomationbyjhon.vercel.app), 5 27launch (Android launcher app; screenshots from the project, see memory notes / D:\Work\Claude for the 27launch folder). Each project = one spread: left page title + one-line what it is + 3 bullets + stack + live link; right page a screenshot (or two). First spread: a title page "Code & Automation, Jhon Buerano". Last page: "Full builds and case studies -> /build" + contact.
- Green "MOVING PICTURES" (editing): Jhon will pick the final reels later. For now: title page, showreel spread (video plays on the page via VideoTexture from `assets/video/showreel.mp4`, muted until tapped), then 2-3 spreads with the reels in `assets/video/reel-*.mp4` (captions from edit.html), last page "-> /edit". Client is always "a dermatology clinic client", never named.
- Red "UNTOLD CHAPTERS": opens to a single spread that says only "Being rewritten." (and nothing else).
Page look: aged cream paper with Geist text in dark ink (no serif fonts: Jhon rejected them). The gold-foil titles on the book covers stay as they are in Blender. The rest of the site palette is forest + cream.

## Weight budget (from PLAN.md, binding)
First paint poster <= 180 KB. 3D download before interactive <= 3 MB target, 5 MB cap (scene.glb + fire loop + JS). Music + sounds load after Enter. Videos load only when the green book opens. DPR cap 1.5, pause rendering when the tab is hidden, bloom (if any) at half res. Three.js from a pinned CDN version as ES modules, no framework, no build step.

## Done means
The page runs from `python -m http.server` in `D:\Work\Claude\portfolio` (launch config `portfolio`, port 8899), no console errors, all three grab + open + put-back flows work, phone fallback works at 390 px, total transfer measured and reported. Screenshots/video of the flows saved to `library\renders\web_*`.
