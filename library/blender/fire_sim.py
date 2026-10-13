"""Mantaflow fire + smoke for the fireplace (Blender 5.2 fluid domain, GAS, bakes to cache_fire).

Everything is built in world space (no parent scale on the sim objects): Mantaflow reads the domain's
own transform, and a rotated domain (yaw of the fire rig) is fine. Emitters: a noise-textured copy of the
log tops (base burn), hot spots on the logs whose fuel is keyed so tongues flare and die back on their own
rhythm, and a low glow over the coal bed.

Pre-roll: the cache starts at frame -PRE, so scene frame 1 already has a burning fire. Cache = frames -72..240
at res 128, 5.5 GB, about 62 minutes on this machine. Mantaflow noise upres is off (it thins the flame).

Re-bake (any change to the sim settings or emitters needs one; shader changes do not):
  cd <scratch dir>   # Mantaflow writes waveletNoiseTile.bin to the working directory
  FIRE_BAKE=force FIRE_STATS=1 blender -b -P build_scene.py -- --skip hand,books,far,props --cam fire --out blender/out/fire_bake.blend
FIRE_STATS then rewrites fire_light.json (flame brightness per frame) that the fire lights are keyed to.
A freshly built scene reads the cache from disk on its own, as long as RES/PRE/END/NOISE and the sim settings match.
"""
import bpy, bmesh, json, math, os, random, time
import numpy as np
from mathutils import Vector
from b_common import *

PRE = int(os.environ.get('FIRE_PRE', 72))    # sim frames before scene frame 1
END = int(os.environ.get('FIRE_END', 240))   # last cached frame (scene runs 1-228, lights/sparks are keyed to 240)
RES = int(os.environ.get('FIRE_RES', 128))   # cells along the longest side
NOISE = int(os.environ.get('FIRE_NOISE', 0)) # Mantaflow noise upres factor. Off: on this build it thins the flame and lifts it off the logs; base res does the detail


def P(key, default):
    """Sim parameter with a FIRE_<key> env override, for tuning runs."""
    return float(os.environ.get('FIRE_' + key, default))

CACHE = os.environ.get('FIRE_CACHE') or os.path.join(BLEND_DIR, 'cache_fire')

# domain box in rig-local units (rig scale = FIRE_SCALE): x,y half sizes and z range
BOX_X, BOX_Y, BOX_Z = 0.34, 0.22, (-0.02, float(os.environ.get('FIRE_TOP', 0.62)))   # top: just under the lintel (0.6)


def cache_ready():
    """True when the last data frame and (if noise is on) the last noise frame are on disk. A freshly built scene reads
    such a cache straight away (checked on Blender 5.2: the 'baked' flag is not needed for playback)."""
    ok = os.path.exists(os.path.join(CACHE, 'data', 'fluid_data_%04d.vdb' % END))
    return ok and os.path.exists(os.path.join(CACHE, 'noise', 'fluid_noise_%04d.vdb' % END))


