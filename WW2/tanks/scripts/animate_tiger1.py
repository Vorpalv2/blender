"""Animated WWII Tiger I (Pz.Kpfw. VI Ausf. E) action sequence builder & renderer for Blender 5.3.1.

Loads our museum-grade tiger_1.blend and upgrades it with:
- Zero-slip kinematic rigging: Tank_Root drives forward along +X while all 192 individual track links
  circulate continuously around the closed track loop, road wheels/sprockets/idlers spin in exact
  mathematical lockstep, and the hull rocks dampedly on its torsion-bar suspension.
- Camouflage locked to Hull_Suspension object coordinates (seamless & zero texture sliding!).
- Turret traverse targeting two engagements (Shot #1 at 2.50s, Shot #2 at 6.50s).
- 8.8 cm KwK 36 L/56 hydraulic barrel recoil (-0.44 m slam back + damped recuperator return).
- True GPU Volumetric double-baffle butterfly muzzle flash (incandescent white-orange core + twin
  lateral baffle gas jets + 22,000 W dynamic orange flash light + glowing APHE tracer shell +
  turbulent volumetric gun smoke & ground blast dust clouds — zero polygon edges!).
- Expanded textured battlefield dirt terrain & dynamic tracking camera with blast shockwave shake.
"""
import math
import os
import random
import sys
import time

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
BASE_BLEND = os.path.join(HERE, 'tiger_1.blend')
ANIM_BLEND = os.path.join(HERE, 'tiger_1_animated.blend')
FRAMES_DIR = os.path.join(HERE, 'anim_frames')
STILLS_DIR = os.path.join(HERE, 'anim_stills')

FPS = 30
DURATION = 10.0
N_FRAMES = int(round(DURATION * FPS))  # 300 frames
SHOT_TIMES = [2.50, 6.50]

SPROCKET_POS = (2.68, 0.72)
IDLER_POS = (-2.68, 0.70)
WHEEL_Z = 0.455


def clamp01(x):
    return max(0.0, min(1.0, x))


def ease(x):
    x = clamp01(x)
    return 0.5 - 0.5 * math.cos(math.pi * x)


def build_track_curve_table():
    pts = []
    for k in range(36):
        pts.append((-2.22 + (k / 36.0) * 4.44, 0.042))
    for k in range(6):
        u = k / 6.0
        pts.append((2.22 + u * 0.72, 0.042 + u * 0.36))
    sx, sz, sr = SPROCKET_POS[0], SPROCKET_POS[1], 0.435
    for k in range(14):
        ang = math.radians(-42.0 + (137.0 * k / 13.0))
        pts.append((sx + sr * math.cos(ang), sz + sr * math.sin(ang)))
    for k in range(34):
        u = k / 34.0
        x = (sx - 0.05) * (1 - u) + (IDLER_POS[0] + 0.05) * u
        z_line = 1.155 * (1 - u) + 1.095 * u
        sag = 0.145 * math.sin(u * math.pi) ** 0.75
        pts.append((x, z_line - sag))
    ix, iz, ir = IDLER_POS[0], IDLER_POS[1], 0.385
    for k in range(14):
        ang = math.radians(90.0 + (142.0 * k / 13.0))
        pts.append((ix + ir * math.cos(ang), iz + ir * math.sin(ang)))
    for k in range(5):
        u = k / 5.0
        pts.append((-2.92 + u * 0.70, 0.40 * (1 - u) + 0.042 * u))

    cum = [0.0]
    for i in range(len(pts)):
        p0, p1 = pts[i], pts[(i + 1) % len(pts)]
        cum.append(cum[-1] + math.hypot(p1[0] - p0[0], p1[1] - p0[1]))
    return pts, cum, cum[-1]


TRACK_PTS, TRACK_CUM, TRACK_LEN = build_track_curve_table()


def eval_track(s):
    d = s % TRACK_LEN
    lo, hi = 0, len(TRACK_PTS) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if TRACK_CUM[mid] <= d:
            lo = mid
        else:
            hi = mid - 1
    p0 = TRACK_PTS[lo]
    p1 = TRACK_PTS[(lo + 1) % len(TRACK_PTS)]
    seg = max(1e-6, TRACK_CUM[lo + 1] - TRACK_CUM[lo])
    frac = (d - TRACK_CUM[lo]) / seg
    x = p0[0] + (p1[0] - p0[0]) * frac
    z = p0[1] + (p1[1] - p0[1]) * frac
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    return x, z, ang


def tank_distance(t):
    v = 2.35
    d = v * t
    if t < 0.6:
        d -= 0.18 * (0.6 - t) ** 2
    for ts in SHOT_TIMES:
        if t > ts:
            dt = t - ts
            d -= 0.045 * (1.0 - math.exp(-dt * 4.0))
    return d


