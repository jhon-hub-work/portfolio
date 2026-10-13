"""Cycles settings for the V2 lookdev (OptiX, OIDN denoise, AgX; the warm photographic grade is done in post: grade_v2.py)."""
import bpy, os


def setup_render(sc, w=1920, h=1080, samples=256, thresh=0.01, transform='AgX', look=None, exposure=0.0, depth16=True):
    r = sc.render
    r.engine = 'CYCLES'
    cy = sc.cycles
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.refresh_devices()
    for d in prefs.devices:
        d.use = (d.type == 'OPTIX')
    cy.device = 'GPU'
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    cy.samples = samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = thresh
    cy.use_denoising = True
    cy.denoiser = 'OPENIMAGEDENOISE'
    cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    cy.denoising_prefilter = 'ACCURATE'
    cy.sample_clamp_indirect = 6
    cy.sample_clamp_direct = 0
    cy.max_bounces = 8; cy.diffuse_bounces = 4; cy.glossy_bounces = 4
    cy.transmission_bounces = 4; cy.volume_bounces = 0
    cy.caustics_reflective = False; cy.caustics_refractive = False
    cy.use_light_tree = True
    r.film_transparent = False
    vs = sc.view_settings
    vs.view_transform = transform
    if look:
        try:
            vs.look = look
        except Exception as e:
            print('look failed', look, e)
    vs.exposure = exposure
    vs.gamma = 1.0
    sc.display_settings.display_device = 'sRGB'
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.color_depth = '16' if depth16 else '8'
    r.fps = 24