def make_domain(coll, rig, scale):
    """Fluid domain: an open-sided gas box (rotated with the rig) that holds the basket and its flames."""
    z0, z1 = BOX_Z
    cen_local = Vector((0.0, 0.0, (z0 + z1) / 2))
    size = Vector((2 * BOX_X * scale, 2 * BOX_Y * scale, (z1 - z0) * scale))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    dom = bpy.context.object
    dom.name = 'Fire_Domain'
    for c in dom.users_collection:
        c.objects.unlink(dom)
    coll.objects.link(dom)
    dom.location = rig.matrix_basis @ cen_local
    dom.rotation_euler = rig.rotation_euler
    dom.scale = size
    dom.display_type = 'WIRE'
    m = dom.modifiers.new('Fluid', 'FLUID')
    m.fluid_type = 'DOMAIN'
    ds = m.domain_settings
    ds.domain_type = 'GAS'
    ds.resolution_max = RES
    # open on every side: air comes up through the grate, smoke leaves through the top
    for k in ('top', 'bottom', 'left', 'right', 'front', 'back'):
        setattr(ds, 'use_collision_border_' + k, False)
    # detail: noise upres (the baked base grid stays at RES)
    ds.use_noise = NOISE > 0
    ds.noise_scale = max(NOISE, 1)
    ds.noise_strength = P('NSTR', 1.0)
    ds.noise_pos_scale = P('NPOS', 2.0)
    ds.noise_time_anim = P('NTIME', 0.25)
    # motion: buoyant, turbulent, flames that curl
    ds.alpha = P('ALPHA', 0.4)                 # density-driven buoyancy
    ds.beta = P('BETA', 1.6)                  # heat-driven buoyancy (taller flames)
    ds.vorticity = P('VORT', 1.8)
    ds.flame_vorticity = P('FVORT', 1.2)
    ds.burning_rate = P('BURN', 6.0)          # how fast fuel becomes flame
    ds.flame_smoke = P('FSMOKE', 0.35)          # smoke made by the flame
    ds.flame_smoke_color = (0.20, 0.18, 0.16)
    ds.flame_ignition = P('IGN', 1.4)
    ds.flame_max_temp = P('MAXTEMP', 3.0)
    ds.time_scale = P('TSCALE', 1.0)
    ds.use_adaptive_timesteps = True
    ds.timesteps_min = 1
    ds.timesteps_max = 6
    ds.use_dissolve_smoke = True
    ds.use_dissolve_smoke_log = True
    ds.dissolve_speed = int(P('DISSOLVE', 90))         # smoke lingers for a few seconds, then thins out
    # cache
    ds.cache_type = 'ALL'
    ds.cache_data_format = 'OPENVDB'
    ds.cache_noise_format = 'OPENVDB'
    ds.cache_frame_start = -PRE
    ds.cache_frame_end = END
    ds.cache_directory = CACHE
    return dom


def make_fuel_texture():
    tx = bpy.data.textures.new('Fire_Burn', 'CLOUDS')
    tx.noise_scale = 0.12
    tx.noise_depth = 4
    tx.contrast = 3.0            # patchy: some of the log top is cold, some burns hard
    return tx


def _flow(coll, me, name, flow_type, fuel, density, tex=None):
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.hide_render = True
    ob.display_type = 'WIRE'
    fm = ob.modifiers.new('Fluid', 'FLUID')
    fm.fluid_type = 'FLOW'
    fs = fm.flow_settings
    fs.flow_type = flow_type
    fs.flow_behavior = 'INFLOW'         # keeps burning every frame, does not move with the mesh
    fs.flow_source = 'MESH'
    fs.surface_distance = 1.2
    fs.fuel_amount = fuel
    fs.temperature = P('FLOWTEMP', 1.0)
    fs.density = density
    fs.smoke_color = (0.22, 0.20, 0.18)
    fs.use_initial_velocity = True
    fs.velocity_normal = 0.7
    fs.velocity_factor = 1.0
    if tex is not None:
        fs.use_texture = True           # uneven burning: noise decides where the surface lights
        fs.noise_texture = tex
        fs.texture_map_type = 'AUTO'
        fs.texture_size = 1.0
    return ob


def emitter_from_log(coll, log, rig, name, tex):
    """Base burn: a copy of a log's upward faces in world space, lit unevenly by a noise texture."""
    bm = bmesh.new()
    bm.from_mesh(log.data)
    bmesh.ops.transform(bm, matrix=rig.matrix_basis @ log.matrix_basis, verts=bm.verts)
    bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < 0.25], context='FACES')
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return _flow(coll, me, name, 'BOTH', P('BASEFUEL', 0.5), 0.12, tex)


def spot_emitters(coll, rig, logs, scale, seed=7):
    """Hot spots on the log tops where the tongues of flame start; each one flares and dies back on its own rhythm
    (fuel keyed over the whole cache, pre-roll included), so flames dance from spot to spot."""
    rng = random.Random(seed)
    out = []
    for li, lg in enumerate(logs):
        n = 4 if li < 2 else 3
        for k in range(n):
            frac = ((k + rng.uniform(0.2, 0.8)) / n - 0.5) * 0.8
            top = lg.matrix_basis @ Vector((frac * lg.dimensions.x, 0.0, lg.dimensions.z * 0.5 * 0.85))
            bm = bmesh.new()
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rng.uniform(0.028, 0.05) * scale)
            for v in bm.verts:
                v.co.z *= 0.7
            bmesh.ops.translate(bm, vec=rig.matrix_basis @ top, verts=bm.verts)
            me = bpy.data.meshes.new('Fire_Spot_%d_%d' % (li, k))
            bm.to_mesh(me)
            bm.free()
            base = rng.uniform(0.9, 1.5) * P('SPOTFUEL', 1.0)
            ob = _flow(coll, me, 'Fire_Spot_%d_%d' % (li, k), 'BOTH', base, 0.10)
            p1, p2, w1, w2 = rng.uniform(0, 6.3), rng.uniform(0, 6.3), rng.uniform(0.10, 0.2), rng.uniform(0.04, 0.09)
            fs = ob.modifiers['Fluid'].flow_settings
            for f in range(-PRE, END + 1, 3):
                amp = 0.5 + 0.5 * math.sin(f * w1 + p1) * math.sin(f * w2 + p2)
                fs.fuel_amount = base * (0.25 + 0.95 * amp)
                fs.keyframe_insert('fuel_amount', frame=f)
            out.append(ob)
    return out