def recoil_stroke(t):
    disp = 0.0
    for ts in SHOT_TIMES:
        dt = t - ts
        if 0.0 <= dt < 0.90:
            if dt < 0.065:
                u = dt / 0.065
                d = -0.44 * (1.0 - (1.0 - u) ** 2)
            else:
                u = (dt - 0.065) / 0.835
                d = -0.44 * (1.0 - ease(u))
            disp = min(disp, d)
    return disp


def hull_recoil_pitch(t):
    pitch = 0.008 * math.sin(t * 4.3) + 0.005 * math.sin(t * 7.1 + 1.2)
    roll = 0.007 * math.sin(t * 3.1 + 0.6)
    heave = 0.012 * math.sin(t * 5.2)
    for ts in SHOT_TIMES:
        dt = t - ts
        if 0.0 <= dt < 1.60:
            env = math.exp(-dt * 3.4) * math.sin(dt * 9.5)
            pitch -= 0.042 * env
            heave -= 0.025 * math.exp(-dt * 4.5) * math.sin(dt * 8.0)
    return pitch, roll, heave


def turret_angles(t):
    yaw1 = math.radians(20.0 - 7.0 * ease((t - 0.2) / 1.9))
    yaw2 = math.radians(-10.0 * ease((t - 3.6) / 2.2))
    yaw = yaw1 + yaw2
    elev = math.radians(2.0 + 1.0 * ease((t - 3.8) / 2.0))
    return yaw, elev


# ---------------------------------------------------------------- load & rig scene
bpy.ops.wm.open_mainfile(filepath=BASE_BLEND)
sc = bpy.context.scene
sc.render.fps = FPS
sc.frame_start = 1
sc.frame_end = N_FRAMES

col_tank = bpy.data.collections.get('Tiger_I_Ausf_E') or sc.collection
col_vfx = bpy.data.collections.new('07_VFX_MuzzleBlast')
col_tank.children.link(col_vfx)
col_studio = bpy.data.collections.get('99_Studio_Lighting') or sc.collection

tank_root = bpy.data.objects.new('Tank_Root', None)
col_tank.objects.link(tank_root)
tank_root.location = Vector((0.0, 0.0, 0.0))

hull_susp = bpy.data.objects.new('Hull_Suspension', None)
col_tank.objects.link(hull_susp)
hull_susp.parent = tank_root
hull_susp.location = Vector((0.0, 0.0, 0.0))

# LOCK PROCEDURAL CAMO & WEATHERING TO Hull_Suspension SO CAMO NEVER SLIDES AS TANK MOVES!
for m in bpy.data.materials:
    if not m.use_nodes or not m.node_tree:
        continue
    nt = m.node_tree
    geom_nodes = [n for n in nt.nodes if n.type == 'NEW_GEOMETRY']
    if geom_nodes and m.name.startswith(('Tiger_', 'Track_', 'Gunmetal_', 'Exhaust_', 'Muzzle_', 'RoadWheel_', 'Tow_', 'Tool_')):
        tc = nt.nodes.new('ShaderNodeTexCoord')
        tc.object = hull_susp
        for g in geom_nodes:
            for lk in list(g.outputs['Position'].links):
                to_sock = lk.to_socket
                nt.links.remove(lk)
                nt.links.new(tc.outputs['Object'], to_sock)

for cname in ('01_Hull', '06_Equipment_Details'):
    col = bpy.data.collections.get(cname)
    if col:
        for ob in col.objects:
            if ob.parent is None:
                ob.parent = hull_susp

turret_pivot = bpy.data.objects.get('Turret_Pivot')
turret_pivot.parent = hull_susp

gun_recoil = bpy.data.objects.new('Gun_Recoil_Pivot', None)
col_gun = bpy.data.collections.get('03_Main_Gun_88mm') or col_tank
col_gun.objects.link(gun_recoil)
gun_recoil.parent = turret_pivot
gun_recoil.location = Vector((0.0, 0.0, 0.0))

recoil_names = (
    'Gun_Barrel_Rear', 'Gun_Barrel_Step', 'Gun_Barrel_Front', 'Gun_Muzzle_Collar',
    'Muzzle_Brake_Rear', 'Muzzle_Brake_Mid', 'Muzzle_Brake_Front', 'Muzzle_Brake_Core',
    'Muzzle_Port_1', 'Muzzle_Port_2',
)
for nm in recoil_names:
    ob = bpy.data.objects.get(nm)
    if ob:
        ob.parent = gun_recoil

