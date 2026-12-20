"""Trace the approved ANTIVIUM artwork into millimetre polygons for the case inlay.

Reads dist/brand/antivium-approved.png (white art on black), keeps the artwork unchanged,
and writes:
  hardware/design/logo_polys.json      polygons (outer + holes) in mm, centred on (0, 0), Y up
  hardware/artwork/logo-inlay-150mm.svg 1:1 black-on-white artwork for vinyl / UV printing
Run with any Python that has opencv-python, numpy and shapely>=2.1.
"""
import json, os, sys
import cv2
import numpy as np
import shapely
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(__file__))
import params as P

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
src = os.path.join(ROOT, 'dist', 'brand', 'antivium-approved.png')
img = cv2.imread(src, cv2.IMREAD_GRAYSCALE)
if img is None or img.shape != (724, 2172):
    raise SystemExit('approved artwork missing or resized; review the trace before continuing')

_, bw = cv2.threshold(img, 128, 255, cv2.THRESH_BINARY)
contours, hier = cv2.findContours(bw, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
hier = hier[0]

ys, xs = np.nonzero(bw)
x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
scale = P.LOGO_W / (x1 - x0)
cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

def to_mm(c):
    c = cv2.approxPolyDP(c, 1.2, True).reshape(-1, 2).astype(float)
    pts = [[round((x - cx) * scale, 4), round(-(y - cy) * scale, 4)] for x, y in c]
    # make orientation consistent: outer CCW, holes CW (in Y-up space)
    return pts

def area(p):
    return 0.5 * sum(p[i][0] * p[i - 1][1] - p[i - 1][0] * p[i][1] for i in range(len(p)))

polys = []
for i, c in enumerate(contours):
    if hier[i][3] != -1 or cv2.contourArea(c) < 20:
        continue
    outer = to_mm(c)
    if area(outer) < 0: outer.reverse()
    holes = []
    j = hier[i][2]
    while j != -1:
        if cv2.contourArea(contours[j]) >= 20:
            h = to_mm(contours[j])
            if area(h) > 0: h.reverse()
            holes.append(h)
        j = hier[j][0]
    polys.append({'outer': outer, 'holes': holes})

# Diagonal pixels touch only at a corner, which leaves self-touching outlines. Fuse them with a
# 0.01 mm buffer (invisible at this size), then triangulate so the solid is watertight.
shape = unary_union([Polygon(p['outer'], p['holes']).buffer(0) for p in polys])
shape = shape.buffer(0.01, join_style='mitre').buffer(-0.005, join_style='mitre').simplify(0.002)
geoms = list(shape.geoms) if isinstance(shape, MultiPolygon) else [shape]
polys = [{'outer': [list(map(lambda v: round(v, 4), c)) for c in g.exterior.coords[:-1]],
          'holes': [[list(map(lambda v: round(v, 4), c)) for c in r.coords[:-1]] for r in g.interiors]} for g in geoms]
verts, index, tris = [], {}, []
def vid(x, y):
    k = (round(x, 4), round(y, 4))
    if k not in index:
        index[k] = len(verts); verts.append(list(k))
    return index[k]
rings = []
for g in geoms:
    g = shapely.geometry.polygon.orient(g, 1.0)          # outer CCW, holes CW
    for r in [g.exterior] + list(g.interiors):
        rings.append([vid(*c) for c in r.coords[:-1]])
    for t in shapely.constrained_delaunay_triangles(g).geoms:
        t = shapely.geometry.polygon.orient(t, 1.0)
        tris.append([vid(*c) for c in t.exterior.coords[:-1]])
w_mm, h_mm = (x1 - x0) * scale, (y1 - y0) * scale
json.dump({'width_mm': round(w_mm, 3), 'height_mm': round(h_mm, 3), 'source': 'dist/brand/antivium-approved.png',
           'px_per_mm': round(1 / scale, 4), 'area_mm2': round(shape.area, 2), 'polygons': polys,
           'mesh': {'verts': verts, 'tris': tris, 'rings': rings}},
          open(os.path.join(os.path.dirname(__file__), 'logo_polys.json'), 'w'))

# 1:1 artwork (mm units) for decal / vinyl / UV print alternatives
pad = 5
d = []
for p in polys:
    for ring in [p['outer']] + p['holes']:
        d.append('M' + ' L'.join(f'{x + w_mm / 2 + pad:.3f},{-y + h_mm / 2 + pad:.3f}' for x, y in ring) + ' Z')
W, H = w_mm + 2 * pad, h_mm + 2 * pad
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.2f}mm" height="{H:.2f}mm" viewBox="0 0 {W:.3f} {H:.3f}">'
       f'<title>ANTIVIUM logo inlay, {P.LOGO_W:.0f} mm wide, 1:1</title>'
       f'<path fill="#000" fill-rule="evenodd" d="{" ".join(d)}"/></svg>\n')
open(os.path.join(ROOT, 'hardware', 'artwork', f'logo-inlay-{P.LOGO_W:.0f}mm.svg'), 'w').write(svg)
print(f'{len(polys)} shapes, {sum(len(p["holes"]) for p in polys)} holes, logo {w_mm:.2f} x {h_mm:.2f} mm')
