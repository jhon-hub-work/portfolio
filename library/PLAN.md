# Library portfolio — 3D bookshelf

Jhon's brief (2026-10-11): portfolio home becomes a dark library lit only by a fire. A bookshelf with
three books placed properly: 1) Coding, 2) Video editing, 3) an empty book that only says
"Being rewritten". Clicking a book: a realistic hand reaches in, grabs it, pulls it out (woosh
sound), the book opens and shows that portfolio's content. Site has background music + fire.
Look target: his reference images (warm photoreal Blender scene: worn leather books with gold
foil titles and raised spine bands, dark wood shelf, fireplace with logs + embers on the left,
realistic hand with good skin, shirt cuff). Harry Potter mood, but simple: only 3 hero books.

Decisions
- Method: Blender (D:\Apps\Blender\blender.exe, 5.2.2 LTS) builds + bakes; Three.js shows it live.
- Static scene lighting baked in Cycles into lightmaps/textures; dynamic flicker on top in Three.js.
- Hand = Blender human base mesh (CC0, download.blender.org/demo/asset-bundles/human-base-meshes)
  with a skin material, rigged, 3 grab animations (one per book).
- Assets only CC0 (Poly Haven, ambientCG, Blender base meshes). No accounts, no paid assets.
- Palette of the rest of the site: forest + cream, Geist. The library is the home page;
  /build and /edit stay as the full scroll pages and the phone fallback.
- Music: "Calm Piano - leberch" (Pixabay licence), approved by Jhon 2026-10-11, for site background + showreel.

Book titles (gold foil on spine + cover)
1. "Code & Automation" — deep blue leather. Content: Salo, Wave3 Collective, n8n, GitHub, link to /build.
2. "Moving Pictures" — deep green leather. Content: showreel + reels (assets/video), link to /edit.
3. Blank, worn red leather, leaning (like "Lost Tales" in the reference). Opens to "Being rewritten."

Hand "thinking" grab (Jhon, 2026-10-11): the hand must not grab straight away. Sequence:
reach in and stop just short of the spine (~0.5 s, ease out) → hesitate (~0.6-0.9 s: fingers
curl/uncurl slightly, index finger hovers or taps the spine once, tiny wrist tilt as if reading
the title) → commit: hook the top of the spine, tilt the book out, pull. Small random variation
each time so it feels alive, not looped. Woosh plays on the pull, not on the reach.

Putting the book back (Jhon): quick return, no hesitation (~0.6 s slide in, hand exits).

Weight budget (Jhon: "make sure the site is not that heavy")
- First paint: a baked still of the scene (WebP/AVIF, ~150 KB) shows instantly; 3D fades in over it.
- 3D download before interactive: target <= 3 MB, hard cap 5 MB. GLB with Draco/Meshopt geometry,
  KTX2 (Basis) textures at 1k (2k only for the hero spines), lighting baked into textures.
- Hand mesh decimated for web (~15-25k tris), 1k skin textures.
- Three.js + addons loaded as ES modules from a pinned CDN version; no framework.
- Music + fire audio load only after the "Enter" click; reels/showreel load only when book 2 opens.
- Render: devicePixelRatio capped at 1.5, render loop pauses when the tab is hidden, bloom at half res.
- Phones/low-power or no WebGL2: show the baked still with three tappable hotspots (same flow, 2D),
  plus links to /build and /edit. No 3D download on those devices.

Phases
1. Lookdev: Blender scene from a Python script + Cycles still render from the hero camera. Jhon approves.
2. Bake + export GLB (Draco/KTX2) + Three.js scene with fire, embers, bloom, mouse parallax.
3. Hand animation, click flow, open-book content, sound, mobile fallback, deploy.

Next to plan (after lookdev approval): the open book itself. How it opens (3D page turns vs.
2D spread), page layout, and the content. Jhon wants everything in the books, but only his BEST
work, curated. Decide with him which projects/reels make the cut and in what order.

Open book decision (Jhon, 2026-10-11): real 3D page turns, like a real book.
Coding book ("Code & Automation") contents, in Jhon's order:
1. Wave3 Collective (wave3collectiveph.com)
2. Salo (saloph.com)
3. Website for a dermatology clinic client (dryoungedit.com): screenshots with name/logo blurred, NO live link, never name the brand (Jhon, 2026-10-11).
4. YTAutomationbyJhon course site (ytautomationbyjhon.vercel.app)
5. 27launch app (Android launcher)
Editing book: Jhon picks later. Focus on the coding book first.

Design lock (Jhon, 2026-10-11): "Use my reference as the design. That is 100% the look I want. I made that design."
images\1.jpg is the master (copy kept at library\reference\master.jpg). Shot-match it.
- Order left to right = reference: RED leaning (title "UNTOLD CHAPTERS", the "being rewritten" book), BLUE middle
  ("CODE & AUTOMATION"), GREEN right ("MOVING PICTURES"). Red leans on blue.
- Neighbour reaction: when BLUE is pulled, red tips into the gap, its base slides, it settles leaning on green
  with a soft thud + dust puff (Blender rigid body, baked). When blue goes back it slides in and lifts red to its lean.

Jhon feedback on v5 (2026-10-11, "getting closer"):
- Hand, fingers and nails don't look human; skin looks rough in the video.
- Fire is not realistic.
- Red book doesn't follow physics: it merges into the blue book.
- Hand grab doesn't follow physics: fingers don't actually hold the book; book floats/tilts on its own.
- Titles "CODE & AUTOMATION" / "MOVING PICTURES" not readable (clipped by the label, too small).
Subagents from now: Haiku 5.5, effort xhigh (global CLAUDE.md).