def make_bed_emitter(coll, rig, name, tex):
    """Low glow over the ember bed under the grate, so the base of the fire is never empty."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=6, y_segments=4, size=1.0)
    for v in bm.verts:
        v.co = rig.matrix_basis @ Vector((v.co.x * 0.30, v.co.y * 0.19, 0.075))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return _flow(coll, me, name, 'FIRE', 0.35, 0.0, tex)


def build_sim(coll, rig, logs, scale):
    """Domain + emitters. logs: list of log objects (children of rig, local coordinates)."""
    dom = make_domain(coll, rig, scale)
    tex = make_fuel_texture()
    ems = [emitter_from_log(coll, lg, rig, 'Fire_Flow_%d' % i, tex) for i, lg in enumerate(logs)]
    ems += spot_emitters(coll, rig, logs, scale)
    ems.append(make_bed_emitter(coll, rig, 'Fire_Flow_bed', tex))
    return dom, ems


def bake(dom, force=False):
    """Bake pre-roll + shot (data, then noise). Skipped when the cache is complete on disk, unless force."""
    sc = bpy.context.scene
    ds = dom.modifiers['Fluid'].domain_settings
    if cache_ready() and not force:
        print('FIRE cache present, not re-baking (%s)' % CACHE)
        return 0.0
    t = time.time()
    with bpy.context.temp_override(object=dom, active_object=dom, selected_objects=[dom], scene=sc):
        bpy.ops.fluid.free_all()
        bpy.ops.fluid.bake_all()
    while ds.is_cache_baking_any:
        time.sleep(2.0)
    dt = time.time() - t
    print('FIRE baked frames %d..%d at res %d (noise x%d) in %.1f s' % (-PRE, END, RES, NOISE, dt))
    return dt


def export_light_curve(dom, rig, path, frames=None):
    """Read the baked flames back frame by frame: total flame amount and its centroid (rig-local units) -> json.
    b_fire keys the fire lights to this, so light and flames flicker together."""
    sc = bpy.context.scene
    frames = frames or range(1, END + 1)
    mass, cent, last = [], [], (0.0, 0.0, 0.3)
    for f in frames:
        sc.frame_set(f)
        bpy.context.view_layer.update()
        de = dom.evaluated_get(bpy.context.evaluated_depsgraph_get()).modifiers['Fluid'].domain_settings
        base = tuple(de.domain_resolution)
        g = np.array(de.flame_grid, dtype=np.float32)
        k = max(1, round((g.size / (base[0] * base[1] * base[2])) ** (1 / 3)))
        dims = (base[0] * k, base[1] * k, base[2] * k)
        g = g.reshape(dims[2], dims[1], dims[0])
        m = float(g.sum())
        if m > 1e-6:
            idx = [np.arange(n) for n in dims]
            c = (float((g.sum((0, 1)) * idx[0]).sum() / m), float((g.sum((0, 2)) * idx[1]).sum() / m), float((g.sum((1, 2)) * idx[2]).sum() / m))
            local = Vector([(c[i] + 0.5) / dims[i] - 0.5 for i in range(3)])
            last = tuple(rig.matrix_world.inverted() @ (dom.matrix_world @ local))
        mass.append(m / (k ** 3))
        cent.append(last)
    json.dump({'frames': list(frames), 'mass': mass, 'centroid': cent}, open(path, 'w'))
    print('FIRE light curve written', path, 'mass mean %.1f sd %.1f' % (np.mean(mass), np.std(mass)))