spin_wheels = []
col_gear = bpy.data.collections.get('04_Running_Gear')
if col_gear:
    for ob in col_gear.objects:
        if ob.parent is None:
            ob.parent = tank_root
        nm = ob.name
        if nm.startswith(('RoadWheel_', 'RoadTire_', 'HubCap_')):
            spin_wheels.append((ob, 0.40))
        elif nm.startswith('Drive_Sprocket_'):
            spin_wheels.append((ob, 0.41))
        elif nm.startswith('Idler_Wheel_'):
            spin_wheels.append((ob, 0.35))

track_links = []
col_tracks = bpy.data.collections.get('05_Tracks')
if col_tracks:
    for ob in col_tracks.objects:
        if ob.parent is None:
            ob.parent = tank_root
        parts = ob.name.split('_')
        if len(parts) == 3 and parts[0] == 'TrackLink':
            sd = parts[1]
            li = int(parts[2])
            s0 = (li / 96.0) * TRACK_LEN
            track_links.append((ob, 1 if sd == 'L' else -1, s0))


# ---------------------------------------------------------------- TRUE 3D VOLUMETRIC MUZZLE FLASH & SMOKE!
def make_volumetric_fire_mat(name, strength=45.0):
    """True 3D volumetric fire shader inside a smooth unit sphere (zero polygon edges!)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    vol = nt.nodes.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (0.18, 0.14, 0.11, 1.0)
    vol.inputs['Density'].default_value = 0.0
    nt.links.new(vol.outputs['Volume'], out.inputs['Volume'])

    tc = nt.nodes.new('ShaderNodeTexCoord')
    # Spherical distance from object center (0 at center -> 1 at outer boundary)
    vlen = nt.nodes.new('ShaderNodeVectorMath')
    vlen.operation = 'LENGTH'
    nt.links.new(tc.outputs['Object'], vlen.inputs[0])

    # Turbulent 3D fire noise distorting the spherical density falloff!
    ns = nt.nodes.new('ShaderNodeTexNoise')
    ns.inputs['Scale'].default_value = 3.8
    ns.inputs['Detail'].default_value = 8.0
    ns.inputs['Roughness'].default_value = 0.65
    ns.inputs['Distortion'].default_value = 0.85
    nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])

    # Subtract noisy edge distortion so flames lick organically with zero spherical edge!
    n_sc = nt.nodes.new('ShaderNodeMath')
    n_sc.operation = 'MULTIPLY'
    n_sc.inputs[1].default_value = 0.42
    nt.links.new(ns.outputs['Fac'], n_sc.inputs[0])

    d_dist = nt.nodes.new('ShaderNodeMath')
    d_dist.operation = 'ADD'
    nt.links.new(vlen.outputs['Value'], d_dist.inputs[0])
    nt.links.new(n_sc.outputs['Value'], d_dist.inputs[1])

    fall = nt.nodes.new('ShaderNodeMapRange')
    fall.clamp = True
    fall.inputs['From Min'].default_value = 0.12
    fall.inputs['From Max'].default_value = 1.02
    fall.inputs['To Min'].default_value = 1.0
    fall.inputs['To Max'].default_value = 0.0
    nt.links.new(d_dist.outputs['Value'], fall.inputs['Value'])

    # Color temperature ramp: incandescent white-yellow core -> bright orange -> fiery red outer tongues!
    cr = nt.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].position = 0.08
    cr.color_ramp.elements[0].color = (0.75, 0.10, 0.01, 1.0)
    e1 = cr.color_ramp.elements.new(0.45)
    e1.color = (1.0, 0.38, 0.04, 1.0)
    cr.color_ramp.elements[2].position = 0.82
    cr.color_ramp.elements[2].color = (1.0, 0.94, 0.72, 1.0)
    nt.links.new(fall.outputs['Result'], cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], vol.inputs['Emission Color'])

    # Animated intensity multiplier
    int_val = nt.nodes.new('ShaderNodeValue')
    int_val.name = 'intensity'
    int_val.outputs[0].default_value = 0.0

    em_mul = nt.nodes.new('ShaderNodeMath')
    em_mul.operation = 'MULTIPLY'
    nt.links.new(fall.outputs['Result'], em_mul.inputs[0])
    nt.links.new(int_val.outputs[0], em_mul.inputs[1])

    em_pow = nt.nodes.new('ShaderNodeMath')
    em_pow.operation = 'MULTIPLY'
    em_pow.inputs[1].default_value = strength
    nt.links.new(em_mul.outputs['Value'], em_pow.inputs[0])
    nt.links.new(em_pow.outputs['Value'], vol.inputs['Emission Strength'])

    # Subtle smoke density inside the flame core
    den_mul = nt.nodes.new('ShaderNodeMath')
    den_mul.operation = 'MULTIPLY'
    den_mul.inputs[1].default_value = 1.8
    nt.links.new(em_mul.outputs['Value'], den_mul.inputs[0])
    nt.links.new(den_mul.outputs['Value'], vol.inputs['Density'])
    return m, int_val


def make_volumetric_smoke_mat(name, smoke_col=(0.30, 0.29, 0.27, 1.0), warm_col=(1.0, 0.42, 0.08, 1.0)):
    """True 3D wispy volumetric gunsmoke / battlefield dust cloud (zero hard borders!)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    vol = nt.nodes.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = smoke_col
    vol.inputs['Anisotropy'].default_value = 0.35
    vol.inputs['Emission Color'].default_value = warm_col
    nt.links.new(vol.outputs['Volume'], out.inputs['Volume'])

    tc = nt.nodes.new('ShaderNodeTexCoord')
    vlen = nt.nodes.new('ShaderNodeVectorMath')
    vlen.operation = 'LENGTH'
    nt.links.new(tc.outputs['Object'], vlen.inputs[0])

    ns = nt.nodes.new('ShaderNodeTexNoise')
    ns.inputs['Scale'].default_value = 4.4
    ns.inputs['Detail'].default_value = 10.0
    ns.inputs['Roughness'].default_value = 0.72
    ns.inputs['Distortion'].default_value = 0.75
    nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])

    # Smooth spherical envelope fading to exact 0.0 well before the bounding box edge!
    fall = nt.nodes.new('ShaderNodeMapRange')
    fall.clamp = True
    fall.inputs['From Min'].default_value = 0.10
    fall.inputs['From Max'].default_value = 0.88
    fall.inputs['To Min'].default_value = 1.0
    fall.inputs['To Max'].default_value = 0.0
    nt.links.new(vlen.outputs['Value'], fall.inputs['Value'])

    n_cr = nt.nodes.new('ShaderNodeValToRGB')
    n_cr.color_ramp.elements[0].position = 0.34
    n_cr.color_ramp.elements[0].color = (0, 0, 0, 1)
    n_cr.color_ramp.elements[1].position = 0.72
    n_cr.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(ns.outputs['Fac'], n_cr.inputs['Fac'])

    m_shape = nt.nodes.new('ShaderNodeMath')
    m_shape.operation = 'MULTIPLY'
    nt.links.new(fall.outputs['Result'], m_shape.inputs[0])
    nt.links.new(n_cr.outputs['Color'], m_shape.inputs[1])

    den_val = nt.nodes.new('ShaderNodeValue')
    den_val.name = 'density'
    den_val.outputs[0].default_value = 0.0
    m_den = nt.nodes.new('ShaderNodeMath')
    m_den.operation = 'MULTIPLY'
    nt.links.new(m_shape.outputs['Value'], m_den.inputs[0])
    nt.links.new(den_val.outputs[0], m_den.inputs[1])
    nt.links.new(m_den.outputs['Value'], vol.inputs['Density'])

    glow_val = nt.nodes.new('ShaderNodeValue')
    glow_val.name = 'warm_glow'
    glow_val.outputs[0].default_value = 0.0
    m_gl = nt.nodes.new('ShaderNodeMath')
    m_gl.operation = 'MULTIPLY'
    nt.links.new(m_shape.outputs['Value'], m_gl.inputs[0])
    nt.links.new(glow_val.outputs[0], m_gl.inputs[1])
    nt.links.new(m_gl.outputs['Value'], vol.inputs['Emission Strength'])
    return m, den_val, glow_val


