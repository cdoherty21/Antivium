"""Extract drawing views from hardware/blender/antivium-farm.blend.

* Elevations: Freestyle line renders from exact orthographic cameras (white lines on transparent),
  visible edges solid, hidden edges dashed. Written to hardware/drawings/_views/<name>.png with the
  view frame recorded in views.json so make_drawings.py can overlay dimensions at true scale.
* Sections: every listed part is sliced with a plane (bmesh bisect) and the cut outlines are
  written to views.json as closed loops in millimetres.

Run after build_model.py:
  python hardware/design/extract_views.py         (bpy module)  or  blender -b -P ... --
"""
import bpy, bmesh, json, math, os, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import params as P
HW = os.path.abspath(os.path.join(HERE, '..'))
OUT = os.path.join(HW, 'drawings', '_views')
os.makedirs(OUT, exist_ok=True)
S = 0.001
PX_PER_MM = 8

bpy.ops.wm.open_mainfile(filepath=os.path.join(HW, 'blender', 'antivium-farm.blend'))
scene = bpy.context.scene
vl = bpy.context.view_layer

PRINTED = ['Front shell', 'Rear shell', 'Core frame', 'Base shell', 'Base plate']
BUTTON = ['Power button bezel', 'Power button cap']
FEET = [f'Rubber foot {i}' for i in range(1, 5)]

# ------------------------------------------------------------------ freestyle setup
holdout = bpy.data.materials.new('holdout')
holdout.use_nodes = True
nt = holdout.node_tree
nt.nodes.clear()
out = nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(nt.nodes.new('ShaderNodeHoldout').outputs[0], out.inputs['Surface'])
vl.material_override = holdout
scene.render.engine = 'CYCLES'
scene.cycles.samples = 1
scene.cycles.use_denoising = False
scene.render.film_transparent = True
scene.render.use_freestyle = True
scene.render.line_thickness_mode = 'ABSOLUTE'
scene.render.line_thickness = 1.0
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
fs = vl.freestyle_settings
fs.crease_angle = math.radians(150)
fs.as_render_pass = False
for ls in list(fs.linesets): fs.linesets.remove(ls)

def lineset(name, visibility, color, thickness, dashed=False):
    ls = fs.linesets.new(name)
    ls.select_by_visibility = True
    ls.visibility = visibility
    ls.select_by_edge_types = True
    ls.select_silhouette = ls.select_border = ls.select_crease = True
    ls.select_external_contour = True
    st = bpy.data.linestyles.new(name)
    st.color = color
    st.thickness = thickness
    st.alpha = 1.0
    if dashed:
        st.use_dashed_line = True
        st.dash1, st.gap1 = 7, 5
    ls.linestyle = st
    return ls
LS_VIS = lineset('visible', 'VISIBLE', (1, 1, 1), 2.6)
LS_HID = lineset('hidden', 'HIDDEN', (0.72, 0.86, 1.0), 1.4, dashed=True)

cam_data = bpy.data.cameras.new('draw')
cam_data.type = 'ORTHO'
cam = bpy.data.objects.new('draw', cam_data)
scene.collection.objects.link(cam)
scene.camera = cam

DIRS = {  # camera position direction, up vector  (camera looks back toward the model)
    'front': (Vector((0, -1, 0)), Vector((0, 0, 1))),
    'rear': (Vector((0, 1, 0)), Vector((0, 0, 1))),
    'right': (Vector((1, 0, 0)), Vector((0, 0, 1))),
    'left': (Vector((-1, 0, 0)), Vector((0, 0, 1))),
    'top': (Vector((0, 0, 1)), Vector((0, 1, 0))),
    'bottom': (Vector((0, 0, -1)), Vector((0, -1, 0))),
}
views = {}

def render_view(name, objects, direction, center, w_mm, h_mm, hidden=True):
    for o in scene.objects:
        if o.type in ('MESH', 'CURVE'):
            o.hide_render = o.name not in objects
    LS_HID.show_render = hidden
    d, up = DIRS[direction]
    c = Vector(center) * S
    cam.location = c + d * 2.0
    # camera looks along its local -Z, so local +Z = d; local +Y = page up; +X = page right
    from mathutils import Matrix
    x = up.cross(d)
    cam.rotation_euler = Matrix((x, up, d)).transposed().to_euler()
    views_axes = {'right': [round(v, 3) for v in x], 'up': [round(v, 3) for v in up]}
    cam_data.ortho_scale = max(w_mm, h_mm) * S
    cam_data.clip_start, cam_data.clip_end = 0.01, 5.0
    scene.render.resolution_x = int(round(w_mm * PX_PER_MM))
    scene.render.resolution_y = int(round(h_mm * PX_PER_MM))
    cam_data.sensor_fit = 'HORIZONTAL' if w_mm >= h_mm else 'VERTICAL'
    scene.render.filepath = os.path.join(OUT, name + '.png')
    bpy.ops.render.render(write_still=True)
    views[name] = {'png': name + '.png', 'direction': direction, 'center': list(center), 'w_mm': w_mm, 'h_mm': h_mm, **views_axes}
    print('view', name)

