"""Build the ANTIVIUM Farm in Blender from params.py.

Produces
  hardware/blender/antivium-farm.blend   full assembly: double-sided white slab (two face shells
                                          with black logo inlays, core frame, two displays back to
                                          back), base with Raspberry Pi 5, cables, fasteners, studio
  hardware/stl/*.stl                     printable parts in print orientation, millimetres
  hardware/renders/*.png                 product, exploded and cutaway renders
  hardware/renders/exploded-anchors.json balloon anchors for the assembly drawing

Run either way:
  blender -b -P hardware/design/build_model.py -- [--no-render] [--samples 96] [--scale 100]
  python hardware/design/build_model.py [same flags]      (with the `bpy` module from PyPI)

In the .blend, select the empty "EXPLODE" and drag its "explode" property (0..1) in
Object Properties > Custom Properties to pull the assembly apart.
"""
import bpy, bmesh, json, math, os, random, struct, sys
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import params as P

HW = os.path.abspath(os.path.join(HERE, '..'))
S = 0.001                     # model is built in millimetres, stored in metres
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
def flag(name, default=None, cast=str):
    if name in argv:
        i = argv.index(name)
        return cast(argv[i + 1]) if default is not None else True
    return default
NO_RENDER = flag('--no-render', None) is True
SAMPLES = flag('--samples', 96, int)
SCALE = flag('--scale', 100, int)
ONLY = flag('--only', '', str)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.length_unit = 'MILLIMETERS'

# --------------------------------------------------------------------------- collections
def coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or scene.collection).children.link(c)
    return c
C = {n: coll(n) for n in ('Front shell', 'Front display', 'Core frame', 'Rear display', 'Rear shell', 'Base',
                          'Base plate', 'Electronics', 'Cables', 'Hardware', 'Studio')}