def make_vol_domain(name, scale_xyz, loc_xyz, mat, parent=None, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=14, radius=1.0)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col_vfx.objects.link(ob)
    if parent:
        ob.parent = parent
    ob.location = Vector(loc_xyz)
    ob.rotation_euler = Euler(rot)
    ob.scale = Vector(scale_xyz)
    try:
        ob.visible_shadow = False
    except AttributeError:
        pass
    return ob


MAT_VOL_FIRE, FIRE_INT = make_volumetric_fire_mat('Vol_Muzzle_Fire', strength=48.0)

# Muzzle flash rig mounted right at the 88mm double-baffle muzzle brake tip!
muzzle_root = bpy.data.objects.new('Muzzle_Blast_Root', None)
col_vfx.objects.link(muzzle_root)
muzzle_root.parent = turret_pivot
muzzle_root.location = Vector((6.52, 0.0, 0.45))

# Realistic Tiger I Double-Baffle Butterfly Muzzle Flash (proportioned accurately to the 88mm!)
# 1. Forward spear jet + hot core right at muzzle bore
make_vol_domain('Vol_Flash_Core', (0.65, 0.45, 0.45), (0.35, 0.0, 0.0), MAT_VOL_FIRE, muzzle_root)
make_vol_domain('Vol_Flash_Fwd', (1.45, 0.42, 0.42), (1.15, 0.0, 0.0), MAT_VOL_FIRE, muzzle_root)
# 2. Twin signature lateral baffle jets blasting out +Y and -Y!
make_vol_domain('Vol_Flash_SideL', (1.20, 0.44, 0.42), (0.14, 0.82, 0.0), MAT_VOL_FIRE, muzzle_root, rot=(0, 0, math.radians(78)))
make_vol_domain('Vol_Flash_SideR', (1.20, 0.44, 0.42), (0.14, -0.82, 0.0), MAT_VOL_FIRE, muzzle_root, rot=(0, 0, math.radians(-78)))

