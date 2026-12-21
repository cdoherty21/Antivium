"""Build the ANTIVIUM Farm, budget edition, in Blender from params.py.

Produces (all under hardware/budget/)
  blender/antivium-farm-budget.blend    full assembly: freestanding double-sided white slab (two face
                                         shells with black logo inlays, core frame), two bare 10.1"
                                         TTL panels back to back, ONE mainboard (Stamp-P4, panel bias,
                                         backlight drivers, buffers, USB-C, power + reset buttons),
                                         steel ballast, magnets, feet, studio
  stl/*.stl                             printable parts in print orientation, millimetres
  stl/parts.json                        volumes, mass + stability estimate
  renders/*.png                         product, exploded, internals, cutaway, profile, bottom renders
  renders/exploded-anchors.json         balloon anchors for the assembly drawing

Run either way:
  blender -b -P hardware/budget/design/build_model.py -- [--no-render] [--samples 64] [--only 01-hero,...]
  python hardware/budget/design/build_model.py [same flags]      (with the `bpy` module from PyPI)

In the .blend, select the empty "EXPLODE" and drag its "explode" property (0..1) in
Object Properties > Custom Properties to pull the assembly apart.
"""
import bpy, bmesh, json, math, os, random, struct, sys
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import params as P

HW = os.path.abspath(os.path.join(HERE, '..'))                       # hardware/budget
TEX = os.path.abspath(os.path.join(HW, '..', 'blender', 'textures'))  # shared app screenshots
LOGO_JSON = os.path.abspath(os.path.join(HW, '..', 'design', 'logo_polys.json'))
S = 0.001
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
def flag(name, default=None, cast=str):
    if name in argv:
        i = argv.index(name)
        return cast(argv[i + 1]) if default is not None else True
    return default
NO_RENDER = flag('--no-render', None) is True
SAMPLES = flag('--samples', 64, int)
SCALE = flag('--scale', 100, int)
ONLY = flag('--only', '', str)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.length_unit = 'MILLIMETERS'

# --------------------------------------------------------------------------- collections
# --------------------------------------------------------------------------- collections
def coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or scene.collection).children.link(c)
    return c
C = {n: coll(n) for n in ('Front shell', 'Front panel', 'Core frame', 'Rear panel', 'Rear shell', 'Mainboard',
                          'Ballast', 'Cables', 'Hardware', 'Studio')}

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
    'housing': material('Board back housing', (0.035, 0.036, 0.04), 0.5, metal=0.3),
    'pcb_blue': material('PCB blue', (0.02, 0.10, 0.42), 0.45),
    'green': material('Wire green', (0.05, 0.45, 0.08), 0.4),
    'jumper': material('Jumper cap red', (0.55, 0.03, 0.03), 0.45),
    'lens': material('Camera hole ring', (0.02, 0.02, 0.025), 0.2, metal=0.5),
}

