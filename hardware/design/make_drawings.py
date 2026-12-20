"""Compose the ANTIVIUM Farm blueprint sheets (A3 landscape SVG) and the combined PDF.

Inputs: params.py, logo_polys.json, hardware/drawings/_views (from extract_views.py),
        hardware/renders (from build_model.py), hardware/stl/parts.json
Output: hardware/drawings/sheet-0N-*.svg and hardware/drawings/antivium-farm-blueprints.pdf
        (PDF needs Node + Playwright: node hardware/design/sheets_to_pdf.cjs)
"""
import base64, datetime, html, json, math, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import params as P
HW = os.path.abspath(os.path.join(HERE, '..'))
DR = os.path.join(HW, 'drawings')
VJ = json.load(open(os.path.join(DR, '_views', 'views.json')))
VIEWS = VJ['views']
LOGO = json.load(open(os.path.join(HERE, 'logo_polys.json')))
PARTS = json.load(open(os.path.join(HW, 'stl', 'parts.json')))
DATE = '2026-12-20'
REV = 'A'

BG, INK, DIM, FAINT = '#123f74', '#f2f8ff', '#cfe6ff', '#7fa8d6'
Z0 = P.SLAB_Z0
ZC = Z0 + P.OPEN_ZC
f1 = lambda v: (f'{v:.2f}'.rstrip('0').rstrip('.'))

def png64(path, photo=False, crop=None):
    """Embed an image. Renders (photo=True) are downscaled to JPEG to keep the sheets small."""
    if photo:
        try:
            import io
            from PIL import Image
            im = Image.open(path).convert('RGB')
            if crop: im = im.crop(crop)
            im.thumbnail((1400, 1400))
            buf = io.BytesIO(); im.save(buf, 'JPEG', quality=88)
            return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()
        except ImportError:
            pass
    return 'data:image/png;base64,' + base64.b64encode(open(path, 'rb').read()).decode()