# 3. Dynamic orange blast Point Light illuminating the front glacis, gun barrel & muddy ground!
ld_fl = bpy.data.lights.new('Muzzle_Flash_Light', 'POINT')
ld_fl.color = (1.0, 0.52, 0.14)
ld_fl.shadow_soft_size = 0.65
ld_fl.energy = 0.0
ob_fl_light = bpy.data.objects.new('Muzzle_Flash_Light', ld_fl)
col_vfx.objects.link(ob_fl_light)
ob_fl_light.parent = muzzle_root
ob_fl_light.location = Vector((0.85, 0.0, 0.10))

# 4. Glowing 8.8 cm APHE Tracer Shell streaking downrange!
m_tr = bpy.data.materials.new('Tracer_Shell_Mat')
m_tr.use_nodes = True
em_tr = m_tr.node_tree.nodes.new('ShaderNodeEmission')
em_tr.inputs['Color'].default_value = (1.0, 0.72, 0.20, 1.0)
em_tr.inputs['Strength'].default_value = 60.0
out_tr = next(n for n in m_tr.node_tree.nodes if n.type == 'OUTPUT_MATERIAL')
m_tr.node_tree.links.new(em_tr.outputs[0], out_tr.inputs[0])
bm_tr = bmesh.new()
bmesh.ops.create_cone(bm_tr, cap_ends=True, segments=16, radius1=0.048, radius2=0.025, depth=1.80)
bmesh.ops.rotate(bm_tr, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'Y'), verts=bm_tr.verts)
me_tr = bpy.data.meshes.new('Tracer_88mm')
bm_tr.to_mesh(me_tr)
bm_tr.free()
me_tr.materials.append(m_tr)
ob_tracer = bpy.data.objects.new('Tracer_88mm', me_tr)
col_vfx.objects.link(ob_tracer)
ob_tracer.parent = muzzle_root
ob_tracer.location = Vector((0.0, 0.0, 0.0))
ob_tracer.scale = Vector((0.001, 0.001, 0.001))

# 5. World-space volumetric gunsmoke & ground blast dust clouds (drift naturally as tank drives through!)
smoke_clusters = []
for si, ts in enumerate(SHOT_TIMES):
    m_sm, den_sm, gl_sm = make_volumetric_smoke_mat(f'Vol_GunSmoke_S{si}', (0.34, 0.33, 0.31, 1.0), (1.0, 0.42, 0.08, 1.0))
    m_du, den_du, gl_du = make_volumetric_smoke_mat(f'Vol_BlastDust_S{si}', (0.26, 0.21, 0.15, 1.0), (0.95, 0.45, 0.12, 1.0))
    puffs = []
    specs = [
        # (offset_local_muzzle, vel_local, base_r, is_dust)
        ((1.2, 0.0, 0.1), (4.6, 0.1, 0.8), 0.90, False),
        ((2.2, 0.2, 0.2), (6.4, 0.5, 1.2), 1.05, False),
        ((0.4, 1.2, 0.1), (1.0, 4.2, 0.9), 0.95, False),
        ((0.4, -1.2, 0.1), (1.0, -4.2, 0.9), 0.95, False),
        ((0.9, 2.0, 0.2), (1.5, 5.4, 1.3), 1.05, False),
        ((0.9, -2.0, 0.2), (1.5, -5.4, 1.3), 1.05, False),
        # Ground dust shockwave kicked up right under the muzzle blast!
        ((1.4, 0.0, -1.8), (1.8, 1.4, 0.65), 1.15, True),
        ((1.8, -1.5, -1.8), (2.2, -2.2, 0.65), 1.15, True),
        ((1.8, 1.5, -1.8), (2.2, 2.2, 0.65), 1.15, True),
        ((2.8, 0.4, -1.8), (3.0, 0.8, 0.70), 1.20, True),
    ]
    for pi, (off, vel, r0, is_d) in enumerate(specs):
        ob_p = make_vol_domain(f'VolSmoke_S{si}_{pi}', (0.001, 0.001, 0.001), (0, 0, -20), m_du if is_d else m_sm)
        puffs.append((ob_p, off, vel, r0, is_d))
    smoke_clusters.append((ts, den_sm, gl_sm, den_du, gl_du, puffs))


