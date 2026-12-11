"""Museum-grade Panzerkampfwagen VI Tiger Ausf. E (Tiger I — Tank 131) 3D model for Blender 5.3.1.

1:1 real-world meters (+X = front, +Y = left, +Z = up, ground at Z = 0):
- Hull length: 6.32 m | Total length with 8.8 cm KwK 36 L/56 gun & double-baffle muzzle brake: 8.45 m
- Combat width: 3.56 m | Height to commander's cupola: 2.98 m | Ground clearance: 0.47 m
- True interleaved Schachtellaufwerk (8 axles / 24 road wheels per side with 12-bolt dished rims,
  rubber tires & armored hub caps), realistic painted & bolted front drive sprockets with bare
  gunmetal teeth, spoked rear idlers, and 96 individual 725 mm Kgs 63/725/130 combat track links
  per side with chevron grousers, end pins & dual inner guide horns.
- Horseshoe turret with flush welded roof, cast Walzenblende stepped gun mantlet, coaxial MG 34,
  silky 64-segment 8.8 cm KwK 36 L/56 cannon + double-baffle muzzle brake, commander's drum cupola
  with 5 armored vision slits, loader's hatch, hollow triple Nebelwurfgerät smoke dischargers,
  Rommelkiste stowage bin, sculpted spare track links on turret cheeks & front nose, radio whip
  antenna, twin perforated exhaust shrouds + Feifel air cleaners, pioneer tools, and weathered
  RAL 7028 Dunkelgelb 3-tone Normandy camouflage with rainwater streaking, mud & edge chipping.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.join(HERE, 'textures')
OUT_BLEND = os.path.join(HERE, 'tiger_1.blend')
RENDER_DIR = os.path.join(HERE, 'renders')
os.makedirs(RENDER_DIR, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def make_col(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or sc.collection).children.link(c)
    return c


COL_TANK = make_col('Tiger_I_Ausf_E')
COL_HULL = make_col('01_Hull', COL_TANK)
COL_TURRET = make_col('02_Turret', COL_TANK)
COL_GUN = make_col('03_Main_Gun_88mm', COL_TANK)
COL_GEAR = make_col('04_Running_Gear', COL_TANK)
COL_TRACKS = make_col('05_Tracks', COL_TANK)
COL_DETAIL = make_col('06_Equipment_Details', COL_TANK)
COL_STUDIO = make_col('99_Studio_Lighting')


# ---------------------------------------------------------------- PBR materials
def new_mat(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m, nt, bsdf, out


def make_armor_material(name='Tiger_RHA_Camo', cast_rough=False):
    """Authentic weathered RAL 7028 Dunkelgelb + Olivgrün + Rotbraun Normandy camo with
    vertical rainwater grime streaking, AO crevice dirt, steel edge chipping, RHA bump, & lower mud."""
    m, nt, bsdf, _ = new_mat(name)
    geom = nt.nodes.new('ShaderNodeNewGeometry')
    pos = geom.outputs['Position']  # World space -> seamless camo across hull, turret & fenders!

    # --- 1. Authentic 3-tone airbrushed camo bands (world space)
    n_c1 = nt.nodes.new('ShaderNodeTexNoise')
    n_c1.inputs['Scale'].default_value = 0.42
    n_c1.inputs['Detail'].default_value = 4.5
    n_c1.inputs['Roughness'].default_value = 0.52
    n_c1.inputs['Distortion'].default_value = 0.65
    nt.links.new(pos, n_c1.inputs['Vector'])

    r_green = nt.nodes.new('ShaderNodeValToRGB')
    r_green.color_ramp.elements[0].position = 0.52
    r_green.color_ramp.elements[0].color = (0, 0, 0, 1)
    r_green.color_ramp.elements[1].position = 0.62
    r_green.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(n_c1.outputs['Fac'], r_green.inputs['Fac'])

    map_c2 = nt.nodes.new('ShaderNodeMapping')
    map_c2.inputs['Location'].default_value = (11.3, -7.4, 3.2)
    nt.links.new(pos, map_c2.inputs['Vector'])
    n_c2 = nt.nodes.new('ShaderNodeTexNoise')
    n_c2.inputs['Scale'].default_value = 0.48
    n_c2.inputs['Detail'].default_value = 4.0
    n_c2.inputs['Distortion'].default_value = 0.72
    nt.links.new(map_c2.outputs['Vector'], n_c2.inputs['Vector'])

    r_brown = nt.nodes.new('ShaderNodeValToRGB')
    r_brown.color_ramp.elements[0].position = 0.58
    r_brown.color_ramp.elements[0].color = (0, 0, 0, 1)
    r_brown.color_ramp.elements[1].position = 0.68
    r_brown.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(n_c2.outputs['Fac'], r_brown.inputs['Fac'])

    mix_g = nt.nodes.new('ShaderNodeMix')
    mix_g.data_type = 'RGBA'
    mix_g.inputs[6].default_value = (0.285, 0.232, 0.132, 1.0)   # RAL 7028 Dunkelgelb
    mix_g.inputs[7].default_value = (0.088, 0.118, 0.068, 1.0)   # RAL 6003 Olivgrün
    nt.links.new(r_green.outputs['Color'], mix_g.inputs[0])

    mix_b = nt.nodes.new('ShaderNodeMix')
    mix_b.data_type = 'RGBA'
    mix_b.inputs[7].default_value = (0.145, 0.058, 0.038, 1.0)   # RAL 8017 Rotbraun
    nt.links.new(r_brown.outputs['Color'], mix_b.inputs[0])
    nt.links.new(mix_g.outputs[2], mix_b.inputs[6])

    # --- 2. Vertical rainwater & oil grime streaking (stretched along Z!)
    map_st = nt.nodes.new('ShaderNodeMapping')
    map_st.inputs['Scale'].default_value = (2.8, 2.8, 0.35)
    nt.links.new(pos, map_st.inputs['Vector'])
    n_streak = nt.nodes.new('ShaderNodeTexNoise')
    n_streak.inputs['Scale'].default_value = 3.2
    n_streak.inputs['Detail'].default_value = 9.0
    n_streak.inputs['Roughness'].default_value = 0.68
    nt.links.new(map_st.outputs['Vector'], n_streak.inputs['Vector'])

    r_streak = nt.nodes.new('ShaderNodeValToRGB')
    r_streak.color_ramp.elements[0].position = 0.30
    r_streak.color_ramp.elements[0].color = (0.68, 0.65, 0.60, 1.0)
    r_streak.color_ramp.elements[1].position = 0.72
    r_streak.color_ramp.elements[1].color = (1.06, 1.05, 1.02, 1.0)
    nt.links.new(n_streak.outputs['Fac'], r_streak.inputs['Fac'])

    mul_st = nt.nodes.new('ShaderNodeMix')
    mul_st.data_type = 'RGBA'
    mul_st.blend_type = 'MULTIPLY'
    mul_st.inputs[0].default_value = 0.85
    nt.links.new(mix_b.outputs[2], mul_st.inputs[6])
    nt.links.new(r_streak.outputs['Color'], mul_st.inputs[7])

    # --- 3. Deep Ambient Occlusion grease/grime in corners, bolts & recesses
    ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
    ao.samples = 16
    ao.inputs['Distance'].default_value = 0.45
    ao_ramp = nt.nodes.new('ShaderNodeValToRGB')
    ao_ramp.color_ramp.elements[0].position = 0.18
    ao_ramp.color_ramp.elements[0].color = (0.045, 0.040, 0.034, 1.0)
    ao_ramp.color_ramp.elements[1].position = 0.88
    ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(ao.outputs['AO'], ao_ramp.inputs['Fac'])

    mul_ao = nt.nodes.new('ShaderNodeMix')
    mul_ao.data_type = 'RGBA'
    mul_ao.blend_type = 'MULTIPLY'
    mul_ao.inputs[0].default_value = 0.92
    nt.links.new(mul_st.outputs[2], mul_ao.inputs[6])
    nt.links.new(ao_ramp.outputs['Color'], mul_ao.inputs[7])

    # --- 4. True PER-PIXEL edge-only metallic chipping (ShaderNodeBevel dot Normal -> zero flat-face bleeding!)
    bev = nt.nodes.new('ShaderNodeBevel')
    bev.samples = 4
    bev.inputs['Radius'].default_value = 0.024

    vdot = nt.nodes.new('ShaderNodeVectorMath')
    vdot.operation = 'DOT_PRODUCT'
    nt.links.new(geom.outputs['Normal'], vdot.inputs[0])
    nt.links.new(bev.outputs['Normal'], vdot.inputs[1])

    edge_map = nt.nodes.new('ShaderNodeMapRange')
    edge_map.clamp = True
    edge_map.inputs['From Min'].default_value = 0.975
    edge_map.inputs['From Max'].default_value = 0.84
    edge_map.inputs['To Min'].default_value = 0.0
    edge_map.inputs['To Max'].default_value = 1.0
    nt.links.new(vdot.outputs['Value'], edge_map.inputs['Value'])

    n_chip = nt.nodes.new('ShaderNodeTexNoise')
    n_chip.inputs['Scale'].default_value = 26.0
    n_chip.inputs['Detail'].default_value = 10.0
    nt.links.new(pos, n_chip.inputs['Vector'])

    pt_mul = nt.nodes.new('ShaderNodeMath')
    pt_mul.operation = 'MULTIPLY'
    nt.links.new(edge_map.outputs['Result'], pt_mul.inputs[0])
    nt.links.new(n_chip.outputs['Fac'], pt_mul.inputs[1])

    r_chip = nt.nodes.new('ShaderNodeValToRGB')
    r_chip.color_ramp.elements[0].position = 0.30
    r_chip.color_ramp.elements[0].color = (0, 0, 0, 1)
    r_chip.color_ramp.elements[1].position = 0.52
    r_chip.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(pt_mul.outputs['Value'], r_chip.inputs['Fac'])

    mix_chip = nt.nodes.new('ShaderNodeMix')
    mix_chip.data_type = 'RGBA'
    mix_chip.inputs[7].default_value = (0.11, 0.112, 0.120, 1.0)
    nt.links.new(r_chip.outputs['Color'], mix_chip.inputs[0])
    nt.links.new(mul_ao.outputs[2], mix_chip.inputs[6])

    # --- 5. Lower-hull European mud & dust splatter gradient
    sep_w = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(pos, sep_w.inputs['Vector'])
    z_map = nt.nodes.new('ShaderNodeMapRange')
    z_map.inputs['From Min'].default_value = 0.18
    z_map.inputs['From Max'].default_value = 1.25
    z_map.inputs['To Min'].default_value = 0.65
    z_map.inputs['To Max'].default_value = 0.0
    nt.links.new(sep_w.outputs['Z'], z_map.inputs['Value'])

    n_mud = nt.nodes.new('ShaderNodeTexNoise')
    n_mud.inputs['Scale'].default_value = 6.5
    n_mud.inputs['Detail'].default_value = 10.0
    n_mud.inputs['Roughness'].default_value = 0.72
    nt.links.new(pos, n_mud.inputs['Vector'])

    mud_mul = nt.nodes.new('ShaderNodeMath')
    mud_mul.operation = 'MULTIPLY'
    nt.links.new(z_map.outputs['Result'], mud_mul.inputs[0])
    nt.links.new(n_mud.outputs['Fac'], mud_mul.inputs[1])

    mix_mud = nt.nodes.new('ShaderNodeMix')
    mix_mud.data_type = 'RGBA'
    mix_mud.inputs[7].default_value = (0.125, 0.098, 0.068, 1.0)
    nt.links.new(mud_mul.outputs['Value'], mix_mud.inputs[0])
    nt.links.new(mix_chip.outputs[2], mix_mud.inputs[6])

    nt.links.new(mix_mud.outputs[2], bsdf.inputs['Base Color'])

    met_map = nt.nodes.new('ShaderNodeMapRange')
    met_map.inputs['To Min'].default_value = 0.16
    met_map.inputs['To Max'].default_value = 0.86
    nt.links.new(r_chip.outputs['Color'], met_map.inputs['Value'])
    nt.links.new(met_map.outputs['Result'], bsdf.inputs['Metallic'])

    r_map = nt.nodes.new('ShaderNodeMapRange')
    r_map.inputs['From Min'].default_value = 0.2
    r_map.inputs['From Max'].default_value = 0.8
    r_map.inputs['To Min'].default_value = 0.46
    r_map.inputs['To Max'].default_value = 0.78
    nt.links.new(n_streak.outputs['Fac'], r_map.inputs['Value'])
    nt.links.new(r_map.outputs['Result'], bsdf.inputs['Roughness'])

    # Rolled steel / cast armor micro-pitting bump
    n_steel = nt.nodes.new('ShaderNodeTexNoise')
    n_steel.inputs['Scale'].default_value = 48.0 if cast_rough else 30.0
    n_steel.inputs['Detail'].default_value = 12.0
    n_steel.inputs['Roughness'].default_value = 0.74
    nt.links.new(pos, n_steel.inputs['Vector'])

    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.24 if cast_rough else 0.11
    bump.inputs['Distance'].default_value = 0.008
    nt.links.new(n_steel.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def make_metal_material(name, base_col, rough=0.45, metal=0.88, bump_str=0.14, scale=32.0):
    m, nt, bsdf, _ = new_mat(name)
    geom = nt.nodes.new('ShaderNodeNewGeometry')
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = 9.0
    n.inputs['Roughness'].default_value = 0.68
    nt.links.new(geom.outputs['Position'], n.inputs['Vector'])

    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = tuple(c * 0.58 for c in base_col[:3]) + (1.0,)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = tuple(min(1.0, c * 1.38) for c in base_col[:3]) + (1.0,)
    nt.links.new(n.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    rmap = nt.nodes.new('ShaderNodeMapRange')
    rmap.inputs['To Min'].default_value = max(0.14, rough - 0.15)
    rmap.inputs['To Max'].default_value = min(0.95, rough + 0.15)
    nt.links.new(n.outputs['Fac'], rmap.inputs['Value'])
    nt.links.new(rmap.outputs['Result'], bsdf.inputs['Roughness'])
    bsdf.inputs['Metallic'].default_value = metal

    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = bump_str
    bump.inputs['Distance'].default_value = 0.006
    nt.links.new(n.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def make_decal_material(name, png_path):
    m, nt, bsdf, out = new_mat(name)
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(png_path)
    tex.extension = 'CLIP'
    bsdf.inputs['Roughness'].default_value = 0.68
    bsdf.inputs['Metallic'].default_value = 0.05
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])

    # Clean Cycles Transparent BSDF mix -> zero dark rectangle shadow/backing!
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(tex.outputs['Alpha'], mix.inputs['Fac'])
    nt.links.new(tr.outputs['BSDF'], mix.inputs[1])
    nt.links.new(bsdf.outputs['BSDF'], mix.inputs[2])
    nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])
    try:
        m.surface_render_method = 'DITHERED'
    except AttributeError:
        pass
    return m


MAT_ARMOR = make_armor_material('Tiger_RHA_Camo', cast_rough=False)
MAT_CAST = make_armor_material('Tiger_Cast_Mantlet', cast_rough=True)
MAT_TRACK = make_metal_material('Track_Steel_Muddy', (0.092, 0.078, 0.066, 1.0), rough=0.56, metal=0.76, bump_str=0.28, scale=22.0)
MAT_GUNMETAL = make_metal_material('Gunmetal_Dark', (0.058, 0.062, 0.068, 1.0), rough=0.34, metal=0.94, bump_str=0.10, scale=42.0)
MAT_SOOT = make_metal_material('Muzzle_Soot', (0.015, 0.014, 0.014, 1.0), rough=0.86, metal=0.28, bump_str=0.20, scale=35.0)
MAT_RUST = make_metal_material('Exhaust_Rust', (0.145, 0.058, 0.028, 1.0), rough=0.84, metal=0.45, bump_str=0.34, scale=28.0)
MAT_RUBBER = make_metal_material('RoadWheel_Rubber', (0.028, 0.028, 0.030, 1.0), rough=0.86, metal=0.02, bump_str=0.16, scale=45.0)
MAT_CABLE = make_metal_material('Tow_Cable_Steel', (0.14, 0.144, 0.152, 1.0), rough=0.40, metal=0.92, bump_str=0.38, scale=85.0)
MAT_WOOD = make_metal_material('Tool_Wood_Oak', (0.18, 0.10, 0.050, 1.0), rough=0.75, metal=0.0, bump_str=0.18, scale=16.0)
MAT_GLASS = make_metal_material('Periscope_Glass', (0.015, 0.045, 0.038, 1.0), rough=0.06, metal=0.20, bump_str=0.0)
MAT_DARK_RECESS = make_metal_material('Interior_Shadow', (0.005, 0.005, 0.006, 1.0), rough=0.98, metal=0.0, bump_str=0.0)

MAT_BALKENKREUZ = make_decal_material('Decal_Balkenkreuz', os.path.join(TEX_DIR, 'balkenkreuz.png'))
MAT_NUM_131 = make_decal_material('Decal_131', os.path.join(TEX_DIR, 'turret_131.png'))


# ---------------------------------------------------------------- bmesh helpers (ZERO faceting on cylinders!)
def link_obj(ob, col):
    col.objects.link(ob)
    return ob


def finish_mesh(bm, name, col, mat, bevel=0.0, segs=2, smooth=False, sharp_bevel_only=False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0 and len(bm.edges) > 0:
        if sharp_bevel_only:
            # ONLY bevel sharp edges (> 35 deg) so curved cylinder barrels stay 100% silky smooth!
            edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.62]
        else:
            edges = list(bm.edges)
        if edges:
            try:
                bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segs, affect='EDGES', clamp_overlap=True)
            except Exception:
                pass
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    ob = bpy.data.objects.new(name, me)
    link_obj(ob, col)
    me.materials.append(mat)
    if smooth:
        mod = ob.modifiers.new('WeightedNormal', 'WEIGHTED_NORMAL')
        mod.keep_sharp = False
    return ob


def add_box(name, center, size, col, mat, rot=(0, 0, 0), bevel=0.010, segs=2, smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    ob = finish_mesh(bm, name, col, mat, bevel=bevel, segs=segs, smooth=smooth)
    ob.location = Vector(center)
    ob.rotation_euler = Euler(rot)
    return ob


def add_prism(name, profile_xz, width_y, col, mat, y_center=0.0, bevel=0.012, segs=2, smooth=False):
    bm = bmesh.new()
    y0, y1 = y_center - width_y / 2.0, y_center + width_y / 2.0
    v_r = [bm.verts.new((x, y0, z)) for x, z in profile_xz]
    v_l = [bm.verts.new((x, y1, z)) for x, z in profile_xz]
    bm.faces.new(v_r)
    bm.faces.new(list(reversed(v_l)))
    n = len(profile_xz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v_r[i], v_r[j], v_l[j], v_l[i]))
    return finish_mesh(bm, name, col, mat, bevel=bevel, segs=segs, smooth=smooth, sharp_bevel_only=True)


def add_extrude_xy(name, profile_xy, z0, z1, col, mat, bevel=0.014, segs=2, smooth=True):
    bm = bmesh.new()
    v_bot = [bm.verts.new((x, y, z0)) for x, y in profile_xy]
    v_top = [bm.verts.new((x, y, z1)) for x, y in profile_xy]
    bm.faces.new(list(reversed(v_bot)))
    bm.faces.new(v_top)
    n = len(profile_xy)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v_bot[i], v_bot[j], v_top[j], v_top[i]))
    return finish_mesh(bm, name, col, mat, bevel=bevel, segs=segs, smooth=smooth, sharp_bevel_only=True)


def add_cyl(name, center, r1, r2, length, col, mat, axis='Z', segs=48, rot=(0, 0, 0), bevel=0.005, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=length)
    if axis == 'X':
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'Y'), verts=bm.verts)
    elif axis == 'Y':
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'X'), verts=bm.verts)
    ob = finish_mesh(bm, name, col, mat, bevel=bevel, segs=2, smooth=smooth, sharp_bevel_only=True)
    ob.location = Vector(center)
    ob.rotation_euler = Euler(rot)
    return ob


def add_hollow_tube(name, center, r_out, r_in, length, col, mat, axis='Z', segs=32, rot=(0, 0, 0)):
    """Open-ended hollow cylinder (for smoke grenade launchers, exhaust tips, muzzle rings!)."""
    bm = bmesh.new()
    hl = length / 2.0
    rings = []
    for rad, zz in ((r_out, -hl), (r_out, hl), (r_in, hl), (r_in, -hl)):
        ring = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ring.append(bm.verts.new((rad * math.cos(a), rad * math.sin(a), zz)))
        rings.append(ring)
    for k in range(4):
        kn = (k + 1) % 4
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((rings[k][i], rings[k][j], rings[kn][j], rings[kn][i]))
    if axis == 'X':
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'Y'), verts=bm.verts)
    elif axis == 'Y':
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'X'), verts=bm.verts)
    ob = finish_mesh(bm, name, col, mat, bevel=0.002, segs=1, smooth=True, sharp_bevel_only=True)
    ob.location = Vector(center)
    ob.rotation_euler = Euler(rot)
    return ob


def add_tube_path(name, pts, radius, col, mat, segs=12):
    cd = bpy.data.curves.new(name + '_c', 'CURVE')
    cd.dimensions = '3D'
    cd.bevel_depth = radius
    cd.bevel_resolution = max(2, segs // 3)
    sp = cd.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (p[0], p[1], p[2], 1.0)
    ob = bpy.data.objects.new(name, cd)
    link_obj(ob, col)
    cd.materials.append(mat)
    return ob


def add_decal_quad(name, center, w, h, normal_axis, col, mat, rot_z=0.0):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new('UVMap')
    hw, hh = w / 2.0, h / 2.0
    if normal_axis == '+Y':
        vs = [bm.verts.new((hw, 0, -hh)), bm.verts.new((-hw, 0, -hh)),
              bm.verts.new((-hw, 0, hh)), bm.verts.new((hw, 0, hh))]
    elif normal_axis == '-Y':
        vs = [bm.verts.new((-hw, 0, -hh)), bm.verts.new((hw, 0, -hh)),
              bm.verts.new((hw, 0, hh)), bm.verts.new((-hw, 0, hh))]
    elif normal_axis == '-X':
        vs = [bm.verts.new((0, hw, -hh)), bm.verts.new((0, -hw, -hh)),
              bm.verts.new((0, -hw, hh)), bm.verts.new((0, hw, hh))]
    else:
        vs = [bm.verts.new((-hw, -hh, 0)), bm.verts.new((hw, -hh, 0)),
              bm.verts.new((hw, hh, 0)), bm.verts.new((-hw, hh, 0))]
    f = bm.faces.new(vs)
    for loop, uv in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        loop[uv_layer].uv = uv
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    link_obj(ob, col)
    me.materials.append(mat)
    ob.location = Vector(center)
    ob.rotation_euler = Euler((0, 0, rot_z))
    try:
        ob.visible_shadow = False  # decal never casts a dark box shadow onto armor!
    except AttributeError:
        pass
    return ob


# ========================================================================
# 0. BUILD SCULPTED TRACK LINK MESH FIRST (reused on tracks, nose & turret!)
# ========================================================================
def create_track_link_mesh(name='Tiger_TrackLink_725mm'):
    bm = bmesh.new()
    shoe = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.122, 0.725, 0.036), verts=shoe['verts'])
    for gx in (-0.036, 0.036):
        cl = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(0.025, 0.715, 0.028), verts=cl['verts'])
        bmesh.ops.translate(bm, vec=(gx, 0.0, -0.027), verts=cl['verts'])
    for hy in (-0.065, 0.065):
        hn = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(0.056, 0.026, 0.095), verts=hn['verts'])
        bmesh.ops.translate(bm, vec=(0.0, hy, 0.062), verts=hn['verts'])
    pin = bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.018, radius2=0.018, depth=0.755)
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'X'), verts=pin['verts'])
    bmesh.ops.translate(bm, vec=(0.064, 0.0, 0.0), verts=pin['verts'])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(MAT_TRACK)
    return me


TRACK_LINK_ME = create_track_link_mesh()


# ========================================================================
# 1. HULL (Iconic boxy Tiger I interlocking armor hull)
# ========================================================================
lower_profile = [
    (-2.98, 0.72), (-2.72, 0.47), (2.42, 0.47),
    (3.02, 0.88), (3.02, 1.24), (-3.04, 1.24),
]
add_prism('Hull_Lower_Tub', lower_profile, 2.04, COL_HULL, MAT_ARMOR, bevel=0.015)

upper_profile = [
    (-3.06, 1.22), (2.96, 1.22), (2.38, 1.33),
    (2.26, 1.84), (-3.06, 1.84), (-3.12, 1.26),
]
add_prism('Hull_Upper_Superstructure', upper_profile, 3.16, COL_HULL, MAT_ARMOR, bevel=0.018)

# Protruding side armor ears & heavy towing shackles
for sgn, sd in ((1, 'L'), (-1, 'R')):
    y_ear = sgn * 1.545
    ear_prof = [(-3.26, 1.24), (-3.04, 1.24), (-3.04, 1.72), (-3.24, 1.62)]
    add_prism(f'Hull_Rear_Ear_{sd}', ear_prof, 0.082, COL_HULL, MAT_ARMOR, y_center=y_ear, bevel=0.008)
    f_ear_prof = [(2.88, 0.86), (3.22, 0.96), (3.22, 1.24), (2.88, 1.24)]
    add_prism(f'Hull_Front_Ear_{sd}', f_ear_prof, 0.085, COL_HULL, MAT_ARMOR, y_center=sgn * 0.98, bevel=0.008)
    add_cyl(f'Tow_Pin_Front_{sd}', (3.12, sgn * 0.98, 1.09), 0.036, 0.036, 0.16, COL_DETAIL, MAT_GUNMETAL, axis='Y', segs=20)
    add_box(f'Tow_Shackle_Front_{sd}', (3.22, sgn * 0.98, 1.09), (0.14, 0.11, 0.12), COL_DETAIL, MAT_GUNMETAL, bevel=0.018)
    add_cyl(f'Tow_Pin_Rear_{sd}', (-3.18, y_ear, 1.44), 0.034, 0.034, 0.15, COL_DETAIL, MAT_GUNMETAL, axis='Y', segs=20)

# Interlocking armor plate finger-joints along front nose lip
for k in range(7):
    yk = -1.35 + k * 0.45
    add_box(f'Armor_Interlock_Weld_{k}', (2.98, yk, 1.23), (0.09, 0.22, 0.07), COL_HULL, MAT_ARMOR, bevel=0.006)

# Driver's armored visor (Fahrersehklappe)
add_box('Driver_Visor_Frame', (2.34, 0.62, 1.62), (0.14, 0.56, 0.22), COL_HULL, MAT_CAST, rot=(0, math.radians(-12), 0), bevel=0.012)
add_box('Driver_Visor_Hood', (2.38, 0.62, 1.67), (0.16, 0.48, 0.08), COL_HULL, MAT_CAST, rot=(0, math.radians(8), 0), bevel=0.008)
add_box('Driver_Visor_Slit', (2.39, 0.62, 1.60), (0.06, 0.38, 0.045), COL_HULL, MAT_GLASS, bevel=0.003)
for bx in (-0.21, 0.21):
    add_cyl(f'Visor_Bolt_{bx:.2f}', (2.39, 0.62 + bx, 1.62), 0.022, 0.022, 0.05, COL_HULL, MAT_GUNMETAL, axis='X', segs=8)

# Bow MG 34 Kugelblende 80 ball mount
add_cyl('MG_Mount_Ring', (2.33, -0.62, 1.60), 0.165, 0.145, 0.10, COL_HULL, MAT_CAST, axis='X', segs=40, bevel=0.008)
bm_ball = bmesh.new()
bmesh.ops.create_uvsphere(bm_ball, u_segments=28, v_segments=18, radius=0.105)
ob_ball = finish_mesh(bm_ball, 'MG_Kugelblende_Ball', COL_HULL, MAT_GUNMETAL, smooth=True)
ob_ball.location = Vector((2.37, -0.62, 1.60))
add_cyl('Bow_MG34_Shroud', (2.56, -0.62, 1.60), 0.028, 0.025, 0.36, COL_HULL, MAT_GUNMETAL, axis='X', segs=24, bevel=0.003)
add_hollow_tube('Bow_MG34_FlashHider', (2.76, -0.62, 1.60), 0.024, 0.014, 0.075, COL_HULL, MAT_SOOT, axis='X', segs=20)

# Driver's & Radio Operator's roof hatches + periscopes
for sgn, nm in ((1, 'Driver'), (-1, 'RadioOp')):
    hy = sgn * 0.68
    add_cyl(f'{nm}_Hatch_Rim', (1.76, hy, 1.855), 0.31, 0.29, 0.045, COL_HULL, MAT_ARMOR, segs=36, bevel=0.006)
    add_cyl(f'{nm}_Hatch_Lid', (1.76, hy, 1.885), 0.265, 0.255, 0.035, COL_HULL, MAT_ARMOR, segs=36, bevel=0.005)
    add_box(f'{nm}_Hatch_Hinge', (1.52, hy + sgn * 0.22, 1.87), (0.14, 0.08, 0.05), COL_HULL, MAT_GUNMETAL, bevel=0.005)
    add_box(f'{nm}_Periscope', (2.06, hy, 1.89), (0.12, 0.16, 0.09), COL_HULL, MAT_ARMOR, bevel=0.008)
    add_box(f'{nm}_Periscope_Glass', (2.11, hy, 1.895), (0.03, 0.11, 0.035), COL_HULL, MAT_GLASS, bevel=0.002)

# Front Bosch Headlights
for sgn, sd in ((1, 'L'), (-1, 'R')):
    add_box(f'Headlight_Bracket_{sd}', (2.34, sgn * 1.18, 1.84), (0.12, 0.05, 0.14), COL_DETAIL, MAT_ARMOR, bevel=0.005)
    add_cyl(f'Headlight_Body_{sd}', (2.38, sgn * 1.18, 1.94), 0.085, 0.070, 0.14, COL_DETAIL, MAT_ARMOR, axis='X', segs=32, bevel=0.006)
    add_cyl(f'Headlight_BlackoutCap_{sd}', (2.455, sgn * 1.18, 1.94), 0.082, 0.075, 0.03, COL_DETAIL, MAT_GUNMETAL, axis='X', segs=32, bevel=0.004)
    add_box(f'Headlight_Slit_{sd}', (2.472, sgn * 1.18, 1.94), (0.015, 0.095, 0.022), COL_DETAIL, MAT_GLASS, bevel=0.002)

# Fenders & 5-segment armored side skirts (Schürzen)
for sgn, sd in ((1, 'L'), (-1, 'R')):
    mf_prof = [(2.94, 1.24), (3.44, 1.24), (3.62, 1.00), (3.55, 0.96), (3.38, 1.19), (2.94, 1.19)]
    add_prism(f'Fender_Front_{sd}', mf_prof, 0.72, COL_HULL, MAT_ARMOR, y_center=sgn * 1.46, bevel=0.006)
    rf_prof = [(-3.04, 1.24), (-3.42, 1.18), (-3.50, 0.96), (-3.44, 0.94), (-3.36, 1.14), (-3.04, 1.19)]
    add_prism(f'Fender_Rear_{sd}', rf_prof, 0.70, COL_HULL, MAT_ARMOR, y_center=sgn * 1.46, bevel=0.006)
    for seg_i in range(5):
        sx = -2.42 + seg_i * 1.18
        tilt_x = math.radians((-18 if not (sd == 'R' and seg_i == 4) else -23) * sgn)
        add_box(f'SideSkirt_{sd}_{seg_i}', (sx, sgn * 1.72, 1.18), (1.14, 0.038, 0.24),
                COL_HULL, MAT_ARMOR, rot=(tilt_x, 0, 0), bevel=0.004)
        add_box(f'Skirt_Hinge_{sd}_{seg_i}', (sx, sgn * 1.59, 1.26), (0.16, 0.12, 0.05), COL_HULL, MAT_ARMOR, bevel=0.004)

# Rear Engine Deck (4 recessed cooling louver grilles + Maybach HL230 access hatch)
add_box('Engine_Hatch_Center', (-2.05, 0.0, 1.875), (1.42, 0.96, 0.065), COL_HULL, MAT_ARMOR, bevel=0.010)
add_box('Engine_Hatch_Handle_F', (-1.48, 0.0, 1.915), (0.04, 0.24, 0.035), COL_HULL, MAT_GUNMETAL, bevel=0.004)
add_box('Engine_Hatch_Handle_R', (-2.62, 0.0, 1.915), (0.04, 0.24, 0.035), COL_HULL, MAT_GUNMETAL, bevel=0.004)
for sgn, sd in ((1, 'L'), (-1, 'R')):
    add_box(f'Radiator_Recess_{sd}', (-1.68, sgn * 1.02, 1.845), (0.86, 0.72, 0.035), COL_HULL, MAT_DARK_RECESS, bevel=0.003)
    add_box(f'Radiator_Rim_{sd}', (-1.68, sgn * 1.02, 1.858), (0.90, 0.76, 0.025), COL_HULL, MAT_ARMOR, bevel=0.004)
    for li in range(8):
        lx = -2.04 + li * 0.102
        add_box(f'Radiator_Louver_{sd}_{li}', (lx, sgn * 1.02, 1.868), (0.045, 0.68, 0.035),
                COL_HULL, MAT_ARMOR, rot=(0, math.radians(28), 0), bevel=0.003)
    add_cyl(f'Fan_Recess_{sd}', (-2.55, sgn * 1.02, 1.848), 0.35, 0.35, 0.03, COL_HULL, MAT_DARK_RECESS, segs=36, bevel=0.002)
    add_cyl(f'Fan_Ring_{sd}', (-2.55, sgn * 1.02, 1.868), 0.39, 0.37, 0.04, COL_HULL, MAT_ARMOR, segs=36, bevel=0.005)
    add_cyl(f'Fan_Hole_{sd}', (-2.55, sgn * 1.02, 1.872), 0.31, 0.31, 0.045, COL_HULL, MAT_DARK_RECESS, segs=32, bevel=0.002)
    for fi in range(6):
        fx = -2.80 + fi * 0.10
        add_box(f'Fan_Slat_{sd}_{fi}', (fx, sgn * 1.02, 1.882), (0.038, 0.56, 0.028),
                COL_HULL, MAT_ARMOR, rot=(0, math.radians(-24), 0), bevel=0.002)

# Twin Rear Exhaust Stacks with Shrouds, Hollow Soot Tips & Feifel Air Cleaners!
for sgn, sd in ((1, 'L'), (-1, 'R')):
    ey = sgn * 0.44
    add_cyl(f'Exhaust_Shroud_{sd}', (-3.22, ey, 1.44), 0.165, 0.155, 0.86, COL_DETAIL, MAT_CAST, segs=32, bevel=0.008)
    # Recessed heat-vent slots on shroud back
    for vi in range(4):
        add_box(f'Shroud_Vent_{sd}_{vi}', (-3.37, ey, 1.24 + vi * 0.14), (0.03, 0.14, 0.03), COL_DETAIL, MAT_DARK_RECESS, bevel=0.002)
    add_cyl(f'Exhaust_Pipe_{sd}', (-3.22, ey, 1.72), 0.092, 0.088, 0.62, COL_DETAIL, MAT_RUST, segs=32, bevel=0.004)
    add_hollow_tube(f'Exhaust_Tip_{sd}', (-3.26, ey, 2.02), 0.074, 0.056, 0.14, COL_DETAIL, MAT_SOOT, rot=(0, math.radians(-35), 0), segs=24)
    fy = sgn * 1.08
    add_cyl(f'Feifel_Canister_{sd}', (-3.24, fy, 1.56), 0.145, 0.145, 0.54, COL_DETAIL, MAT_ARMOR, segs=32, bevel=0.008)
    add_cyl(f'Feifel_Cap_{sd}', (-3.24, fy, 1.85), 0.16, 0.12, 0.09, COL_DETAIL, MAT_ARMOR, segs=32, bevel=0.005)
    add_tube_path(f'Feifel_Hose_{sd}', [
        (-3.24, fy, 1.86), (-3.18, fy * 0.92, 1.96), (-2.95, fy * 0.78, 1.92), (-2.75, fy * 0.68, 1.84)
    ], 0.042, COL_DETAIL, MAT_RUBBER, segs=12)

# 2m Stabantenne (radio whip antenna on right rear deck!)
add_cyl('Antenna_Base', (-2.88, -1.42, 1.90), 0.048, 0.038, 0.12, COL_DETAIL, MAT_RUBBER, segs=18)
add_cyl('Antenna_Whip', (-2.92, -1.42, 2.92), 0.012, 0.004, 1.96, COL_DETAIL, MAT_GUNMETAL, rot=(0, math.radians(-3), 0), segs=12, bevel=0.0)

# Rear 15-ton Jack + Wooden Block + Tow Cables + Pioneer Tools
add_box('Rear_Jack_Body', (-3.18, 0.0, 0.94), (0.14, 0.78, 0.14), COL_DETAIL, MAT_GUNMETAL, bevel=0.008)
add_cyl('Rear_Jack_Crank', (-3.24, 0.44, 0.94), 0.025, 0.025, 0.18, COL_DETAIL, MAT_GUNMETAL, axis='Y', segs=14)
add_box('Rear_Jack_Block', (-3.16, -0.92, 0.98), (0.14, 0.34, 0.20), COL_DETAIL, MAT_WOOD, bevel=0.008)

for sgn, sd in ((1, 'L'), (-1, 'R')):
    yc = sgn * 1.44
    add_tube_path(f'Tow_Cable_{sd}', [
        (2.40, yc, 1.865), (1.80, yc + sgn * 0.03, 1.865), (0.60, yc - sgn * 0.02, 1.865),
        (-0.80, yc + sgn * 0.02, 1.865), (-2.15, yc, 1.865), (-2.75, yc - sgn * 0.08, 1.865),
    ], 0.022, COL_DETAIL, MAT_CABLE, segs=12)
    add_cyl(f'Cable_Eye_F_{sd}', (2.52, yc, 1.865), 0.075, 0.075, 0.032, COL_DETAIL, MAT_GUNMETAL, segs=24, bevel=0.004)
    add_cyl(f'Cable_Eye_R_{sd}', (-2.84, yc - sgn * 0.10, 1.865), 0.075, 0.075, 0.032, COL_DETAIL, MAT_GUNMETAL, segs=24, bevel=0.004)

add_cyl('Shovel_Handle', (1.12, 1.32, 1.88), 0.020, 0.020, 0.85, COL_DETAIL, MAT_WOOD, axis='X', segs=16)
add_box('Shovel_Blade', (1.62, 1.32, 1.875), (0.24, 0.18, 0.025), COL_DETAIL, MAT_GUNMETAL, bevel=0.004)
add_cyl('Fire_Extinguisher', (-1.08, -1.36, 1.91), 0.068, 0.068, 0.44, COL_DETAIL, MAT_ARMOR, axis='X', segs=24, bevel=0.006)

# ACTUAL SCULPTED SPARE TRACK LINKS pinned across the lower front nose!
add_box('Front_Spare_Track_Bar', (3.08, 0.0, 1.07), (0.05, 1.72, 0.05), COL_DETAIL, MAT_GUNMETAL, bevel=0.005)
for sp_i in range(7):
    sy = -0.66 + sp_i * 0.22
    ob_sp = bpy.data.objects.new(f'Front_Spare_Link_{sp_i}', TRACK_LINK_ME)
    link_obj(ob_sp, COL_DETAIL)
    ob_sp.location = Vector((3.08, sy, 1.04))
    # Rotate so wide cleats face forward along the sloped lower glacis!
    ob_sp.rotation_euler = Euler((math.radians(90), math.radians(66), math.radians(90)))
    ob_sp.scale = Vector((1.2, 0.36, 1.0))


# ========================================================================
# 2. ICONIC HORSESHOE TURRET & 8.8 CM KwK 36 L/56 MAIN GUN
# ========================================================================
TURRET_PIVOT = bpy.data.objects.new('Turret_Pivot', None)
link_obj(TURRET_PIVOT, COL_TURRET)
TURRET_PIVOT.location = Vector((0.08, 0.0, 1.85))
TURRET_PIVOT.rotation_euler = Euler((0.0, 0.0, math.radians(12.0)))


def parent_to_turret(ob):
    ob.parent = TURRET_PIVOT
    return ob


parent_to_turret(add_cyl('Turret_Ring_Collar', (0.0, 0.0, 0.03), 1.06, 1.04, 0.07, COL_TURRET, MAT_GUNMETAL, segs=64, bevel=0.005))

# Smooth high-resolution continuous horseshoe turret shell (NO stair-stepped roof!)
turret_xy = [
    (1.16, -0.78),
    (1.16, 0.78),
    (0.66, 1.18),
    (-0.28, 1.24),
]
for k in range(1, 32):
    ang = math.radians(90.0 + 180.0 * k / 32.0)
    turret_xy.append((-0.34 + 1.18 * math.cos(ang), 1.22 * math.sin(ang)))
turret_xy.extend([(-0.28, -1.24), (0.66, -1.18)])

parent_to_turret(add_extrude_xy('Turret_Main_Shell', turret_xy, 0.05, 0.83, COL_TURRET, MAT_ARMOR, bevel=0.020, segs=3, smooth=True))

# 3 forged armored turret lifting lugs around roof perimeter
for lx, ly in ((0.76, 0.96), (0.76, -0.96), (-1.28, 0.0)):
    parent_to_turret(add_box(f'Turret_LiftLug_{lx:.1f}_{ly:.1f}', (lx, ly, 0.855), (0.09, 0.045, 0.075), COL_TURRET, MAT_CAST, bevel=0.006))

# Heavy cast Walzenblende gun mantlet
mantlet_prof = [
    (1.06, 0.14), (1.36, 0.18), (1.42, 0.34), (1.44, 0.56), (1.36, 0.72), (1.06, 0.76)
]
parent_to_turret(add_prism('Turret_Gun_Mantlet', mantlet_prof, 1.48, COL_TURRET, MAT_CAST, y_center=0.0, bevel=0.022, segs=3, smooth=True))
parent_to_turret(add_box('Mantlet_Center_Step', (1.43, 0.0, 0.45), (0.14, 1.40, 0.24), COL_TURRET, MAT_CAST, bevel=0.022, segs=3, smooth=True))

# Recessed T.Z.F. 9b binocular sight apertures (flush armored ring + deep dark hole!)
for sy in (0.34, 0.46):
    parent_to_turret(add_hollow_tube(f'Sight_Ring_{sy:.2f}', (1.505, sy, 0.47), 0.036, 0.024, 0.03, COL_TURRET, MAT_CAST, axis='X', segs=24))
    parent_to_turret(add_cyl(f'Sight_Hole_{sy:.2f}', (1.495, sy, 0.47), 0.023, 0.023, 0.02, COL_TURRET, MAT_DARK_RECESS, axis='X', segs=20, bevel=0.0))

# Coaxial MG 34 armored port + hollow barrel tip
parent_to_turret(add_cyl('Coax_MG_Port', (1.49, -0.38, 0.46), 0.042, 0.038, 0.08, COL_TURRET, MAT_GUNMETAL, axis='X', segs=24))
parent_to_turret(add_hollow_tube('Coax_MG_Tip', (1.56, -0.38, 0.46), 0.017, 0.010, 0.10, COL_TURRET, MAT_SOOT, axis='X', segs=18))

# --- SILKY 64-SEGMENT 8.8 cm KwK 36 L/56 MAIN CANNON ---
parent_to_turret(add_cyl('Gun_Recoil_Sleeve', (1.84, 0.0, 0.45), 0.165, 0.142, 0.86, COL_GUN, MAT_ARMOR, axis='X', segs=64, bevel=0.010))
parent_to_turret(add_cyl('Gun_Sleeve_Collar', (2.28, 0.0, 0.45), 0.155, 0.125, 0.12, COL_GUN, MAT_CAST, axis='X', segs=64, bevel=0.008))
parent_to_turret(add_cyl('Gun_Barrel_Rear', (3.12, 0.0, 0.45), 0.112, 0.095, 1.62, COL_GUN, MAT_ARMOR, axis='X', segs=64, bevel=0.004))
parent_to_turret(add_cyl('Gun_Barrel_Step', (3.94, 0.0, 0.45), 0.100, 0.086, 0.10, COL_GUN, MAT_ARMOR, axis='X', segs=64, bevel=0.004))
parent_to_turret(add_cyl('Gun_Barrel_Front', (5.04, 0.0, 0.45), 0.084, 0.068, 2.14, COL_GUN, MAT_ARMOR, axis='X', segs=64, bevel=0.004))
parent_to_turret(add_cyl('Gun_Muzzle_Collar', (6.15, 0.0, 0.45), 0.088, 0.088, 0.10, COL_GUN, MAT_GUNMETAL, axis='X', segs=48, bevel=0.005))

# Iconic Double-Baffle Muzzle Brake (Mündungsbremse) with hollow bore & blast chambers!
parent_to_turret(add_cyl('Muzzle_Brake_Rear', (6.27, 0.0, 0.45), 0.132, 0.132, 0.11, COL_GUN, MAT_SOOT, axis='X', segs=48, bevel=0.010))
parent_to_turret(add_cyl('Muzzle_Brake_Mid', (6.44, 0.0, 0.45), 0.134, 0.134, 0.095, COL_GUN, MAT_SOOT, axis='X', segs=48, bevel=0.010))
parent_to_turret(add_hollow_tube('Muzzle_Brake_Front', (6.61, 0.0, 0.45), 0.130, 0.052, 0.115, COL_GUN, MAT_SOOT, axis='X', segs=48))
parent_to_turret(add_cyl('Muzzle_Brake_Core', (6.44, 0.0, 0.45), 0.080, 0.080, 0.44, COL_GUN, MAT_SOOT, axis='X', segs=36, bevel=0.004))
parent_to_turret(add_box('Muzzle_Port_1', (6.36, 0.0, 0.45), (0.088, 0.255, 0.132), COL_GUN, MAT_DARK_RECESS, bevel=0.006))
parent_to_turret(add_box('Muzzle_Port_2', (6.53, 0.0, 0.45), (0.088, 0.255, 0.132), COL_GUN, MAT_DARK_RECESS, bevel=0.006))

# Commander's Drum Cupola (64-segment smooth cast drum + 5 vision slits + hatch!)
parent_to_turret(add_cyl('Commander_Cupola_Drum', (-0.52, 0.56, 0.99), 0.38, 0.36, 0.32, COL_TURRET, MAT_CAST, segs=64, bevel=0.008))
parent_to_turret(add_cyl('Commander_Cupola_Rim', (-0.52, 0.56, 1.155), 0.405, 0.395, 0.045, COL_TURRET, MAT_CAST, segs=64, bevel=0.006))
parent_to_turret(add_cyl('Commander_Cupola_Hatch', (-0.52, 0.56, 1.19), 0.335, 0.325, 0.04, COL_TURRET, MAT_ARMOR, segs=48, bevel=0.006))
for vi in range(5):
    ang = math.radians(-120 + vi * 60)
    vx = -0.52 + 0.365 * math.cos(ang)
    vy = 0.56 + 0.365 * math.sin(ang)
    parent_to_turret(add_box(f'Cupola_Visor_{vi}', (vx, vy, 1.03), (0.05, 0.15, 0.072),
                             COL_TURRET, MAT_CAST, rot=(0, 0, ang), bevel=0.005))
    parent_to_turret(add_box(f'Cupola_Glass_{vi}', (vx + 0.016 * math.cos(ang), vy + 0.016 * math.sin(ang), 1.03),
                             (0.025, 0.11, 0.028), COL_TURRET, MAT_GLASS, rot=(0, 0, ang), bevel=0.002))
parent_to_turret(add_box('Cupola_Hinge', (-0.88, 0.72, 1.155), (0.14, 0.10, 0.08), COL_TURRET, MAT_GUNMETAL, bevel=0.005))

# Loader's Hatch + Ventilator Dome
parent_to_turret(add_cyl('Loader_Hatch_Rim', (0.08, -0.56, 0.855), 0.32, 0.30, 0.045, COL_TURRET, MAT_ARMOR, segs=48, bevel=0.006))
parent_to_turret(add_cyl('Loader_Hatch_Lid', (0.08, -0.56, 0.888), 0.275, 0.265, 0.036, COL_TURRET, MAT_ARMOR, segs=48, bevel=0.005))
parent_to_turret(add_box('Loader_Hatch_Hinge', (-0.18, -0.72, 0.875), (0.14, 0.08, 0.05), COL_TURRET, MAT_GUNMETAL, bevel=0.004))
parent_to_turret(add_cyl('Turret_Ventilator', (0.64, 0.0, 0.865), 0.15, 0.11, 0.075, COL_TURRET, MAT_CAST, segs=36, bevel=0.008))

# Rear Turret Stowage Bin (Rommelkiste) with rear "131" decal!
bin_xy = [(-1.42, -0.68), (-1.42, 0.68), (-1.84, 0.56), (-1.84, -0.56)]
parent_to_turret(add_extrude_xy('Turret_Rommelkiste', bin_xy, 0.20, 0.72, COL_TURRET, MAT_ARMOR, bevel=0.012, segs=2, smooth=False))
parent_to_turret(add_extrude_xy('Rommelkiste_Lid', [(x * 1.01, y * 1.02) for x, y in bin_xy], 0.71, 0.75, COL_TURRET, MAT_ARMOR, bevel=0.008, smooth=False))
for ly in (-0.36, 0.36):
    parent_to_turret(add_box(f'Rommelkiste_Latch_{ly:.2f}', (-1.855, ly, 0.62), (0.035, 0.06, 0.12), COL_TURRET, MAT_GUNMETAL, bevel=0.003))
parent_to_turret(add_decal_quad('Decal_Bin_131', (-1.852, 0.0, 0.44), 0.56, 0.28, '-X', COL_TURRET, MAT_NUM_131))

# Circular Escape Hatch on right-rear turret wall
parent_to_turret(add_cyl('Turret_Escape_Hatch', (-0.98, -1.04, 0.42), 0.28, 0.26, 0.08,
                         COL_TURRET, MAT_ARMOR, axis='Y', rot=(0, 0, math.radians(-32)), segs=40, bevel=0.008))

# Hollow Triple Smoke Grenade Dischargers (positioned cleanly at top-front turret cheek!)
for sgn, sd in ((1, 'L'), (-1, 'R')):
    parent_to_turret(add_box(f'Smoke_Mount_{sd}', (1.03, sgn * 0.94, 0.68), (0.20, 0.07, 0.08),
                             COL_TURRET, MAT_ARMOR, rot=(0, 0, math.radians(-38 * sgn)), bevel=0.004))
    for ti in range(3):
        tx = 0.96 + ti * 0.075
        ty = sgn * (1.05 - ti * 0.052)
        yaw = math.radians((-28 + ti * 14) * sgn)
        parent_to_turret(add_hollow_tube(f'Smoke_Tube_{sd}_{ti}', (tx, ty, 0.76), 0.044, 0.034, 0.22,
                                         COL_TURRET, MAT_GUNMETAL, rot=(0, math.radians(46), yaw), segs=24))

# ACTUAL SCULPTED SPARE TRACK LINKS hung vertically on BOTH turret flanks (5 per side!)
for sgn, sd in ((1, 'L'), (-1, 'R')):
    for k in range(5):
        tx = 0.20 - k * 0.20
        ty = sgn * (1.265 if tx < 0.0 else (1.265 - tx * 0.08))
        ob_tl = bpy.data.objects.new(f'Turret_SpareTrack_{sd}_{k}', TRACK_LINK_ME)
        link_obj(ob_tl, COL_TURRET)
        ob_tl.parent = TURRET_PIVOT
        ob_tl.location = Vector((tx, ty, 0.45))
        # Orient link vertically with cleats facing outward!
        ob_tl.rotation_euler = Euler((math.radians(90 * sgn), 0.0, 0.0))
        ob_tl.scale = Vector((1.22, 0.86, 1.0))
        parent_to_turret(add_cyl(f'Turret_TrackHook_{sd}_{k}', (tx, ty + sgn * 0.025, 0.77), 0.016, 0.016, 0.14,
                                 COL_TURRET, MAT_GUNMETAL, axis='X', segs=12))

# Crisp Historical Decals: "131" cleanly positioned on the flat mid-front cheek (zero overlap!) + Hull Balkenkreuz
parent_to_turret(add_decal_quad('Decal_Turret_131_L', (0.76, 1.115, 0.43), 0.62, 0.31, '+Y', COL_TURRET, MAT_NUM_131, rot_z=math.radians(-38.6)))
parent_to_turret(add_decal_quad('Decal_Turret_131_R', (0.76, -1.115, 0.43), 0.62, 0.31, '-Y', COL_TURRET, MAT_NUM_131, rot_z=math.radians(38.6)))
add_decal_quad('Decal_Balkenkreuz_L', (0.15, 1.586, 1.54), 0.42, 0.42, '+Y', COL_HULL, MAT_BALKENKREUZ)
add_decal_quad('Decal_Balkenkreuz_R', (0.15, -1.586, 1.54), 0.42, 0.42, '-Y', COL_HULL, MAT_BALKENKREUZ)


# ========================================================================
# 3. RUNNING GEAR: DETAILED BOLTED ROAD WHEELS & ARMOR-PAINTED SPROCKET!
# ========================================================================
def create_road_wheel_mesh(name, r_outer=0.40, width=0.115):
    """High-detail 800mm Tiger I dished road wheel with 12 raised lug bolts & rubber tire band."""
    bm_steel = bmesh.new()
    r_rim = r_outer * 0.855
    hw = width / 2.0
    prof = [
        (0.055, -hw * 0.62), (r_rim * 0.48, -hw * 0.40), (r_rim * 0.80, -hw * 0.88),
        (r_rim, -hw * 0.92), (r_rim, hw * 0.92),
        (r_rim * 0.80, hw * 0.88), (r_rim * 0.48, hw * 0.40), (0.055, hw * 0.62),
    ]
    segs = 48
    rings = []
    for rad, yy in prof:
        ring = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ring.append(bm_steel.verts.new((rad * math.cos(a), yy, rad * math.sin(a))))
        rings.append(ring)
    for k in range(len(rings) - 1):
        for i in range(segs):
            j = (i + 1) % segs
            bm_steel.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))
    bm_steel.faces.new(list(reversed(rings[0])))
    bm_steel.faces.new(rings[-1])

    # Add 12 crisp hex lug bolts on BOTH sides of the dished steel rim!
    for y_side in (-hw * 0.66, hw * 0.66):
        for bi in range(12):
            ang = 2 * math.pi * bi / 12
            bx, bz = 0.255 * math.cos(ang), 0.255 * math.sin(ang)
            bolt = bmesh.ops.create_cone(bm_steel, cap_ends=True, segments=6, radius1=0.015, radius2=0.014, depth=0.022)
            bmesh.ops.rotate(bm_steel, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'X'), verts=bolt['verts'])
            bmesh.ops.translate(bm_steel, vec=(bx, y_side, bz), verts=bolt['verts'])

    bmesh.ops.recalc_face_normals(bm_steel, faces=bm_steel.faces)
    me_steel = bpy.data.meshes.new(name + '_Steel')
    bm_steel.to_mesh(me_steel)
    bm_steel.free()
    for p in me_steel.polygons:
        p.use_smooth = True
    me_steel.materials.append(MAT_ARMOR)

    bm_rub = bmesh.new()
    prof_r = [(r_rim * 0.98, -hw), (r_outer, -hw * 0.92), (r_outer, hw * 0.92), (r_rim * 0.98, hw)]
    rings_r = []
    for rad, yy in prof_r:
        ring = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ring.append(bm_rub.verts.new((rad * math.cos(a), yy, rad * math.sin(a))))
        rings_r.append(ring)
    for k in range(len(rings_r)):
        kn = (k + 1) % len(rings_r)
        for i in range(segs):
            j = (i + 1) % segs
            bm_rub.faces.new((rings_r[k][i], rings_r[k][j], rings_r[kn][j], rings_r[kn][i]))
    bmesh.ops.recalc_face_normals(bm_rub, faces=bm_rub.faces)
    me_rub = bpy.data.meshes.new(name + '_Rubber')
    bm_rub.to_mesh(me_rub)
    bm_rub.free()
    for p in me_rub.polygons:
        p.use_smooth = True
    me_rub.materials.append(MAT_RUBBER)
    return me_steel, me_rub


WHEEL_STEEL_ME, WHEEL_RUBBER_ME = create_road_wheel_mesh('Tiger_RoadWheel_800mm')


def create_sprocket_meshes():
    """Realistic Tiger I drive sprocket: Dunkelgelb bolted armored hub + bare steel toothed gear rings!"""
    # 1. Bare gunmetal dual toothed rings
    bm_t = bmesh.new()
    n_teeth = 20
    r_base, r_tip = 0.355, 0.435
    for y_off in (-0.23, 0.23):
        res = bmesh.ops.create_cone(bm_t, cap_ends=True, segments=48, radius1=r_base, radius2=r_base, depth=0.055)
        bmesh.ops.rotate(bm_t, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'X'), verts=res['verts'])
        bmesh.ops.translate(bm_t, vec=(0, y_off, 0), verts=res['verts'])
        for ti in range(n_teeth):
            ang = 2 * math.pi * ti / n_teeth
            r_mid = (r_base + r_tip) * 0.5
            tooth = bmesh.ops.create_cube(bm_t, size=1.0)
            bmesh.ops.scale(bm_t, vec=(0.088, 0.048, 0.052), verts=tooth['verts'])
            bmesh.ops.rotate(bm_t, cent=(0, 0, 0), matrix=Matrix.Rotation(ang, 3, 'Y'), verts=tooth['verts'])
            bmesh.ops.translate(bm_t, vec=(r_mid * math.cos(ang), y_off, r_mid * math.sin(ang)), verts=tooth['verts'])
    bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
    me_teeth = bpy.data.meshes.new('Tiger_Sprocket_Teeth')
    bm_t.to_mesh(me_teeth)
    bm_t.free()
    for p in me_teeth.polygons:
        p.use_smooth = True
    me_teeth.materials.append(MAT_GUNMETAL)

    # 2. Dunkelgelb-painted cast armored hub drum + flat-domed 12-bolt cap!
    bm_h = bmesh.new()
    drum = bmesh.ops.create_cone(bm_h, cap_ends=True, segments=48, radius1=0.28, radius2=0.24, depth=0.58)
    bmesh.ops.rotate(bm_h, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'X'), verts=drum['verts'])
    for y_cap in (-0.31, 0.31):
        cap = bmesh.ops.create_cone(bm_h, cap_ends=True, segments=36, radius1=0.19, radius2=0.16, depth=0.06)
        bmesh.ops.rotate(bm_h, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'X'), verts=cap['verts'])
        bmesh.ops.translate(bm_h, vec=(0, y_cap, 0), verts=cap['verts'])
        for bi in range(10):
            ang = 2 * math.pi * bi / 10
            bolt = bmesh.ops.create_cone(bm_h, cap_ends=True, segments=6, radius1=0.016, radius2=0.015, depth=0.03)
            bmesh.ops.rotate(bm_h, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'X'), verts=bolt['verts'])
            bmesh.ops.translate(bm_h, vec=(0.215 * math.cos(ang), y_cap * 0.92, 0.215 * math.sin(ang)), verts=bolt['verts'])
    bmesh.ops.recalc_face_normals(bm_h, faces=bm_h.faces)
    me_hub = bpy.data.meshes.new('Tiger_Sprocket_Hub')
    bm_h.to_mesh(me_hub)
    bm_h.free()
    for p in me_hub.polygons:
        p.use_smooth = True
    me_hub.materials.append(MAT_CAST)
    return me_teeth, me_hub


SPROCKET_TEETH_ME, SPROCKET_HUB_ME = create_sprocket_meshes()

SPROCKET_POS = (2.68, 0.72)
IDLER_POS = (-2.68, 0.70)
WHEEL_Z = 0.455
AXLE_XS = [-2.12 + i * 0.605 for i in range(8)]

for sgn, sd in ((1, 'L'), (-1, 'R')):
    y_track = sgn * 1.42

    for suffix, me in (('Teeth', SPROCKET_TEETH_ME), ('Hub', SPROCKET_HUB_ME)):
        ob_sp = bpy.data.objects.new(f'Drive_Sprocket_{suffix}_{sd}', me)
        link_obj(ob_sp, COL_GEAR)
        ob_sp.location = Vector((SPROCKET_POS[0], y_track, SPROCKET_POS[1]))
    add_cyl(f'Final_Drive_Housing_{sd}', (SPROCKET_POS[0], sgn * 1.08, SPROCKET_POS[1]),
            0.24, 0.21, 0.34, COL_GEAR, MAT_CAST, axis='Y', segs=32, bevel=0.008)

    for dy_id in (-0.15, 0.15):
        add_cyl(f'Idler_Wheel_{sd}_{dy_id:+.2f}', (IDLER_POS[0], y_track + dy_id, IDLER_POS[1]),
                0.35, 0.34, 0.09, COL_GEAR, MAT_ARMOR, axis='Y', segs=40, bevel=0.010)
    add_cyl(f'Idler_Hub_{sd}', (IDLER_POS[0], y_track, IDLER_POS[1]),
            0.14, 0.14, 0.42, COL_GEAR, MAT_CAST, axis='Y', segs=24, bevel=0.008)

    for idx, ax in enumerate(AXLE_XS):
        y_offsets = [-0.265, 0.02, 0.265] if idx % 2 == 0 else [-0.145, 0.145]
        add_cyl(f'Axle_Stub_{sd}_{idx}', (ax, sgn * 1.24, WHEEL_Z), 0.075, 0.075, 0.68, COL_GEAR, MAT_GUNMETAL, axis='Y', segs=16)
        for wi, dy in enumerate(y_offsets):
            wy = y_track + sgn * dy
            ob_w = bpy.data.objects.new(f'RoadWheel_{sd}_{idx}_{wi}', WHEEL_STEEL_ME)
            link_obj(ob_w, COL_GEAR)
            ob_w.location = Vector((ax, wy, WHEEL_Z))
            ob_r = bpy.data.objects.new(f'RoadTire_{sd}_{idx}_{wi}', WHEEL_RUBBER_ME)
            link_obj(ob_r, COL_GEAR)
            ob_r.location = Vector((ax, wy, WHEEL_Z))
        if idx % 2 == 0:
            add_cyl(f'HubCap_{sd}_{idx}', (ax, y_track + sgn * 0.325, WHEEL_Z), 0.102, 0.082, 0.068,
                    COL_GEAR, MAT_CAST, axis='Y', segs=24, bevel=0.006)
            add_cyl(f'HubCap_Bolt_{sd}_{idx}', (ax, y_track + sgn * 0.365, WHEEL_Z), 0.032, 0.028, 0.025,
                    COL_GEAR, MAT_GUNMETAL, axis='Y', segs=6, bevel=0.002)


# ========================================================================
# 4. CONTINUOUS 96-LINK 725 MM COMBAT TRACKS WITH SAG
# ========================================================================
def sample_track_loop():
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
    total_len = cum[-1]
    n_links = 96
    step = total_len / n_links
    out = []
    for li in range(n_links):
        d = li * step
        idx = 0
        while idx < len(pts) - 1 and cum[idx + 1] < d:
            idx += 1
        seg_l = max(1e-6, cum[idx + 1] - cum[idx])
        frac = (d - cum[idx]) / seg_l
        p0, p1 = pts[idx], pts[(idx + 1) % len(pts)]
        x = p0[0] + (p1[0] - p0[0]) * frac
        z = p0[1] + (p1[1] - p0[1]) * frac
        ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        out.append((x, z, ang))
    return out


TRACK_SAMPLES = sample_track_loop()
for sgn, sd in ((1, 'L'), (-1, 'R')):
    y_track = sgn * 1.42
    for li, (tx, tz, tang) in enumerate(TRACK_SAMPLES):
        ob_lk = bpy.data.objects.new(f'TrackLink_{sd}_{li:02d}', TRACK_LINK_ME)
        link_obj(ob_lk, COL_TRACKS)
        ob_lk.location = Vector((tx, y_track, tz))
        ob_lk.rotation_euler = Euler((0.0, -tang, 0.0))


# ========================================================================
# 5. CYCLES METAL GPU STUDIO PRESENTATION & LIGHTING
# ========================================================================
m_fl, nt_fl, bsdf_fl, _ = new_mat('Studio_Concrete_Floor')
geom_fl = nt_fl.nodes.new('ShaderNodeNewGeometry')
n_fl = nt_fl.nodes.new('ShaderNodeTexNoise')
n_fl.inputs['Scale'].default_value = 1.4
n_fl.inputs['Detail'].default_value = 10.0
n_fl.inputs['Roughness'].default_value = 0.72
nt_fl.links.new(geom_fl.outputs['Position'], n_fl.inputs['Vector'])
r_fl = nt_fl.nodes.new('ShaderNodeValToRGB')
r_fl.color_ramp.elements[0].position = 0.22
r_fl.color_ramp.elements[0].color = (0.032, 0.033, 0.036, 1.0)
r_fl.color_ramp.elements[1].position = 0.78
r_fl.color_ramp.elements[1].color = (0.075, 0.073, 0.070, 1.0)
nt_fl.links.new(n_fl.outputs['Fac'], r_fl.inputs['Fac'])
nt_fl.links.new(r_fl.outputs['Color'], bsdf_fl.inputs['Base Color'])
bsdf_fl.inputs['Roughness'].default_value = 0.72
b_fl = nt_fl.nodes.new('ShaderNodeBump')
b_fl.inputs['Strength'].default_value = 0.09
nt_fl.links.new(n_fl.outputs['Fac'], b_fl.inputs['Height'])
nt_fl.links.new(b_fl.outputs['Normal'], bsdf_fl.inputs['Normal'])

bm_fl = bmesh.new()
bmesh.ops.create_grid(bm_fl, x_segments=4, y_segments=4, size=28.0)
ob_fl = finish_mesh(bm_fl, 'Studio_Floor', COL_STUDIO, m_fl)
ob_fl.location = Vector((0.0, 0.0, 0.0))

world = bpy.data.worlds.new('Studio_World')
sc.world = world
try:
    world.use_nodes = True
except Exception:
    pass
wnt = world.node_tree
bg = next(n for n in wnt.nodes if n.type == 'BACKGROUND')
bg.inputs[0].default_value = (0.022, 0.026, 0.034, 1.0)
bg.inputs[1].default_value = 0.75


def add_studio_light(name, loc, look, energy, size_x, size_y, color):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.shape = 'RECTANGLE'
    ld.size = size_x
    ld.size_y = size_y
    ld.energy = energy
    ld.color = color
    ob = bpy.data.objects.new(name, ld)
    link_obj(ob, COL_STUDIO)
    ob.location = Vector(loc)
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y')
    return ob


# Cinematic 4-point museum studio softboxes
add_studio_light('Key_Warm_Softbox', (8.0, 6.5, 6.8), (1.0, 0.0, 1.3), 2600.0, 6.0, 4.0, (1.0, 0.93, 0.84))
add_studio_light('Rim_Cool_Back', (-7.5, -5.8, 5.2), (0.0, 0.0, 1.5), 2200.0, 7.0, 3.0, (0.74, 0.87, 1.0))
add_studio_light('Fill_Low_Front', (5.5, -7.8, 2.6), (0.8, 0.0, 1.1), 850.0, 5.5, 2.5, (0.86, 0.91, 1.0))
add_studio_light('Top_Overhead_Strip', (0.5, 0.0, 8.8), (0.5, 0.0, 1.6), 950.0, 8.0, 2.5, (1.0, 0.98, 0.95))

cam_d = bpy.data.cameras.new('Studio_Camera')
cam = bpy.data.objects.new('Studio_Camera', cam_d)
link_obj(cam, COL_STUDIO)
sc.camera = cam
cam.rotation_mode = 'QUATERNION'
cam_d.lens = 44.0
cam_d.sensor_width = 36.0
cam_d.clip_start, cam_d.clip_end = 0.1, 200.0

# Configure Cycles with Apple Metal GPU + OpenImageDenoise (falls back cleanly if CPU)
sc.render.engine = 'CYCLES'
sc.cycles.samples = 96
sc.cycles.use_denoising = True
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use = True
    sc.cycles.device = 'GPU'
except Exception:
    sc.cycles.device = 'CPU'

sc.view_settings.view_transform = 'AgX'
try:
    sc.view_settings.look = 'AgX - Medium High Contrast'
except TypeError:
    pass


def aim_camera(loc, target, lens=44.0):
    cam.location = Vector(loc)
    cam.rotation_quaternion = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y')
    cam_d.lens = lens


# Hero camera framing the ENTIRE Tiger I from Feifel rear to 88mm double-baffle muzzle brake!
aim_camera((10.8, 7.2, 2.85), (1.35, 0.0, 1.40), lens=44.0)
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
print(f'SAVED BLEND: {OUT_BLEND}')

if '--render' in sys.argv:
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    views = [
        ('01_hero_front', (10.8, 7.2, 2.85), (1.35, 0.0, 1.40), 44.0),
        ('02_rear_3q', (-8.4, -6.2, 3.55), (-0.25, 0.0, 1.42), 45.0),
        ('03_side_profile', (1.75, 16.4, 1.85), (1.75, 0.0, 1.45), 48.0),
        ('04_turret_detail', (3.9, 3.7, 3.55), (0.35, 0.0, 2.15), 54.0),
    ]
    for vname, loc, tgt, lens in views:
        aim_camera(loc, tgt, lens)
        sc.render.filepath = os.path.join(RENDER_DIR, f'{vname}.png')
        bpy.ops.render.render(write_still=True)
        print(f'RENDERED: {vname}.png')
    aim_camera((10.8, 7.2, 2.85), (1.35, 0.0, 1.40), 44.0)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