Z0 = P.SLAB_Z0
BYC = (P.BASE_Y0 + P.BASE_Y1) / 2
YM = P.YM
ASSY = PRINTED + BUTTON + FEET + ['Front display cover glass', 'Rear display cover glass']   # glass occludes
# general arrangement (visible edges only)
render_view('ga_front', ASSY, 'front', (0, YM, P.TOTAL_H / 2 - 2), 300, 285, hidden=False)
render_view('ga_right', ASSY, 'right', (0, BYC, P.TOTAL_H / 2 - 2), 130, 285, hidden=False)
render_view('ga_top', ASSY, 'top', (0, BYC, 0), 300, 130, hidden=False)
render_view('ga_rear', ASSY, 'rear', (0, YM, P.TOTAL_H / 2 - 2), 300, 285, hidden=False)
# parts
SC = Z0 + P.SLAB_H / 2
render_view('shell_front', ['Front shell'], 'front', (0, 0, SC - 6), 300, 250)
render_view('shell_back', ['Front shell'], 'rear', (0, 0, SC - 6), 300, 250, hidden=False)
render_view('shell_bottom', ['Front shell'], 'bottom', (0, P.SHELL_D / 2 + 1.5, 0), 300, 30, hidden=False)
render_view('core_front', ['Core frame'], 'front', (0, YM, SC - 6), 300, 250, hidden=False)
render_view('core_bottom', ['Core frame'], 'bottom', (0, YM, 0), 300, 30, hidden=False)
render_view('base_top', ['Base shell'], 'top', (0, BYC, 0), 300, 130)
render_view('base_bottom', ['Base shell'], 'bottom', (0, BYC, 0), 300, 130, hidden=False)
render_view('base_front', ['Base shell'], 'front', (0, BYC, P.BASE_H / 2), 300, 60, hidden=False)
render_view('base_left', ['Base shell'], 'left', (0, BYC, P.BASE_H / 2), 130, 60, hidden=False)
render_view('base_right', ['Base shell'], 'right', (0, BYC, P.BASE_H / 2), 130, 60, hidden=False)
render_view('plate_top', ['Base plate'], 'top', (0, BYC, 0), 300, 130, hidden=False)

# ------------------------------------------------------------------ sections
def section(name, objects, axis, at):
    no = {'x': Vector((1, 0, 0)), 'y': Vector((0, 1, 0)), 'z': Vector((0, 0, 1))}[axis]
    co = no * at * S
    proj = {'x': (1, 2), 'y': (0, 2), 'z': (0, 1)}[axis]
    dg = bpy.context.evaluated_depsgraph_get()
    parts = []
    for on, cls in objects:
        o = bpy.data.objects.get(on)
        if o is None: continue
        bm = bmesh.new()
        bm.from_object(o, dg)
        bm.transform(o.matrix_world)
        res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no, dist=1e-9)
        edges = [e for e in res['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]
        adj = {}
        key = lambda v: (round(v.co[proj[0]] / S, 4), round(v.co[proj[1]] / S, 4))
        for e in edges:
            a, b = key(e.verts[0]), key(e.verts[1])
            if a == b: continue
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
        loops, seen = [], set()
        for start in list(adj):
            if start in seen: continue
            loop, prev, cur = [start], None, start
            seen.add(start)
            while True:
                nxt = [n for n in adj[cur] if n != prev and (n not in seen or (n == start and len(loop) > 2))]
                if not nxt: break
                prev, cur = cur, nxt[0]
                if cur == start: break
                loop.append(cur); seen.add(cur)
            if len(loop) > 2: loops.append(loop)
        bm.free()
        if loops: parts.append({'name': on, 'cls': cls, 'loops': loops})
    views[name] = {'section': True, 'axis': axis, 'at': at, 'parts': parts}
    print('section', name, len(parts), 'parts')

SLAB_PARTS = [('Front shell', 'print'), ('Rear shell', 'print'), ('Core frame', 'print'),
              ('Front logo inlay (black)', 'logo'), ('Rear logo inlay (black)', 'logo'),
              ('Front foam gasket 0.5 mm', 'foam'), ('Rear foam gasket 0.5 mm', 'foam'),
              ('Front display cover glass', 'glass'), ('Front display module', 'metal'),
              ('Rear display cover glass', 'glass'), ('Rear display module', 'metal'),
              ('EVA foam press band (front)', 'foam'), ('EVA foam press band (rear)', 'foam'),
              ('Magnet 10x3 (front shell) 4', 'steel'), ('Magnet 10x3 (core, front) 4', 'steel'),
              ('Magnet 10x3 (core, rear) 4', 'steel'), ('Magnet 10x3 (rear shell) 4', 'steel'),
              ('Base shell', 'print'), ('Base plate', 'print')]
section('sec_A', SLAB_PARTS, 'x', 105.0)
E_PARTS = [('Front shell', 'print'), ('Rear shell', 'print'), ('Core frame', 'print'), ('Base shell', 'print'),
           ('M3x25 socket head bolt (tongue) 2', 'steel'), ('M3x25 bolt shank 2', 'steel'), ('M3 hex nut (tongue) 2', 'metal')]
section('sec_E', E_PARTS, 'x', 70.0)
B_PARTS = [('Base shell', 'print'), ('Base plate', 'print'), ('Front shell', 'print'), ('Rear shell', 'print'),
           ('Core frame', 'print'), ('Raspberry Pi 5 PCB', 'pcb'), ('Active Cooler base', 'metal'),
           ('M3x10 socket head screw (tongue) 1', 'steel'), ('M3 heat-set insert (core tongue) 1', 'brass')]
B_PARTS += [(o.name, 'metal') for o in bpy.data.objects if o.name.startswith('Active Cooler fin')]
section('sec_B', B_PARTS, 'x', -92.0)

json.dump({'px_per_mm': PX_PER_MM, 'views': views}, open(os.path.join(OUT, 'views.json'), 'w'))
print('wrote', os.path.join(OUT, 'views.json'))
