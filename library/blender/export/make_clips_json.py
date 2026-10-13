"""clips.json for the site (what WEB_CONTRACT.md asks of the Export side). System python.  python make_clips_json.py"""
import os, json, struct
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, 'work')
OUT = r'D:\Work\Claude\portfolio\assets\library'
FPS = 24


def t(f):
    return round((f - 1) / FPS, 4)


def seg(a, b):
    return dict(from_frame=a, to_frame=b, from_t=t(a), to_t=t(b))


clips = {}
BOOK = {'green': 'Book2_Moving', 'blue': 'Book1_Code', 'red': 'Book3_Untold'}
for mode in ('red', 'blue', 'green'):
    d = json.load(open(os.path.join(WORK, 'clip_%s.json' % mode)))
    end = d['end']
    c = dict(
        node=BOOK[mode], book_label={'green': 'Moving Pictures', 'blue': 'Code & Automation', 'red': 'Untold Chapters'}[mode],
        animated_nodes=['HandRig', BOOK[mode]] + (['Book3_Untold'] if mode == 'blue' else []),
        start_frame=1, end_frame=end, end_t=t(end), duration_s=round((end - 1) / FPS, 4),
        reach_start_frame=14, think_start_frame=56, think_end_frame=78, hook_frame=94, tilt_end_frame=113,
        grip_frame=132, grip_t=t(132),
        woosh_frame=138, woosh_t=t(138),          # start of the pull = grip + ~6
        pull_end_frame=151,
        book_in_hand_frame=204, book_in_hand_t=t(204),   # the book has finished its slide out (ease-out ends here): camera can ease toward it
        putback=dict(speed=2.5, note='play reversed from the end, skip the think beat',
                     segments=[seg(end if mode != 'blue' else 228, 78), seg(56, 1)]),
    )
    if mode == 'blue':
        c['red_landing_frame'] = 177
        c['red_landing_t'] = t(177)
        c['thud_note'] = 'red hits green at frame 177 (first impact): play the thud there; red keeps settling until frame 228'
        c['putback']['segments'] = [seg(228, 78), seg(56, 1)]
    clips['grab_' + mode] = c

glb = os.path.join(OUT, 'scene.glb')
sizes = {n: os.path.getsize(os.path.join(OUT, n)) for n in ('scene.glb', 'fire_loop.webm', 'fire_loop.mp4', 'fire_light.json', 'poster.webp',
                                                           'poster_mobile.webp', 'hotspots.json') if os.path.exists(os.path.join(OUT, n))}