# ---------------------------------------------------------------- BATTLEFIELD TERRAIN & TRACK RUTS
old_fl = bpy.data.objects.get('Studio_Floor')
if old_fl:
    bpy.data.objects.remove(old_fl, do_unlink=True)

m_ter = bpy.data.materials.new('Battlefield_Mud_Terrain')
m_ter.use_nodes = True
nt_t = m_ter.node_tree
for n in list(nt_t.nodes):
    nt_t.nodes.remove(n)
out_t = nt_t.nodes.new('ShaderNodeOutputMaterial')
bsdf_t = nt_t.nodes.new('ShaderNodeBsdfPrincipled')
nt_t.links.new(bsdf_t.outputs['BSDF'], out_t.inputs['Surface'])
geom_t = nt_t.nodes.new('ShaderNodeNewGeometry')

n_mac = nt_t.nodes.new('ShaderNodeTexNoise')
n_mac.inputs['Scale'].default_value = 0.55
n_mac.inputs['Detail'].default_value = 10.0
n_mac.inputs['Roughness'].default_value = 0.74
nt_t.links.new(geom_t.outputs['Position'], n_mac.inputs['Vector'])

r_ter = nt_t.nodes.new('ShaderNodeValToRGB')
r_ter.color_ramp.elements[0].position = 0.28
r_ter.color_ramp.elements[0].color = (0.036, 0.031, 0.024, 1.0)
e_mid = r_ter.color_ramp.elements.new(0.55)
e_mid.color = (0.082, 0.068, 0.052, 1.0)
r_ter.color_ramp.elements[2].position = 0.80
r_ter.color_ramp.elements[2].color = (0.130, 0.112, 0.084, 1.0)
nt_t.links.new(n_mac.outputs['Fac'], r_ter.inputs['Fac'])
nt_t.links.new(r_ter.outputs['Color'], bsdf_t.inputs['Base Color'])
bsdf_t.inputs['Roughness'].default_value = 0.88

n_grav = nt_t.nodes.new('ShaderNodeTexNoise')
n_grav.inputs['Scale'].default_value = 4.5
n_grav.inputs['Detail'].default_value = 12.0
nt_t.links.new(geom_t.outputs['Position'], n_grav.inputs['Vector'])
b_ter = nt_t.nodes.new('ShaderNodeBump')
b_ter.inputs['Strength'].default_value = 0.38
b_ter.inputs['Distance'].default_value = 0.06
nt_t.links.new(n_grav.outputs['Fac'], b_ter.inputs['Height'])
nt_t.links.new(b_ter.outputs['Normal'], bsdf_t.inputs['Normal'])

bm_ter = bmesh.new()
bmesh.ops.create_grid(bm_ter, x_segments=48, y_segments=18, size=1.0)
bmesh.ops.scale(bm_ter, vec=(80.0, 36.0, 1.0), verts=bm_ter.verts)
bmesh.ops.translate(bm_ter, vec=(20.0, 0.0, 0.0), verts=bm_ter.verts)
me_ter = bpy.data.meshes.new('Battlefield_Terrain')
bm_ter.to_mesh(me_ter)
bm_ter.free()
me_ter.materials.append(m_ter)
ob_ter = bpy.data.objects.new('Battlefield_Terrain', me_ter)
col_studio.objects.link(ob_ter)

rng = random.Random(42)
for rk in range(42):
    rx = rng.uniform(-6.0, 38.0)
    ry = rng.choice([-1, 1]) * rng.uniform(3.6, 13.0)
    rz = rng.uniform(0.06, 0.24)
    bm_r = bmesh.new()
    bmesh.ops.create_icosphere(bm_r, subdivisions=2, radius=rng.uniform(0.18, 0.55))
    bmesh.ops.scale(bm_r, vec=(rng.uniform(0.9, 1.8), rng.uniform(0.8, 1.4), rng.uniform(0.35, 0.65)), verts=bm_r.verts)
    me_r = bpy.data.meshes.new(f'Rock_{rk}')
    bm_r.to_mesh(me_r)
    bm_r.free()
    for p in me_r.polygons:
        p.use_smooth = True
    me_r.materials.append(m_ter)
    ob_r = bpy.data.objects.new(f'Rock_{rk}', me_r)
    col_studio.objects.link(ob_r)
    ob_r.location = Vector((rx, ry, rz * 0.35))

# Parent studio lights to Tank_Root so dramatic lighting travels seamlessly with the Tiger!
for ob in list(col_studio.objects):
    if ob.type == 'LIGHT':
        ob.parent = tank_root