Status 2026-10-11 20:20: physics pass in progress (Haiku 5.5 helper; b_physics.py). Next after it passes:
send Jhon the clay test videos (physics_green_test.mp4, physics_blue_test.mp4), then one look pass
(human hand/nails/smooth skin, realistic fire, readable titles), then web build (Three.js).
Grip spec (Jhon): index finger arcs over the top, thumb on the left side, other fingers on the right.

## HANDOFF (2026-10-12)
Approved by Jhon (clay): all six clips, file renders\clay_all_six.mp4 — grab/put-back for red, blue (middle; red
slides into the gap and lands on green, returns on put-back), green. Feedback: "they just need more smoothness".
Jhon will send a Blender reference of a hand picking books for timing/easing inspiration. Don't change motion before that.

How the motion is built (blender\):
- b_physics.py: FK grip pose (GRIP_FK) from the approved green grip; per-mode wrist search grip_search_box (exact box
  collision vs all books + shelf; pad targets PAD_TARGET; blue/red use a spine pinch). Caches in cache_physics\
  (gripbox_<mode>.json = wrist + finger offsets; green's is the approved one; blue/red start from it).
  Then smooth_curves + b_collide.resolve (per-frame push/open so nothing passes through a book).
  Pull: pull_offset() straight out until clear, then drift. Red: no tilt, lift + ease off blue, approach yaw -55.
- b_books.py: red moved forward, RED_Y = 0.035 (was 0.084 fitted) so a hand can reach it; Far_0 nudged 3 mm right.
- b_collide.py: exact hand-vs-box test; check_physics.py prints it at the end (its old BVH hand depth under-reported).
- Put-backs: reverse of the grab (END->78, then 56->1, skip the think beat) at 2.5x. In Three.js: play actions reversed.
Build: blender -b -P build_scene.py -- --anim green|blue|red [--skip fire] --out <path>; PHYS_SEARCH=1 re-runs the grip search.
Checks: blender -b <blend> -P check_physics.py -- --mode <m> ; clay video: render_physics.py.

Open: fire helper (Sonnet 5.5) building a Mantaflow fire in b_fire.py (renders\fire_*.jpg, fire_close.mp4).
Next after smoothness: colour pass (skin less waxy + real nails, leather, readable gold titles), then web build
(Three.js, weight budget above), open-book 3D page turns with the coding book contents listed above.
Subagents: Sonnet 5.5, effort xhigh (global CLAUDE.md).
Fire DONE (2026-10-12): real Mantaflow fire (b_fire.py rewritten, fire_sim.py, fire_light.json), cache 5.3 GB in
blender\cache_fire (git-ignored; a normal build reads it, no re-bake). Renders: renders\fire_v1-5.jpg,
fire_final_hero.jpg, fire_final_close.jpg, fire_close.mp4. Weak spots: fire small in the hero shot (upright hides
half), flames capped at the lintel, little smoke, coal bed a bit lava-like. Re-bake recipe in the helper notes:
FIRE_BAKE=force FIRE_STATS=1 blender -b -P build_scene.py -- --skip hand,books,far,props --cam fire --out blender\out\fire_bake.blend
(run from a scratch folder). library.blend still needs a rebuild to pick up the new fire.

Web build started 2026-10-12: contract in WEB_CONTRACT.md; export helper -> assets/library/*, site helper -> index.html
(library front page), js/library/, css/library.css. Old two-door index backed up in the session scratchpad.
DEPLOY WARNING: the Blender project (library/blender incl. 5.3 GB cache_fire, assets_src, renders) sits inside the site
folder. Before any Netlify deploy, publish only the site files (or move the Blender project out). Ask Jhon how he deploys.

Web front page BUILT (2026-10-12): index.html = library (js/library/*, css/library.css, assets/library/*).
Export: scene.glb 1.8 MB (Draco+WebP), fire_loop, posters, clips.json. Transfer: first paint 228 KB, 3D ~2.9 MB.
Reviewed + fixed: hand skin, cover colour, fire visibility, copy "Three books", intro overlay. Walkthroughs:
renders/web_flow_{blue,green,red}.mp4, sheets renders/web_sheet_{rest,grab,open}.jpg.
Open with Jhon: grab speed (?speed=, default 1; ~11 s to open), listen to the synthesized sounds, Safari/Firefox untested,
smoothness pass after his Blender hand reference, green book's final reels (he picks). Deploy: publish site files only
(not library/). Old two-door index: library/index_twodoor.bak.html.

## V2 DIRECTION (Jhon, 2026-10-12) — supersedes the earlier design lock
New master reference: reference/v2_master.gif ("make it like this, 100% like this"): soft photographic look, slow camera
drift, strong depth of field, fireplace far back on the left heavily blurred with candles, camera looking ALONG the shelf
at an angle, many muted cloth/leather books (dusty blue, tan, brown, sage) with gold bands. This new GIF wins over the old
master.jpg wherever they conflict.
Decisions: rebuild the site in Next.js + React Three Fiber + Tailwind (static export for Netlify), state machine
SHELF -> GRABBING -> OPEN -> RETURN. Titles stay Code & Automation / Moving Pictures / Untold Chapters; third book stays
"Being rewritten." Hand grab (thinking pause), physics rules, page turns, sound, weight budget all carry over.
Order: (1) Blender lookdev still + short camera-drift clip matching the GIF -> Jhon approves; (2) re-fit the three grabs
to the new layout (same checks); (3) export; (4) Next.js/R3F site (ported from js/library).
V2 site additions (Jhon, 2026-10-12): page = HERO (3D library) + BOTTOM section (contact details, key highlights,
inline Calendly calendly.com/bueranojhon, lazy-loaded). First-visit tooltip "Click or tap a book to explore" + books
tilt preview. "List view" toggle (accessible HTML fallback, auto on low-power). Titles unchanged (Jhon's explicit choice).