b = open(glb, 'rb').read()
j = json.loads(b[20:20 + struct.unpack('<I', b[12:16])[0]])
cam_node = [n for n in j['nodes'] if n.get('name') == 'Camera'][0]
cam = j['cameras'][cam_node['camera']]['perspective']
ex = cam_node.get('extras', {})
card = [n for n in j['nodes'] if n.get('name') == 'FireCard']
anch = [n for n in j['nodes'] if n.get('name') == 'FireAnchor'][0]
out = dict(
    schema=1,
    fps=FPS,
    time_convention='glTF animation time t = (frame - 1) / 24 (frame 1 = t 0). All frame numbers below are Blender frames (1-based).',
    rest_pose='Rest pose of the scene = frame 1 of any clip (hand off-screen right, books in place). Hide the HandRig node while no clip plays: '
              'at 16:9 its sleeve just touches the right frame edge and on ultra-wide screens it shows. The three clips start with the books within '
              '1 mm / 0.7 deg of each other (red settles about 1 mm in the first frames of grab_blue).',
    clips=clips,
    nodes=dict(books=['Book1_Code', 'Book2_Moving', 'Book3_Untold'], book_pages_children=['Book1_Code_pages', 'Book2_Moving_pages', 'Book3_Untold_pages'],
               hand=['HandRig', 'Hand'], camera='Camera', fire_anchor='FireAnchor', fire_card='FireCard' if card else None,
               environment=['Env_Shelf', 'Env_Wall', 'Env_Fire', 'Env_Books'],
               click_targets='the three book nodes (node.userData.click_target); each has a *_pages child that belongs to it'),
    camera=dict(node='Camera', yfov_deg=round(float(np.degrees(cam['yfov'])), 4), aspect_ref=round(cam['aspectRatio'], 5),
                sensor_fit=ex.get('sensor_fit'), lens_mm=ex.get('lens_mm'), sensor_height_mm=ex.get('sensor_height_mm'),
                lens_shift_y=ex.get('shift_y'), lens_shift_x=ex.get('shift_x'),
                note='glTF cameras cannot carry lens shift: the hero framing has a vertical lens shift of %.4f x the frame height (negative = frame window '
                     'lower than the optical axis). In three.js: th = tan(fov/2); off = shift_y * 2 * th; projectionMatrix.makePerspective(-near*th*aspect, '
                     'near*th*aspect, near*(th+off), near*(-th+off), near, far). That reproduces poster.webp pixel for pixel (checked).' % ex.get('shift_y', 0),
                parallax='the site may move the camera a few cm / <= 2 deg; the baked environment was projected from this exact camera'),
    fire=dict(anchor_node='FireAnchor', anchor_world_blender=None, card_node='FireCard' if card else None,
              loop=dict(files=['fire_loop.webm', 'fire_loop.mp4'], light='fire_light.json',
                        note='flames on black, FULL-RANGE video (black = true 0): additive blending, depthWrite false, toneMapped false, colorSpace sRGB'),
              ),
    environment_materials=dict(
        note='Env_* base colour textures are the fire-lit Cycles render projected into the atlas (display-referred, flames and sparks removed). '
             'Use them unlit: material.emissiveMap = material.map; emissive = white; color = black; roughness 1. Flicker = emissiveIntensity * (1 + k * (fire_light - 0.5)). '
             'If you prefer lights: ambient of intensity pi (r155+) reproduces the baked look, extra light then brightens it.',
        hero_and_hand='PBR (base colour, tangent normal, ORM: G = roughness, B = metallic; gold foil is metallic). Not lit in the bake. Starting recipe (see library/blender/export/loadtest/index.html): '
                      'directional 0xff7a2c x2.6 from Blender (-0.85,-0.65,0.20), 0xff5c18 x1.0 from (-0.55,-0.45,-0.20), 0x7399ff x0.9 from (0.95,-0.9,0.75), hemisphere 0x302840/0x180c06 x0.3, '
                      'scene.environment (RoomEnvironment) at 0.04, NoToneMapping, sRGB output.'),
    compression=dict(geometry='KHR_draco_mesh_compression (three DRACOLoader, decoder from the same pinned three version)',
                     textures='EXT_texture_webp (KTX2 not available: toktx is not installed on this machine)',
                     animation='uncompressed, resampled (tolerance 5e-5)'),
    files={k: dict(bytes=v) for k, v in sizes.items()},
    hotspots='hotspots.json',
)
fc = json.load(open(os.path.join(WORK, 'fire_card.json')))
a = fc['anchor']; c = fc['center']
out['fire']['anchor_world_gltf'] = [round(a[0], 4), round(a[2], 4), round(-a[1], 4)]
out['fire']['card'] = dict(width_m=round(fc['size_m'][0], 4), height_m=round(fc['size_m'][1], 4), center_world_gltf=[round(c[0], 4), round(c[2], 4), round(-c[1], 4)],
                           distance_from_camera_m=round(fc['depth'], 3), video_px=[fc['loop_px'][0] + fc['loop_px'][0] % 2, fc['loop_px'][1]],
                           frame_crop_of_hero_16x9=[round(v, 4) for v in fc['crop_frac']],
                           note='The video was pre-attenuated x0.55 (display-referred additive over the already-lit hearth overshoots; 0.5 fitted the Cycles poster best). '
                                'Screen blending (CustomBlending: src OneFactor, dst OneMinusSrcColor) with the video x1.4 is the other good option. '
                                'The right part of the card is hidden behind the shelf upright (depth test does that).')
fl = json.load(open(os.path.join(OUT, 'fire_light.json')))
out['fire']['loop']['frames'] = fl['frames']; out['fire']['loop']['duration_s'] = fl['duration']; out['fire']['loop']['fps'] = fl['fps']
out['fire']['loop']['sparks'] = 'not in the loop (the site adds its own particles)'
json.dump(out, open(os.path.join(OUT, 'clips.json'), 'w'), indent=1)
print('CLIPS written', {k: v['end_frame'] for k, v in clips.items()}, 'files', sizes)
