# Handoff (2026-10-12 20:25)

## Where we are
- V2 look APPROVED by Jhon ("love this"): renders/v2_look_v8.jpg, renders/v2_drift.mp4, scene blender/v2/library_v2.blend.
- Next.js site built at D:\Work\Claude\portfolio-next (still uses the OLD V1 scene.glb). Known bug: Calendly embed shows a white box with empty dark space below; fit its height.

## Paused job: fit the six hand grabs into the V2 scene
- Paused for Jhon's GPU. Resume notes: blender/v2/PROGRESS.txt (last line).
- Built so far: v2_physics.py, v2_collide.py, v2_grab.py, v2_check.py, library_v2_{green,blue,red}.blend.
- Was tuning red's approach yaw (blender/v2/tmp/ry0|ry20|ry40) so the arm doesn't block the camera.
- Remaining: pick red yaw -> exact collision check all 6 clips (<= ~3 mm, no book/book or book/shelf overlap) -> graded stills renders/v2_hand_{red,blue,green}.jpg -> six clips 1280x720 -> self-review close-up crops vs grip spec -> send Jhon stills first, then clips.
- Grip spec: index arched over top, thumb left face, other fingers right face, spine pinch for blue/red, no penetration, human-looking. Motion unchanged (approved).

## Waiting on Jhon
- Blender hand-picking reference (then smoothness pass), which reels go in the green book, deploy method (Netlify drag-drop or CLI; site files only).
- After hands approved: export V2 scene.glb under WEB_CONTRACT.md, drop into portfolio-next.

## Jhon feedback on the red grey test (blender/v2/tmp/rd_sheet.jpg), 2026-10-12
- "Hands too long and not too natural." Fix NEXT SESSION, before any stills.
- Match how the hand looks in his GIF reference (reference/v2_master.gif, frames in blender/v2/ref_frames): proportions, size vs books, pose, how the arm enters. Study those frames first.
- Also mine: arm crosses the fireplace from bottom-left; carried book too big/close to camera.
- Hands in the GIF (checked 2026-10-12, frames f08-f30): navy ribbed-knit sweater sleeve (not a shirt cuff); short, natural, warm-skinned hand; enters from lower-left close to the camera (big in frame, slightly soft focus); relaxed curved fingers reaching forward, then a light fingertip pinch on a book's top/spine. Wrist and forearm short in frame, no long thin arm.

## HAND DIRECTION (Jhon, 2026-10-12 20:30) - top priority next session
- The hand must look like the GIF's hand (reference/v2_master.gif; his phone recording of it: reference/hand_ref_phone.mp4): navy ribbed sweater, short natural warm hand, enters from the LOWER LEFT close to camera, relaxed fingers browse along the spines, fingertip pinch. Motion EVEN SMOOTHER than the GIF (the GIF loop jumps).
- The current V1 rig hand (long thin arm, from far) is WRONG for V2: don't render it again. Needs a new hand/arm setup (sweater sleeve, proportions, camera-near placement) and grabs re-planned for that entry.
- Jhon was disappointed nobody flagged the hand in the GIF. Show him a grey/quick still of the new hand + sleeve FIRST for approval before any physics/blending/rendering.

## Paused 2026-10-13 for PC restart
- Hand fix pass (HM5) was stopped mid-way. Jhon's asks: keep LEFT hand + current position; add a BIT of knuckles and veins (subtle); NO claw (relaxed fingers, no hooked finger, thumb visible in f28 pinch); add blur (motion blur + soft DOF like GIF). Nice-to-have: less orange skin, chunkier knit sleeve. Re-run from blender/v2/PROGRESS.txt [HM4]/[HM5]. Output: renders/v2_handmatch_still.jpg (+ keep v1).
- Jhon suggested trying https://github.com/MaxLiu22/Motion2MixamoRig (video motion -> Mixamo rig) for the hand motion: evaluate next session.

## Paused 2026-10-13 (resume next week) - HM5/HM6 done, next = HM7
- HM5 (knuckles+veins subtle, blur, softer skin, chunkier sleeve) + HM6 (re-posed f05/f14 fingers) done. See blender/v2/PROGRESS.txt [HM5] [HM6].
- Jhon: f28 (3rd frame, pinch) is GOOD and LOCKED - never re-render it. Don't run hm5/make_jobs.py (rewrites f28); use hm5/hm6_jobs.py (f05+f14 only).
- f14 still not GIF: reads as a pointing hand (2 fingers out, 2 tucked); GIF has ~3 fingers reaching gracefully. Cause: our hand sits ~2 cm too close to the spines, so fingers must curl to avoid books.
- APPROVED NEXT (HM7): move hand back ~2 cm (away from spines) in f05 + f14 only, then open fingers like GIF (graceful cascade, bend at MCP, soft PIP/DIP, no hooks, no book penetration). Re-check vs GIF yourself, then send close-ups.
- Motion2MixamoRig verdict: no (full body only, no fingers). Candidate for Stage B finger motion: WiLoR-mini (separate venv on D:, test 3 frames first); MediaPipe hand_landmarker.task as smoke test. Not approved yet - ask.
- renders/v2_handmatch_detail.jpg is stale (old f14).