class Sheet:
    def __init__(self, num, title, scale, subtitle=''):
        self.num, self.title, self.scale, self.subtitle = num, title, scale, subtitle
        self.el = []
    def add(self, s): self.el.append(s)
    def text(self, x, y, s, size=2.6, anchor='start', weight='normal', fill=INK, rot=0, cls=''):
        t = f' transform="rotate({rot} {x:.2f} {y:.2f})"' if rot else ''
        self.add(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" fill="{fill}"{t}>{html.escape(str(s))}</text>')
    def line(self, x1, y1, x2, y2, w=0.25, col=INK, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ''
        self.add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{col}" stroke-width="{w}"{d}/>')
    def rect(self, x, y, w, h, sw=0.3, col=INK, fill='none', rx=0):
        self.add(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{rx}" stroke="{col}" stroke-width="{sw}" fill="{fill}"/>')
    def arrow(self, x, y, ang, size=2.2, col=DIM):
        a = math.radians(ang)
        p1 = (x - size * math.cos(a) + 0.7 * math.sin(a), y - size * math.sin(a) - 0.7 * math.cos(a))
        p2 = (x - size * math.cos(a) - 0.7 * math.sin(a), y - size * math.sin(a) + 0.7 * math.cos(a))
        self.add(f'<path d="M{x:.2f},{y:.2f} L{p1[0]:.2f},{p1[1]:.2f} L{p2[0]:.2f},{p2[1]:.2f} Z" fill="{col}"/>')
    def label(self, x, y, s, size=3.6):
        self.text(x, y, s, size, 'middle', 'bold')
        w = len(s) * size * 0.6
        self.line(x - w / 2, y + 1.2, x + w / 2, y + 1.2, 0.3)
    def note(self, x, y, lines, size=2.4, lh=3.4):
        for i, l in enumerate(lines): self.text(x, y + i * lh, l, size)
    def leader(self, x, y, tx, ty, s, size=2.4):
        self.line(x, y, tx, ty, 0.2, DIM)
        self.add(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="0.5" fill="{DIM}"/>')
        right = tx >= x
        self.line(tx, ty, tx + (4 if right else -4), ty, 0.2, DIM)
        self.text(tx + (5 if right else -5), ty + 0.9, s, size, 'start' if right else 'end', fill=DIM)

    # dimension between two sheet points; orient h or v; off = sheet mm from the first point's line
    def dim(self, a, b, orient, off, text, size=2.6, ext=True):
        (x1, y1), (x2, y2) = a, b
        if orient == 'h':
            yl = (min(y1, y2) if off < 0 else max(y1, y2)) + off
            if ext:
                s = 1 if yl > y1 else -1
                self.line(x1, y1 + s * 1.0, x1, yl + s * 1.5, 0.15, DIM)
                s = 1 if yl > y2 else -1
                self.line(x2, y2 + s * 1.0, x2, yl + s * 1.5, 0.15, DIM)
            lo, hi = sorted((x1, x2))
            self.line(lo, yl, hi, yl, 0.18, DIM)
            if hi - lo > 7:
                self.arrow(lo, yl, 180); self.arrow(hi, yl, 0)
                self.text((lo + hi) / 2, yl - 1.0, text, size, 'middle', fill=DIM)
            else:
                self.arrow(lo, yl, 0); self.arrow(hi, yl, 180)
                self.line(hi, yl, hi + 4, yl, 0.18, DIM)
                self.text(hi + 4.5, yl + 0.9, text, size, 'start', fill=DIM)
        else:
            xl = (min(x1, x2) if off < 0 else max(x1, x2)) + off
            if ext:
                s = 1 if xl > x1 else -1
                self.line(x1 + s * 1.0, y1, xl + s * 1.5, y1, 0.15, DIM)
                s = 1 if xl > x2 else -1
                self.line(x2 + s * 1.0, y2, xl + s * 1.5, y2, 0.15, DIM)
            lo, hi = sorted((y1, y2))
            self.line(xl, lo, xl, hi, 0.18, DIM)
            if hi - lo > 7:
                self.arrow(xl, lo, 270); self.arrow(xl, hi, 90)
                self.text(xl - 1.0, (lo + hi) / 2, text, size, 'middle', fill=DIM, rot=-90)
            else:
                self.arrow(xl, lo, 90); self.arrow(xl, hi, 270)
                self.line(xl, hi, xl, hi + 4, 0.18, DIM)
                self.text(xl - 1.0, hi + 4.5, text, size, 'end', fill=DIM, rot=-90)

    def frame(self, total):
        W, H = 420, 297
        self.add(f'<rect x="0" y="0" width="{W}" height="{H}" fill="{BG}"/>')
        self.add(f'<rect x="0" y="0" width="{W}" height="{H}" fill="url(#grid)"/>')
        self.rect(8, 8, W - 16, H - 16, 0.6)
        self.rect(10, 10, W - 20, H - 20, 0.2)
        for i in range(1, 8):   # zone ticks
            x = 10 + i * (W - 20) / 8
            self.line(x, 8, x, 10, 0.3); self.line(x, H - 10, x, H - 8, 0.3)
        for i in range(1, 6):
            y = 10 + i * (H - 20) / 6
            self.line(8, y, 10, y, 0.3); self.line(W - 10, y, W - 8, y, 0.3)
        # title block
        x0, y0, w, h = W - 10 - 178, H - 10 - 38, 178, 38
        self.rect(x0, y0, w, h, 0.5, fill=BG)
        self.line(x0, y0 + 11, x0 + w, y0 + 11, 0.3)
        self.line(x0, y0 + 22, x0 + w, y0 + 22, 0.3)
        self.line(x0, y0 + 30, x0 + w, y0 + 30, 0.3)
        for xx in (x0 + 44, x0 + 88, x0 + 132):
            self.line(xx, y0 + 22, xx, y0 + 38, 0.3)
        self.text(x0 + 3, y0 + 4.6, 'ANTIVIUM FARM', 4.4, weight='bold')
        self.text(x0 + 3, y0 + 9.2, 'DOUBLE-SIDED DESK HABITAT · RASPBERRY PI 5 + 2 × TOUCH DISPLAY 2 10.1"', 2.3, fill=DIM)
        self.text(x0 + 3, y0 + 17.6, self.title, 4.4, weight='bold')
        if self.subtitle: self.text(x0 + w - 3, y0 + 17.6, self.subtitle, 2.4, 'end', fill=DIM)
        for i, (k, v) in enumerate((('SHEET', f'{self.num} / {total}'), ('SCALE', self.scale), ('UNITS', 'mm'), ('REV / DATE', f'{REV}  {DATE}'))):
            self.text(x0 + 3 + i * 44, y0 + 25.6, k, 1.9, fill=FAINT)
            self.text(x0 + 3 + i * 44, y0 + 29.0, v, 2.6, weight='bold')
        self.text(x0 + 3, y0 + 33.8, 'THIRD-ANGLE PROJECTION · TOLERANCES ±0.2 UNLESS STATED · DISPLAY OUTLINE PER RPi PRODUCT', 1.9, fill=DIM)
        self.text(x0 + 3, y0 + 36.6, 'BRIEF RP-010276-MM (REFERENCE ONLY): MEASURE YOUR PANELS AND UPDATE params.py BEFORE PRINTING', 1.9, fill=DIM)
        # projection symbol
        sx, sy = x0 - 22, y0 + 26
        self.add(f'<path d="M{sx},{sy-4} L{sx+7},{sy-2.5} L{sx+7},{sy+2.5} L{sx},{sy+4} Z" stroke="{INK}" stroke-width="0.3" fill="none"/>')
        self.add(f'<circle cx="{sx+14}" cy="{sy}" r="4" stroke="{INK}" stroke-width="0.3" fill="none"/>')
        self.add(f'<circle cx="{sx+14}" cy="{sy}" r="2.5" stroke="{INK}" stroke-width="0.3" fill="none"/>')

    def svg(self, total):
        body = list(self.el)
        self.el = []
        self.frame(total)
        frame = self.el
        defs = f'''<defs>
<pattern id="grid" width="10" height="10" patternUnits="userSpaceOnUse"><path d="M10,0 L0,0 0,10" fill="none" stroke="#1d4f8a" stroke-width="0.15"/></pattern>
<pattern id="h_print" width="1.6" height="1.6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="1.6" stroke="{INK}" stroke-width="0.22"/></pattern>
<pattern id="h_metal" width="1.4" height="1.4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path d="M0,0 V1.4 M0,0 H1.4" stroke="{DIM}" stroke-width="0.18"/></pattern>
<pattern id="h_pcb" width="0.9" height="0.9" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)"><line x1="0" y1="0" x2="0" y2="0.9" stroke="#9fe0b0" stroke-width="0.2"/></pattern>
<pattern id="h_foam" width="1.2" height="1.2" patternUnits="userSpaceOnUse"><circle cx="0.6" cy="0.6" r="0.22" fill="{DIM}"/></pattern>
</defs>'''
        return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="420mm" height="297mm" '
                f'viewBox="0 0 420 297" font-family="Courier New, Courier, monospace">{defs}' + ''.join(frame[:3]) +
                ''.join(body) + ''.join(frame[3:]) + '</svg>\n')

# ------------------------------------------------------------------ view placement
class View:
    """An extracted orthographic view placed on a sheet at scale s, model centre -> (X0, Y0)."""
    def __init__(self, sheet, name, X0, Y0, s, image=True, opacity=1.0):
        v = VIEWS[name]
        self.sh, self.s, self.X0, self.Y0 = sheet, s, X0, Y0
        self.r, self.u = v['right'], v['up']
        c = v['center']
        self.cu = sum(a * b for a, b in zip(c, self.r))
        self.cv = sum(a * b for a, b in zip(c, self.u))
        w, h = v['w_mm'] * s, v['h_mm'] * s
        if image:
            sheet.add(f'<image x="{X0 - w / 2:.3f}" y="{Y0 - h / 2:.3f}" width="{w:.3f}" height="{h:.3f}" opacity="{opacity}" '
                      f'preserveAspectRatio="none" href="{png64(os.path.join(DR, "_views", v["png"]))}"/>')
    def p(self, x, y, z):
        u = x * self.r[0] + y * self.r[1] + z * self.r[2]
        v = x * self.u[0] + y * self.u[1] + z * self.u[2]
        return (self.X0 + (u - self.cu) * self.s, self.Y0 - (v - self.cv) * self.s)
    def caption(self, text, dy):
        self.sh.label(self.X0, self.Y0 + dy, text)

class SectionView:
    """Bisected part outlines (axis x: model (y, z)), drawn hatched."""
    STYLE = {'print': 'url(#h_print)', 'metal': 'url(#h_metal)', 'steel': '#0a1a2e', 'brass': 'url(#h_metal)',
             'glass': '#8fc3ee', 'foam': 'url(#h_foam)', 'logo': '#050c16', 'pcb': 'url(#h_pcb)', 'rubber': '#0a1a2e'}
    def __init__(self, sheet, name, X0, Y0, s, cu, cv, clip=None):
        self.sh, self.s, self.X0, self.Y0, self.cu, self.cv = sheet, s, X0, Y0, cu, cv
        v = VIEWS[name]
        cid = f'clip{abs(hash((name, X0, Y0))) % 100000}'
        if clip:
            (u0, v0, u1, v1) = clip
            a, b = self.p(u0, v1), self.p(u1, v0)
            sheet.add(f'<clipPath id="{cid}"><rect x="{a[0]:.2f}" y="{a[1]:.2f}" width="{b[0] - a[0]:.2f}" height="{b[1] - a[1]:.2f}"/></clipPath>')
            sheet.add(f'<g clip-path="url(#{cid})">')
        order = {'print': 0, 'logo': 1, 'glass': 2, 'metal': 3, 'foam': 4, 'pcb': 5, 'brass': 6, 'steel': 7, 'rubber': 8}
        for part in sorted(v['parts'], key=lambda q: order.get(q['cls'], 9)):
            d = ' '.join('M' + ' L'.join(f'{self.p(a, b)[0]:.3f},{self.p(a, b)[1]:.3f}' for a, b in loop) + ' Z' for loop in part['loops'])
            sw = 0.25 if s < 2 else 0.35
            sheet.add(f'<path d="{d}" fill="{self.STYLE.get(part["cls"], "none")}" fill-rule="evenodd" stroke="{INK}" stroke-width="{sw}"/>')
        if clip:
            sheet.add('</g>')
            a, b = self.p(clip[0], clip[3]), self.p(clip[2], clip[1])
            sheet.add(f'<rect x="{a[0]:.2f}" y="{a[1]:.2f}" width="{b[0] - a[0]:.2f}" height="{b[1] - a[1]:.2f}" rx="3" fill="none" stroke="{DIM}" stroke-width="0.3" stroke-dasharray="2 1"/>')
    def p(self, u, v):
        return (self.X0 + (u - self.cu) * self.s, self.Y0 - (v - self.cv) * self.s)

def logo_path(sheet, cx, cy, s, fill=INK, opacity=1.0):
    d = []
    for poly in LOGO['polygons']:
        for ring in [poly['outer']] + poly['holes']:
            d.append('M' + ' L'.join(f'{cx + x * s:.3f},{cy - y * s:.3f}' for x, y in ring) + ' Z')
    sheet.add(f'<path d="{" ".join(d)}" fill="{fill}" fill-rule="evenodd" opacity="{opacity}"/>')

def centreline(sh, x1, y1, x2, y2):
    sh.line(x1, y1, x2, y2, 0.15, FAINT, '6 1.2 1 1.2')

sheets = []
L, R, T = -P.SLAB_W / 2, P.SLAB_W / 2, P.TOTAL_H
YM = P.YM
BYC = (P.BASE_Y0 + P.BASE_Y1) / 2
ow, oh = P.OPEN_W / 2, P.OPEN_H
lw, lh = LOGO['width_mm'], LOGO['height_mm']
lz = Z0 + P.LOGO_ZC
pw, ph = P.POCKET_W / 2, P.POCKET_H
CABLES = PARTS.get('_cable_routes_mm', {})

# =========================================================================== 1 general arrangement
sh = Sheet(1, 'GENERAL ARRANGEMENT', '1:2', 'DOUBLE-SIDED · BOTH FACES IDENTICAL')
fv = View(sh, 'ga_front', 112, 162, 0.5)
tv = View(sh, 'ga_top', 112, 47, 0.5)
rv = View(sh, 'ga_right', 237, 162, 0.5)
sh.dim(fv.p(L, 0, -2.2), fv.p(R, 0, -2.2), 'h', 9, '280')
sh.dim(fv.p(L, 0, 0), fv.p(L, 0, T), 'v', -12, f'{f1(P.TOTAL_H)}  (+2.2 FEET)')
sh.dim(fv.p(R, 0, 0), fv.p(R, 0, P.BASE_H), 'v', 9, '45')
sh.dim(fv.p(R, 0, Z0), fv.p(R, 0, T), 'v', 9, '220')
sh.dim(fv.p(-ow, 0, Z0 + P.OPEN_Z0), fv.p(ow, 0, Z0 + P.OPEN_Z0), 'h', 10, f'{f1(P.OPEN_W)} WINDOW')
sh.dim(fv.p(-ow, 0, Z0 + P.OPEN_Z0), fv.p(-ow, 0, Z0 + P.OPEN_Z0 + oh), 'v', 10, f'{f1(P.OPEN_H)}')
sh.dim(fv.p(L, 0, Z0 + 60), fv.p(-ow, 0, Z0 + 60), 'h', 0, f'{f1(P.BORDER_SIDE)}', ext=False)
sh.dim(fv.p(ow + 40, 0, Z0), fv.p(ow + 40, 0, Z0 + P.OPEN_Z0), 'v', 0, f'{f1(P.BORDER_BOTTOM)}', ext=False)
sh.dim(fv.p(ow + 40, 0, Z0 + P.OPEN_Z0 + oh), fv.p(ow + 40, 0, T), 'v', 0, f'{f1(P.BORDER_TOP)}', ext=False)
sh.dim(fv.p(-lw / 2, 0, lz + lh / 2), fv.p(lw / 2, 0, lz + lh / 2), 'h', -5, f'LOGO {f1(lw)}')
centreline(sh, *fv.p(0, 0, -6), *fv.p(0, 0, T + 8))
centreline(sh, *fv.p(-lw / 2 - 12, 0, lz), *fv.p(lw / 2 + 12, 0, lz))
sh.leader(*fv.p(lw / 2 - 4, 0, lz - 6), *fv.p(R + 34, 0, T + 2), 'LOGO ON BOTH FACES: BLACK INLAY')
sh.text(fv.p(R + 34, 0, T + 2)[0] + 5, fv.p(R + 34, 0, T + 2)[1] + 4.3, '0.6 DEEP, CENTRED ON TOP BORDER H & V', 2.4, fill=DIM)
sh.leader(*fv.p(R + 1.5, 0, P.BUTTON_Z), *fv.p(R + 34, 0, P.BUTTON_Z + 30), 'Ø12 POWER BUTTON (RIGHT END)')
sh.dim(tv.p(L, P.BASE_Y1, 0), tv.p(R, P.BASE_Y1, 0), 'h', -5, '280')
sh.dim(tv.p(R, P.BASE_Y0, 0), tv.p(R, P.BASE_Y1, 0), 'v', 6, f1(P.BASE_D))
sh.dim(rv.p(0, P.BASE_Y0, 0), rv.p(0, P.BASE_Y1, 0), 'h', 9, f1(P.BASE_D))
sh.dim(rv.p(0, 0, T), rv.p(0, P.SLAB_D, T), 'h', -6, f1(P.SLAB_D))
sh.dim(rv.p(0, P.BASE_Y0, P.BASE_H), rv.p(0, 0, P.BASE_H), 'h', -46, f1(-P.BASE_Y0))
sh.leader(*rv.p(0, P.SHELL_D / 2, T - 60), *rv.p(0, P.BASE_Y1 + 6, T - 70), 'FACE SHELL 01')
sh.leader(*rv.p(0, YM, T - 76), *rv.p(0, P.BASE_Y1 + 6, T - 84), 'CORE 03')
sh.leader(*rv.p(0, P.SLAB_D - P.SHELL_D / 2, T - 92), *rv.p(0, P.BASE_Y1 + 6, T - 98), 'FACE SHELL 01 (REAR)')
fv.caption('FRONT VIEW (REAR VIEW IDENTICAL)', 80)
tv.caption('TOP VIEW', 37)
rv.caption('RIGHT VIEW', 78)
sh.add(f'<image x="268" y="16" width="140" height="93.3" href="{png64(os.path.join(HW, "renders", "01-hero.png"), photo=True)}"/>')
sh.rect(268, 16, 140, 93.3, 0.3)
sh.text(270, 113, 'RENDER (Blender, Cycles) — not to scale', 2.2, fill=DIM)
lv = View(sh, 'base_left', 300, 166, 0.5)
lv.caption('LEFT END 1:2', 20)
sh.leader(*lv.p(-140, P.USBC_Y, P.USBC_CUT_ZC), *lv.p(-140, P.USBC_Y - 45, 55), 'USB-C POWER IN')
sh.note(268, 202, ['OVERALL 280 W × 110 D × 265 H (267.2 WITH FEET)',
                   f'SLAB 280 × 220 × {f1(P.SLAB_D)}: SHELL 10.05 | CORE 10 | SHELL 10.05',
                   'TWO 10.1" PANELS BACK TO BACK, 1920 × 1200 EACH;',
                   'REAR PANEL SHOWS THE MIRROR IMAGE = SEE-THROUGH',
                   'NO FASTENERS VISIBLE ON EITHER FACE: MAGNETS +',
                   'BOLTS HIDDEN IN THE BASE SOCKET',
                   'PRINTED PARTS: WHITE PLA OR PETG; LOGO: BLACK, FLUSH'], 2.3, 3.4)
sheets.append(sh)

# =========================================================================== 2 face shell + logo
sh = Sheet(2, 'PART 01 FACE SHELL (×2) · PART 02 LOGO', '1:2 / 1:1', 'WHITE + BLACK MULTI-MATERIAL')
bf = View(sh, 'shell_front', 100, 100, 0.5)
br = View(sh, 'shell_back', 272, 100, 0.5)
bb = View(sh, 'shell_bottom', 100, 192, 0.5)
sh.dim(bf.p(L, 0, Z0), bf.p(R, 0, Z0), 'h', 10, '280')
sh.dim(bf.p(L, 0, Z0), bf.p(L, 0, T), 'v', -8, '220')
sh.dim(bf.p(-ow, 0, Z0 + P.OPEN_Z0 + oh), bf.p(ow, 0, Z0 + P.OPEN_Z0 + oh), 'h', 6.5, f'WINDOW {f1(P.OPEN_W)} × {f1(P.OPEN_H)} R{f1(P.OPEN_R)}')
sh.dim(bf.p(-pw, 0, ZC - ph / 2), bf.p(pw, 0, ZC - ph / 2), 'h', -3.5, f'POCKET {f1(P.POCKET_W)} × {f1(P.POCKET_H)} R{f1(P.DISPLAY_R + P.POCKET_CLR)} (HIDDEN)', size=2.2)
sh.dim(bf.p(R, 0, Z0), bf.p(R, 0, Z0 + P.OPEN_Z0), 'v', 6, f1(P.OPEN_Z0))
sh.dim(bf.p(R, 0, Z0 + P.OPEN_Z0), bf.p(R, 0, Z0 + P.OPEN_Z0 + oh), 'v', 6, f1(P.OPEN_H))
sh.dim(bf.p(R, 0, Z0 + P.OPEN_Z0 + oh), bf.p(R, 0, T), 'v', 6, f1(P.BORDER_TOP))
sh.dim(bf.p(R, 0, lz), bf.p(R, 0, T), 'v', 15, f1(T - lz))
centreline(sh, *bf.p(0, 0, Z0 - 16), *bf.p(0, 0, T + 6))
centreline(sh, *bf.p(-lw / 2 - 8, 0, lz), *bf.p(lw / 2 + 8, 0, lz))
sh.leader(*bf.p(-ow + 1, 0, Z0 + P.OPEN_Z0 + oh - 1), *bf.p(-ow + 30, 0, Z0 + P.OPEN_Z0 + oh - 24), 'WINDOW EDGE 1.5 × 45° CHAMFER')
bf.caption('FACE (PRINT FACE DOWN)', 70)
mx, mz = P.MAGNETS[3]
sh.leader(*br.p(mx, P.SHELL_D, Z0 + mz), *br.p(mx - 20, P.SHELL_D, Z0 + 256), f'8× Ø{f1(P.MAGNET_POCKET_D)} × {f1(P.MAGNET_POCKET_T)} MAGNET POCKET')
px_, pz_ = P.PEGS[1]
sh.leader(*br.p(px_, P.SHELL_D, Z0 + pz_), *br.p(px_ + 26, P.SHELL_D, Z0 + 248), f'2× PEG Ø{f1(P.PEG_D)} × {f1(P.PEG_L)}')
sh.dim(br.p(-105, 0, Z0 + 202), br.p(105, 0, Z0 + 202), 'h', -14, '210', size=2.3)
sh.dim(br.p(-45, 0, Z0 + 202), br.p(45, 0, Z0 + 202), 'h', -8, '90', size=2.3)
sh.dim(br.p(132.3, 0, Z0 + 60), br.p(132.3, 0, Z0 + 140), 'v', -12, '80', size=2.3)
sh.dim(br.p(132.3, 0, Z0), br.p(132.3, 0, Z0 + 60), 'v', -12, '60', size=2.3)
sh.dim(br.p(-132.3, 0, Z0 + 60), br.p(132.3, 0, Z0 + 60), 'h', 0.01, '264.6', size=2.3, ext=False)
sh.leader(*br.p(P.BOLT_X, 0, Z0 + P.BOLT_Z), *br.p(P.BOLT_X + 30, 0, Z0 - 28), f'2× Ø{f1(P.M3_CLEAR)} + HEX {f1(P.HEX_AF)} AF × {f1(P.HEX_DEPTH)} (OUTER FACE)')
br.caption('BACK FACE (MATES WITH CORE)', 70)
sh.dim(bb.p(-P.TONGUE_W / 2, 0, 0), bb.p(P.TONGUE_W / 2, 0, 0), 'h', -5, f'TONGUE {f1(P.TONGUE_W)} × {f1(P.SHELL_D)} × {f1(P.TONGUE_H)} HIGH')
sh.dim(bb.p(-P.BOLT_X, 0, 0), bb.p(P.BOLT_X, 0, 0), 'h', 9, f'{f1(2 * P.BOLT_X)} BOLT C/L')
sh.dim(bb.p(R, 0, 0), bb.p(R, P.SHELL_D, 0), 'v', 5, f1(P.SHELL_D))
bb.caption('BOTTOM VIEW', 16)
lx, ly = 300, 198
logo_path(sh, lx, ly, 1.0)
sh.dim((lx - lw / 2, ly - lh / 2), (lx + lw / 2, ly - lh / 2), 'h', -5, f'{f1(lw)}')
sh.dim((lx + lw / 2, ly - lh / 2), (lx + lw / 2, ly + lh / 2), 'v', 5, f'{f1(lh)}')
sh.label(lx, ly + 22, 'PART 02 LOGO INLAY 1:1')
sh.note(lx - 75, ly + 28, [f'TRACED FROM dist/brand/antivium-approved.png ({LOGO["px_per_mm"]:.2f} px/mm), ART UNCHANGED',
                           f'AREA {LOGO["area_mm2"]:.0f} mm²  ·  DEPTH {P.LOGO_DEPTH} (3 × 0.2 LAYERS)  ·  FLUSH WITH FACE',
                           'PRINT FACE-DOWN: FIRST 3 LAYERS BLACK, SAME ORIGIN AS PART 01',
                           'ONE PART SERVES BOTH FACES: THE REAR COPY IS TURNED 180° ABOUT', 'THE VERTICAL AXIS, SO ITS LOGO READS CORRECTLY FROM BEHIND'], 2.2, 3.1)
sheets.append(sh)

# =========================================================================== 3 core frame
sh = Sheet(3, 'PART 03 CORE FRAME', '1:2', 'WHITE · SPACER, CABLES, TONGUE')
cf = View(sh, 'core_front', 110, 105, 0.5)
cb = View(sh, 'core_bottom', 110, 212, 0.5)
cw, chh = P.CORE_WIN_W / 2, P.CORE_WIN_H
sh.dim(cf.p(-cw, 0, ZC - chh / 2), cf.p(cw, 0, ZC - chh / 2), 'h', 14, f'WINDOW {f1(P.CORE_WIN_W)} × {f1(P.CORE_WIN_H)} R{f1(P.CORE_WIN_R)}')
sh.dim(cf.p(-cw, 0, ZC + chh / 2), cf.p(-cw, 0, ZC - chh / 2), 'v', -10, f1(P.CORE_WIN_H))
sh.leader(*cf.p(pw - 3, 0, ZC + 20), *cf.p(pw + 40, 0, ZC + 40), f'FOAM RECESS {f1(P.FOAM_RECESS)} DEEP, BOTH FACES')
sh.text(cf.p(pw + 40, 0, ZC + 40)[0] + 5, cf.p(pw + 40, 0, ZC + 40)[1] + 4, f'(POCKET OUTLINE {f1(P.POCKET_W)} × {f1(P.POCKET_H)})', 2.2, fill=DIM)
sh.dim(cf.p(-P.CHANNEL_W / 2, 0, Z0 + 10), cf.p(P.CHANNEL_W / 2, 0, Z0 + 10), 'h', 0.01, f'CHANNEL {f1(P.CHANNEL_W)}', size=2.3, ext=False)
sh.leader(*cf.p(105, 0, Z0 + 202), *cf.p(150, 0, Z0 + 238), f'8× Ø{f1(P.MAGNET_POCKET_D)} × {f1(P.MAGNET_POCKET_T)} EACH FACE (AS PART 01)')
sh.leader(*cf.p(125, 0, Z0 + 208), *cf.p(150, 0, Z0 + 228), f'2× Ø{f1(P.PEG_HOLE_D)} × {f1(P.PEG_HOLE_L)} EACH FACE')
sh.dim(cf.p(L, 0, Z0), cf.p(R, 0, Z0), 'h', 16, '280 × 220 R10, 10 THICK')
cf.caption('FRONT FACE (REAR FACE SAME, CHANNEL OPENS TO REAR)', 80)
sh.dim(cb.p(-P.TONGUE_INSERT_X, 0, 0), cb.p(P.TONGUE_INSERT_X, 0, 0), 'h', -5, f'{f1(2 * P.TONGUE_INSERT_X)}  2× Ø4 × 6 INSERT', size=2.3)
sh.dim(cb.p(-P.BOLT_X, 0, 0), cb.p(P.BOLT_X, 0, 0), 'h', 9, f'{f1(2 * P.BOLT_X)}  2× Ø3.4 THROUGH (Y)', size=2.3)
sh.dim(cb.p(R, P.CORE_Y0, 0), cb.p(R, P.CORE_Y1, 0), 'v', 5, f1(P.CORE_D))
cb.caption('BOTTOM VIEW (TONGUE)', 14)
sh.add(f'<image x="300" y="16" width="72" height="96" href="{png64(os.path.join(HW, "renders", "07-cutaway.png"), photo=True, crop=(600, 140, 1320, 1100))}"/>')
sh.rect(300, 16, 72, 96, 0.3)
sh.text(336, 116, 'CUTAWAY RENDER AT X = −20 (NTS)', 2.0, 'middle', fill=DIM)
sh.text(336, 119.5, 'SHELL | PANEL | CORE | PANEL | SHELL · TONGUE IN SOCKET', 2.0, 'middle', fill=DIM)
# magnet polarity diagram
gx, gy = 268, 172
sh.text(gx, gy - 6, 'MAGNET POLARITY (ALL 32 MAGNETS)', 2.6, weight='bold')
for i, (lab, y0_, pol) in enumerate((('SHELL 01 (FRONT)', 0, 'S'), ('CORE 03 FRONT', 1, 'N'), ('CORE 03 REAR', 2, 'N'), ('SHELL 01 (REAR)', 3, 'S'))):
    x = gx + i * 33
    sh.rect(x, gy, 26, 9, 0.3, fill='#1d4f8a')
    sh.text(x + 13, gy + 6, f'{pol} → CORE' if pol == 'S' else 'N OUT', 2.3, 'middle', 'bold')
    sh.text(x + 13, gy + 13, lab, 1.9, 'middle', fill=DIM)
sh.note(gx, gy + 20, ['CORE: EVERY MAGNET N-POLE OUTWARD (BOTH FACES).',
                      'SHELLS: EVERY MAGNET S-POLE TOWARD THE CORE.',
                      'CHECK EACH AGAINST A MARKED REFERENCE MAGNET',
                      'BEFORE GLUING (CA OR 2-PART EPOXY).',
                      'BECAUSE THE TWO SHELLS ARE IDENTICAL, ONE',
                      'RULE SERVES BOTH. 8 PAIRS ≈ 16 kgf PER FACE.'], 2.2, 3.2)
sh.note(30, 240, ['CORE FACES SIT ON EACH DISPLAY BACK (PLANE Y = 10.05 / 20.05): 1.5 mm EVA IN THE 1.0 RECESS PRELOADS BOTH PANELS',
                  'AGAINST THEIR LIPS. THE FRONT PANEL\'S CONNECTORS ARE AT THE BOTTOM, THE REAR PANEL IS MOUNTED UPSIDE-DOWN SO ITS',
                  'CONNECTORS ARE AT THE TOP — THEY NEVER MEET IN THE 10 mm GAP. PRINT FRONT FACE DOWN; NO SUPPORTS.'], 2.3, 3.3)
sheets.append(sh)

# =========================================================================== 4 sections
sh = Sheet(4, 'SECTIONS & DETAILS', 'AS SHOWN', 'A–A X = 105 · E X = 70 · B–B X = −92')
sa = SectionView(sh, 'sec_A', 50, 150, 0.5, cu=YM, cv=P.TOTAL_H / 2)
sh.label(50, 236, 'SECTION A–A  1:2')
sh.dim(sa.p(P.BASE_Y0, 0), sa.p(P.BASE_Y1, 0), 'h', 6, f1(P.BASE_D))
sh.dim(sa.p(P.BASE_Y1, 0), sa.p(P.BASE_Y1, T), 'v', 6, f1(T))
zt = ZC + P.DISPLAY_H / 2
dD = SectionView(sh, 'sec_A', 150, 92, 3.0, cu=YM, cv=zt + 5, clip=(-4, zt - 16, P.SLAB_D + 4, zt + 26))
sh.label(150, 92 + 70, 'DETAIL D  3:1  (WINDOW TOP EDGE + MAGNETS) · SLAB 30.1')
yy = zt - 13
for (a, b, t) in ((0, P.LIP_T, '2.5'), (P.DISPLAY_Y0, P.DISPLAY_Y1, f'{f1(P.DISPLAY_T)}'), (P.CORE_Y0, P.CORE_Y1, 'CORE 10'),
                  (P.SLAB_D - P.DISPLAY_Y1, P.SLAB_D - P.DISPLAY_Y0, f'{f1(P.DISPLAY_T)}'), (P.SLAB_D - P.LIP_T, P.SLAB_D, '2.5')):
    sh.dim(dD.p(a, yy), dD.p(b, yy), 'h', 0, t, size=2.0, ext=False)
sh.leader(*dD.p(P.DISPLAY_Y0 + 0.5, zt - 6), *dD.p(-8, zt - 2), 'FRONT PANEL')
sh.leader(*dD.p(P.SLAB_D - P.DISPLAY_Y0 - 0.5, zt - 6), *dD.p(P.SLAB_D + 8, zt - 2), 'REAR PANEL')
sh.leader(*dD.p(P.CORE_Y0 + 0.5, zt - 4), *dD.p(-8, zt + 6), 'EVA PRESS BAND')
mz = Z0 + P.MAGNETS[3][1]
sh.leader(*dD.p(P.CORE_Y0 + 1.5, mz), *dD.p(-8, zt + 21), '4 MAGNETS Ø10 × 3 IN LINE')
sh.leader(*dD.p(1.2, zt + 1), *dD.p(-8, zt + 14), 'GASKET 0.5')
dE = SectionView(sh, 'sec_E', 300, 52, 2.0, cu=YM, cv=Z0 - 4, clip=(-9, Z0 - 17, P.SLAB_D + 9, Z0 + 8))
sh.label(300, 52 + 32, 'DETAIL E  2:1  (TONGUE THROUGH-BOLT, X = 70)')
sh.leader(*dE.p(2.5, Z0 + P.BOLT_Z), *dE.p(-2, Z0 + 13), 'M3×25 SHCS IN HEX POCKET')
sh.leader(*dE.p(P.SLAB_D - 2.5, Z0 + P.BOLT_Z), *dE.p(P.SLAB_D + 2, Z0 + 13), 'M3 NUT IN HEX POCKET')
sh.dim(dE.p(-0.3, Z0 - P.TONGUE_H - 2), dE.p(P.SLAB_D + 0.3, Z0 - P.TONGUE_H - 2), 'h', 0.01, f'SOCKET {f1(P.SOCKET_D)} (0.3 CLR)', size=2.1, ext=False)
sB = SectionView(sh, 'sec_B', 300, 176, 1.0, cu=BYC, cv=26, clip=(P.BASE_Y0 - 4, -4, P.BASE_Y1 + 4, 60))
sh.label(300, 176 + 40, 'SECTION B–B  1:1  (BASE AT PI 5 / TONGUE SCREW)')
sh.leader(*sB.p(P.TONGUE_INSERT_Y, P.BASE_H - P.SOCKET_DEPTH - P.LEDGE_T - 1.5), *sB.p(P.BASE_Y0 - 2, 6), 'M3×10 SHCS → CORE INSERT')
sh.leader(*sB.p(P.PI_CY + 20, P.PI_PCB_Z + 0.8), *sB.p(P.BASE_Y1 + 6, 16), 'PI 5 ON 6 mm STANDOFFS')
sh.leader(*sB.p(P.pi_xy(34, 30)[1], P.PI_PCB_Z + 6), *sB.p(P.BASE_Y1 + 6, 30), 'ACTIVE COOLER')
sh.dim(sB.p(P.BASE_Y0, 0), sB.p(P.BASE_Y0, P.BASE_H), 'v', -6, '45')
legend = [('url(#h_print)', 'PRINTED PLA/PETG'), ('#8fc3ee', 'GLASS'), ('url(#h_metal)', 'METAL / BRASS'),
          ('url(#h_foam)', 'FOAM'), ('url(#h_pcb)', 'PCB'), ('#0a1a2e', 'STEEL / MAGNET')]
for i, (fill, t) in enumerate(legend):
    x = 100 + (i % 3) * 52; y = 214 + (i // 3) * 8
    sh.rect(x, y, 6, 4, 0.25, fill=fill); sh.text(x + 8, y + 3.2, t, 2.3)
sheets.append(sh)

# =========================================================================== 5 base shell
sh = Sheet(5, 'PART 04 BASE SHELL', '1:2', 'WHITE · PRINT TOP FACE DOWN')
bt = View(sh, 'base_top', 100, 60, 0.5)
bo = View(sh, 'base_bottom', 100, 148, 0.5)
bfr = View(sh, 'base_front', 285, 40, 0.5)
bl = View(sh, 'base_left', 250, 112, 1.0)
brt = View(sh, 'base_right', 250, 188, 1.0)
sh.dim(bt.p(L, P.BASE_Y1, 0), bt.p(R, P.BASE_Y1, 0), 'h', -5, '280  R8')
sh.dim(bt.p(L, P.BASE_Y0, 0), bt.p(L, P.BASE_Y1, 0), 'v', -5, f1(P.BASE_D))
sh.dim(bt.p(-P.SOCKET_W / 2, P.BASE_Y0, 0), bt.p(P.SOCKET_W / 2, P.BASE_Y0, 0), 'h', 6, f'SOCKET {f1(P.SOCKET_W)} × {f1(P.SOCKET_D)} × {f1(P.SOCKET_DEPTH)} DEEP, CENTRED')
sh.dim(bt.p(R, P.BASE_Y0, 0), bt.p(R, P.SOCKET_Y0, 0), 'v', 5, f1(P.SOCKET_Y0 - P.BASE_Y0))
bt.caption('TOP VIEW', 37)
sh.leader(*bo.p(-P.TONGUE_INSERT_X, P.TONGUE_INSERT_Y, 0), *bo.p(50, P.BASE_Y0 - 9, 0), '2× Ø3.4 IN LEDGES')
sh.leader(*bo.p(-128, P.BASE_Y0 + 9, 0), *bo.p(-100, P.BASE_Y0 - 9, 0), f'6× Ø{f1(P.BOSS_D)} BOSS, Ø4 × 6 INSERT')
sh.dim(bo.p(-128, P.BASE_Y0 + 9, 0), bo.p(128, P.BASE_Y0 + 9, 0), 'h', 30, '256 (BOSS C/L)', size=2.3)
sh.dim(bo.p(128, P.BASE_Y0 + 9, 0), bo.p(128, P.BASE_Y1 - 9, 0), 'v', 10, f1(P.BASE_D - 18), size=2.3)
bo.caption('BOTTOM VIEW (INSIDE)', 37)
bfr.caption('FRONT VIEW (REAR SAME) — PLAIN', 22)
sh.dim(bl.p(0, P.BASE_Y1, 0), bl.p(0, P.USBC_Y, 0), 'h', -48, f1(P.BASE_Y1 - P.USBC_Y), size=2.3)
sh.dim(bl.p(0, P.BASE_Y1, 0), bl.p(0, P.BASE_Y1, P.USBC_CUT_ZC), 'v', 6, f1(P.USBC_CUT_ZC), size=2.3)
sh.leader(*bl.p(-140, P.USBC_Y, P.USBC_CUT_ZC + 2), *bl.p(-140, P.USBC_Y - 20, 55), f'USB-C {f1(P.USBC_CUT_W)} × {f1(P.USBC_CUT_H)} R2.5')
sh.leader(*bl.p(-140, P.BASE_Y0 + 12, 30), *bl.p(-140, P.BASE_Y0 - 6, 56), 'VENTS 2.6 × 16 @ 7')
bl.caption('LEFT END 1:1', 33)
sh.dim(brt.p(0, P.BASE_Y0, 0), brt.p(0, P.BUTTON_Y, 0), 'h', 6, f'{f1(P.BUTTON_Y - P.BASE_Y0)} (CENTRED)')
sh.dim(brt.p(0, P.BASE_Y0, 0), brt.p(0, P.BASE_Y0, P.BUTTON_Z), 'v', -5, f'{f1(P.BUTTON_Z)}')
sh.leader(*brt.p(140, P.BUTTON_Y + 4, P.BUTTON_Z + 4), *brt.p(140, P.BUTTON_Y + 30, 55), f'Ø{f1(P.BUTTON_D)} FOR 12 mm PUSH BUTTON')
brt.caption('RIGHT END 1:1', 33)
sh.note(30, 236, ['WALL 3.0 · TOP 3.0 · OUTER TOP EDGE R1.5 · SOCKET COLLAR 3.0 WALL, 12.5 DEEP, M3 LEDGES 3.0 THICK',
                  'FRONT AND REAR WALLS ARE PLAIN: BOTH ARE VIEWING SIDES. POWER, VENTS AND BUTTON ARE ON THE ENDS.',
                  f'SOLID VOLUME {PARTS["antivium-base.stl"]["solid_volume_cm3"]} cm³ · SUPPORTS: NONE (BRIDGES ≤ 31 mm)'], 2.3, 3.3)
sheets.append(sh)

# =========================================================================== 6 base plate
sh = Sheet(6, 'PART 05 BASE PLATE', '1:1', 'WHITE · CARRIES PI 5 + BALLAST')
pt = View(sh, 'plate_top', 175, 100, 1.0)
hx = sorted({round(x, 2) for x, _ in P.PI_HOLES}); hy = sorted({round(y, 2) for _, y in P.PI_HOLES})
sh.leader(*pt.p(hx[1], hy[1], 9), *pt.p(hx[1] + 60, P.BASE_Y1 + 22, 9), '4× Ø6 STANDOFF 6 HIGH, Ø3.6 × 4.5 FOR M2.5 INSERT')
sh.dim(pt.p(hx[0], hy[1], 0), pt.p(hx[1], hy[1], 0), 'h', -10, '49', size=2.3)
sh.dim(pt.p(hx[1], hy[0], 0), pt.p(hx[1], hy[1], 0), 'v', 8, '58 (RPi 5 PATTERN)', size=2.3)
sh.dim(pt.p(L, P.BASE_Y0, 0), pt.p(hx[0], P.BASE_Y0, 0), 'h', 14, f1(hx[0] - L), size=2.3)
sh.dim(pt.p(L, P.BASE_Y0, 0), pt.p(L, hy[0], 0), 'v', -6, f1(hy[0] - P.BASE_Y0), size=2.3)
sh.dim(pt.p(L, P.BASE_Y0, 0), pt.p(R, P.BASE_Y0, 0), 'h', 24, '280')
sh.dim(pt.p(L, P.BASE_Y0, 0), pt.p(L, P.BASE_Y1, 0), 'v', -16, f1(P.BASE_D))
sh.leader(*pt.p(-127, P.pi_xy(34, 30)[1] - 10, 3), *pt.p(-100, P.BASE_Y0 - 12, 3), '8 INTAKE SLOTS 2.6 × 30 @ 5.8')
sh.leader(*pt.p(P.BALLAST_X1, P.BALLAST_Y1, 3), *pt.p(P.BALLAST_X1 + 6, P.BASE_Y1 + 14, 3),
          f'BALLAST FENCE 2 × 4 HIGH, BAY {f1(P.BALLAST_X1 - P.BALLAST_X0)} × {f1(P.BALLAST_Y1 - P.BALLAST_Y0)}')
sh.leader(*pt.p(128, P.BASE_Y0 + 9, 3), *pt.p(150, P.BASE_Y0 - 12, 3), f'6× Ø{f1(P.M3_CLEAR)} CSK FROM BELOW (M3×6)')
sh.leader(*pt.p(-120, P.BASE_Y1 - 14, 0), *pt.p(-100, P.BASE_Y1 + 10, 0), '4× Ø12.4 × 0.8 FOOT RECESS (UNDERSIDE)')
pt.caption('TOP VIEW 1:1', 72)
sh.note(30, 240, ['PI 5 COMPONENT SIDE UP: USB-C/HDMI EDGE AGAINST THE LEFT END WALL, USB/ETHERNET TOWARD THE FRONT (INSIDE).',
                  'BALLAST (RECOMMENDED — THE SLAB CARRIES TWO PANELS): 160 × 50 × 6 STEEL FLAT BAR ≈ 380 g, DOUBLE-SIDED TAPE.',
                  f'DEBOSSED RATING LABEL ON THE UNDERSIDE · SOLID VOLUME {PARTS["antivium-base-plate.stl"]["solid_volume_cm3"]} cm³ · NO SUPPORTS'], 2.3, 3.3)
sheets.append(sh)

# =========================================================================== 7 exploded + BOM
sh = Sheet(7, 'EXPLODED ASSEMBLY & BILL OF MATERIALS', 'NTS')
ix, iy, iw = 14, 14, 205
ih = iw * 1440 / 1920
sh.add(f'<image x="{ix}" y="{iy}" width="{iw}" height="{ih:.2f}" href="{png64(os.path.join(HW, "renders", "06-exploded.png"), photo=True)}"/>')
sh.rect(ix, iy, iw, ih, 0.3)
anchors = json.load(open(os.path.join(HW, 'renders', 'exploded-anchors.json')))
balloons = [('front_shell', 1, 176, 36), ('front_logo', 2, 150, 24), ('magnet', 15, 127, 22), ('front_display', 6, 106, 25),
            ('core', 3, 66, 34), ('rear_display', 6, 60, 50), ('rear_shell', 1, 58, 70), ('foam', 24, 70, 90),
            ('bolt', 16, 165, 84), ('button', 14, 176, 98), ('base', 4, 182, 112), ('plate', 5, 176, 136),
            ('ballast', 26, 150, 152), ('pi', 7, 70, 130), ('cooler', 8, 72, 114), ('foot', 25, 92, 158)]
for key, n, dx, dy in balloons:
    if key not in anchors: continue
    ax, ay = ix + anchors[key][0] / 1920 * iw, iy + anchors[key][1] / 1440 * ih
    bx_, by_ = dx, dy          # absolute balloon position on the sheet
    sh.line(ax, ay, bx_, by_, 0.25, '#0b2546')
    sh.add(f'<circle cx="{ax:.2f}" cy="{ay:.2f}" r="0.7" fill="#0b2546"/>')
    sh.add(f'<circle cx="{bx_:.2f}" cy="{by_:.2f}" r="3.4" fill="{BG}" stroke="{INK}" stroke-width="0.35"/>')
    sh.text(bx_, by_ + 1.1, str(n), 3.0, 'middle', 'bold')
fl, rl = CABLES.get('front_dsi_route_mm', 0), CABLES.get('rear_dsi_route_mm', 0)
BOM = [
    ('01', 'Face shell (window, glass pocket, tongue)', 'White PLA/PETG', 2, 'antivium-face-shell-white.stl'),
    ('02', 'Logo inlay, 150 × 25.5 × 0.6', 'Black PLA/PETG', 2, 'antivium-face-shell-logo-black.stl'),
    ('03', 'Core frame (spacer, channel, tongue)', 'White PLA/PETG', 1, 'antivium-core-frame.stl'),
    ('04', 'Base shell', 'White PLA/PETG', 1, 'antivium-base.stl'),
    ('05', 'Base plate', 'White PLA/PETG', 1, 'antivium-base-plate.stl'),
    ('06', 'Raspberry Pi Touch Display 2, 10.1"', '1920 × 1200 IPS', 2, 'Raspberry Pi'),
    ('07', 'Raspberry Pi 5, 4 GB or 8 GB', '', 1, 'Raspberry Pi'),
    ('08', 'Raspberry Pi 5 Active Cooler', '', 1, 'Raspberry Pi'),
    ('09', 'Raspberry Pi 27 W USB-C PSU (5.1 V 5 A)', '', 1, 'Raspberry Pi'),
    ('10', 'microSD 32 GB A2, Raspberry Pi OS', '', 1, ''),
    ('11', 'DSI FFC 22-pin 0.5 mini–mini 300 mm', 'front panel', 1, f'route ≈{fl} mm'),
    ('12', 'DSI FFC 22-pin 0.5 mini–mini 500 mm', 'rear panel', 1, f'route ≈{rl} mm'),
    ('13', 'Panel power leads (supplied) + ext.', '26 AWG red/black', 2, 'rear ≈400 mm'),
    ('14', '12 mm momentary push button, NO', '+2-pin header on J2', 1, ''),
    ('15', 'Neodymium magnet N52 Ø10 × 3', 'Nickel', 32, '8/shell · 16 core'),
    ('16', 'M3 × 25 socket head ISO 4762', 'Black oxide', 2, 'tongue through-bolt'),
    ('17', 'M3 hex nut ISO 4032', 'Steel', 2, ''),
    ('18', 'M3 heat-set insert, Ø4.0 hole, L5.7', 'Brass', 8, '2 core · 6 base'),
    ('19', 'M3 × 10 socket head ISO 4762', 'Black oxide', 2, 'tongue to base'),
    ('20', 'M3 × 6 countersunk DIN 7991', 'Black oxide', 6, 'base plate'),
    ('21', 'M2.5 heat-set insert, Ø3.6 hole', 'Brass', 4, 'Pi standoffs'),
    ('22', 'M2.5 × 6 pan head', 'Steel', 4, 'Pi'),
    ('23', 'Foam tape 0.5 × 10, black', 'EVA', '1.6 m', 'both lips'),
    ('24', 'EVA foam strip 1.5 × 8', 'EVA', '1.6 m', 'both press bands'),
    ('25', 'Rubber bumper Ø12 × 3', 'Black', 4, ''),
    ('26', 'Steel flat bar 160 × 50 × 6 (recommended)', 'Steel ≈380 g', 1, 'ballast'),
]
tx, ty = 226, 16
cols = [(0, 'NO'), (8, 'DESCRIPTION'), (86, 'MATERIAL / SPEC'), (124, 'QTY'), (134, 'NOTE / FILE')]
sh.rect(tx - 2, ty - 4, 186, 7 + len(BOM) * 5.0, 0.3)
for cx_, t in cols: sh.text(tx + cx_, ty, t, 2.2, weight='bold', fill=DIM)
sh.line(tx - 2, ty + 1.6, tx + 184, ty + 1.6, 0.3)
for i, row in enumerate(BOM):
    y = ty + 6 + i * 5.0
    for (cx_, _), val in zip(cols, row):
        txt = str(val)
        sh.text(tx + cx_, y, txt if len(txt) < 46 else txt[:45] + '…', 2.05 if cx_ != 134 else 1.8)
    if i < len(BOM) - 1: sh.line(tx - 2, y + 1.6, tx + 184, y + 1.6, 0.1, FAINT)
sh.note(18, 175, ['ASSEMBLY ORDER',
                  '1  Heat-set inserts: core tongue (2), base (6), plate (4 × M2.5). Glue magnets per sheet 3 polarity rule.',
                  '2  Foam tape (23) on both shell lips; EVA (24) in both core recesses.',
                  '3  Front shell face-down on a cloth; front panel in face-down, connectors toward the tongue; plug in FFC (11) + power.',
                  '4  Lay cables in the core channel; drop the core on (pegs locate, magnets snap).',
                  '5  Rear panel: plug in FFC (12) + power, lay it face-UP on the core with its connectors at the TOP; route its cables',
                  '   down the core cavity on the left side (X ≈ −40) and into the channel. Rear shell on; 2 × M3×25 + nuts through the tongue.',
                  '6  Base: button (14) in the right end → J2. Pi (07) + cooler on the plate, ballast (26), feet (25).',
                  '7  Seat the tongue in the socket, feed cables, 2 × M3×10 (19) up through the ledges. Front FFC → CAM/DISP 0,',
                  '   rear FFC → CAM/DISP 1; power front → GPIO 2/6, rear → GPIO 4/14. Close with 6 × M3×6 (20).'], 2.2, 3.3)
sheets.append(sh)

# =========================================================================== 8 wiring schematic
sh = Sheet(8, 'WIRING SCHEMATIC', 'NTS', 'ONE PI 5 DRIVES BOTH PANELS')
def block(x, y, w, h, title, lines=(), ttl=3.0, lx=3):
    sh.rect(x, y, w, h, 0.45, rx=1.5)
    sh.rect(x, y, w, 7, 0.0, fill='#1d4f8a', rx=1.5)
    sh.text(x + 3, y + 5, title, ttl, weight='bold')
    for i, l in enumerate(lines): sh.text(x + lx, y + 12 + i * 4, l, 2.2, fill=DIM)
def pin(x, y, name, side='r'):
    sh.add(f'<circle cx="{x}" cy="{y}" r="1.1" fill="{BG}" stroke="{INK}" stroke-width="0.35"/>')
    sh.text(x + (2.5 if side == 'r' else -2.5), y + 0.9, name, 2.2, 'start' if side == 'r' else 'end')
def wire_(pts, col, w=0.9):
    d = 'M' + ' L'.join(f'{x},{y}' for x, y in pts)
    sh.add(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linejoin="round"/>')
block(20, 36, 60, 30, 'PSU  (09)', ['Raspberry Pi 27 W USB-C', '5.1 V ⎓ 5 A, USB PD'])
block(140, 22, 118, 166, 'RASPBERRY PI 5  (07)', ['in base, on plate 05', 'Active Cooler (08) on FAN', 'microSD (10): Raspberry Pi OS,', 'ANTIVIUM in Chromium kiosk'])
block(322, 22, 80, 58, 'FRONT PANEL  (06)', ['Touch Display 2 10.1"', 'connectors at the bottom', 'rotate 90° (landscape)', 'shows ANTIVIUM'], lx=27)
block(322, 92, 80, 58, 'REAR PANEL  (06)', ['Touch Display 2 10.1"', 'mounted upside-down', 'rotate 270° + mirror X', 'shows the mirror image'], lx=27)
block(322, 160, 80, 30, 'POWER BUTTON  (14)', ['12 mm momentary, NO'], lx=27)
block(20, 140, 60, 36, 'ACTIVE COOLER  (08)', ['4-pin JST-SH to FAN', 'PWM fan curve in firmware'])
pin(140, 56, 'USB-C PWR IN', 'r'); pin(80, 56, 'USB-C', 'l')
pin(258, 42, 'GPIO 2  +5 V', 'l'); pin(258, 50, 'GPIO 6  GND', 'l'); pin(258, 66, 'CAM/DISP 0', 'l')
pin(258, 108, 'GPIO 4  +5 V', 'l'); pin(258, 116, 'GPIO 14  GND', 'l'); pin(258, 134, 'CAM/DISP 1', 'l')
pin(258, 175, 'J2  PWR BUT', 'l'); pin(140, 158, 'FAN', 'r'); pin(80, 158, 'FAN', 'l')
for y_, t in ((42, '+5 V'), (50, 'GND'), (66, 'DSI 22-pin'), (108, '+5 V'), (116, 'GND'), (134, 'DSI 22-pin')):
    pin(322, y_, t, 'r')
pin(322, 172, 'A', 'r'); pin(322, 180, 'B', 'r')
wire_([(81, 56), (139, 56)], '#e8e8e8', 1.4); sh.text(110, 53.5, 'USB-C CABLE', 2.1, 'middle', fill=DIM)
for y_, col in ((42, '#ff5a5a'), (50, '#101010'), (108, '#ff5a5a'), (116, '#101010')):
    wire_([(259, y_), (321, y_)], col, 0.9)
wire_([(259, 66), (321, 66)], '#e2a040', 2.4); sh.text(290, 63.5, f'FFC 300 mm', 2.1, 'middle', fill=DIM)
wire_([(259, 134), (321, 134)], '#e2a040', 2.4); sh.text(290, 131.5, f'FFC 500 mm', 2.1, 'middle', fill=DIM)
sh.text(290, 39.5, 'RED / BLACK 26 AWG', 2.0, 'middle', fill=DIM)
sh.text(290, 105.5, 'RED / BLACK ≈400 mm', 2.0, 'middle', fill=DIM)
wire_([(259, 175), (290, 175), (290, 172), (321, 172)], '#ffd23f', 0.8)
wire_([(259, 177), (295, 177), (295, 180), (321, 180)], '#101010', 0.8)
wire_([(81, 158), (139, 158)], '#101010', 0.7)
gx, gy = 146, 104
sh.text(gx, gy - 4, 'GPIO HEADER, PINS 1–14 (PIN 1 SQUARE PAD)', 2.1, weight='bold', fill=DIM)
names = {1: '3V3', 2: '5V', 3: 'SDA', 4: '5V', 5: 'SCL', 6: 'GND', 7: 'GP4', 8: 'TXD', 9: 'GND', 10: 'RXD', 11: 'GP17', 12: 'GP18', 13: 'GP27', 14: 'GND'}
for i in range(7):
    for row in range(2):
        n = i * 2 + row + 1
        x, y = gx + i * 12.5, gy + (1 - row) * 9
        used = n in (2, 4, 6, 14)
        sh.rect(x, y, 11, 7, 0.3, fill='#2c6db3' if used else 'none')
        sh.text(x + 5.5, y + 3.2, str(n), 2.1, 'middle', 'bold')
        sh.text(x + 5.5, y + 6.2, names[n], 1.8, 'middle', fill=INK if used else FAINT)
sh.note(146, 134, ['FRONT: red → 2, black → 6', 'REAR:  red → 4, black → 14'], 2.2, 3.3)
sh.note(20, 200, ['NOTES',
                  '•  Both panels are powered from the Pi 5 GPIO 5 V rail, fed straight from the USB-C input: use the 27 W PSU.',
                  '•  Power budget: Pi 5 ≈ 12 W peak with cooler + 2 × 5.1 W panels = 22.2 W of 27 W. Keep USB devices under ≈ 4 W.',
                  '•  Raspberry Pi lists the 10" Touch Display 2 as supporting multiple panels on Pi 5 (two MIPI ports). Not supported on Pi 4.',
                  '•  FFC: lift the latch, contacts toward the board, insert squarely, close. Bends ≥ 5 mm radius; never crease.',
                  f'•  Measured cable routes in the model: front FFC ≈ {fl} mm, rear FFC ≈ {rl} mm → 300 mm and 500 mm cables leave slack.',
                  '•  J2 (PWR BUT): two pads beside the RTC battery connector; solder a 2-pin header. Acts like the on-board power button.',
                  '•  See-through effect: the rear panel must show the front image mirrored left↔right (README › Software).'], 2.3, 3.5)
sheets.append(sh)

# =========================================================================== write
os.makedirs(DR, exist_ok=True)
for old in os.listdir(DR):
    if old.startswith('sheet-') and old.endswith('.svg'): os.remove(os.path.join(DR, old))
names = ['general-arrangement', 'face-shell-and-logo', 'core-frame', 'sections', 'base-shell', 'base-plate', 'exploded-bom', 'wiring']
paths = []
for sh, n in zip(sheets, names):
    p = os.path.join(DR, f'sheet-{sh.num:02d}-{n}.svg')
    open(p, 'w').write(sh.svg(len(sheets)))
    paths.append(p)
    print('wrote', os.path.relpath(p, HW))
json.dump([os.path.basename(p) for p in paths], open(os.path.join(DR, '_views', 'sheets.json'), 'w'))
