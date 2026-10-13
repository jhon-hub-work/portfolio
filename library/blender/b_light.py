"""Lights, world and Cycles settings."""
import bpy, math, os
from mathutils import Vector
from b_common import *

FIRE_COL = (1.0, 0.48, 0.17)


def aim(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()


def build_lights(coll):
    sc = bpy.context.scene
    # world: near black, faintly cool so blacks are not dead
    w = bpy.data.worlds.new('World'); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.010, 0.016, 0.035, 1)
    bg.inputs['Strength'].default_value = 0.12

    def area(name, loc, tgt, size, power, col, shape='RECTANGLE', sy=None):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.shape = shape; ld.size = size; ld.size_y = sy or size
        ld.energy = power; ld.color = col
        ob = bpy.data.objects.new(name, ld); coll.objects.link(ob)
        ob.location = loc; aim(ob, tgt)
        return ob

    # Fire glow spilling in from the left/front (the hearth's bounce): main shaping light
    area('Fire_Key', (-0.85, -0.65, 0.20), (0.03, 0.0, 0.12), 0.28, 13, FIRE_COL, sy=0.5)
    # low warm kicker so the fingers/hand get a rim from the same fire colour
    area('Fire_Low', (-0.55, -0.45, -0.20), (0.10, -0.05, 0.12), 0.25, 6, (1.0, 0.36, 0.09))
    # weak warm bounce from the hearth floor so the back planks are not lost
    area('Fire_Bounce', (-0.60, -1.10, -0.55), (0.10, 0.10, 0.15), 0.8, 5, (1.0, 0.40, 0.12), sy=0.8)
    from b_fire import flicker_driver
    for nm, amt, sd in (('Fire_Key', 0.30, 3), ('Fire_Low', 0.35, 5), ('Fire_Bounce', 0.25, 7)):
        flicker_driver(bpy.data.objects[nm].data, 'energy', bpy.data.objects[nm].data.energy, amt, sd)
    # faint cool fill from the right, high
    area('Cool_Fill', (0.95, -0.9, 0.75), (0.0, 0.0, 0.1), 1.2, 3, (0.45, 0.6, 1.0))


def setup_render(sc, args):
    r = sc.render
    r.engine = 'CYCLES'
    cy = sc.cycles
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.refresh_devices()
    for d in prefs.devices:
        d.use = (d.type == 'OPTIX')
    cy.device = 'GPU'
    final = args.render == 'final'
    anim = args.render == 'anim'
    if args.res:
        r.resolution_x, r.resolution_y = (int(v) for v in args.res.split('x'))
    else:
        r.resolution_x, r.resolution_y = (1920, 1080) if final else ((1280, 720) if anim else (960, 540))
    r.resolution_percentage = 100
    cy.samples = args.samples or (700 if final else (96 if anim else 128))
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.008 if final else (0.03 if anim else 0.02)
    cy.use_denoising = not os.environ.get('NODENOISE')
    cy.denoiser = 'OPENIMAGEDENOISE'
    cy.denoising_input_passes = os.environ.get('DNPASSES', 'RGB')
    cy.denoising_prefilter = 'ACCURATE'
    cy.sample_clamp_indirect = 8
    cy.sample_clamp_direct = 0
    cy.max_bounces = 10; cy.diffuse_bounces = 5; cy.glossy_bounces = 5
    cy.transmission_bounces = 6; cy.volume_bounces = 2
    cy.caustics_reflective = False; cy.caustics_refractive = False
    r.film_transparent = False
    vs = sc.view_settings
    vs.view_transform = os.environ.get('VT', 'Filmic')
    try:
        vs.look = os.environ.get('LOOK', 'AgX - Medium High Contrast') if vs.view_transform == 'AgX' else os.environ.get('LOOK', 'Medium High Contrast')
    except Exception:
        pass
    vs.exposure = -0.3
    sc.display_settings.display_device = 'sRGB'
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.color_depth = '16' if final else '8'