# ---------------------------------------------------------------- KEYFRAME 300 FRAMES
cam = bpy.data.objects.get('Studio_Camera')
cam_d = cam.data
cam.rotation_mode = 'QUATERNION'
cam_d.animation_data_create()

shot_origins = {}
for ts in SHOT_TIMES:
    d_s = tank_distance(ts)
    y_s, el_s = turret_angles(ts)
    R_t = Euler((0.0, -el_s, y_s)).to_matrix()
    m_world = Vector((d_s + 0.08, 0.0, 1.85)) + R_t @ Vector((6.52, 0.0, 0.45))
    shot_origins[ts] = (m_world, R_t)

t_build = time.time()
for f in range(N_FRAMES):
    fr = f + 1
    t = f / FPS
    D = tank_distance(t)

    tank_root.location = (D, 0.0, 0.0)
    tank_root.keyframe_insert('location', frame=fr)

    pitch, roll, heave = hull_recoil_pitch(t)
    hull_susp.location = (0.0, 0.0, heave)
    hull_susp.rotation_euler = (roll, pitch, 0.0)
    hull_susp.keyframe_insert('location', frame=fr)
    hull_susp.keyframe_insert('rotation_euler', frame=fr)

    tyaw, telev = turret_angles(t)
    turret_pivot.rotation_euler = (0.0, 0.0, tyaw)
    turret_pivot.keyframe_insert('rotation_euler', frame=fr)

    rec = recoil_stroke(t)
    gun_recoil.location = (rec, 0.0, 0.0)
    gun_recoil.keyframe_insert('location', frame=fr)

    for ob_w, rad in spin_wheels:
        ob_w.rotation_euler = (0.0, D / rad, 0.0)
        ob_w.keyframe_insert('rotation_euler', frame=fr)

    for ob_lk, sgn, s0 in track_links:
        tx, tz, tang = eval_track(s0 - D)
        ob_lk.location = (tx, sgn * 1.42, tz)
        ob_lk.rotation_euler = (0.0, -tang, 0.0)
        ob_lk.keyframe_insert('location', frame=fr)
        ob_lk.keyframe_insert('rotation_euler', frame=fr)

    # Volumetric muzzle flash + flash light + streaking 88mm APHE tracer
    fl_int = 0.0
    fl_light_e = 0.0
    fl_scale = 0.001
    tr_x = 0.0
    tr_sc = 0.001
    for ts in SHOT_TIMES:
        dt = t - ts
        if 0.0 <= dt < 0.16:
            u = dt / 0.16
            fl_int = max(fl_int, (1.0 - u) ** 1.15)
            fl_light_e = max(fl_light_e, 22000.0 * (1.0 - u) ** 1.5)
            fl_scale = max(fl_scale, 0.65 + 0.55 * (1.0 - (1.0 - min(1.0, dt / 0.05)) ** 2))
        if 0.0 <= dt < 0.35:
            tr_x = 1.4 + dt * 95.0
            tr_sc = 1.0

    FIRE_INT.outputs[0].default_value = fl_int
    FIRE_INT.outputs[0].keyframe_insert('default_value', frame=fr)
    ld_fl.energy = fl_light_e
    ld_fl.keyframe_insert('energy', frame=fr)
    muzzle_root.scale = (fl_scale, fl_scale, fl_scale)
    muzzle_root.keyframe_insert('scale', frame=fr)
    ob_tracer.location = (tr_x, 0.0, 0.0)
    ob_tracer.scale = (tr_sc, tr_sc, tr_sc)
    ob_tracer.keyframe_insert('location', frame=fr)
    ob_tracer.keyframe_insert('scale', frame=fr)

    # World-space volumetric gunsmoke & ground shockwave dust clouds!
    for ts, den_sm, gl_sm, den_du, gl_du, puffs in smoke_clusters:
        dt = t - ts
        if 0.0 <= dt < 3.4:
            u = dt / 3.4
            sm_d = clamp01(dt / 0.10) * ((1.0 - u) ** 1.65) * 1.45
            du_d = clamp01(dt / 0.16) * ((1.0 - u) ** 1.50) * 1.15
            warm = max(0.0, 1.0 - dt / 0.22) * 14.0
            m_orig, R_t = shot_origins[ts]
            for ob_p, off, vel, r0, is_d in puffs:
                drag = (1.0 - math.exp(-dt * 2.4)) / 2.4
                pos_w = m_orig + R_t @ (Vector(off) + Vector(vel) * drag)
                if is_d:
                    pos_w.z = max(0.45, pos_w.z + 0.20 * dt)
                else:
                    pos_w.z += 0.38 * dt
                sc_p = r0 * (0.45 + 1.65 * (1.0 - math.exp(-dt * 2.6)) + 0.32 * dt)
                ob_p.location = pos_w
                ob_p.scale = (sc_p, sc_p, sc_p * (0.62 if is_d else 0.92))
                ob_p.rotation_euler = (0.18 * dt, 0.25 * dt, 0.42 * dt)
                ob_p.keyframe_insert('location', frame=fr)
                ob_p.keyframe_insert('scale', frame=fr)
                ob_p.keyframe_insert('rotation_euler', frame=fr)
        else:
            sm_d, du_d, warm = 0.0, 0.0, 0.0
            for ob_p, *_ in puffs:
                ob_p.location = (0, 0, -20)
                ob_p.scale = (0.001, 0.001, 0.001)
                ob_p.keyframe_insert('location', frame=fr)
                ob_p.keyframe_insert('scale', frame=fr)

        den_sm.outputs[0].default_value = sm_d
        den_sm.outputs[0].keyframe_insert('default_value', frame=fr)
        gl_sm.outputs[0].default_value = warm
        gl_sm.outputs[0].keyframe_insert('default_value', frame=fr)
        den_du.outputs[0].default_value = du_d
        den_du.outputs[0].keyframe_insert('default_value', frame=fr)
        gl_du.outputs[0].default_value = warm * 0.65
        gl_du.outputs[0].keyframe_insert('default_value', frame=fr)

    # Wide cinematic tracking camera framing BOTH the full Tiger I AND full 88mm blast on both shots!
    cam_prog = ease(t / DURATION)
    cx = D + 12.6 - 1.2 * cam_prog
    cy = 8.9 - 0.9 * cam_prog
    cz = 2.95 - 0.70 * cam_prog
    tx = D + 2.35 + 0.20 * math.sin(t * 0.6)
    ty = 0.0
    tz = 1.48

    sh_x = sh_y = sh_z = 0.0
    for ts in SHOT_TIMES:
        dt = t - ts
        if 0.0 <= dt < 0.45:
            amp = 0.16 * math.exp(-dt * 8.5)
            sh_x += amp * math.sin(dt * 88.0)
            sh_y += amp * math.cos(dt * 74.0)
            sh_z += amp * 0.8 * math.sin(dt * 105.0)

    cam_loc = Vector((cx + sh_x, cy + sh_y, cz + sh_z))
    cam_tgt = Vector((tx + sh_x * 0.4, ty + sh_y * 0.4, tz + sh_z * 0.4))
    cam.location = cam_loc
    cam.rotation_quaternion = (cam_tgt - cam_loc).to_track_quat('-Z', 'Y')
    cam_d.lens = 40.0 + 3.0 * cam_prog
    cam.keyframe_insert('location', frame=fr)
    cam.keyframe_insert('rotation_quaternion', frame=fr)
    cam_d.keyframe_insert('lens', frame=fr)