# --------------------------------------------------------------------------- materials
def material(name, color, rough=0.5, metal=0.0, coat=0.0, emit=None, emit_strength=0.0, sss=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Coat Weight'].default_value = coat
    if sss:
        b.inputs['Subsurface Weight'].default_value = sss
        b.inputs['Subsurface Radius'].default_value = (0.002, 0.002, 0.002)
    if alpha < 1:
        b.inputs['Alpha'].default_value = alpha
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = emit_strength
    m.diffuse_color = (*color, 1)
    return m

M = {
    'white': material('Case white PLA', (0.86, 0.86, 0.84), 0.42, sss=0.03),
    'logo': material('Logo black PLA', (0.005, 0.005, 0.005), 0.55),
    'glass': material('Display glass', (0.004, 0.004, 0.005), 0.03, coat=1.0),
    'alu': material('Display back aluminium', (0.55, 0.56, 0.58), 0.38, metal=1.0),
    'pcb': material('PCB green', (0.02, 0.18, 0.06), 0.45),
    'pcb_black': material('PCB black', (0.02, 0.02, 0.022), 0.5),
    'silver': material('Port steel', (0.75, 0.75, 0.76), 0.25, metal=1.0),
    'chip': material('Chip package', (0.03, 0.03, 0.03), 0.35),
    'gold': material('Gold pins', (0.9, 0.65, 0.25), 0.25, metal=1.0),
    'brass': material('Brass insert', (0.78, 0.58, 0.25), 0.3, metal=1.0),
    'steel': material('Black oxide screw', (0.04, 0.04, 0.045), 0.35, metal=1.0),
    'zinc': material('Zinc screw', (0.7, 0.71, 0.72), 0.3, metal=1.0),
    'rubber': material('Rubber', (0.015, 0.015, 0.015), 0.8),
    'foam': material('Black foam', (0.01, 0.01, 0.01), 0.95),
    'ffc': material('FFC polyimide', (0.75, 0.47, 0.13), 0.35, alpha=1.0),
    'ffc_end': material('FFC stiffener', (0.08, 0.25, 0.75), 0.4),
    'red': material('Wire red', (0.6, 0.02, 0.02), 0.4),
    'black': material('Wire black', (0.02, 0.02, 0.02), 0.4),
    'yellow': material('Wire yellow', (0.75, 0.6, 0.02), 0.4),
    'plastic_dark': material('Dark plastic', (0.03, 0.03, 0.035), 0.5),
    'fin': material('Heatsink aluminium', (0.62, 0.63, 0.66), 0.3, metal=1.0),
    'cap': material('Button cap', (0.9, 0.9, 0.88), 0.35),
    'floor': material('Studio floor', (0.34, 0.35, 0.36), 0.65),
}

def screen_material(name, image_file, strength=2.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(os.path.join(HW, 'blender', 'textures', image_file))
    tex.interpolation = 'Closest'
    nt.links.new(tex.outputs['Color'], b.inputs['Emission Color'])
    b.inputs['Base Color'].default_value = (0.0, 0.0, 0.0, 1)
    b.inputs['Emission Strength'].default_value = strength
    b.inputs['Roughness'].default_value = 0.04
    b.inputs['Coat Weight'].default_value = 1.0
    return m
M['screen_start'] = screen_material('Screen: start', 'screen-start.png')
M['screen_colony'] = screen_material('Screen: colony', 'screen-colony.png')

# --------------------------------------------------------------------------- geometry helpers
def link(ob, c):
    c.objects.link(ob)
    return ob

def rrect(w, h, r, seg=10, cx=0.0, cy=0.0):
    r = max(0.05, min(r, w / 2 - 0.01, h / 2 - 0.01))
    pts = []
    for x, y, a0 in ((cx + w / 2 - r, cy + h / 2 - r, 0), (cx - w / 2 + r, cy + h / 2 - r, 90),
                     (cx - w / 2 + r, cy - h / 2 + r, 180), (cx + w / 2 - r, cy - h / 2 + r, 270)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((x + r * math.cos(a), y + r * math.sin(a)))
    return pts

def circle(r, cx=0.0, cy=0.0, seg=32):
    return [(cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]

def to3(pts, plane, off):
    if plane == 'XZ': return [Vector((u * S, off * S, v * S)) for u, v in pts]
    if plane == 'XY': return [Vector((u * S, v * S, off * S)) for u, v in pts]
    if plane == 'YZ': return [Vector((off * S, u * S, v * S)) for u, v in pts]
    raise ValueError(plane)

def mesh_object(name, bm, c, mat=None, smooth_angle=35):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    if mat: me.materials.append(mat)
    link(ob, c)
    finish_shading(ob, smooth_angle)
    return ob

def finish_shading(ob, angle=35):
    me = ob.data
    if hasattr(me, 'shade_smooth'):
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(angle))

def loft(name, rings, c, mat=None):
    bm = bmesh.new()
    vr = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rings[0])
    for a, b in zip(vr, vr[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(list(reversed(vr[0])))
    bm.faces.new(vr[-1])
    return mesh_object(name, bm, c, mat)

def prism(name, pts, plane, a, b, c, mat=None):
    return loft(name, [to3(pts, plane, a), to3(pts, plane, b)], c, mat)

def box(name, x0, x1, y0, y1, z0, z1, c, mat=None):
    return prism(name, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 'XY', z0, z1, c, mat)

def cyl(name, r, a, b, cx, cy, plane, c, mat=None, seg=32):
    return prism(name, circle(r, cx, cy, seg), plane, a, b, c, mat)

def cone(name, r0, r1, a, b, cx, cy, plane, c, mat=None, seg=32):
    return loft(name, [to3(circle(r0, cx, cy, seg), plane, a), to3(circle(r1, cx, cy, seg), plane, b)], c, mat)

def apply_modifiers(ob):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)

TMP = coll('_tmp')
def boolean(target, cutters, op='DIFFERENCE', solver='EXACT'):
    if not cutters: return target
    cc = bpy.data.collections.new('_cutters')
    TMP.children.link(cc)
    for o in cutters:
        for uc in list(o.users_collection): uc.objects.unlink(o)
        cc.objects.link(o)
    m = target.modifiers.new('bool', 'BOOLEAN')
    m.operation = op
    m.operand_type = 'COLLECTION'
    m.collection = cc
    m.solver = solver
    apply_modifiers(target)
    for o in cutters:
        me = o.data
        bpy.data.objects.remove(o)
        if me and me.users == 0: bpy.data.meshes.remove(me)
    bpy.data.collections.remove(cc)
    finish_shading(target)
    return target

def curve_to_mesh(name, cu, c, mat=None):
    tmp = bpy.data.objects.new(name + '_curve', cu)
    TMP.objects.link(tmp)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    bm = bmesh.new(); bm.from_mesh(me)       # curve conversion leaves caps and walls unwelded
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005 * S)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    if mat: me.materials.append(mat)
    link(ob, c)
    return ob

LOGO = json.load(open(os.path.join(HERE, 'logo_polys.json')))
def logo_solid(name, y0, y1, c, mat=None):
    """The traced approved artwork, extruded along Y between y0 and y1, centred on the top border.
    Built from the constrained-Delaunay triangulation in logo_polys.json, so it is watertight."""
    m = LOGO['mesh']
    zc = P.SLAB_Z0 + P.LOGO_ZC
    bm = bmesh.new()
    front = [bm.verts.new(Vector((x, y0, zc + y)) * S) for x, y in m['verts']]
    back = [bm.verts.new(Vector((x, y1, zc + y)) * S) for x, y in m['verts']]
    for t in m['tris']:
        bm.faces.new([front[i] for i in reversed(t)])
        bm.faces.new([back[i] for i in t])
    for ring in m['rings']:
        for i in range(len(ring)):
            a, b = ring[i], ring[(i + 1) % len(ring)]
            bm.faces.new((front[a], front[b], back[b], back[a]))
    return mesh_object(name, bm, c, mat, 20)

def text_solid(name, body, size, c, mat=None, depth=0.6):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    cu.size = size * S
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    cu.space_character = 1.12   # keep glyphs from touching (touching glyphs are non-manifold)
    cu.extrude = depth / 2 * S
    return curve_to_mesh(name, cu, c, mat)

def strip(name, path, width, thick, c, mat):
    """Flat flexible cable: a ribbon swept along a polyline (mm)."""
    pts = [Vector(p) for p in path]
    # smooth the polyline (Chaikin) so bends look like real folds
    for _ in range(3):
        sm = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            sm += [a.lerp(b, 0.25), a.lerp(b, 0.75)]
        sm.append(pts[-1])
        pts = sm
    bm = bmesh.new()
    rows = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side = t.cross(Vector((0, 1, 0)))
        if side.length < 0.3: side = t.cross(Vector((0, 0, 1)))
        side.normalize()
        nrm = side.cross(t).normalized()
        row = []
        for sx, sn in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            row.append(bm.verts.new((p + side * sx * width / 2 + nrm * sn * thick / 2) * S))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bm.faces.new(list(reversed(rows[0])))
    bm.faces.new(rows[-1])
    return mesh_object(name, bm, c, mat, 60)

def wire(name, path, radius, c, mat):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius * S
    cu.bevel_resolution = 3
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(path) - 1)
    for bp, p in zip(sp.bezier_points, path):
        bp.co = Vector(p) * S
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
    cu.use_fill_caps = True
    return curve_to_mesh(name, cu, c, mat)

Z0 = P.SLAB_Z0
ZC = Z0 + P.OPEN_ZC              # window / glass centre height (world)
SCZ = Z0 + P.SLAB_H / 2
# the rear face shell is the front shell turned 180 deg about the vertical axis through the mid-plane
ROT_Z = (Matrix.Translation(Vector((0, P.YM * S, 0))) @ Matrix.Rotation(math.pi, 4, 'Z') @
         Matrix.Translation(Vector((0, -P.YM * S, 0))))
# the rear display faces backwards AND is upside-down (connectors at the top, clear of the front panel's)
ROT_X = (Matrix.Translation(Vector((0, P.YM * S, ZC * S))) @ Matrix.Rotation(math.pi, 4, 'X') @
         Matrix.Translation(Vector((0, -P.YM * S, -ZC * S))))

def copy_xf(ob, name, c, M):
    me = ob.data.copy()
    me.transform(M)
    o = bpy.data.objects.new(name, me)
    link(o, c)
    return o

def hexagon(af, cx, cy):
    r = af / 2 / math.cos(math.radians(30))
    return [(cx + r * math.cos(math.radians(30 + 60 * i)), cy + r * math.sin(math.radians(30 + 60 * i))) for i in range(6)]

def fillet_rings(w, h, r, cz, y_face, direction, f=P.EDGE_FILLET, steps=5):
    """Rounded face edge: rings from the inset face outline to full size, moving in +/-Y."""
    out = []
    for k in range(steps + 1):
        t = math.radians(90 * k / steps)
        inset, dy = f * (1 - math.sin(t)), f * (1 - math.cos(t))
        out.append(to3(rrect(w - 2 * inset, h - 2 * inset, r - inset, 12, 0, cz), 'XZ', y_face + direction * dy))
    return out

# =========================================================================== FACE SHELL (x2) + logo
def build_shell():
    rings = fillet_rings(P.SLAB_W, P.SLAB_H, P.FRAME_R, SCZ, 0.0, +1)
    rings.append(to3(rrect(P.SLAB_W, P.SLAB_H, P.FRAME_R, 12, 0, SCZ), 'XZ', P.SHELL_D))
    sh = loft('Front shell', rings, C['Front shell'], M['white'])
    adds = [box('t', -P.TONGUE_W / 2, P.TONGUE_W / 2, 0, P.SHELL_D, Z0 - P.TONGUE_H, Z0 + 0.5, TMP)]
    for x, z in P.PEGS:
        adds.append(cyl('peg', P.PEG_D / 2, P.SHELL_D - 0.5, P.SHELL_D + P.PEG_L, x, Z0 + z, 'XZ', TMP, seg=20))
    boolean(sh, adds, 'UNION')
    ch = P.WINDOW_CHAMFER
    win = loft('w', [to3(rrect(P.OPEN_W + 2 * (ch + 0.5), P.OPEN_H + 2 * (ch + 0.5), P.OPEN_R + ch + 0.5, 6, 0, ZC), 'XZ', -0.5),
                     to3(rrect(P.OPEN_W, P.OPEN_H, P.OPEN_R, 6, 0, ZC), 'XZ', ch),
                     to3(rrect(P.OPEN_W, P.OPEN_H, P.OPEN_R, 6, 0, ZC), 'XZ', P.LIP_T + 0.5)], TMP)
    cut = [win, prism('p', rrect(P.POCKET_W, P.POCKET_H, P.DISPLAY_R + P.POCKET_CLR, 8, 0, ZC), 'XZ', P.LIP_T, P.SHELL_D + 1, TMP)]
    for x, z in P.MAGNETS:
        cut.append(cyl('m', P.MAGNET_POCKET_D / 2, P.SHELL_D - P.MAGNET_POCKET_T, P.SHELL_D + 1, x, Z0 + z, 'XZ', TMP, seg=28))
    for sx in (-1, 1):
        cut.append(cyl('b', P.M3_CLEAR / 2, -1, P.SHELL_D + 1, sx * P.BOLT_X, Z0 + P.BOLT_Z, 'XZ', TMP, seg=20))
        cut.append(prism('hex', hexagon(P.HEX_AF, sx * P.BOLT_X, Z0 + P.BOLT_Z), 'XZ', -1, P.HEX_DEPTH, TMP))
    cut.append(logo_solid('lc', -0.3, P.LOGO_DEPTH, TMP))
    boolean(sh, cut)
    return sh

front_shell = build_shell()
front_logo = logo_solid('Front logo inlay (black)', 0.0, P.LOGO_DEPTH, C['Front shell'], M['logo'])
front_gasket = prism('Front foam gasket 0.5 mm', rrect(P.POCKET_W - 1.0, P.POCKET_H - 1.0, P.DISPLAY_R, 8, 0, ZC), 'XZ',
                     P.LIP_T, P.LIP_T + P.GASKET_T, C['Front shell'], M['foam'])
boolean(front_gasket, [prism('g', rrect(P.OPEN_W + 3, P.OPEN_H + 3, 2, 6, 0, ZC), 'XZ', P.LIP_T - 1, P.LIP_T + 1, TMP)])
rear_shell = copy_xf(front_shell, 'Rear shell', C['Rear shell'], ROT_Z)
rear_logo = copy_xf(front_logo, 'Rear logo inlay (black)', C['Rear shell'], ROT_Z)
rear_gasket = copy_xf(front_gasket, 'Rear foam gasket 0.5 mm', C['Rear shell'], ROT_Z)

# =========================================================================== CORE FRAME
def build_core():
    core = prism('Core frame', rrect(P.SLAB_W, P.SLAB_H, P.FRAME_R, 12, 0, SCZ), 'XZ', P.CORE_Y0, P.CORE_Y1,
                 C['Core frame'], M['white'])
    boolean(core, [box('t', -P.TONGUE_W / 2, P.TONGUE_W / 2, P.CORE_Y0, P.CORE_Y1, Z0 - P.TONGUE_H, Z0 + 0.5, TMP)], 'UNION')
    pocket = rrect(P.POCKET_W, P.POCKET_H, P.DISPLAY_R + P.POCKET_CLR, 8, 0, ZC)
    cut = [prism('win', rrect(P.CORE_WIN_W, P.CORE_WIN_H, P.CORE_WIN_R, 8, 0, ZC), 'XZ', P.CORE_Y0 - 1, P.CORE_Y1 + 1, TMP),
           prism('rf', pocket, 'XZ', P.CORE_Y0 - 1, P.CORE_Y0 + P.FOAM_RECESS, TMP),
           prism('rr', pocket, 'XZ', P.CORE_Y1 - P.FOAM_RECESS, P.CORE_Y1 + 1, TMP),
           box('ch', -P.CHANNEL_W / 2, P.CHANNEL_W / 2, P.CHANNEL_Y0, P.CORE_Y1 + 1,
               Z0 - P.TONGUE_H - 1, ZC - P.CORE_WIN_H / 2 + 1, TMP)]
    for x, z in P.MAGNETS:
        cut.append(cyl('mf', P.MAGNET_POCKET_D / 2, P.CORE_Y0 - 1, P.CORE_Y0 + P.MAGNET_POCKET_T, x, Z0 + z, 'XZ', TMP, seg=28))
        cut.append(cyl('mr', P.MAGNET_POCKET_D / 2, P.CORE_Y1 - P.MAGNET_POCKET_T, P.CORE_Y1 + 1, x, Z0 + z, 'XZ', TMP, seg=28))
    for x, z in P.PEGS:
        cut.append(cyl('pf', P.PEG_HOLE_D / 2, P.CORE_Y0 - 1, P.CORE_Y0 + P.PEG_HOLE_L, x, Z0 + z, 'XZ', TMP, seg=20))
        cut.append(cyl('pr', P.PEG_HOLE_D / 2, P.CORE_Y1 - P.PEG_HOLE_L, P.CORE_Y1 + 1, x, Z0 + z, 'XZ', TMP, seg=20))
    for sx in (-1, 1):
        cut.append(cyl('b', P.M3_CLEAR / 2, P.CORE_Y0 - 1, P.CORE_Y1 + 1, sx * P.BOLT_X, Z0 + P.BOLT_Z, 'XZ', TMP, seg=20))
        cut.append(cyl('ti', P.INSERT_M3_D / 2, Z0 - P.TONGUE_H - 1, Z0 - P.TONGUE_H + P.INSERT_M3_L,
                       sx * P.TONGUE_INSERT_X, P.TONGUE_INSERT_Y, 'XY', TMP, seg=20))
    boolean(core, cut)
    return core
core = build_core()
for side, (y0, y1) in (('front', (P.CORE_Y0, P.CORE_Y0 + P.FOAM_RECESS)), ('rear', (P.CORE_Y1 - P.FOAM_RECESS, P.CORE_Y1))):
    fo = prism(f'EVA foam press band ({side})', rrect(P.POCKET_W - 0.8, P.POCKET_H - 0.8, P.DISPLAY_R, 8, 0, ZC), 'XZ', y0, y1,
               C['Core frame'], M['foam'])
    boolean(fo, [prism('w', rrect(P.CORE_WIN_W + 1.6, P.CORE_WIN_H + 1.6, P.CORE_WIN_R, 8, 0, ZC), 'XZ', y0 - 1, y1 + 1, TMP)])

# =========================================================================== DISPLAYS (front + rear)
def build_display(c):
    y0, y1 = P.DISPLAY_Y0, P.DISPLAY_Y1
    parts = [prism('Display cover glass', rrect(P.DISPLAY_W, P.DISPLAY_H, P.DISPLAY_R, 8, 0, ZC), 'XZ', y0, y0 + 1.1, c, M['glass'])]
    body = prism('Display module', rrect(P.DISPLAY_W - 2, P.DISPLAY_H - 2, P.DISPLAY_R - 1, 8, 0, ZC), 'XZ',
                 y0 + 1.1, y1 - 1.6, c, M['alu'])
    boolean(body, [prism('rp', rrect(P.DISPLAY_W - 24, P.DISPLAY_H - 24, 4, 6, 0, ZC), 'XZ', y1 - 2.2, y1, TMP)])
    parts += [body,
              box('Display driver board', -60, 60, y1 - 1.6, y1 - 0.2, Z0 + 26, Z0 + 52, c, M['pcb_black']),
              box('Display DSI connector (22-pin)', -9, 9, y1 - 0.2, y1 + 1.6, Z0 + 36, Z0 + 41, c, M['plastic_dark']),
              box('Display power connector', 16, 23, y1 - 0.2, y1 + 3.8, Z0 + 37, Z0 + 41.5, c, M['plastic_dark'])]
    bm = bmesh.new()
    ax, az = P.ACTIVE_W / 2, P.ACTIVE_H / 2
    vs = [bm.verts.new(Vector((x, y0 - 0.02, ZC + z)) * S) for x, z in ((-ax, -az), (ax, -az), (ax, az), (-ax, az))]
    face = bm.faces.new(vs)
    uv = bm.loops.layers.uv.new('UVMap')
    for loop, t in zip(face.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv].uv = t
    me = bpy.data.meshes.new('Display active area')
    bm.to_mesh(me); bm.free()
    scr = link(bpy.data.objects.new('Display active area (1920x1200)', me), c)
    me.materials.append(M['screen_start'])
    parts.append(scr)
    return parts, scr

front_parts, front_screen = build_display(C['Front display'])
for o in front_parts:
    o.name = 'Front ' + o.name[0].lower() + o.name[1:]
rear_screen = None
for o in front_parts:
    r = copy_xf(o, o.name.replace('Front ', 'Rear ', 1), C['Rear display'], ROT_X)
    finish_shading(r)
    if o is front_screen:
        rear_screen = r
        # seen from behind the rear panel shows the MIRROR image of the front: the see-through effect.
        # ROT_X turned the image upside-down; flip V back so it stays upright.
        for d in r.data.uv_layers[0].data:
            d.uv = (d.uv[0], 1 - d.uv[1])
screens = [front_screen, rear_screen]

# =========================================================================== BASE SHELL
BYC = (P.BASE_Y0 + P.BASE_Y1) / 2
def build_base():
    f = P.EDGE_FILLET
    rings = [to3(rrect(P.BASE_W, P.BASE_D, P.BASE_R, 10, 0, BYC), 'XY', P.PLATE_T)]
    for k in range(6):
        t = math.radians(90 * k / 5)
        inset, z = f * (1 - math.cos(t)), P.BASE_H - f + f * math.sin(t)
        rings.append(to3(rrect(P.BASE_W - 2 * inset, P.BASE_D - 2 * inset, P.BASE_R - inset, 10, 0, BYC), 'XY', z))
    base = loft('Base shell', rings, C['Base'], M['white'])
    w = P.BASE_WALL
    boolean(base, [prism('cav', rrect(P.BASE_W - 2 * w, P.BASE_D - 2 * w, P.BASE_R - w, 10, 0, BYC), 'XY',
                         P.PLATE_T - 1, P.BASE_H - P.BASE_TOP_T, TMP)])
    sw = P.SOCKET_WALL
    adds = [box('col', -P.SOCKET_W / 2 - sw, P.SOCKET_W / 2 + sw, P.SOCKET_Y0 - sw, P.SOCKET_Y1 + sw,
                P.BASE_H - P.SOCKET_DEPTH - P.LEDGE_T, P.BASE_H - P.BASE_TOP_T + 0.5, TMP)]
    for x, y in P.PLATE_SCREWS:
        adds.append(cyl('boss', P.BOSS_D / 2, P.PLATE_T, P.BASE_H - P.BASE_TOP_T + 0.5, x, y, 'XY', TMP, seg=24))
    boolean(base, adds, 'UNION')
    cut = [box('slot', -P.SOCKET_W / 2, P.SOCKET_W / 2, P.SOCKET_Y0, P.SOCKET_Y1, P.BASE_H - P.SOCKET_DEPTH, P.BASE_H + 1, TMP),
           box('gap', -P.SOCKET_W / 2 + P.LEDGE_LEN, P.SOCKET_W / 2 - P.LEDGE_LEN, P.SOCKET_Y0, P.SOCKET_Y1,
               P.BASE_H - P.SOCKET_DEPTH - P.LEDGE_T - 1, P.BASE_H - P.SOCKET_DEPTH + 0.1, TMP)]
    for sx in (-1, 1):
        cut.append(cyl('ls', P.M3_CLEAR / 2, P.BASE_H - P.SOCKET_DEPTH - P.LEDGE_T - 1, P.BASE_H - P.SOCKET_DEPTH + 0.1,
                       sx * P.TONGUE_INSERT_X, P.TONGUE_INSERT_Y, 'XY', TMP, seg=20))
    for x, y in P.PLATE_SCREWS:
        cut.append(cyl('bi', P.INSERT_M3_D / 2, P.PLATE_T - 1, P.PLATE_T + P.INSERT_M3_L, x, y, 'XY', TMP, seg=20))
    xl, xr = -P.BASE_W / 2, P.BASE_W / 2
    cut.append(prism('usbc', rrect(P.USBC_CUT_W, P.USBC_CUT_H, 2.5, 6, P.USBC_Y, P.USBC_CUT_ZC), 'YZ', xl - 1, xl + w + 1, TMP))
    cut.append(cyl('btn', P.BUTTON_D / 2, xr - w - 1, xr + 1, P.BUTTON_Y, P.BUTTON_Z, 'YZ', TMP))
    for y in [P.BASE_Y0 + 12 + 7 * i for i in range(14)]:
        if abs(y - P.USBC_Y) > 10:
            cut.append(prism('vl', rrect(2.6, 16, 1.25, 4, y, 28), 'YZ', xl - 1, xl + w + 1, TMP))
        if abs(y - P.BUTTON_Y) > 12:
            cut.append(prism('vr', rrect(2.6, 16, 1.25, 4, y, 28), 'YZ', xr - w - 1, xr + 1, TMP))
    boolean(base, cut)
    return base
base = build_base()

# =========================================================================== BASE PLATE
def build_plate():
    f = 1.0
    rings = []
    for k in range(5):
        t = math.radians(90 * k / 4)
        inset, z = f * (1 - math.sin(t)), f * (1 - math.cos(t))
        rings.append(to3(rrect(P.BASE_W - 2 * inset, P.BASE_D - 2 * inset, P.BASE_R - inset, 10, 0, BYC), 'XY', z))
    rings.append(to3(rrect(P.BASE_W, P.BASE_D, P.BASE_R, 10, 0, BYC), 'XY', P.PLATE_T))
    plate = loft('Base plate', rings, C['Base plate'], M['white'])
    adds = [cyl('so', 3.0, P.PLATE_T - 0.5, P.PI_PCB_Z, x, y, 'XY', TMP, seg=24) for x, y in P.PI_HOLES]
    bx0, bx1, by0, by1 = P.BALLAST_X0, P.BALLAST_X1, P.BALLAST_Y0, P.BALLAST_Y1
    for x0, x1, y0, y1 in ((bx0 - 2, bx1 + 2, by0 - 2, by0), (bx0 - 2, bx1 + 2, by1, by1 + 2),
                           (bx0 - 2, bx0, by0, by1), (bx1, bx1 + 2, by0, by1)):
        adds.append(box('fence', x0, x1, y0, y1, P.PLATE_T - 0.5, P.PLATE_T + 4, TMP))
    boolean(plate, adds, 'UNION')
    cut = []
    csk = (P.M3_CSK_D - P.M3_CLEAR) / 2
    for x, y in P.PLATE_SCREWS:
        cut.append(cyl('h', P.M3_CLEAR / 2, -1, P.PLATE_T + 1, x, y, 'XY', TMP, seg=20))
        cut.append(cone('k', P.M3_CSK_D / 2 + 0.3, P.M3_CLEAR / 2, -0.3, csk, x, y, 'XY', TMP, seg=20))
    for x, y in P.PI_HOLES:
        cut.append(cyl('pi', 1.8, P.PI_PCB_Z - 4.5, P.PI_PCB_Z + 1, x, y, 'XY', TMP, seg=20))
    for x, y in P.FOOT_POS:
        cut.append(cyl('ft', P.FOOT_D / 2 + 0.2, -1, 0.8, x, y, 'XY', TMP, seg=32))
    for i in range(8):    # intake slots under the Pi 5 Active Cooler
        cut.append(prism('in', rrect(2.6, 30, 1.25, 4, -127 + i * 5.8, P.pi_xy(34, 30)[1]), 'XY', -1, P.PLATE_T + 1, TMP))
    for txt, dy, size in (('ANTIVIUM FARM', 12, 8), ('RASPBERRY PI 5  +  2 x TOUCH DISPLAY 2  10.1 IN', 0, 3.6),
                          ('5 V  5 A  USB-C  27 W', -7, 3.6)):
        t = text_solid('lbl', txt, size, TMP, depth=1.2)
        t.data.transform(Matrix.Rotation(math.pi, 4, 'Y'))   # reads correctly from below
        t.data.transform(Matrix.Translation(Vector((40, BYC + dy, 0)) * S))
        cut.append(t)
    boolean(plate, cut)
    return plate
plate = build_plate()

# =========================================================================== Raspberry Pi 5
random.seed(5)
def pi_box(name, u, w, du, dw, h, mat, z0=None):
    x, y = P.pi_xy(u, w)
    z0 = P.PI_PCB_Z + P.PI_T if z0 is None else z0
    return box(name, x - dw / 2, x + dw / 2, y - du / 2, y + du / 2, z0, z0 + h, C['Electronics'], mat)

def build_pi():
    pcb = prism('Raspberry Pi 5 PCB', rrect(P.PI_W, P.PI_L, 3, 6, P.PI_CX, P.PI_CY), 'XY', P.PI_PCB_Z, P.PI_PCB_Z + P.PI_T,
                C['Electronics'], M['pcb'])
    boolean(pcb, [cyl('h', 1.375, P.PI_PCB_Z - 1, P.PI_PCB_Z + 3, x, y, 'XY', TMP, seg=20) for x, y in P.PI_HOLES])
    pi_box('Pi USB-C power', 11.2, 2.4, 9.0, 7.4, 3.2, M['silver'])
    pi_box('Pi micro-HDMI 0', 25.8, 2.8, 7.5, 6.5, 3.5, M['silver'])
    pi_box('Pi micro-HDMI 1', 39.2, 2.8, 7.5, 6.5, 3.5, M['silver'])
    pi_box('Pi Gigabit Ethernet', 85 + 2.6 - 10.65, 10.2, 21.3, 16.0, 13.5, M['silver'])
    pi_box('Pi USB 3.0 stack', 85 + 2.2 - 8.75, 29.1, 17.5, 13.3, 16.0, M['silver'])
    pi_box('Pi USB 2.0 stack', 85 + 2.2 - 8.75, 47.0, 17.5, 13.3, 16.0, M['silver'])
    pi_box('Pi CAM/DISP 0 (22-pin)', 48.5, 6.5, 15.0, 4.0, 2.8, M['plastic_dark'])
    pi_box('Pi CAM/DISP 1 (22-pin)', 63.0, 6.5, 15.0, 4.0, 2.8, M['plastic_dark'])
    pi_box('Pi RP1 I/O controller', 61.0, 24.0, 7.0, 7.0, 0.9, M['chip'])
    pi_box('Pi microSD slot', 6.0, 28.0, 13.0, 12.0, 1.4, M['silver'], z0=P.PI_PCB_Z - 1.4)
    pi_box('Pi fan header', 72.0, 22.0, 5.0, 4.0, 4.0, M['cap'])
    pi_box('Pi RTC battery connector J5', 67.0, 3.0, 4.0, 3.2, 3.0, M['cap'])
    pi_box('Pi power button', 1.5, 9.0, 3.0, 4.0, 2.5, M['cap'])
    pi_box('Pi GPIO header shroud', 32.23, 52.5, 51.0, 5.0, 2.5, M['plastic_dark'])
    for n in range(1, 41):
        x, y = P.gpio_xy(n)
        box(f'Pi GPIO pin {n}', x - 0.32, x + 0.32, y - 0.32, y + 0.32, P.PI_PCB_Z + P.PI_T, P.PI_PCB_Z + P.PI_T + 8.5,
            C['Electronics'], M['gold'])
    cx, cy = P.pi_xy(34.0, 30.0)
    zt = P.PI_PCB_Z + P.PI_T
    box('Active Cooler base', cx - 21, cx + 21, cy - 27, cy + 27, zt + 1.0, zt + 2.6, C['Electronics'], M['fin'])
    for i in range(18):
        fy = cy - 26 + i * 3.0
        box(f'Active Cooler fin {i+1}', cx - 21, cx + 21, fy, fy + 1.0, zt + 2.6, zt + 8.6, C['Electronics'], M['fin'])
    cyl('Active Cooler fan housing', 15.5, zt + 8.6, zt + 10.4, cx, cy - 8, 'XY', C['Electronics'], M['plastic_dark'], seg=40)
    cyl('Active Cooler fan hub', 6.5, zt + 10.4, zt + 10.8, cx, cy - 8, 'XY', C['Electronics'], M['chip'], seg=32)
    for i in range(70):
        u, w = random.uniform(10, 75), random.uniform(8, 48)
        if 7 < u < 61 and 9 < w < 51: continue
        pi_box(f'Pi passive {i}', u, w, random.choice((1.0, 1.6, 2.0)), random.choice((0.5, 0.8, 1.2)), 0.5, M['chip'])
    for i, (x, y) in enumerate(P.PI_HOLES):
        cyl(f'M2.5x6 pan screw (Pi) {i+1}', 2.2, zt, zt + 1.7, x, y, 'XY', C['Hardware'], M['zinc'], seg=20)
        cyl(f'M2.5 heat-set insert (Pi) {i+1}', 1.8, P.PI_PCB_Z - 4.0, P.PI_PCB_Z, x, y, 'XY', C['Hardware'], M['brass'], seg=16)
build_pi()

bx = P.BASE_W / 2
cyl('Power button bezel', 7.6, bx, bx + 1.4, P.BUTTON_Y, P.BUTTON_Z, 'YZ', C['Electronics'], M['silver'], seg=40)
cyl('Power button cap', 5.0, bx + 1.4, bx + 2.6, P.BUTTON_Y, P.BUTTON_Z, 'YZ', C['Electronics'], M['cap'], seg=40)
cyl('Power button body', 6.0, bx - 18, bx - P.BASE_WALL, P.BUTTON_Y, P.BUTTON_Z, 'YZ', C['Electronics'], M['plastic_dark'], seg=32)
cyl('Power button nut', 8.0, bx - P.BASE_WALL - 2.0, bx - P.BASE_WALL, P.BUTTON_Y, P.BUTTON_Z, 'YZ', C['Electronics'], M['silver'], seg=6)
bcy = (P.BALLAST_Y0 + P.BALLAST_Y1) / 2
ballast = box('Ballast: steel flat bar 160x50x6', P.BALLAST_X0 + 10, P.BALLAST_X0 + 170, bcy - 25, bcy + 25,
              P.PLATE_T, P.PLATE_T + 6, C['Base plate'], M['zinc'])

# =========================================================================== fasteners, magnets, feet
for i, (x, z) in enumerate(P.MAGNETS):
    cyl(f'Magnet 10x3 (front shell) {i+1}', P.MAGNET_D / 2, P.SHELL_D - P.MAGNET_T, P.SHELL_D, x, Z0 + z, 'XZ', C['Hardware'], M['zinc'], seg=28)
    cyl(f'Magnet 10x3 (core, front) {i+1}', P.MAGNET_D / 2, P.CORE_Y0 + 0.2, P.CORE_Y0 + 0.2 + P.MAGNET_T, x, Z0 + z, 'XZ', C['Hardware'], M['zinc'], seg=28)
    cyl(f'Magnet 10x3 (core, rear) {i+1}', P.MAGNET_D / 2, P.CORE_Y1 - 0.2 - P.MAGNET_T, P.CORE_Y1 - 0.2, x, Z0 + z, 'XZ', C['Hardware'], M['zinc'], seg=28)
    cyl(f'Magnet 10x3 (rear shell) {i+1}', P.MAGNET_D / 2, P.CORE_Y1, P.CORE_Y1 + P.MAGNET_T, x, Z0 + z, 'XZ', C['Hardware'], M['zinc'], seg=28)
for i, sx in enumerate((-1, 1)):
    x = sx * P.BOLT_X
    zb = Z0 + P.BOLT_Z
    head = cyl(f'M3x25 socket head bolt (tongue) {i+1}', 2.75, P.HEX_DEPTH - 3.0, P.HEX_DEPTH, x, zb, 'XZ', C['Hardware'], M['steel'], seg=24)
    boolean(head, [prism('hx', hexagon(2.5, x, zb), 'XZ', P.HEX_DEPTH - 4, P.HEX_DEPTH - 1.5, TMP)])
    cyl(f'M3x25 bolt shank {i+1}', 1.5, P.HEX_DEPTH, P.HEX_DEPTH + 25, x, zb, 'XZ', C['Hardware'], M['steel'], seg=16)
    nut = prism(f'M3 hex nut (tongue) {i+1}', hexagon(5.5, x, zb), 'XZ', P.SLAB_D - P.HEX_DEPTH, P.SLAB_D - P.HEX_DEPTH + 2.4, C['Hardware'], M['zinc'])
    boolean(nut, [cyl('nh', 1.5, P.SLAB_D - 6, P.SLAB_D, x, zb, 'XZ', TMP, seg=16)])
    xi = sx * P.TONGUE_INSERT_X
    cyl(f'M3 heat-set insert (core tongue) {i+1}', 2.1, Z0 - P.TONGUE_H, Z0 - P.TONGUE_H + 5.7, xi, P.TONGUE_INSERT_Y, 'XY', C['Hardware'], M['brass'], seg=16)
    zl = P.BASE_H - P.SOCKET_DEPTH - P.LEDGE_T
    cyl(f'M3x10 socket head screw (tongue) {i+1}', 2.75, zl - 3.0, zl, xi, P.TONGUE_INSERT_Y, 'XY', C['Hardware'], M['steel'], seg=24)
csk = (P.M3_CSK_D - P.M3_CLEAR) / 2
for i, (x, y) in enumerate(P.PLATE_SCREWS):
    cone(f'M3x6 countersunk screw (plate) {i+1}', P.M3_CSK_D / 2 - 0.1, P.M3_CLEAR / 2 - 0.2, 0.05, csk, x, y, 'XY', C['Hardware'], M['steel'], seg=20)
    cyl(f'M3 heat-set insert (base) {i+1}', 2.1, P.PLATE_T, P.PLATE_T + 5.7, x, y, 'XY', C['Hardware'], M['brass'], seg=16)
for i, (x, y) in enumerate(P.FOOT_POS):
    cyl(f'Rubber foot {i+1}', P.FOOT_D / 2, -2.2, 0.8, x, y, 'XY', C['Hardware'], M['rubber'], seg=32)

# =========================================================================== cables
def path_len(pts):
    return sum((Vector(a) - Vector(b)).length for a, b in zip(pts, pts[1:]))
cable_report = {}
zt_pcb = P.PI_PCB_Z + P.PI_T
dsi0, dsi1 = P.pi_xy(48.5, 6.5), P.pi_xy(63.0, 6.5)
yc = (P.CHANNEL_Y0 + P.CORE_Y1) / 2
zbot = Z0 - P.TONGUE_H - 2
front_dsi = [(0, P.DISPLAY_Y1 + 1.6, Z0 + 38.5), (0, yc, Z0 + 33), (0, yc, Z0 + 4), (0, yc, zbot),
             (-25, yc - 4, 30), (-75, -8, 27), (dsi0[0] + 14, dsi0[1] - 4, 22), (dsi0[0] + 4, dsi0[1], zt_pcb + 6),
             (dsi0[0] + 0.5, dsi0[1], zt_pcb + 1.4)]
rz_top = 2 * ZC - (Z0 + 38.5)
rear_dsi = [(0, P.SLAB_D - P.DISPLAY_Y1 - 1.6, rz_top), (-20, yc, rz_top - 8), (-40, yc, rz_top - 30), (-40, yc, Z0 + 30),
            (-40, yc, zbot), (-55, yc - 6, 30), (-90, -14, 26), (dsi1[0] + 14, dsi1[1] - 6, 22), (dsi1[0] + 4, dsi1[1], zt_pcb + 6),
            (dsi1[0] + 0.5, dsi1[1], zt_pcb + 1.4)]
strip('Front display DSI ribbon (CAM/DISP 0)', front_dsi, 13.0, 0.3, C['Cables'], M['ffc'])
strip('Rear display DSI ribbon (CAM/DISP 1)', rear_dsi, 13.0, 0.3, C['Cables'], M['ffc'])
cable_report['front_dsi_route_mm'] = round(path_len(front_dsi))
cable_report['rear_dsi_route_mm'] = round(path_len(rear_dsi))
top = zt_pcb + 8.5
def power_pair(label, jst, xdown, pins, z_run):
    lens = []
    for (pin, col, dx) in zip(pins, (M['red'], M['black']), (0, 2.5)):
        px, py = P.gpio_xy(pin)
        pts = [(jst[0] + dx - 1, jst[1], jst[2]), (xdown + dx, yc - 1.5, jst[2] + (6 if jst[2] > ZC else -6)),
               (xdown + dx, yc - 1.5, Z0 + 10), (xdown + dx, yc - 1, zbot - 1), (px + 30, py - 12, z_run),
               (px, py, top + 16), (px, py, top + 2)]
        wire(f'{label} {"+5 V (red) to GPIO" if col is M["red"] else "GND (black) to GPIO"} pin {pin}', pts, 0.7, C['Cables'], col)
        box(f'{label} Dupont housing pin {pin}', px - 1.25, px + 1.25, py - 1.25, py + 1.25, top - 6, top + 8, C['Cables'], M['plastic_dark'])
        lens.append(round(path_len(pts)))
    return max(lens)
cable_report['front_power_route_mm'] = power_pair('Front display power', (20, P.DISPLAY_Y1 + 3.8, Z0 + 39), 22, (2, 6), 30)
cable_report['rear_power_route_mm'] = power_pair('Rear display power', (20, P.SLAB_D - P.DISPLAY_Y1 - 3.8, 2 * ZC - (Z0 + 39)), 36, (4, 14), 28)
j2 = P.pi_xy(67.0, 3.0)
for k, mat in enumerate((M['yellow'], M['black'])):
    wire(f'Power button lead {k+1} to J2', [(bx - 18, P.BUTTON_Y + (k - 0.5) * 3, P.BUTTON_Z), (60, P.BASE_Y0 + 16, 14),
                                           (-40, P.BASE_Y0 + 12, 16), (j2[0] + 14, j2[1] - 8, 18), (j2[0], j2[1] - 1 + k * 2, zt_pcb + 6),
                                           (j2[0], j2[1] - 1 + k * 2, zt_pcb + 3)], 0.55, C['Cables'], mat)
wire('Active Cooler fan lead', [P.pi_xy(48, 22) + (P.PI_PCB_Z + 11,), P.pi_xy(66, 20) + (P.PI_PCB_Z + 8,),
                                P.pi_xy(72, 22) + (zt_pcb + 4,)], 0.45, C['Cables'], M['black'])
print('cable routes (mm):', cable_report)

# =========================================================================== hierarchy + explode rig
def empty(name, parent=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 20 * S
    link(e, C['Hardware'])
    e.parent = parent
    return e
ctrl = empty('EXPLODE')
ctrl['explode'] = 0.0
ctrl.id_properties_ui('explode').update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0,
                                        description='0 = assembled, 1 = fully exploded')
g_slab, g_plate = empty('Group: slab'), empty('Group: base plate')
g_fshell, g_fdisp = empty('Group: front shell', g_slab), empty('Group: front display', g_slab)
g_rshell, g_rdisp = empty('Group: rear shell', g_slab), empty('Group: rear display', g_slab)
def drive(ob, axis, dist):
    fc = ob.driver_add('delta_location', axis)
    d = fc.driver
    d.type = 'SCRIPTED'
    v = d.variables.new()
    v.name, v.type = 'f', 'SINGLE_PROP'
    v.targets[0].id = ctrl
    v.targets[0].data_path = '["explode"]'
    d.expression = f'f*{dist * S:.4f}'
drive(g_slab, 2, 140); drive(g_plate, 2, -95)
drive(g_fshell, 1, -110); drive(g_fdisp, 1, -55); drive(g_rshell, 1, 110); drive(g_rdisp, 1, 55)

def parent_all(objs, g):
    for o in objs:
        if o.parent is None: o.parent = g
HWO = list(C['Hardware'].objects)
pick = lambda *pre: [o for o in HWO if o.name.startswith(pre)]
parent_all([o for o in list(C['Base plate'].objects) + list(C['Electronics'].objects) if not o.name.startswith('Power button')]
           + pick('M3x6', 'Rubber', 'M2.5', 'M3 heat-set insert (base)'), g_plate)
parent_all(list(C['Front shell'].objects) + pick('Magnet 10x3 (front shell)', 'M3x25'), g_fshell)
parent_all(list(C['Rear shell'].objects) + pick('Magnet 10x3 (rear shell)', 'M3 hex nut'), g_rshell)
parent_all(list(C['Front display'].objects), g_fdisp)
parent_all(list(C['Rear display'].objects), g_rdisp)
parent_all(list(C['Core frame'].objects) + pick('Magnet 10x3 (core', 'M3 heat-set insert (core'), g_slab)

# =========================================================================== STL export (print orientation, mm)
def write_stl(path, objs, xf):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    tris = []
    for o in objs:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        mw = o.matrix_world
        for t in me.loop_triangles:
            tris.append([xf(Vector(mw @ me.vertices[i].co) / S) for i in t.vertices])
        ev.to_mesh_clear()
    with open(path, 'wb') as fh:
        fh.write(b'ANTIVIUM Farm part, millimetres'.ljust(80, b' '))
        fh.write(struct.pack('<I', len(tris)))
        for a, b, c in tris:
            n = (b - a).cross(c - a)
            n = n.normalized() if n.length else n
            fh.write(struct.pack('<12fH', *n, *a, *b, *c, 0))
    return len(tris)

def volume_cm3(o):
    bm = bmesh.new(); bm.from_mesh(o.data)
    v = bm.calc_volume(signed=True) / (S ** 3) / 1000.0
    bm.free(); return abs(v)

os.makedirs(os.path.join(HW, 'stl'), exist_ok=True)
for old in os.listdir(os.path.join(HW, 'stl')):
    if old.endswith('.stl'): os.remove(os.path.join(HW, 'stl', old))
face_down = lambda v: Vector((v.x, -(v.z - Z0), v.y))                       # shell: face on the bed
core_down = lambda v: Vector((v.x, -(v.z - Z0), v.y - P.CORE_Y0))           # core: front face on the bed, channel open upward
top_down = lambda v: Vector((v.x, -v.y, P.BASE_H - v.z))                    # base: top on the bed
as_is = lambda v: Vector((v.x, v.y, v.z))
parts = [('antivium-face-shell-white.stl', [front_shell], face_down, 'White PLA/PETG, print 2 (front + rear)', 2),
         ('antivium-face-shell-logo-black.stl', [front_logo], face_down, 'Black PLA/PETG, same plate & origin as the shell, print 2', 2),
         ('antivium-core-frame.stl', [core], core_down, 'White PLA/PETG', 1),
         ('antivium-base.stl', [base], top_down, 'White PLA/PETG', 1),
         ('antivium-base-plate.stl', [plate], as_is, 'White PLA/PETG', 1)]
report = {}
for fn, objs, xf, note, qty in parts:
    n = write_stl(os.path.join(HW, 'stl', fn), objs, xf)
    vol = sum(volume_cm3(o) for o in objs)
    report[fn] = {'triangles': n, 'solid_volume_cm3': round(vol, 1), 'material': note, 'quantity': qty}
    print(f'STL {fn}: {n} tris, {vol:.1f} cm3 x{qty}')
report['_cable_routes_mm'] = cable_report
json.dump(report, open(os.path.join(HW, 'stl', 'parts.json'), 'w'), indent=2)

# =========================================================================== studio, cameras, render settings
bpy.data.collections.remove(TMP)
world = bpy.data.worlds.new('Studio'); scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.78, 0.79, 0.8, 1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.16

def sweep():
    """Cyclorama: floor that curves up into a back wall."""
    bm = bmesh.new()
    prof = [(-3000 + i * 690, -2.2) for i in range(6)]
    for i in range(6, 13):
        a = math.radians((i - 6) * 15)
        prof.append((450 + 300 * math.sin(a), -2.2 + 300 * (1 - math.cos(a))))
    prof.append((750, 2500))
    rows = [[bm.verts.new(Vector((x, y, z)) * S) for (y, z) in prof] for x in (-3500, 3500)]
    for k in range(len(prof) - 1):
        bm.faces.new((rows[0][k], rows[0][k + 1], rows[1][k + 1], rows[1][k]))
    return mesh_object('Studio sweep', bm, C['Studio'], M['floor'], 80)
floor = sweep()

def look_at(o, target):
    d = (Vector(target) * S - o.location)
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()

def area(name, loc, target, size, power, color=(1, 1, 1)):
    l = bpy.data.lights.new(name, 'AREA')
    l.shape = 'RECTANGLE'; l.size, l.size_y = size[0] * S, size[1] * S
    l.energy = power; l.color = color
    o = link(bpy.data.objects.new(name, l), C['Studio'])
    o.location = Vector(loc) * S
    o.visible_camera = False
    look_at(o, target)
    return o
area('Key light', (-650, -700, 750), (0, 0, 130), (600, 400), 55)
area('Fill light', (800, -450, 300), (0, 0, 120), (500, 500), 16, (0.95, 0.97, 1.0))
area('Rim light', (300, 700, 700), (0, 0, 150), (500, 300), 45)

def camera(name, loc, target, lens=70):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens; cd.clip_start = 0.01; cd.clip_end = 20
    cam = link(bpy.data.objects.new(name, cd), C['Studio'])
    cam.location = Vector(loc) * S
    look_at(cam, target)
    return cam
cams = {
    'hero': camera('Camera: hero', (-560, -980, 520), (0, 12, 128), 70),
    'front': camera('Camera: front', (0, -1500, 160), (0, 15, 150), 120),
    'logo': camera('Camera: logo detail', (-90, -420, 300), (0, 0, Z0 + P.LOGO_ZC - 8), 105),
    'rear': camera('Camera: rear', (600, 1020, 480), (0, 15, 125), 70),
    'exploded': camera('Camera: exploded', (-1250, -1250, 720), (0, 15, 125), 62),
    'cutaway': camera('Camera: cutaway', (860, -190, 330), (-20, 15, 128), 55),
}
scene.camera = cams['hero']
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.render.resolution_x, scene.render.resolution_y = 1920, 1280
scene.render.resolution_percentage = SCALE
try: scene.view_settings.view_transform = 'AgX'; scene.view_settings.look = 'AgX - Punchy'
except Exception: pass

os.makedirs(os.path.join(HW, 'blender'), exist_ok=True)
for img in bpy.data.images:
    if img.source == 'FILE': img.pack()
blend_path = os.path.join(HW, 'blender', 'antivium-farm.blend')
bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
print('saved', blend_path)

if NO_RENDER:
    sys.exit(0)

# =========================================================================== renders
out = os.path.join(HW, 'renders')
os.makedirs(out, exist_ok=True)
def set_explode(v):
    ctrl['explode'] = v
    for o in C['Cables'].objects: o.hide_render = v > 0
    bpy.context.view_layer.update()

def render(name, cam, res=(1920, 1280)):
    if ONLY and name not in ONLY.split(','): return
    scene.camera = cams[cam]
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.filepath = os.path.join(out, name + '.png')
    bpy.ops.render.render(write_still=True)
    print('rendered', name)

def set_screen(m):
    for s in screens: s.data.materials[0] = m

set_explode(0)
render('01-hero', 'hero')
render('02-front', 'front', (1600, 1600))
render('03-logo-detail', 'logo', (1920, 1080))
floor.rotation_euler.z = math.pi      # turn the backdrop around for the rear view
render('04-rear', 'rear')
floor.rotation_euler.z = 0
set_screen(M['screen_colony'])
render('05-hero-colony', 'hero')
set_screen(M['screen_start'])

set_explode(1)
floor.location.z = -110 * S        # the plate group drops below the floor line when exploded
if not ONLY or '06-exploded' in ONLY:
    from bpy_extras.object_utils import world_to_camera_view
    scene.camera = cams['exploded']; scene.render.resolution_x, scene.render.resolution_y = 1920, 1440
    anchors = {}
    # drivers are only evaluated at render time in background mode, so add the explode offsets here
    EXPL = {'Group: slab': (0, 0, 140), 'Group: base plate': (0, 0, -95), 'Group: front shell': (0, -110, 0),
            'Group: front display': (0, -55, 0), 'Group: rear shell': (0, 110, 0), 'Group: rear display': (0, 55, 0)}
    def explode_offset(o):
        off = Vector()
        while o is not None:
            if o.name in EXPL: off += Vector(EXPL[o.name]) * S
            o = o.parent
        return off
    spots = {'front_shell': ('Front shell', (P.SLAB_W / 2 - 15, 0, Z0 + P.SLAB_H - 15)),
             'front_logo': ('Front logo inlay (black)', None),
             'front_display': ('Front display module', (-100, P.DISPLAY_Y0, ZC + 50)),
             'core': ('Core frame', (-P.SLAB_W / 2 + 6, P.CORE_Y0, Z0 + 150)),
             'foam': ('EVA foam press band (front)', (-P.POCKET_W / 2 + 3, P.CORE_Y0, ZC - 40)),
             'rear_display': ('Rear display module', (-110, P.SLAB_D - P.DISPLAY_Y1, ZC + 60)),
             'rear_shell': ('Rear shell', (-P.SLAB_W / 2 + 14, P.SLAB_D, Z0 + 60)),
             'magnet': ('Magnet 10x3 (front shell) 2', None),
             'bolt': ('M3x25 socket head bolt (tongue) 1', None),
             'base': ('Base shell', (120, P.BASE_Y0, 30)),
             'plate': ('Base plate', (110, P.BASE_Y0 + 3, 2)),
             'pi': ('Raspberry Pi 5 PCB', None), 'cooler': ('Active Cooler fan housing', None),
             'button': ('Power button cap', None), 'ballast': ('Ballast: steel flat bar 160x50x6', None),
             'foot': ('Rubber foot 1', None)}
    for key, (obname, local) in spots.items():
        o = bpy.data.objects[obname]
        if local:
            cen = o.matrix_world @ (Vector(local) * S)
        else:
            pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
            cen = sum(pts, Vector()) / 8
        cen += explode_offset(o)
        c2 = world_to_camera_view(scene, scene.camera, cen)
        anchors[key] = [round(c2.x * 1920, 1), round((1 - c2.y) * 1440, 1)]
    json.dump(anchors, open(os.path.join(out, 'exploded-anchors.json'), 'w'), indent=1)
render('06-exploded', 'exploded', (1920, 1440))
set_explode(0)
floor.location.z = 0

# cutaway: slice everything at X = -20 (keep the left half), viewed from the right
if not ONLY or '07-cutaway' in ONLY:
    cutter = box('Section cutter', -20, 400, -400, 400, -50, 600, scene.collection)
    cutter.hide_render = True
    for o in list(scene.objects):
        if o.type == 'MESH' and o is not cutter and o.name != 'Studio sweep':
            m = o.modifiers.new('section', 'BOOLEAN')
            m.operation, m.object, m.solver = 'DIFFERENCE', cutter, 'EXACT'
            m.use_hole_tolerant = True
    for o in C['Cables'].objects: o.hide_render = True
    floor.rotation_euler.z = math.pi / 2
    render('07-cutaway', 'cutaway')
print('done')