def screen_material(name, image_file, strength=2.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(os.path.join(TEX, image_file))
    tex.interpolation = 'Closest'
    nt.links.new(tex.outputs['Color'], b.inputs['Emission Color'])
    b.inputs['Base Color'].default_value = (0.0, 0.0, 0.0, 1)
    b.inputs['Emission Strength'].default_value = strength
    b.inputs['Roughness'].default_value = 0.04
    b.inputs['Coat Weight'].default_value = 1.0
    return m
M['screen_logo'] = screen_material('Screen: boot logo', 'screen-logo.png', 2.2)
M['screen_logo_rear'] = screen_material('Screen: boot logo (rear, L/R mirror off)', 'screen-logo-mirror.png', 2.2)
M['screen_farm'] = screen_material('Screen: farm', 'screen-farm.png', 2.2)
M['white_pcb'] = material('PCB white solder mask', (0.82, 0.83, 0.82), 0.4)
M['silk'] = material('Silkscreen', (0.92, 0.92, 0.9), 0.5)
M['panel_frame'] = material('Panel backlight frame', (0.62, 0.63, 0.65), 0.35, metal=1.0)
M['panel_edge'] = material('Panel glass edge', (0.03, 0.035, 0.04), 0.1, coat=1.0)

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

LOGO = json.load(open(LOGO_JSON))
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


def boxes(name, specs, c, mat):
    """Many axis-aligned boxes (x0, x1, y0, y1, z0, z1) in one mesh object."""
    bm = bmesh.new()
    for x0, x1, y0, y1, z0, z1 in specs:
        v = [bm.verts.new(Vector(p) * S) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                                    (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            bm.faces.new([v[i] for i in f])
    return mesh_object(name, bm, c, mat, 30)


Z0 = P.SLAB_Z0
PZC = Z0 + P.PANEL_ZC            # panel centre height (world)
ZC = Z0 + P.OPEN_ZC              # window centre height (world)
XC = P.OPEN_XC
SCZ = Z0 + P.SLAB_H / 2
YM = P.YM
# everything on the rear side is the front part turned 180 deg about the vertical axis through the mid-plane
ROT_Z = (Matrix.Translation(Vector((0, YM * S, 0))) @ Matrix.Rotation(math.pi, 4, 'Z') @
         Matrix.Translation(Vector((0, -YM * S, 0))))
PB = PZC - P.PANEL_H / 2         # panel bottom edge (world)
MBZ = Z0 + P.MB_Z                # mainboard top face (world)
MBY0, MBY1 = YM - P.MB_W / 2, YM + P.MB_W / 2
ZIF_Y = MBY0 + 0.4               # front ZIF sits on the board's front edge (rear one mirrored)
FPC_RELIEF = (P.FPC_W / 2 + 1.5)

# =========================================================================== FACE SHELL (x2) + logo
def build_shell():
    rings = fillet_rings(P.SLAB_W, P.SLAB_H, P.FRAME_R, SCZ, 0.0, +1)
    rings.append(to3(rrect(P.SLAB_W, P.SLAB_H, P.FRAME_R, 12, 0, SCZ), 'XZ', P.SHELL_D))
    sh = loft('Front shell', rings, C['Front shell'], M['white'])
    boolean(sh, [cyl('peg', P.PEG_D / 2, P.SHELL_D - 0.5, P.SHELL_D + P.PEG_L, x, Z0 + z, 'XZ', TMP, seg=20) for x, z in P.PEGS], 'UNION')
    ch = P.WINDOW_CHAMFER
    win = loft('w', [to3(rrect(P.OPEN_W + 2 * (ch + 0.5), P.OPEN_H + 2 * (ch + 0.5), P.OPEN_R + ch + 0.5, 6, XC, ZC), 'XZ', -0.5),
                     to3(rrect(P.OPEN_W, P.OPEN_H, P.OPEN_R, 6, XC, ZC), 'XZ', ch),
                     to3(rrect(P.OPEN_W, P.OPEN_H, P.OPEN_R, 6, XC, ZC), 'XZ', P.LIP_T + 0.5)], TMP)
    cut = [win, prism('p', rrect(P.POCKET_W, P.POCKET_H, P.POCKET_R, 4, 0, PZC), 'XZ', P.LIP_T, P.SHELL_D + 1, TMP)]
    # the panel FPC and the backlight leads drop out of the pocket into the core's mainboard pocket
    cut.append(box('fpc', P.FPC_X - FPC_RELIEF, P.FPC_X + FPC_RELIEF, P.PANEL_Y0 + 1.0, P.SHELL_D + 1,
                   MBZ + 0.5, PB + 1, TMP))
    cut.append(box('led', P.LED_LEAD_X - 3, P.LED_LEAD_X + 3, P.PANEL_Y0 + 2.0, P.SHELL_D + 1, MBZ + 0.5, PB + 1, TMP))
    for x, z in P.MAGNETS:
        cut.append(cyl('m', P.MAGNET_POCKET_D / 2, P.SHELL_D - P.MAGNET_POCKET_T, P.SHELL_D + 1, x, Z0 + z, 'XZ', TMP, seg=28))
    for x, y in P.FEET:
        if y < YM:
            cut.append(cyl('ft', P.FOOT_D / 2 + 0.2, Z0 - 1, Z0 + P.FOOT_RECESS, x, y, 'XY', TMP, seg=32))
    cut.append(logo_solid('lc', -0.3, P.LOGO_DEPTH, TMP))
    boolean(sh, cut)
    return sh

front_shell = build_shell()
front_logo = logo_solid('Front logo inlay (black)', 0.0, P.LOGO_DEPTH, C['Front shell'], M['logo'])
front_gasket = prism('Front foam gasket 0.5 mm', rrect(P.POCKET_W - 1.0, P.POCKET_H - 1.0, 1.0, 4, 0, PZC), 'XZ',
                     P.LIP_T, P.LIP_T + P.GASKET_T, C['Front shell'], M['foam'])
boolean(front_gasket, [prism('g', rrect(P.OPEN_W + 3, P.OPEN_H + 3, 2, 6, XC, ZC), 'XZ', P.LIP_T - 1, P.LIP_T + 1, TMP)])
rear_shell = copy_xf(front_shell, 'Rear shell', C['Rear shell'], ROT_Z)
rear_logo = copy_xf(front_logo, 'Rear logo inlay (black)', C['Rear shell'], ROT_Z)
rear_gasket = copy_xf(front_gasket, 'Rear foam gasket 0.5 mm', C['Rear shell'], ROT_Z)

# =========================================================================== CORE FRAME
USBC_Y = YM + P.USBC_DY
USBC_ZC = MBZ + P.USBC_H / 2
BTN_Y = YM + P.BTN_DY
BTN_ZC = MBZ + 1.75
WALL_IN = P.MB_POCKET[1]         # inner face of the right wall (pocket end)
BAL = (P.BALLAST_X0, P.BALLAST_X0 + P.BALLAST_L, P.BALLAST_Y0, P.BALLAST_Y0 + P.BALLAST_T,
       Z0 + P.BALLAST_Z0, Z0 + P.BALLAST_Z0 + P.BALLAST_H)
def build_core():
    core = prism('Core frame', rrect(P.SLAB_W, P.SLAB_H, P.FRAME_R, 12, 0, SCZ), 'XZ', P.CORE_Y0, P.CORE_Y1,
                 C['Core frame'], M['white'])
    band = rrect(P.PANEL_W + 1.0, P.PANEL_H + 1.0, 1.0, 4, 0, PZC)
    cut = [prism('win', rrect(P.CORE_WIN_W, P.CORE_WIN_H, P.CORE_WIN_R, 8, 0, PZC), 'XZ', P.CORE_Y0 - 1, P.CORE_Y1 + 1, TMP),
           prism('rf', band, 'XZ', P.CORE_Y0 - 1, P.CORE_Y0 + P.FOAM_RECESS, TMP),
           prism('rr', band, 'XZ', P.CORE_Y1 - P.FOAM_RECESS, P.CORE_Y1 + 1, TMP)]
    px0, px1, pz0, pz1 = P.MB_POCKET
    # mainboard pocket: through the core, closed by the two shells' bottom borders
    cut.append(box('mb', px0, px1, P.CORE_Y0 - 1, P.CORE_Y1 + 1, Z0 + pz0, PB - 1.0, TMP))
    bx0, bx1, by0, by1, bz0, bz1 = BAL
    cut.append(box('ballast', bx0 - 0.5, bx1 + 0.5, by0 - 0.5, P.CORE_Y1 + 1, bz0 - 0.5, bz1 + 0.5, TMP))
    cut.append(prism('usbc', rrect(P.USBC_CUT_W, P.USBC_CUT_H, P.USBC_CUT_H / 2 - 0.01, 8, USBC_Y, USBC_ZC), 'YZ',
                     WALL_IN - 1, P.SLAB_W / 2 + 1, TMP))
    cut.append(prism('usbc_ch', rrect(P.USBC_CUT_W + 1.6, P.USBC_CUT_H + 1.6, P.USBC_CUT_H / 2 + 0.79, 8, USBC_Y, USBC_ZC), 'YZ',
                     P.SLAB_W / 2 - 0.8, P.SLAB_W / 2 + 1, TMP))
    cut.append(cyl('btn', P.BTN_HOLE_D / 2, WALL_IN - 1, P.SLAB_W / 2 + 1, BTN_Y, BTN_ZC, 'YZ', TMP, seg=32))
    cut.append(cyl('btn_cb', 3.7, WALL_IN - 1, WALL_IN + 1.0, BTN_Y, BTN_ZC, 'YZ', TMP, seg=32))   # flange counterbore
    cut.append(cone('btn_ch', P.BTN_HOLE_D / 2, P.BTN_HOLE_D / 2 + 0.8, P.SLAB_W / 2 - 0.8, P.SLAB_W / 2 + 0.01, BTN_Y, BTN_ZC, 'YZ', TMP, seg=32))
    rx, ry = P.RESET_X, YM + P.RESET_DY
    cut.append(cyl('rst', P.RESET_HOLE_D / 2, Z0 - 1, Z0 + P.MB_POCKET[2] + 0.5, rx, ry, 'XY', TMP, seg=20))
    cut.append(cone('rst_ch', P.RESET_HOLE_D / 2 + 1.0, P.RESET_HOLE_D / 2, Z0 - 0.01, Z0 + 1.0, rx, ry, 'XY', TMP, seg=24))
    for x, z in P.MAGNETS:
        cut.append(cyl('mf', P.MAGNET_POCKET_D / 2, P.CORE_Y0 - 1, P.CORE_Y0 + P.MAGNET_POCKET_T, x, Z0 + z, 'XZ', TMP, seg=28))
        cut.append(cyl('mr', P.MAGNET_POCKET_D / 2, P.CORE_Y1 - P.MAGNET_POCKET_T, P.CORE_Y1 + 1, x, Z0 + z, 'XZ', TMP, seg=28))
    for x, z in P.PEGS:
        cut.append(cyl('pf', P.PEG_HOLE_D / 2, P.CORE_Y0 - 1, P.CORE_Y0 + P.PEG_HOLE_L, x, Z0 + z, 'XZ', TMP, seg=20))
        cut.append(cyl('pr', P.PEG_HOLE_D / 2, P.CORE_Y1 - P.PEG_HOLE_L, P.CORE_Y1 + 1, x, Z0 + z, 'XZ', TMP, seg=20))
    labels = (('ANTIVIUM FARM', -40, 4.2, 4.4), ('5V 2A USB-C', -40, -4.0, 2.8),
              ('RESET', rx, 6.2, 2.6), ('HOLD 5 S', rx, -6.2, 2.4))
    for txt, x, dy, size in labels:
        t = text_solid('lbl', txt, size, TMP, depth=1.2)
        t.data.transform(Matrix.Rotation(math.pi, 4, 'Y'))      # reads correctly from below
        t.data.transform(Matrix.Translation(Vector((x, YM + dy, Z0)) * S))
        cut.append(t)
    boolean(core, cut)
    # ribs carrying the mainboard (full core depth, so they print from the bed without supports)
    ribs = [box('rib', x - 3, x + 3, P.CORE_Y0, P.CORE_Y1, Z0 + pz0 - 0.5, MBZ - P.MB_T, TMP) for x, _ in P.MB_SCREWS]
    boolean(core, ribs, 'UNION')
    boolean(core, [cyl('m2', 0.8, MBZ - P.MB_T - 5, MBZ, x, YM + dy, 'XY', TMP, seg=16) for x, dy in P.MB_SCREWS])
    return core
core = build_core()
for side, (y0, y1) in (('front', (P.CORE_Y0, P.CORE_Y0 + P.FOAM_RECESS)), ('rear', (P.CORE_Y1 - P.FOAM_RECESS, P.CORE_Y1))):
    fo = prism(f'EVA foam press band ({side})', rrect(P.PANEL_W + 0.2, P.PANEL_H + 0.2, 1.0, 4, 0, PZC), 'XZ', y0, y1,
               C['Core frame'], M['foam'])
    boolean(fo, [prism('w', rrect(P.CORE_WIN_W + 1.6, P.CORE_WIN_H + 1.6, P.CORE_WIN_R, 8, 0, PZC), 'XZ', y0 - 1, y1 + 1, TMP),
                 box('mbcut', P.MB_POCKET[0], P.MB_POCKET[1], y0 - 1, y1 + 1, Z0, PB + 1.0, TMP)])

# =========================================================================== BARE PANELS (front + rear)
def build_panel(c):
    """10.1" 1024 x 600 TTL panel seen from the front: glass at Y = 3, backlight frame back at Y = 8.4."""
    y0, yg, y1 = P.PANEL_Y0, P.PANEL_Y0 + P.PANEL_GLASS_T, P.PANEL_Y1
    W, H = P.PANEL_W, P.PANEL_H
    parts = [prism('panel TFT glass', rrect(W - 0.4, H - 0.4, 0.4, 2, 0, PZC), 'XZ', y0, yg, c, M['panel_edge']),
             prism('panel backlight frame', rrect(W, H, 0.8, 3, 0, PZC), 'XZ', yg, y1, c, M['panel_frame'])]
    # label + stamped ribs on the back plate
    parts.append(box('panel back label', -40, 10, y1 - 0.02, y1 + 0.06, PZC + 20, PZC + 40, c, M['silk']))
    for k in range(3):
        parts.append(box(f'panel back rib {k+1}', -100 + k * 75, -40 + k * 75, y1 - 0.02, y1 + 0.25, PZC - 52, PZC - 49, c, M['panel_frame']))
    # FPC: leaves the bottom edge, drops through the shell relief, turns back into the core and into the ZIF
    zb, zz = PB, MBZ + P.ZIF_H * 0.55
    fx = P.FPC_X
    path = [(fx, yg + 0.6, zb + 3.0), (fx, yg + 0.6, zb - 0.6), (fx, yg + 1.4, zb - 6.0), (fx, yg + 2.2, zz + 4.0),
            (fx, yg + 4.5, zz + 0.6), (fx, ZIF_Y + 1.0, zz), (fx, ZIF_Y + P.ZIF_D - 0.8, zz)]
    parts.append(strip('panel FPC 50-pin', path, P.FPC_W, P.FPC_T * 3, c, M['ffc']))
    parts.append(box('panel FPC stiffener', fx - P.FPC_W / 2, fx + P.FPC_W / 2, ZIF_Y + 0.8, ZIF_Y + P.ZIF_D - 0.6,
                     zz + 0.15, zz + 0.45, c, M['ffc_end']))
    # driver ICs bonded on the glass ledge are hidden behind the bezel: model the FPC root only
    parts.append(box('panel FPC root', fx - P.FPC_W / 2 - 1, fx + P.FPC_W / 2 + 1, yg - 0.2, yg + 0.8, zb - 0.3, zb + 3.5, c, M['ffc']))
    # backlight leads (2 wires) to the 2-pin socket on the board's front edge
    lx = P.LED_LEAD_X
    for k, (col, dx) in enumerate((('red', -0.8), ('black', 0.8))):
        wire(f'panel backlight lead {col}', [(lx + dx, yg + 2.2, zb + 1.0), (lx + dx, yg + 3.0, zb - 3.0), (lx + dx, yg + 3.6, MBZ + 6),
                                            (lx + dx, MBY0 + 1.0, MBZ + 3.2), (lx + dx, MBY0 + 2.2, MBZ + 2.2)], 0.45, c, M[col])
    # active area (emissive screenshot)
    bm = bmesh.new()
    ax, az = P.ACTIVE_W / 2, P.ACTIVE_H / 2
    vs = [bm.verts.new(Vector((XC + x, y0 - 0.02, ZC + z)) * S) for x, z in ((-ax, -az), (ax, -az), (ax, az), (-ax, az))]
    face = bm.faces.new(vs)
    uv = bm.loops.layers.uv.new('UVMap')
    for loop, t in zip(face.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv].uv = t
    me = bpy.data.meshes.new('panel active area')
    bm.to_mesh(me); bm.free()
    scr_o = link(bpy.data.objects.new('panel active area (1024x600)', me), c)
    me.materials.append(M['screen_farm'])
    parts.append(scr_o)
    return parts, scr_o

front_parts, front_screen = build_panel(C['Front panel'])
for o in front_parts:
    o.name = 'Front ' + o.name
rear_screen = None
for o in front_parts:
    r = copy_xf(o, o.name.replace('Front ', 'Rear ', 1), C['Rear panel'], ROT_Z)
    finish_shading(r)
    if o is front_screen:
        rear_screen = r
        # from behind, the rear panel shows the MIRROR image of the front (its L/R pin is low)
        for d in r.data.uv_layers[0].data:
            d.uv = (1 - d.uv[0], d.uv[1])
screens = [front_screen, rear_screen]

# =========================================================================== MAINBOARD
CM = C['Mainboard']
mb_t0 = MBZ - P.MB_T
pcb = box('Mainboard PCB 186 x 24', P.MB_X0, P.MB_X1, MBY0, MBY1, mb_t0, MBZ, CM, M['pcb_black'])
boolean(pcb, [cyl('mh', 1.1, mb_t0 - 1, MBZ + 1, x, YM + dy, 'XY', TMP, seg=16) for x, dy in P.MB_SCREWS])
def part(name, x0, x1, dy0, dy1, h, mat, z0=None):
    z0 = MBZ if z0 is None else z0
    return box(name, x0, x1, YM + dy0, YM + dy1, z0, z0 + h, CM, mat)
sx, sdy, sw, sd, sh_ = P.STAMP
part('U1 M5Stamp-P4 module (ESP32-P4NRW32)', sx - sw / 2, sx + sw / 2, sdy - sd / 2, sdy + sd / 2, 1.0, M['pcb_blue'])
part('U1 shield can', sx - sw / 2 + 1.5, sx + sw / 2 - 1.5, sdy - sd / 2 + 1.2, sdy + sd / 2 - 1.2, sh_, M['silver'], MBZ + 1.0 - 0.01)
# castellated pads along the long edges
pads = []
for k in range(22):
    x = sx - sw / 2 + 1.4 + k * (sw - 2.8) / 21
    for e in (-1, 1):
        pads.append((x - 0.35, x + 0.35, YM + sdy + e * sd / 2 - 0.5, YM + sdy + e * sd / 2 + 0.5, MBZ, MBZ + 0.05))
boxes('U1 castellated pads', pads, CM, M['gold'])
# FPC connectors: front edge (front panel) and rear edge (rear panel, mirrored X)
for tag, x, dy0, dy1 in (('J2 front panel', P.ZIF_X, -P.MB_W / 2 + 0.4, -P.MB_W / 2 + 0.4 + P.ZIF_D),
                          ('J3 rear panel', -P.ZIF_X, P.MB_W / 2 - 0.4 - P.ZIF_D, P.MB_W / 2 - 0.4)):
    part(f'{tag} FPC connector 50-pin 0.5 mm', x - P.ZIF_L / 2, x + P.ZIF_L / 2, dy0, dy1, P.ZIF_H, M['plastic_dark'])
    flip = (dy0 + 1.6, dy1) if dy0 < 0 else (dy0, dy1 - 1.6)
    part(f'{tag} FPC latch', x - P.ZIF_L / 2 + 1.0, x + P.ZIF_L / 2 - 1.0, *flip, P.ZIF_H + 0.25, M['cap'])
# three 16-bit buffers: two between the FPC connectors, one beside the module
for i, (x, dy) in enumerate(((-7.0, 0.0), (7.0, 0.0), (24.5, 0.0))):
    part(f'U{2+i} 74LVC16244 buffer (TSSOP-48)', x - 6.25, x + 6.25, dy - 3.05, dy + 3.05, 1.1, M['chip'])
    pads = [(x - 6.0 + k * 0.5 - 0.12, x - 6.0 + k * 0.5 + 0.12, YM + dy + e * 3.05 - 0.05 + (0 if e < 0 else -0.95),
             YM + dy + e * 3.05 + (0.95 if e < 0 else 0.05), MBZ, MBZ + 0.4) for k in range(24) for e in (-1, 1)]
    boxes(f'U{2+i} leads', pads, CM, M['silver'])
# panel bias: TPS65150 + boost inductor + VCOM trimmer
part('U5 TPS65150 panel bias (AVDD / VGH / VGL / VCOM)', -48.2, -40.4, -3.2, 3.2, 1.2, M['chip'])
part('L1 boost inductor 4.7 uH', -38.0, -34.0, -9.0, -5.0, 2.0, M['plastic_dark'])
part('RV1 VCOM trimmer', -38.0, -35.0, 5.0, 8.0, 1.5, M['cap'])
cyl('RV1 VCOM trimmer screw', 1.0, MBZ + 1.5, MBZ + 1.8, -36.5, YM + 6.5, 'XY', CM, M['silver'], seg=16)
# backlight LED boost drivers (one per panel)
for i, x in enumerate((84.0, 96.0)):
    part(f'U{6+i} TPS61169 backlight driver ({"front" if i == 0 else "rear"})', x - 1.5, x + 1.5, -7.5, -5.9, 1.1, M['chip'])
    part(f'L{2+i} 10 uH', x - 2.0, x + 2.0, -3.0, 1.0, 2.0, M['plastic_dark'])
    part(f'D{2+i} SS34 Schottky', x - 1.4, x + 1.4, 3.0, 6.0, 1.2, M['chip'])
# panel logic rail and USB input protection
part('U8 SY8089 3.3 V buck (panel VDD)', 103.5, 106.5, -7.5, -5.9, 1.0, M['chip'])
part('L4 2.2 uH', 103.0, 107.0, -3.0, 1.0, 1.6, M['plastic_dark'])
part('F1 polyfuse 2 A 1206', 109.0, 112.2, -9.0, -7.4, 0.9, M['yellow'])
part('D1 TVS SMAJ5.0A', 109.0, 113.4, -5.0, -2.4, 2.1, M['chip'])
cyl('C1 220 uF 10 V', 3.15, MBZ, MBZ + 5.4, 111.0, YM + 4.5, 'XY', CM, M['silver'], seg=28)
cyl('C1 base', 3.3, MBZ, MBZ + 1.0, 111.0, YM + 4.5, 'XY', CM, M['plastic_dark'], seg=4)
# backlight sockets (JST-SH 2-pin): front socket on the front edge, rear socket on the rear edge
for tag, x, e in (('J4 front backlight', P.LED_LEAD_X, -1), ('J5 rear backlight', -P.LED_LEAD_X, 1)):
    d0, d1 = (-P.MB_W / 2 + 0.6, -P.MB_W / 2 + 4.85) if e < 0 else (P.MB_W / 2 - 4.85, P.MB_W / 2 - 0.6)
    part(f'{tag} socket JST-SH 2-pin', x - 2.0, x + 2.0, d0, d1, 2.9, M['cap'])
# USB-C (power + firmware over USB-Serial-JTAG) and the power button at the right end
jx1 = P.SLAB_W / 2 - 0.4
box('J1 USB-C receptacle (power in + flashing)', jx1 - P.USBC_L, jx1, USBC_Y - P.USBC_W / 2, USBC_Y + P.USBC_W / 2,
    MBZ, MBZ + P.USBC_H, CM, M['silver'])
box('J1 tongue', jx1 - 3.0, jx1 + 0.03, USBC_Y - 3.4, USBC_Y + 3.4, MBZ + 0.75, MBZ + P.USBC_H - 0.75, CM, M['chip'])
for i, yy in enumerate((USBC_Y - 1.2, USBC_Y + 1.2)):
    box(f'R{i+1} 5.1k CC', 116.0, 117.6, yy - 0.4, yy + 0.4, MBZ, MBZ + 0.45, CM, M['chip'])
part('SW1 POWER side-push tact switch', P.MB_X1 - 4.6, P.MB_X1 - 0.6, P.BTN_DY - 3.0, P.BTN_DY + 3.0, 3.5, M['silver'])
box('SW1 actuator', P.MB_X1 - 0.6, P.MB_X1 + 0.2, BTN_Y - 1.0, BTN_Y + 1.0, BTN_ZC - 0.75, BTN_ZC + 0.75, CM, M['plastic_dark'])
# reset switch: through-hole 6 x 6 on the UNDERSIDE, actuator above the pinhole
rx, ry = P.RESET_X, YM + P.RESET_DY
box('SW2 RESET tact switch 6x6 (underside)', rx - 3, rx + 3, ry - 3, ry + 3, mb_t0 - 3.5, mb_t0, CM, M['silver'])
cyl('SW2 actuator', 1.75, mb_t0 - 3.5 - 1.5, mb_t0 - 3.5, rx, ry, 'XY', CM, M['plastic_dark'], seg=20)
# small passives scattered along the board for realism (decoupling + pull-ups)
random.seed(4)
passives = []
for k in range(70):
    x = random.uniform(P.MB_X0 + 3, 100)
    if any(a - 1 < x < b + 1 for a, b in ((-48.5, -33), (-16, 31), (39, 69.5), (82, 98.5))):
        continue
    dy = random.choice((-9.5, -7.5, 7.5, 9.5)) + random.uniform(-0.5, 0.5)
    passives.append((x - 0.5, x + 0.5, YM + dy - 0.25, YM + dy + 0.25, MBZ, MBZ + 0.5))
boxes('Passives 0402', passives, CM, M['chip'])
for i, (x, dy) in enumerate(P.MB_SCREWS):
    cyl(f'Mainboard M2x5 screw {i+1}', 1.9, MBZ, MBZ + 1.3, x, YM + dy, 'XY', CM, M['zinc'], seg=20)
# printed power button plunger in the right wall
plunger = loft('Power button plunger (printed)', [to3(circle(3.4, BTN_Y, BTN_ZC, 32), 'YZ', WALL_IN - 0.15),
                                                  to3(circle(3.4, BTN_Y, BTN_ZC, 32), 'YZ', WALL_IN + 0.85)], CM, M['white'])
boolean(plunger, [cyl('shaft', P.BTN_CAP_D / 2, WALL_IN, P.SLAB_W / 2 + P.BTN_PROUD, BTN_Y, BTN_ZC, 'YZ', TMP, seg=32)], 'UNION')

# =========================================================================== BALLAST
ballast = box(f'Ballast: steel bar {P.BALLAST_H:.0f} x {P.BALLAST_T:.0f} x {P.BALLAST_L:.0f}', *BAL, C['Ballast'], M['zinc'])

# =========================================================================== magnets, feet
for i, (x, z) in enumerate(P.MAGNETS):
    cyl(f'Magnet 8x3 (front shell) {i+1}', P.MAGNET_D / 2, P.SHELL_D - P.MAGNET_T, P.SHELL_D, x, Z0 + z, 'XZ', C['Hardware'], M['zinc'], seg=28)
    cyl(f'Magnet 8x3 (core, front) {i+1}', P.MAGNET_D / 2, P.CORE_Y0 + 0.2, P.CORE_Y0 + 0.2 + P.MAGNET_T, x, Z0 + z, 'XZ', C['Hardware'], M['zinc'], seg=28)
    cyl(f'Magnet 8x3 (core, rear) {i+1}', P.MAGNET_D / 2, P.CORE_Y1 - 0.2 - P.MAGNET_T, P.CORE_Y1 - 0.2, x, Z0 + z, 'XZ', C['Hardware'], M['zinc'], seg=28)
    cyl(f'Magnet 8x3 (rear shell) {i+1}', P.MAGNET_D / 2, P.CORE_Y1, P.CORE_Y1 + P.MAGNET_T, x, Z0 + z, 'XZ', C['Hardware'], M['zinc'], seg=28)
for i, (x, y) in enumerate(P.FEET):
    cyl(f'Rubber foot {i+1}', P.FOOT_D / 2, 0.0, P.FOOT_H, x, y, 'XY', C['Hardware'], M['rubber'], seg=32)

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
EXPL = {'Group: slab': (0, 0, 80), 'Group: front shell': (0, -150, 0), 'Group: front panel': (0, -80, 0),
        'Group: rear shell': (0, 150, 0), 'Group: rear panel': (0, 80, 0), 'Group: mainboard': (90, 0, -76),
        'Group: ballast': (-60, 0, -76)}
g_slab = empty('Group: slab')
G = {k: empty(k, g_slab) for k in EXPL if k != 'Group: slab'}
G['Group: slab'] = g_slab
def drive(ob, axis, dist):
    fc = ob.driver_add('delta_location', axis)
    d = fc.driver
    d.type = 'SCRIPTED'
    v = d.variables.new()
    v.name, v.type = 'f', 'SINGLE_PROP'
    v.targets[0].id = ctrl
    v.targets[0].data_path = '["explode"]'
    d.expression = f'f*{dist * S:.4f}'
for k, off in EXPL.items():
    for ax_, dv in enumerate(off):
        if dv: drive(G[k], ax_, dv)
def parent_all(objs, g):
    for o in objs:
        if o.parent is None and o.type in ('MESH', 'CURVE'): o.parent = g
HWO = list(C['Hardware'].objects)
pick = lambda *pre: [o for o in HWO if o.name.startswith(pre)]
feet = pick('Rubber foot')
cy_ = lambda o: sum((o.matrix_world @ Vector(c_)).y for c_ in o.bound_box) / 8 / S
front_feet = [f for f in feet if cy_(f) < YM]
rear_feet = [f for f in feet if cy_(f) >= YM]
parent_all(list(C['Front shell'].objects) + pick('Magnet 8x3 (front shell)') + front_feet, G['Group: front shell'])
parent_all(list(C['Rear shell'].objects) + pick('Magnet 8x3 (rear shell)') + rear_feet, G['Group: rear shell'])
parent_all(list(C['Front panel'].objects), G['Group: front panel'])
parent_all(list(C['Rear panel'].objects), G['Group: rear panel'])
parent_all(list(C['Mainboard'].objects), G['Group: mainboard'])
parent_all(list(C['Ballast'].objects), G['Group: ballast'])
parent_all(list(C['Core frame'].objects) + pick('Magnet 8x3 (core'), g_slab)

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
        fh.write(b'ANTIVIUM Farm budget part, millimetres'.ljust(80, b' '))
        fh.write(struct.pack('<I', len(tris)))
        for a, b, c in tris:
            n = (b - a).cross(c - a)
            n = n.normalized() if n.length else n
            fh.write(struct.pack('<12fH', *n, *a, *b, *c, 0))
    return len(tris)

def mass_props(o):
    """Volume (cm3) and centroid (mm, world) of a closed mesh by signed tetrahedra."""
    me = o.data
    me.calc_loop_triangles()
    mw = o.matrix_world
    vol, cen = 0.0, Vector()
    for t in me.loop_triangles:
        a, b, c = (mw @ me.vertices[i].co / S for i in t.vertices)
        v = a.dot(b.cross(c)) / 6.0
        vol += v; cen += v * (a + b + c) / 4.0
    return abs(vol) / 1000.0, (cen / vol if vol else cen)

os.makedirs(os.path.join(HW, 'stl'), exist_ok=True)
for old in os.listdir(os.path.join(HW, 'stl')):
    if old.endswith('.stl'): os.remove(os.path.join(HW, 'stl', old))
face_down = lambda v: Vector((v.x, -(v.z - Z0), v.y))                       # shell: face on the bed
core_down = lambda v: Vector((v.x, -(v.z - Z0), v.y - P.CORE_Y0))           # core: front face on the bed
plunger_down = lambda v: Vector((v.y - BTN_Y, v.z - BTN_ZC, v.x - (WALL_IN - 0.15)))   # flange on the bed
parts = [('antivium-budget-face-shell-white.stl', [front_shell], face_down, 'White PLA/PETG, print 2 (front + rear)', 2),
         ('antivium-budget-face-shell-logo-black.stl', [front_logo], face_down, 'Black PLA/PETG, same plate & origin as the shell, print 2', 2),
         ('antivium-budget-core-frame.stl', [core], core_down, 'White PLA/PETG', 1),
         ('antivium-budget-power-button.stl', [plunger], plunger_down, 'White PLA/PETG, flange down', 1)]
report = {}
for fn, objs, xf, note, qty in parts:
    n = write_stl(os.path.join(HW, 'stl', fn), objs, xf)
    vol = sum(mass_props(o)[0] for o in objs)
    report[fn] = {'triangles': n, 'solid_volume_cm3': round(vol, 1), 'material': note, 'quantity': qty}
    print(f'STL {fn}: {n} tris, {vol:.1f} cm3 x{qty}')

# --------------------------------------------------------------------------- mass + stability estimate
items = []
for o in (front_shell, rear_shell, core):
    v, c_ = mass_props(o)
    items.append((o.name, v * P.PLA_DENSITY * P.PRINT_FILL, c_))
for o in (front_logo, rear_logo):
    v, c_ = mass_props(o); items.append((o.name, v * P.PLA_DENSITY, c_))
items.append(('Front panel (estimate)', P.PANEL_MASS, Vector((0, (P.PANEL_Y0 + P.PANEL_Y1) / 2, PZC))))
items.append(('Rear panel (estimate)', P.PANEL_MASS, Vector((0, 2 * YM - (P.PANEL_Y0 + P.PANEL_Y1) / 2, PZC))))
bv, bc = mass_props(ballast)
items.append(('Steel ballast', bv * P.STEEL_DENSITY, bc))
nm = len(P.MAGNETS) * 4
items.append((f'Magnets {nm} x 1.1 g', nm * 1.1, Vector((0, YM, Z0 + 110))))
items.append(('Mainboard + FPCs', 30.0, Vector((40, YM, MBZ))))
def stab(its):
    m = sum(w for _, w, _ in its)
    zc_ = sum(w * c_.z for _, w, c_ in its) / m
    g = 9.81
    return {'mass_g': round(m), 'com_height_mm': round(zc_, 1),
            'tip_angle_deg': round(math.degrees(math.atan(P.TIP_PIVOT / zc_)), 1),
            'push_to_tip_at_top_edge_N': round(m / 1000 * g * P.TIP_PIVOT / P.TOTAL_H, 2),
            'push_to_tip_at_screen_centre_N': round(m / 1000 * g * P.TIP_PIVOT / ZC, 2)}
report['_stability'] = {'pivot_from_midplane_mm': P.TIP_PIVOT, 'top_edge_height_mm': P.TOTAL_H,
                        'screen_centre_height_mm': round(ZC, 1),
                        'with_ballast': stab(items), 'without_ballast': stab([i for i in items if i[0] != 'Steel ballast']),
                        'items': [{'part': n_, 'mass_g': round(w), 'z_mm': round(c_.z, 1)} for n_, w, c_ in items]}
print('stability:', report['_stability']['with_ballast'], report['_stability']['without_ballast'])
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
    prof = [(-3000 + i * 690, 0.0) for i in range(6)]
    for i in range(6, 13):
        a = math.radians((i - 6) * 15)
        prof.append((450 + 300 * math.sin(a), 300 * (1 - math.cos(a))))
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
area('Key light', (-650, -700, 700), (0, 0, 100), (600, 400), 50)
area('Fill light', (800, -450, 260), (0, 0, 90), (500, 500), 15, (0.95, 0.97, 1.0))
area('Rim light', (300, 700, 650), (0, 0, 120), (500, 300), 42)

def camera(name, loc, target, lens=70):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens; cd.clip_start = 0.01; cd.clip_end = 20
    cam = link(bpy.data.objects.new(name, cd), C['Studio'])
    cam.location = Vector(loc) * S
    look_at(cam, target)
    return cam
cams = {
    'hero': camera('Camera: hero', (-520, -900, 420), (0, 23, 96), 70),
    'front': camera('Camera: front', (0, -1400, 110), (0, 23, 103), 120),
    'logo': camera('Camera: logo detail', (-80, -400, 260), (0, 0, Z0 + P.LOGO_ZC - 8), 105),
    'rear': camera('Camera: rear', (560, 960, 400), (0, 23, 94), 70),
    'exploded': camera('Camera: exploded', (1250, -1000, 640), (25, 30, 105), 88),
    'internals': camera('Camera: internals', (360, 700, 380), (25, 23, 70), 52),
    'mainboard': camera('Camera: mainboard', (30, -200, 230), (35, 23, 11), 40),
    'cutaway': camera('Camera: cutaway', (620, -60, 170), (0, 23, 60), 70),
    'profile': camera('Camera: profile', (900, 120, 60), (120, 23, 40), 70),
    'bottom': camera('Camera: bottom', (260, -330, -250), (40, 23, 2), 70),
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
blend_path = os.path.join(HW, 'blender', 'antivium-farm-budget.blend')
bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
print('saved', blend_path)

if NO_RENDER:
    sys.exit(0)

# =========================================================================== renders
out = os.path.join(HW, 'renders')
os.makedirs(out, exist_ok=True)
def set_explode(v):
    ctrl['explode'] = v
    bpy.context.view_layer.update()

def render(name, cam, res=(1920, 1280)):
    if ONLY and name not in ONLY.split(','): return
    scene.camera = cams[cam]
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.filepath = os.path.join(out, name + '.png')
    bpy.ops.render.render(write_still=True)
    print('rendered', name, flush=True)

def set_screens(logo):
    front_screen.data.materials[0] = M['screen_logo'] if logo else M['screen_farm']
    rear_screen.data.materials[0] = M['screen_logo_rear'] if logo else M['screen_farm']

set_explode(0)
set_screens(False)
render('01-hero', 'hero')
render('02-front', 'front', (1600, 1400))
render('03-logo-detail', 'logo', (1920, 1080))
floor.rotation_euler.z = math.pi      # turn the backdrop around for the rear view
render('04-rear', 'rear')
floor.rotation_euler.z = math.pi / 2
render('09-profile', 'profile', (1600, 1100))
floor.rotation_euler.z = 0
set_screens(True)
render('05-hero-logo', 'hero')
set_screens(False)
floor.hide_render = True
render('10-bottom', 'bottom', (1600, 1100))
floor.hide_render = False

# mainboard on its own
if not ONLY or '11-mainboard' in ONLY:
    keep = set(C['Mainboard'].objects) | {floor}
    alone = [o for o in scene.objects if o.type in ('MESH', 'CURVE') and o not in keep]
    for o in alone: o.hide_render = True
    render('11-mainboard', 'mainboard', (1920, 1080))
    for o in alone: o.hide_render = False

# internals: rear shell and rear panel lifted away, seen from behind
hidden = list(C['Rear shell'].objects) + list(C['Rear panel'].objects) + pick('Magnet 8x3 (rear shell)') + rear_feet
for o in hidden: o.hide_render = True
floor.rotation_euler.z = math.pi
render('07-internals', 'internals')
floor.rotation_euler.z = 0
for o in hidden: o.hide_render = False

set_explode(1)
if not ONLY or '06-exploded' in ONLY:
    from bpy_extras.object_utils import world_to_camera_view
    scene.camera = cams['exploded']; scene.render.resolution_x, scene.render.resolution_y = 1920, 1440
    anchors = {}
    def explode_offset(o):      # drivers are only evaluated at render time in background mode
        off = Vector()
        while o is not None:
            if o.name in EXPL: off += Vector(EXPL[o.name]) * S
            o = o.parent
        return off
    spots = {'front_shell': ('Front shell', (P.SLAB_W / 2 - 15, 0, Z0 + P.SLAB_H - 15)),
             'front_logo': ('Front logo inlay (black)', None),
             'front_panel': ('Front panel TFT glass', (-90, P.PANEL_Y0, PZC + 45)),
             'core': ('Core frame', (-P.SLAB_W / 2 + 6, P.CORE_Y0, Z0 + 150)),
             'foam': ('EVA foam press band (front)', (-P.PANEL_W / 2 + 3, P.CORE_Y0, PZC + 30)),
             'rear_panel': ('Rear panel backlight frame', (-60, 2 * YM - P.PANEL_Y1, PZC + 40)),
             'rear_shell': ('Rear shell', (P.SLAB_W / 2 - 14, P.SLAB_D, Z0 + P.SLAB_H - 14)),
             'magnet': ('Magnet 8x3 (front shell) 2', None),
             'mainboard': ('Mainboard PCB 186 x 24', (-30, YM, MBZ)),
             'stamp': ('U1 shield can', None), 'usbc': ('J1 USB-C receptacle (power in + flashing)', None),
             'button': ('Power button plunger (printed)', None), 'reset': ('SW2 RESET tact switch 6x6 (underside)', None),
             'fpc': ('Front panel FPC 50-pin', (P.FPC_X, P.PANEL_Y1, PB - 4)),
             'ballast': (ballast.name, None), 'foot': ('Rubber foot 1', None),
             'gasket': ('Front foam gasket 0.5 mm', (-P.POCKET_W / 2 + 2, P.LIP_T, PZC + 30))}
    for key, (obname, local) in spots.items():
        o = bpy.data.objects[obname]
        if local:
            cen = o.matrix_world @ (Vector(local) * S)
        else:
            pts = [o.matrix_world @ Vector(c_) for c_ in o.bound_box]
            cen = sum(pts, Vector()) / 8
        cen += explode_offset(o)
        c2 = world_to_camera_view(scene, scene.camera, cen)
        anchors[key] = [round(c2.x * 1920, 1), round((1 - c2.y) * 1440, 1)]
    json.dump(anchors, open(os.path.join(out, 'exploded-anchors.json'), 'w'), indent=1)
render('06-exploded', 'exploded', (1920, 1440))
set_explode(0)

# cutaway through the panel FPCs and the FPC connectors (X = FPC_X): keep the left part, view from the right
if not ONLY or '08-cutaway' in ONLY:
    xcut = P.FPC_X + 0.03
    cutter = box('Section cutter', xcut, 400, -400, 400, -50, 600, scene.collection)
    cutter.hide_render = True
    for o in list(scene.objects):
        if o.type == 'MESH' and o is not cutter and o.name != 'Studio sweep':
            m = o.modifiers.new('section', 'BOOLEAN')
            m.operation, m.object, m.solver = 'DIFFERENCE', cutter, 'EXACT'
            m.use_hole_tolerant = True
    floor.rotation_euler.z = math.pi / 2
    render('08-cutaway', 'cutaway')
print('done')