print(f'keyframed {N_FRAMES} frames in {time.time() - t_build:.1f}s', flush=True)

# EEVEE Next with crisp GPU Volumetrics + Raytracing + Shadows
for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
sc.eevee.taa_render_samples = 32
try:
    sc.eevee.use_raytracing = True
    sc.eevee.use_shadows = True
    sc.eevee.use_gtao = True
    sc.eevee.volumetric_start = 0.5
    sc.eevee.volumetric_end = 45.0
    sc.eevee.volumetric_tile_size = '4'
    sc.eevee.volumetric_samples = 48
    sc.eevee.use_volumetric_lights = True
except AttributeError:
    pass

sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.compression = 15
sc.view_settings.view_transform = 'AgX'
try:
    sc.view_settings.look = 'AgX - Medium High Contrast'
except TypeError:
    pass

sc.frame_set(int(round(SHOT_TIMES[0] * FPS)) + 2)
bpy.ops.wm.save_as_mainfile(filepath=ANIM_BLEND)
print(f'SAVED ANIMATED BLEND: {ANIM_BLEND}', flush=True)

if '--stills' in sys.argv:
    os.makedirs(STILLS_DIR, exist_ok=True)
    ts_str = sys.argv[sys.argv.index('--stills') + 1]
    for s in ts_str.split(','):
        t_s = float(s)
        f_idx = min(N_FRAMES, max(1, int(round(t_s * FPS)) + 1))
        sc.frame_set(f_idx)
        out_p = os.path.join(STILLS_DIR, f'still_{t_s:05.2f}s.png')
        sc.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        print(f'STILL: {out_p}', flush=True)
elif '--render-all' in sys.argv:
    os.makedirs(FRAMES_DIR, exist_ok=True)
    sc.render.filepath = os.path.join(FRAMES_DIR, 'f_')
    t0 = time.time()
    bpy.ops.render.render(animation=True)
    print(f'RENDERED {N_FRAMES} FRAMES in {time.time() - t0:.1f}s', flush=True)
