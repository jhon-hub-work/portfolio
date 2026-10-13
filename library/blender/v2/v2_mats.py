"""V2 materials: polished warm wood, light cloth for filler books, stone/plaster, flame, wax, brass."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import bpy, math
from b_common import MB, srgb, tex_path
from v2_cfg import FOIL_DIR


def wood_mat(name, tint=(0.42, 0.24, 0.14), seed=0, scale=1.1, rot=(0, 0, 0), value=1.0, rough=(0.30, 0.50), coat=0.30, tex_amt=0.45):
    """Satin-varnished walnut: Poly Haven dark_wood grain, warmed up and kept smooth."""
    mb = MB(name)
    tc = mb.node('ShaderNodeTexCoord', -1400, 0)
    mp = mb.node('ShaderNodeMapping', -1200, 0)
    mp.inputs['Rotation'].default_value = rot
    mp.inputs['Scale'].default_value = (scale, scale, scale)
    mp.inputs['Location'].default_value = (seed * 0.31, seed * 0.17, seed * 0.23)
    mb.link(tc, 'Object', mp, 'Vector')

    def T(kind, cs):
        t = mb.node('ShaderNodeTexImage', -950, 0, extension='REPEAT')
        im = bpy.data.images.load(tex_path('dark_wood', kind), check_existing=True)
        im.colorspace_settings.name = cs
        t.image = im; t.projection = 'BOX'; t.projection_blend = 0.25
        mb.link(mp, 'Vector', t, 'Vector')
        return t
    d, r, nrm = T('diff', 'sRGB'), T('rough', 'Non-Color'), T('nor_gl', 'Non-Color')
    nm = mb.node('ShaderNodeNormalMap', -600, -300); nm.inputs['Strength'].default_value = 0.6
    mb.link(nrm, 'Color', nm, 'Color')
    hs = mb.node('ShaderNodeHueSaturation', -700, 100)
    hs.inputs['Saturation'].default_value = 0.8; hs.inputs['Value'].default_value = 1.4
    mb.link(d, 'Color', hs, 'Color')
    nz = mb.node('ShaderNodeTexNoise', -950, -400); nz.inputs['Scale'].default_value = 2.5; nz.inputs['Detail'].default_value = 5
    mb.link(tc, 'Object', nz, 'Vector')
    tvar = mb.mapr((nz, 'Fac'), 0.3, 0.7, 0.82, 1.18, x=-700, y=-400)
    tx = mb.mix('MIX', (0.16, 0.16, 0.16, 1), (hs, 'Color'), tex_amt, x=-600, y=100)        # smooth varnished wood: keep only part of the grain contrast
    col = mb.mix('MULTIPLY', tx, (*[c * value for c in tint], 1), 1.0, x=-450, y=100)
    col = mb.mix('MULTIPLY', col, (1, 1, 1, 1), 1.0, x=-250, y=100)
    mb.l.new(tvar[0].outputs[0], col[0].inputs[7])
    p = mb.node('ShaderNodeBsdfPrincipled', 150, 0)
    mb.link(col[0], 2, p, 'Base Color')
    rr = mb.mapr((r, 'Color'), 0, 1, rough[0], rough[1], x=-450, y=-150)
    mb.link(rr[0], 0, p, 'Roughness')
    mb.link(nm, 'Normal', p, 'Normal')
    p.inputs['Coat Weight'].default_value = coat; p.inputs['Coat Roughness'].default_value = 0.15
    p.inputs['Specular IOR Level'].default_value = 0.6
    return mb.finish(p)


def filler_mat(name, base_srgb, wear_srgb, mask_path, seed=0, grain=2.5, h=0.28):
    """Light cloth/leather for the filler books: grain from fabric_leather_02, gold band rules from a mask (R) with a
    darker label panel (G). Kept cheap: no bevel/AO nodes (these books sit in the soft focus zones)."""
    mb = MB(name)
    base = srgb(*base_srgb); wearc = srgb(*wear_srgb)
    tc = mb.node('ShaderNodeTexCoord', -1700, 0)
    mp = mb.node('ShaderNodeMapping', -1500, 0)
    mp.inputs['Scale'].default_value = (grain, grain, grain)
    mp.inputs['Location'].default_value = (seed * 0.173, seed * 0.311, seed * 0.097)
    mb.link(tc, 'Object', mp, 'Vector')

    def T(kind, cs):
        t = mb.node('ShaderNodeTexImage', -1250, 0, extension='REPEAT')
        im = bpy.data.images.load(tex_path('fabric_leather_02', kind), check_existing=True)
        im.colorspace_settings.name = cs
        t.image = im; t.projection = 'BOX'; t.projection_blend = 0.3
        mb.link(mp, 'Vector', t, 'Vector')
        return t
    td, tn = T('diff', 'sRGB'), T('nor_gl', 'Non-Color')
    nm = mb.node('ShaderNodeNormalMap', -950, -300); nm.inputs['Strength'].default_value = 0.5
    mb.link(tn, 'Color', nm, 'Color')
    bw = mb.node('ShaderNodeRGBToBW', -950, 0); mb.link(td, 'Color', bw, 'Color')
    grain_v = mb.mapr((bw, 'Val'), 0.25, 0.75, 0.86, 1.14, x=-750, y=0)
    nz = mb.node('ShaderNodeTexNoise', -1250, -400)
    nz.inputs['Scale'].default_value = 7; nz.inputs['Detail'].default_value = 6
    mb.link(tc, 'Object', nz, 'Vector')
    blotch = mb.mapr((nz, 'Fac'), 0.3, 0.7, 0.80, 1.16, x=-950, y=-400)
    zs = mb.node('ShaderNodeSeparateXYZ', -1250, -700); mb.link(tc, 'Object', zs, 'Vector')
    e_lo = mb.mapr((zs, 'Z'), 0.0, 0.05, 1.0, 0.0, x=-1000, y=-700)
    e_hi = mb.mapr((zs, 'Z'), h - 0.05, h, 0.0, 1.0, x=-1000, y=-800)
    ends = mb.math('MAXIMUM', e_lo, e_hi, x=-800, y=-750)          # rubbed top/bottom ends
    grad = mb.mapr((zs, 'Z'), 0.0, h * 0.75, 0.62, 1.0, x=-800, y=-900)       # spines fade darker towards the foot (the GIF's top-lit look)
    col = mb.mix('MULTIPLY', base, grain_v, 1.0, x=-550, y=100)
    col = mb.mix('MULTIPLY', col, (1, 1, 1, 1), 1.0, x=-450, y=100)
    mb.l.new(grad[0].outputs[0], col[0].inputs[7])
    col = mb.mix('MULTIPLY', col, blotch, 1.0, x=-350, y=100)
    col = mb.mix('MIX', col, wearc, mb.math('MULTIPLY', ends, 0.35, x=-550, y=-750), x=-150, y=100)
    # mask
    uv = mb.node('ShaderNodeUVMap', -1250, -1000, uv_map='FoilUV')
    ft = mb.node('ShaderNodeTexImage', -1000, -1000, extension='CLIP', interpolation='Linear')
    im = bpy.data.images.load(mask_path, check_existing=True); im.colorspace_settings.name = 'Non-Color'
    ft.image = im
    mb.link(uv, 'UV', ft, 'Vector')
    sepc = mb.node('ShaderNodeSeparateColor', -700, -1000); mb.link(ft, 'Color', sepc, 'Color')
    lab = (sepc, 'Green')
    col2 = mb.mix('MULTIPLY', col, (0.62, 0.58, 0.55, 1), mb.math('MULTIPLY', lab, 0.7, x=-300, y=-1000), x=50, y=100)
    p = mb.node('ShaderNodeBsdfPrincipled', 300, 100)
    mb.link(col2[0], 2, p, 'Base Color')
    p.inputs['Roughness'].default_value = 0.62
    p.inputs['Specular IOR Level'].default_value = 0.35
    p.inputs['Sheen Weight'].default_value = 0.25; p.inputs['Sheen Roughness'].default_value = 0.5
    mb.link(nm, 'Normal', p, 'Normal')
    g = mb.node('ShaderNodeBsdfPrincipled', 300, -300)
    g.inputs['Base Color'].default_value = (0.62, 0.42, 0.18, 1)
    g.inputs['Metallic'].default_value = 1.0; g.inputs['Roughness'].default_value = 0.5
    mix = mb.node('ShaderNodeMixShader', 650, 0)
    mb.link(mb.math('MULTIPLY', (sepc, 'Red'), 0.68, x=300, y=-600)[0], 0, mix, 'Fac')
    mb.link(p, 0, mix, 1); mb.link(g, 0, mix, 2)
    return mb.finish(mix)


def stone_mat(name, tint=(0.62, 0.50, 0.40), scale=0.55, rough=0.85, sat=0.35, value=1.0, tex_amt=1.0):
    mb = MB(name)
    tc = mb.node('ShaderNodeTexCoord', -1200, 0)
    mp = mb.node('ShaderNodeMapping', -1000, 0)
    mp.inputs['Scale'].default_value = (scale, scale, scale)
    mb.link(tc, 'Object', mp, 'Vector')
    t = mb.node('ShaderNodeTexImage', -750, 0, extension='REPEAT')
    im = bpy.data.images.load(tex_path('castle_brick_07', 'diff'), check_existing=True)
    t.image = im; t.projection = 'BOX'; t.projection_blend = 0.25
    mb.link(mp, 'Vector', t, 'Vector')
    hs = mb.node('ShaderNodeHueSaturation', -500, 0)
    hs.inputs['Saturation'].default_value = sat; hs.inputs['Value'].default_value = value * 1.4
    mb.link(t, 'Color', hs, 'Color')
    flat = (0.5, 0.5, 0.5, 1)
    tx = mb.mix('MIX', flat, (hs, 'Color'), tex_amt, x=-350, y=0)       # tex_amt < 1 keeps the detail low-contrast
    col = mb.mix('MULTIPLY', tx, (*[c * 2.0 for c in tint], 1), 1.0, x=-250, y=0)
    p = mb.node('ShaderNodeBsdfPrincipled', 50, 0)
    mb.link(col[0], 2, p, 'Base Color')
    p.inputs['Roughness'].default_value = rough
    return mb.finish(p)


def plain_mat(name, rgb, rough=0.6, metallic=0.0, coat=0.0, emit=None):
    mb = MB(name)
    p = mb.node('ShaderNodeBsdfPrincipled', 0, 0)
    p.inputs['Base Color'].default_value = (*rgb, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metallic
    p.inputs['Coat Weight'].default_value = coat
    if emit:
        p.inputs['Emission Color'].default_value = (*emit[0], 1); p.inputs['Emission Strength'].default_value = emit[1]
    return mb.finish(p)


def flame_mat(name, strength=2.0, h=1.0, **_ignored):
    """Emissive flame. Temperature t = 0.45*height + 0.65*centre-ness (centre = facing the camera), mapped through a
    deep-orange -> yellow-white ramp; emission also falls towards the rim, so we get a hot core and orange edges."""
    mb = MB(name)
    tc = mb.node('ShaderNodeTexCoord', -1100, 0)
    sp = mb.node('ShaderNodeSeparateXYZ', -900, 0); mb.link(tc, 'Object', sp, 'Vector')
    z = mb.mapr((sp, 'Z'), 0.0, h, 0.0, 1.0, x=-700, y=0)
    lw = mb.node('ShaderNodeLayerWeight', -900, -300); lw.inputs['Blend'].default_value = 0.5
    cen = mb.math('SUBTRACT', 1.0, (lw, 'Facing'), x=-700, y=-300, clamp=True)       # 1 at the centre
    t = mb.math('ADD', mb.math('MULTIPLY', z, 0.25, x=-500, y=0), mb.math('MULTIPLY', mb.math('POWER', cen, 2.6, x=-700, y=-450), 0.85, x=-500, y=-300), x=-300, y=-100, clamp=True)
    cr = mb.node('ShaderNodeValToRGB', -100, -100)
    el = cr.color_ramp.elements
    el[0].position = 0.0; el[0].color = (0.55, 0.07, 0.01, 1)
    el[1].position = 1.0; el[1].color = (1.0, 0.92, 0.60, 1)
    for pos, col in ((0.30, (0.95, 0.28, 0.04, 1)), (0.60, (1.0, 0.55, 0.14, 1))):
        e = el.new(pos); e.color = col
    mb.link(t[0], 0, cr, 'Fac')
    em = mb.node('ShaderNodeEmission', 200, 0)
    mb.link(cr, 'Color', em, 'Color')
    fall = mb.mapr(mb.math('POWER', cen, 3.0, x=-300, y=-450), 0.0, 1.0, 0.12, 1.0, x=-100, y=-400)
    st = mb.math('MULTIPLY', fall, strength, x=100, y=-300)        # input 1 = strength, animated by v2_cam.animate_fire
    mb.link(st[0], 0, em, 'Strength')
    return mb.finish(em), st[0]
