"""Compose the ANTIVIUM Farm ESP32-P4 edition blueprint sheets (A3 landscape SVG) and the combined PDF.

Inputs: params.py, logo_polys.json, hardware/drawings/_views (from extract_views.py),
        hardware/renders (from build_model.py), hardware/stl/parts.json
Output: hardware/esp32-p4/drawings/sheet-0N-*.svg and antivium-farm-esp32p4-blueprints.pdf
        (PDF needs Node + Playwright: node hardware/esp32-p4/design/sheets_to_pdf.cjs)
"""
import base64, datetime, html, json, math, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import params as P
HW = os.path.abspath(os.path.join(HERE, '..'))
DR = os.path.join(HW, 'drawings')
VJ = json.load(open(os.path.join(DR, '_views', 'views.json')))
VIEWS = VJ['views']
LOGO = json.load(open(os.path.join(HW, '..', 'design', 'logo_polys.json')))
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
            self.line(xx, y0 + 22, xx, y0 + 30, 0.3)
        self.text(x0 + 3, y0 + 4.6, 'ANTIVIUM FARM', 4.4, weight='bold')
        self.text(x0 + 3, y0 + 9.2, 'ESP32-P4 EDITION · FREESTANDING DOUBLE-SIDED · 2 × WAVESHARE ESP32-P4 10.1"', 2.3, fill=DIM)
        self.text(x0 + 3, y0 + 17.6, self.title, 4.4, weight='bold')
        if self.subtitle: self.text(x0 + w - 3, y0 + 17.6, self.subtitle, 2.4, 'end', fill=DIM)
        for i, (k, v) in enumerate((('SHEET', f'{self.num} / {total}'), ('SCALE', self.scale), ('UNITS', 'mm'), ('REV / DATE', f'{REV}  {DATE}'))):
            self.text(x0 + 3 + i * 44, y0 + 25.6, k, 1.9, fill=FAINT)
            self.text(x0 + 3 + i * 44, y0 + 29.0, v, 2.6, weight='bold')
        self.text(x0 + 3, y0 + 33.8, 'THIRD-ANGLE PROJECTION · TOLERANCES ±0.2 UNLESS STATED · BOARD OUTLINE PER WAVESHARE DRAWING;', 1.9, fill=DIM)
        self.text(x0 + 3, y0 + 36.6, 'HEADER + SIDE PORTS SCALED FROM IT (±1 mm): MEASURE YOUR BOARDS, UPDATE params.py FIRST', 1.9, fill=DIM)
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
ow, oh = P.OPEN_W / 2, P.OPEN_H
lw, lh = LOGO['width_mm'], LOGO['height_mm']
lz = Z0 + P.LOGO_ZC
pw, ph = P.POCKET_W / 2, P.POCKET_H
ST = PARTS['_stability']; SB, SN = ST['with_ballast'], ST['without_ballast']
CUT = PARTS['_harness_cut_list']
J1Z = Z0 + P.HUB_Z + P.USBC_H / 2
SL = Z0 + P.SLAB_H                         # top edge
BX0, BX1 = P.BALLAST_X0, P.BALLAST_X0 + P.BALLAST_L
HX0, HX1, HZ0, HZ1 = P.HUB_POCKET

# =========================================================================== 1 general arrangement
sh = Sheet(1, 'GENERAL ARRANGEMENT', '1:2', 'FREESTANDING · NO BASE · BOTH FACES IDENTICAL')
fv = View(sh, 'ga_front', 108, 152, 0.5)
tv = View(sh, 'ga_top', 108, 46, 0.5)
rv = View(sh, 'ga_right', 222, 152, 0.5)
sh.dim(fv.p(L, 0, Z0), fv.p(R, 0, Z0), 'h', 12, '280')
sh.dim(fv.p(L, 0, 0), fv.p(L, 0, SL), 'v', -14, f'{f1(T)} ON FEET')
sh.dim(fv.p(R, 0, Z0), fv.p(R, 0, SL), 'v', 9, '220')
sh.dim(fv.p(-ow, 0, Z0 + P.OPEN_Z0), fv.p(ow, 0, Z0 + P.OPEN_Z0), 'h', 6, f'{f1(P.OPEN_W)} WINDOW = ACTIVE AREA + 0.2/SIDE')
sh.dim(fv.p(-ow, 0, Z0 + P.OPEN_Z0), fv.p(-ow, 0, Z0 + P.OPEN_Z0 + oh), 'v', 10, f1(P.OPEN_H))
sh.dim(fv.p(L, 0, Z0 + 70), fv.p(-ow, 0, Z0 + 70), 'h', 0.01, f1(P.BORDER_SIDE), ext=False)
sh.dim(fv.p(ow + 40, 0, Z0), fv.p(ow + 40, 0, Z0 + P.OPEN_Z0), 'v', 0.01, f1(P.BORDER_BOTTOM), ext=False)
sh.dim(fv.p(ow + 40, 0, Z0 + P.OPEN_Z0 + oh), fv.p(ow + 40, 0, SL), 'v', 0.01, f1(P.BORDER_TOP), ext=False)
sh.dim(fv.p(-lw / 2, 0, lz + lh / 2), fv.p(lw / 2, 0, lz + lh / 2), 'h', -5, f'LOGO {f1(lw)}')
centreline(sh, *fv.p(0, 0, -6), *fv.p(0, 0, T + 8))
centreline(sh, *fv.p(-lw / 2 - 12, 0, lz), *fv.p(lw / 2 + 12, 0, lz))
fv.caption('FRONT VIEW (REAR VIEW IDENTICAL, MIRRORED)', 76)
sh.dim(tv.p(L, P.SLAB_D, 0), tv.p(R, P.SLAB_D, 0), 'h', -5, '280')
sh.dim(tv.p(R, 0, 0), tv.p(R, P.SLAB_D, 0), 'v', 6, f1(P.SLAB_D))
tv.caption('TOP VIEW', 21)
sh.dim(rv.p(0, 0, SL), rv.p(0, P.SLAB_D, SL), 'h', -6, f1(P.SLAB_D))
sh.dim(rv.p(0, 0, Z0), rv.p(0, P.SHELL_D, Z0), 'h', 10, f1(P.SHELL_D), size=2.2)
sh.dim(rv.p(0, P.SHELL_D, Z0), rv.p(0, P.CORE_Y1, Z0), 'h', 10, f1(P.CORE_D), size=2.2)
sh.dim(rv.p(0, P.CORE_Y1, Z0), rv.p(0, P.SLAB_D, Z0), 'h', 10, f1(P.SHELL_D), size=2.2)
sh.dim(rv.p(0, P.SLAB_D, 0), rv.p(0, P.SLAB_D, J1Z), 'v', 6, f1(J1Z), size=2.2)
sh.leader(*rv.p(0, YM, J1Z + 1), *rv.p(0, P.SLAB_D + 34, 60), 'USB-C 5 V 3 A IN (ONLY PORT)')
sh.leader(*rv.p(0, P.FOOT_INSET_Y, 1), *rv.p(0, -18, -10), '4 × RUBBER FOOT Ø12')
rv.caption('RIGHT VIEW', 76)
sh.add(f'<image x="268" y="16" width="140" height="93.3" href="{png64(os.path.join(HW, "renders", "01-hero.png"), photo=True)}"/>')
sh.rect(268, 16, 140, 93.3, 0.3)
sh.text(270, 113, 'RENDER (Blender, Cycles) — not to scale', 2.2, fill=DIM)
sh.note(258, 128, [f'OVERALL 280 W × {f1(P.SLAB_D)} D × {f1(T)} H ON ITS FEET — NO BASE',
                   f'SLAB: SHELL {f1(P.SHELL_D)} | CORE {f1(P.CORE_D)} | SHELL {f1(P.SHELL_D)}',
                   'TWO WAVESHARE ESP32-P4 10.1" BOARDS BACK TO BACK,',
                   '800 × 1280 IPS EACH, USED LANDSCAPE (1280 × 800)',
                   'REAR BOARD DRAWS THE MIRROR IMAGE = SEE-THROUGH GLASS',
                   'NO OS, NO BROWSER: BOTH BOARDS BOOT STRAIGHT INTO THE',
                   'ANTIVIUM FIRMWARE. NOTHING ON THE OUTSIDE BUT ONE USB-C.',
                   f'MASS ≈ {SB["mass_g"] / 1000:.1f} kg (EST.) · TIPS PAST {SB["tip_angle_deg"]}° (SHEET 8)',
                   'WHITE PLA/PETG · FLUSH BLACK LOGO ON BOTH FACES',
                   'NO VISIBLE FASTENERS: MAGNETS + LOCATING PEGS'], 2.3, 3.5)
sheets.append(sh)

# =========================================================================== 2 face shell + logo
sh = Sheet(2, 'PART 01 FACE SHELL (×2) · PART 02 LOGO', '1:2 / 1:1', 'WHITE + BLACK MULTI-MATERIAL')
bf = View(sh, 'shell_front', 100, 96, 0.5)
br = View(sh, 'shell_back', 272, 96, 0.5)
bb = View(sh, 'shell_bottom', 100, 190, 0.5)
sh.dim(bf.p(L, 0, Z0), bf.p(R, 0, Z0), 'h', 9, '280')
sh.dim(bf.p(L, 0, Z0), bf.p(L, 0, SL), 'v', -8, '220')
sh.dim(bf.p(-ow, 0, Z0 + P.OPEN_Z0 + oh), bf.p(ow, 0, Z0 + P.OPEN_Z0 + oh), 'h', 6.5, f'WINDOW {f1(P.OPEN_W)} × {f1(P.OPEN_H)} R{f1(P.OPEN_R)}')
sh.dim(bf.p(-pw, 0, ZC - ph / 2), bf.p(pw, 0, ZC - ph / 2), 'h', -3.0, f'POCKET {f1(P.POCKET_W)} × {f1(P.POCKET_H)} R{f1(P.POCKET_R)} (HIDDEN)', size=2.2)
sh.dim(bf.p(R, 0, Z0), bf.p(R, 0, Z0 + P.OPEN_Z0), 'v', 6, f1(P.OPEN_Z0))
sh.dim(bf.p(R, 0, Z0 + P.OPEN_Z0), bf.p(R, 0, Z0 + P.OPEN_Z0 + oh), 'v', 6, f1(P.OPEN_H))
sh.dim(bf.p(R, 0, Z0 + P.OPEN_Z0 + oh), bf.p(R, 0, SL), 'v', 6, f1(P.BORDER_TOP))
sh.dim(bf.p(R, 0, lz), bf.p(R, 0, SL), 'v', 15, f1(SL - lz))
centreline(sh, *bf.p(0, 0, Z0 - 16), *bf.p(0, 0, SL + 6))
centreline(sh, *bf.p(-lw / 2 - 8, 0, lz), *bf.p(lw / 2 + 8, 0, lz))
sh.leader(*bf.p(-ow + 1, 0, Z0 + P.OPEN_Z0 + oh - 1), *bf.p(-ow + 30, 0, Z0 + P.OPEN_Z0 + oh - 24), 'WINDOW EDGE 1.5 × 45° CHAMFER')
bf.caption('FACE (PRINT FACE DOWN)', 68)
mx, mz = P.MAGNETS[3]
sh.leader(*br.p(mx, P.SHELL_D, Z0 + mz), *br.p(mx - 20, P.SHELL_D, Z0 + 252), f'8× Ø{f1(P.MAGNET_POCKET_D)} × {f1(P.MAGNET_POCKET_T)} MAGNET POCKET')
px_, pz_ = P.PEGS[1]
sh.leader(*br.p(px_, P.SHELL_D, Z0 + pz_), *br.p(px_ + 26, P.SHELL_D, Z0 + 244), f'2× PEG Ø{f1(P.PEG_D)} × {f1(P.PEG_L)}')
sh.dim(br.p(-105, 0, Z0 + 202), br.p(105, 0, Z0 + 202), 'h', -14, '210', size=2.3)
sh.dim(br.p(-45, 0, Z0 + 202), br.p(45, 0, Z0 + 202), 'h', -8, '90', size=2.3)
sxw = P.SIDE_WALL_X
sh.dim(br.p(sxw, 0, Z0 + 60), br.p(sxw, 0, Z0 + 140), 'v', -12, '80', size=2.3)
sh.dim(br.p(sxw, 0, Z0), br.p(sxw, 0, Z0 + 60), 'v', -12, '60', size=2.3)
sh.dim(br.p(-sxw, 0, Z0 + 60), br.p(sxw, 0, Z0 + 60), 'h', 0.01, f1(2 * sxw), size=2.3, ext=False)
br.caption('BACK FACE (MATES WITH CORE)', 68)
sh.dim(bb.p(-P.FOOT_X, 0, 0), bb.p(P.FOOT_X, 0, 0), 'h', -5, f'{f1(2 * P.FOOT_X)}  2× Ø{f1(P.FOOT_D + 0.4)} × {f1(P.FOOT_RECESS)} FOOT RECESS')
sh.dim(bb.p(R, 0, 0), bb.p(R, P.SHELL_D, 0), 'v', 5, f1(P.SHELL_D))
sh.dim(bb.p(P.FOOT_X, 0, 0), bb.p(P.FOOT_X, P.FOOT_INSET_Y, 0), 'v', 14, f1(P.FOOT_INSET_Y), size=2.2)
bb.caption('BOTTOM VIEW (STANDS ON THIS EDGE)', 16)
lx, ly = 300, 196
logo_path(sh, lx, ly, 1.0)
sh.dim((lx - lw / 2, ly - lh / 2), (lx + lw / 2, ly - lh / 2), 'h', -5, f'{f1(lw)}')
sh.dim((lx + lw / 2, ly - lh / 2), (lx + lw / 2, ly + lh / 2), 'v', 5, f'{f1(lh)}')
sh.label(lx, ly + 22, 'PART 02 LOGO INLAY 1:1')
sh.note(22, 222, [f'TRACED FROM dist/brand/antivium-approved.png ({LOGO["px_per_mm"]:.2f} px/mm), ART UNCHANGED · AREA {LOGO["area_mm2"]:.0f} mm² · DEPTH {P.LOGO_DEPTH} (3 × 0.2 LAYERS), FLUSH',
                  'PRINT FACE-DOWN: FIRST 3 LAYERS BLACK, SAME ORIGIN AS PART 01. ONE PART SERVES BOTH FACES: THE REAR COPY IS TURNED 180° ABOUT THE',
                  'VERTICAL AXIS, SO ITS LOGO READS CORRECTLY FROM BEHIND. THE SHELL CARRIES TWO OF THE FOUR FEET; THE OTHER SHELL CARRIES THE OTHER TWO.',
                  f'POCKET HOLDS THE WHOLE BOARD ({f1(P.BOARD_T)} DEEP + 0.5 GASKET) · SOLID VOLUME {PARTS["antivium-p4-face-shell-white.stl"]["solid_volume_cm3"]} cm³ EACH · NO SUPPORTS (POCKET IS OPEN UPWARD IN PRINT ORIENTATION)'], 2.2, 3.2)
sheets.append(sh)

# =========================================================================== 3 core frame
sh = Sheet(3, 'PART 03 CORE FRAME', '1:2 / 1:1', 'WHITE · SPACER, HARNESS, HUB, BALLAST')
cf = View(sh, 'core_front', 110, 98, 0.5)
cb = View(sh, 'core_bottom', 110, 206, 0.5)
cr = View(sh, 'core_right', 226, 150, 1.0)
cw, chh = P.CORE_WIN_W / 2, P.CORE_WIN_H
sh.dim(cf.p(-cw, 0, ZC + chh / 2), cf.p(cw, 0, ZC + chh / 2), 'h', -4, f'WINDOW {f1(P.CORE_WIN_W)} × {f1(P.CORE_WIN_H)} R{f1(P.CORE_WIN_R)}')
sh.dim(cf.p(-cw, 0, ZC + chh / 2), cf.p(-cw, 0, ZC - chh / 2), 'v', -10, f1(P.CORE_WIN_H))
rx0, rx1, rz0, rz1 = P.NOTCH_RELIEF
sh.leader(*cf.p(rx0 + 2, 0, ZC + 10), *cf.p(150, 0, ZC + 50), 'PORT-ADAPTER RELIEF, BOTH SIDES')
sh.leader(*cf.p(-60, 0, Z0 + 13), *cf.p(-40, 0, Z0 - 14), f'BALLAST BAY {f1(P.BALLAST_L + 1)} × {f1(P.BALLAST_H + 1)} × {f1(P.CORE_Y1 - P.BALLAST_Y0 + 0.5)} (OPEN TO REAR)')
sh.leader(*cf.p(HX0 + 18, 0, Z0 + 14), *cf.p(60, 0, Z0 - 36), f'HUB POCKET {f1(HX1 - HX0)} × {f1(HZ1 - HZ0)}, 2 RIBS, 2× Ø1.6 FOR M2 × 5')
sh.leader(*cf.p(105, 0, Z0 + 202), *cf.p(150, 0, Z0 + 205), f'8× Ø{f1(P.MAGNET_POCKET_D)} × {f1(P.MAGNET_POCKET_T)} EACH FACE (AS PART 01)')
sh.leader(*cf.p(125, 0, Z0 + 208), *cf.p(150, 0, Z0 + 190), f'2× Ø{f1(P.PEG_HOLE_D)} × {f1(P.PEG_HOLE_L)} EACH FACE')
sh.leader(*cf.p(P.HOUSING_W / 2 + 0.3, 0, ZC - 30), *cf.p(150, 0, ZC + 30), f'FOAM RECESS {f1(P.FOAM_RECESS)} BOTH FACES, {f1(P.HOUSING_W + 1)} × {f1(P.HOUSING_H + 1)}')
sh.dim(cf.p(L, 0, SL), cf.p(R, 0, SL), 'h', -6, f'280 × 220 R10, {f1(P.CORE_D)} THICK')
cf.caption('FRONT FACE (REAR FACE SAME; POCKETS OPEN TO REAR)', 84)
sh.leader(*cb.p(-20, YM, 0), *cb.p(40, P.CORE_Y1 + 10, 0), 'DEBOSSED LABEL 0.6 DEEP')
sh.dim(cb.p(R, P.CORE_Y0, 0), cb.p(R, P.CORE_Y1, 0), 'v', 5, f1(P.CORE_D))
cb.caption('BOTTOM VIEW', 18)
sh.dim(cr.p(0, P.CORE_Y0, Z0), cr.p(0, P.CORE_Y1, Z0), 'h', 6, f1(P.CORE_D), size=2.2)
sh.dim(cr.p(0, P.CORE_Y1, Z0), cr.p(0, P.CORE_Y1, J1Z), 'v', 5, f'{f1(J1Z - Z0)}', size=2.2)
cr.caption('RIGHT END 1:1', 51)
sh.text(226, 205, f'USB-C SLOT {f1(P.USBC_CUT_W)} × {f1(P.USBC_CUT_H)} FULL R', 2.1, 'middle', fill=DIM)
sh.text(226, 208.5, '+ 0.8 × 45° OUTER CHAMFER', 2.1, 'middle', fill=DIM)
sh.add(f'<image x="268" y="16" width="140" height="93.3" href="{png64(os.path.join(HW, "renders", "07-internals.png"), photo=True)}"/>')
sh.rect(268, 16, 140, 93.3, 0.3)
sh.text(338, 113, 'REAR SHELL + REAR BOARD REMOVED (RENDER, NTS)', 2.0, 'middle', fill=DIM)
gx, gy = 262, 136
sh.text(gx, gy - 6, 'MAGNET POLARITY (ALL 32 MAGNETS)', 2.6, weight='bold')
for i, (lab, pol) in enumerate((('SHELL 01 (FRONT)', 'S'), ('CORE 03 FRONT', 'N'), ('CORE 03 REAR', 'N'), ('SHELL 01 (REAR)', 'S'))):
    x = gx + i * 36
    sh.rect(x, gy, 28, 9, 0.3, fill='#1d4f8a')
    sh.text(x + 14, gy + 6, 'S → CORE' if pol == 'S' else 'N OUT', 2.3, 'middle', 'bold')
    sh.text(x + 14, gy + 13, lab, 1.9, 'middle', fill=DIM)
sh.note(gx, gy + 21, ['CORE: EVERY MAGNET N-POLE OUTWARD (BOTH FACES).',
                      'SHELLS: EVERY MAGNET S-POLE TOWARD THE CORE.',
                      'CHECK EACH AGAINST A MARKED REFERENCE MAGNET',
                      'BEFORE GLUING (CA OR 2-PART EPOXY).',
                      'THE SHELLS ARE IDENTICAL, SO ONE RULE SERVES BOTH.'], 2.2, 3.2)
sh.note(22, 236, ['THE CORE PRESSES EACH BOARD\'S BACK HOUSING (PLANES Y = 15 / 35) THROUGH 1.5 mm EVA IN THE 1.0 RECESS, PRELOADING BOTH BOARDS AGAINST',
                  'THEIR LIPS. THE BOARDS ARE TURNED 180° TO EACH OTHER, SO THE FRONT HEADER (X = +25.3) AND REAR HEADER (X = −25.3) NEVER MEET IN THE 20 mm GAP.',
                  f'PRINT FRONT FACE DOWN; ALL POCKETS OPEN UPWARD, NO SUPPORTS · SOLID VOLUME {PARTS["antivium-p4-core-frame.stl"]["solid_volume_cm3"]} cm³'], 2.2, 3.3)
sheets.append(sh)

# =========================================================================== 4 sections
sh = Sheet(4, 'SECTIONS & DETAILS', 'AS SHOWN', 'A–A X = −106 · B–B X = 26.6 (HEADER) · C–C X = 134 (USB-C)')
sa = SectionView(sh, 'sec_A', 38, 150, 0.5, cu=YM, cv=T / 2)
sh.label(38, 220, 'SECTION A–A 1:2')
sh.dim(sa.p(0, 0), sa.p(P.SLAB_D, 0), 'h', 6, f1(P.SLAB_D))
sh.dim(sa.p(P.SLAB_D, 0), sa.p(P.SLAB_D, SL), 'v', 5, f1(T))
zt = ZC + P.GLASS_H / 2
dD = SectionView(sh, 'sec_A', 152, 80, 2.0, cu=YM, cv=zt + 10, clip=(-6, zt - 16, P.SLAB_D + 6, SL + 2))
sh.label(152, 138, 'DETAIL D 2:1 (TOP EDGE: LIP, BOARD, MAGNETS)')
yy = zt - 12
for (a, b, t) in ((0, P.LIP_T, '2.5'), (P.GLASS_Y0, P.BOARD_Y1, f'BOARD {f1(P.BOARD_T)}'), (P.CORE_Y0, P.CORE_Y1, f'CORE {f1(P.CORE_D)}'),
                  (P.SLAB_D - P.BOARD_Y1, P.SLAB_D - P.GLASS_Y0, f'BOARD {f1(P.BOARD_T)}'), (P.SLAB_D - P.LIP_T, P.SLAB_D, '2.5')):
    sh.dim(dD.p(a, yy), dD.p(b, yy), 'h', 0.01, t, size=1.9, ext=False)
sh.leader(*dD.p(P.GLASS_Y0 + 1.6, zt - 4), *dD.p(-7, zt - 6), f'GLASS {f1(P.GLASS_T)}')
sh.leader(*dD.p(P.HOUSING_Y0 + 4, zt - 6), *dD.p(-7, zt + 2), 'BACK HOUSING')
sh.leader(*dD.p(1.0, zt + 0.5), *dD.p(-7, zt + 10), 'GASKET 0.5')
mz = Z0 + P.MAGNETS[3][1]
sh.leader(*dD.p(P.CORE_Y0 + 1.5, mz), *dD.p(-7, mz + 8), '4 MAGNETS Ø10 × 3 IN LINE')
sh.leader(*dD.p(P.CORE_Y0 + 0.5, zt - 9), *dD.p(P.SLAB_D + 12, zt - 4), 'EVA PRESS BAND')
dF = SectionView(sh, 'sec_A', 330, 58, 2.0, cu=YM, cv=16, clip=(-6, -1, P.SLAB_D + 6, 34))
sh.label(330, 103, 'DETAIL F 2:1 (BOTTOM EDGE: BALLAST, FEET)')
sh.leader(*dF.p(P.BALLAST_Y0 + 5, Z0 + 14), *dF.p(-9, 26), f'STEEL BAR {f1(P.BALLAST_H)} × {f1(P.BALLAST_T)}')
sh.leader(*dF.p(P.FOOT_INSET_Y, 1.5), *dF.p(-9, 6), 'FOOT Ø12 × 3 IN 1.0 RECESS')
sh.dim(dF.p(P.FOOT_INSET_Y - P.FOOT_D / 2, -0.5), dF.p(P.SLAB_D - P.FOOT_INSET_Y + P.FOOT_D / 2, -0.5), 'h', 7, f'STANCE {f1(P.SLAB_D - 2 * (P.FOOT_INSET_Y - P.FOOT_D / 2))}', size=2.1)
sB = SectionView(sh, 'sec_B', 140, 196, 1.0, cu=YM, cv=ZC + 6, clip=(-4, ZC - 28, P.SLAB_D + 4, ZC + 42))
sh.label(140, 240, 'SECTION B–B 1:1 (THROUGH THE FRONT HEADER)')
hz21 = ZC + P.hdr_xz(21)[1]
sh.leader(*sB.p(P.BOARD_Y1 + 7, hz21 - 6), *sB.p(P.SLAB_D + 8, ZC - 18), '1 × 10 DUPONT ON PINS 21–39')
sh.leader(*sB.p(P.BOARD_Y1 + 2, ZC + P.hdr_xz(3)[1]), *sB.p(P.SLAB_D + 8, ZC + 30), f'HEADER PINS +{f1(P.HDR_PIN_UP - P.HDR_RECESS)} PAST HOUSING')
sh.dim(sB.p(P.BOARD_Y1, ZC - 24), sB.p(P.BOARD_Y1 + P.DUPONT_L - P.HDR_RECESS, ZC - 24), 'h', 0.01, f1(P.DUPONT_L - P.HDR_RECESS), size=2.0, ext=False)
sD = SectionView(sh, 'sec_D', 330, 150, 2.0, cu=YM, cv=16, clip=(-6, -1, P.SLAB_D + 6, 33))
sh.label(330, 194, 'SECTION C–C 2:1 (POWER INLET J1)')
sh.leader(*sD.p(YM, J1Z + 1), *sD.p(-9, 28), 'J1 USB-C ON HUB PCB')
sh.dim(sD.p(P.SLAB_D + 2, Z0), sD.p(P.SLAB_D + 2, J1Z), 'v', 3, f1(J1Z - Z0), size=2.0)
legend = [('url(#h_print)', 'PRINTED PLA/PETG'), ('#8fc3ee', 'GLASS'), ('url(#h_metal)', 'HOUSING / METAL'),
          ('url(#h_foam)', 'FOAM'), ('url(#h_pcb)', 'PCB / CONNECTOR'), ('#0a1a2e', 'STEEL / MAGNET / RUBBER')]
for i, (fill, t) in enumerate(legend):
    x = 250 + (i % 2) * 52; y = 206 + (i // 2) * 8
    sh.rect(x, y, 6, 4, 0.25, fill=fill); sh.text(x + 8, y + 3.2, t, 2.3)
sheets.append(sh)

# =========================================================================== 5 Waveshare board reference
sh = Sheet(5, 'PART 04 WAVESHARE ESP32-P4 10.1" — AS MODELLED', '1:2', 'BOUGHT-IN · ×2')
bfv = View(sh, 'board_front', 85, 70, 0.5)
bbv = View(sh, 'board_back', 85, 180, 0.5)
brv = View(sh, 'board_right', 168, 180, 0.5)
gw, gh = P.GLASS_W / 2, P.GLASS_H / 2
aw, ah = P.ACTIVE_W / 2, P.ACTIVE_H / 2
sh.dim(bfv.p(-gw, 0, ZC - gh), bfv.p(gw, 0, ZC - gh), 'h', 6, f'GLASS {f1(P.GLASS_W)} R{f1(P.GLASS_R)}')
sh.dim(bfv.p(-gw, 0, ZC - gh), bfv.p(-gw, 0, ZC + gh), 'v', -6, f1(P.GLASS_H))
sh.dim(bfv.p(-aw, 0, ZC + ah), bfv.p(aw, 0, ZC + ah), 'h', -10, f'ACTIVE {f1(P.ACTIVE_W)} × {f1(P.ACTIVE_H)} (CENTRED)')
sh.dim(bfv.p(gw, 0, ZC + ah), bfv.p(gw, 0, ZC + gh), 'v', 6, f1(gh - ah), size=2.1)
sh.leader(*bfv.p(0, 0, ZC + gh - P.CAM_HOLE_FROM_TOP), *bfv.p(40, 0, ZC + gh + 18), f'CAMERA WINDOW R{f1(P.CAM_HOLE_R)}, {f1(P.CAM_HOLE_FROM_TOP)} FROM TOP (BEHIND LIP)')
bfv.caption('FRONT', 56)
hw_, hh_ = P.HOUSING_W / 2, P.HOUSING_H / 2
sh.dim(bbv.p(hw_, 0, ZC + hh_), bbv.p(-hw_, 0, ZC + hh_), 'h', -6, f'HOUSING {f1(P.HOUSING_W)} × {f1(P.HOUSING_H)} R{f1(P.HOUSING_R)}')
sh.dim(bbv.p(-118.1, 0, ZC - 67.5), bbv.p(118.1, 0, ZC - 67.5), 'h', 14, '236.2 (M2.5 × 4 DEEP)', size=2.1)
sh.dim(bbv.p(-118.1, 0, ZC - 67.5), bbv.p(-118.1, 0, ZC + 67.5), 'v', -14, '135', size=2.1)
sh.dim(bbv.p(0, 0, ZC + P.HDR_Z), bbv.p(P.HDR_X, 0, ZC + P.HDR_Z), 'h', 0.01, f'{f1(P.HDR_X)}', size=2.1, ext=False)
sh.dim(bbv.p(P.HDR_X + 10, 0, ZC), bbv.p(P.HDR_X + 10, 0, ZC + P.HDR_Z), 'v', 0.01, f1(P.HDR_Z), size=2.0, ext=False)
centreline(sh, *bbv.p(-hw_ - 4, 0, ZC), *bbv.p(hw_ + 4, 0, ZC))
centreline(sh, *bbv.p(0, 0, ZC - hh_ - 4), *bbv.p(0, 0, ZC + hh_ + 4))
sh.leader(*bbv.p(P.HDR_X, 0, ZC + P.HDR_Z + 24), *bbv.p(-hw_ - 8, 0, ZC + hh_ + 30), '2 × 20 HEADER, PIN 1 TOP, ODD PINS OUTBOARD')
sh.leader(*bbv.p(hw_ - 4, 0, ZC + 20), *bbv.p(hw_ - 30, 0, ZC + hh_ + 26), f'PORT NOTCH {f1(P.NOTCH_D)} DEEP')
bbv.caption('BACK (FRONT-VIEW X MIRRORED)', 56)
for name, z, kind in P.SIDE:
    if kind == 'hole' and 'LED' not in name and 'RESET' not in name: continue
    a = brv.p(0, 10, ZC + z)
    tx_, ty_ = 186, a[1]
    sh.line(a[0] + 1, a[1], tx_ - 1, ty_, 0.18, DIM)
    sh.text(tx_, ty_ + 0.8, name.upper(), 2.0, fill=DIM)
sh.dim(brv.p(0, P.GLASS_Y0, ZC - gh), brv.p(0, P.BOARD_Y1, ZC - gh), 'h', 5, f1(P.BOARD_T), size=2.1)
brv.caption('RIGHT EDGE', 56)
# header map
x0, y0 = 252, 26
sh.text(x0 + 66, y0 - 6, '40-PIN HEADER — AS USED', 3.0, 'middle', 'bold')
USE = {n: 'h' for n in P.HARNESS}; USE.update({n: 'r' for n in P.ROLE_JUMPER}); USE.update({n: 'b' for n in P.BUTTON_PINS})
NAMES = {1: 'GPIO48', 2: 'GND', 3: 'GPIO47', 4: 'GPIO52', 5: 'GPIO46', 6: 'GPIO51', 7: 'GND', 8: 'GPIO50', 9: 'GPIO32', 10: 'GPIO49',
         11: 'GND', 12: 'GPIO35', 13: 'USB DP', 14: 'GPIO34', 15: 'USB DM', 16: 'GND', 17: 'GPIO25', 18: 'GPIO31', 19: 'GPIO24', 20: 'GPIO30',
         21: 'GND', 22: 'GPIO29', 23: 'GPIO22', 24: '3V3', 25: 'GPIO21', 26: 'GPIO28', 27: 'GND', 28: 'GPIO4', 29: 'GPIO5', 30: 'GPIO3',
         31: 'RXD0 (GPIO38)', 32: 'GND', 33: 'TXD0 (GPIO37)', 34: 'GPIO2', 35: 'GND', 36: 'SCL (GPIO8)', 37: '5V', 38: 'SDA (GPIO7)', 39: '5V', 40: '3V3'}
ROLE = {21: 'SYNC', 23: 'UART1 TX', 25: 'UART1 RX', 35: 'POWER', 37: 'IN', 39: 'IN', 16: 'ROLE', 18: 'ROLE (REAR = LOW)',
        1: 'FEED*', 3: 'RAIN*', 5: 'VIEW*', 7: 'BUTTONS*'}
COL = {'h': '#2c6db3', 'r': '#7d4fbf', 'b': 'none'}
for r_ in range(20):
    y = y0 + r_ * 5.0
    for c_ in range(2):
        n = r_ * 2 + c_ + 1
        bx_ = x0 + 52 + c_ * 10
        u = USE.get(n)
        sh.rect(bx_, y, 9, 4.2, 0.3, fill=COL.get(u, 'none') if u else 'none')
        if u == 'b': sh.rect(bx_ + 0.6, y + 0.6, 7.8, 3.0, 0.25, col=INK)
        sh.text(bx_ + 4.5, y + 3.1, str(n), 2.1, 'middle', 'bold')
        lab = NAMES[n] + (f'  {ROLE[n]}' if n in ROLE else '')
        if c_ == 0: sh.text(bx_ - 1.5, y + 3.0, lab, 1.9, 'end', fill=INK if u else FAINT)
        else: sh.text(bx_ + 10.5, y + 3.0, lab, 1.9, 'start', fill=INK if u else FAINT)
ly_ = y0 + 104
for i, (fill, t) in enumerate((('#2c6db3', 'HARNESS, BOTH BOARDS'), ('#7d4fbf', 'JUMPER CAP, REAR BOARD ONLY'), (None, '* OPTIONAL BUTTONS, FRONT ONLY'))):
    sh.rect(x0 + i * 52, ly_, 5, 3.5, 0.3, fill=fill or 'none')
    if fill is None: sh.rect(x0 + i * 52 + 0.6, ly_ + 0.6, 3.8, 2.3, 0.25)
    sh.text(x0 + i * 52 + 7, ly_ + 2.9, t, 1.9)
sh.note(240, 146, ['WAVESHARE ESP32-P4-WIFI6-TOUCH-LCD-10.1 (SKU VARIES BY SELLER)',
                   '• ESP32-P4NRW32: 2 × RISC-V 360 MHz, 32 MB PSRAM, 32 MB FLASH',
                   '• ESP32-C6 CO-PROCESSOR: WI-FI 6 + BLE 5 (FOR OTA UPDATES)',
                   '• 10.1" IPS 800 × 1280, MIPI-DSI 2-LANE, JD9365 DRIVER',
                   '• GT9271 10-POINT CAPACITIVE TOUCH ON 3.2 mm COVER GLASS',
                   '• SIDE ADAPTER: USB-C UART (5 V IN, FLASH, LOG), USB-C OTG,',
                   '  POWER SWITCH, BOOT/RESET, LEDS — NOT REACHABLE WHEN CLOSED',
                   '',
                   'BUY BOTH BOARDS IN ONE ORDER (SAME P4 CHIP REVISION).',
                   'MEASURE: GLASS, HOUSING, HEADER POSITION, HEADER HEIGHT',
                   'ABOVE THE HOUSING, AND THE PORT NOTCH. UPDATE params.py',
                   '(GLASS_*, HOUSING_*, HDR_*, NOTCH_*) AND REBUILD.',
                   'IN THE CASE: SET EACH BOARD\'S POWER SWITCH TO ON.'], 2.15, 3.3)
sheets.append(sh)

# =========================================================================== 6 exploded + BOM
sh = Sheet(6, 'EXPLODED ASSEMBLY & BILL OF MATERIALS', 'NTS')
ix, iy, iw = 14, 14, 205
ih = iw * 1440 / 1920
sh.add(f'<image x="{ix}" y="{iy}" width="{iw}" height="{ih:.2f}" href="{png64(os.path.join(HW, "renders", "06-exploded.png"), photo=True)}"/>')
sh.rect(ix, iy, iw, ih, 0.3)
anchors = json.load(open(os.path.join(HW, 'renders', 'exploded-anchors.json')))
BALLOONS = [('magnet', 11, 52, 56), ('front_logo', 2, 68, 42), ('front_shell', 1, 86, 37), ('core', 3, 104, 34),
            ('rear_board', 4, 124, 38), ('header', 7, 150, 62), ('jumper', 10, 150, 76), ('rear_shell', 1, 180, 44),
            ('front_board', 4, 40, 70), ('gasket', 13, 36, 86), ('foam', 14, 84, 100), ('foot', 15, 50, 120),
            ('ballast', 12, 100, 130), ('hub', 5, 160, 130), ('usbc', 6, 172, 104)]
for key, n, bx_, by_ in BALLOONS:
    if key not in anchors: continue
    ax, ay = ix + anchors[key][0] / 1920 * iw, iy + anchors[key][1] / 1440 * ih
    sh.line(ax, ay, bx_, by_, 0.25, '#0b2546')
    sh.add(f'<circle cx="{ax:.2f}" cy="{ay:.2f}" r="0.7" fill="#0b2546"/>')
    sh.add(f'<circle cx="{bx_:.2f}" cy="{by_:.2f}" r="3.4" fill="{BG}" stroke="{INK}" stroke-width="0.35"/>')
    sh.text(bx_, by_ + 1.1, str(n), 3.0, 'middle', 'bold')
red = sum(c['cut_mm'] for c in CUT if c['colour'] == 'red')
blk = sum(c['cut_mm'] for c in CUT if c['colour'] == 'black' and c['gauge'] == '22 AWG')
sig = sum(c['cut_mm'] for c in CUT if c['gauge'] == '26 AWG')
bal_g = round(P.BALLAST_L * P.BALLAST_T * P.BALLAST_H / 1000 * P.STEEL_DENSITY)
BOM = [
    ('01', 'Face shell (window, pocket, feet recesses)', 'White PLA/PETG', 2, 'antivium-p4-face-shell-white.stl'),
    ('02', f'Logo inlay, {f1(lw)} × {f1(lh)} × 0.6', 'Black PLA/PETG', 2, 'antivium-p4-face-shell-logo-black.stl'),
    ('03', 'Core frame (spacer, ballast bay, hub pocket)', 'White PLA/PETG', 1, 'antivium-p4-core-frame.stl'),
    ('04', 'Waveshare ESP32-P4-WIFI6-Touch-LCD-10.1', '800×1280 IPS + touch', 2, 'buy both together'),
    ('05', 'Power hub PCB 30 × 15 (sheet 7)', 'see schematic', 1, 'or protoboard'),
    ('06', '  J1 USB-C receptacle, 6-pin power-only', 'top mount, 3 A', 1, 'on hub'),
    ('07', 'Dupont 1 × 10 female housing + crimps', '2.54 mm', 2, '6 contacts each'),
    ('08', f'Silicone wire 22 AWG red {red} / black {blk} mm', 'power', 1, 'sheet 8 cut list'),
    ('09', f'Silicone wire 26 AWG yel/grn/blk, {sig} mm', 'UART sync', 1, 'sheet 8 cut list'),
    ('10', 'Jumper cap 2.54 mm', 'any', 1, 'rear board 16–18'),
    ('11', 'Neodymium magnet N52 Ø10 × 3', 'Nickel', 32, '8/shell · 16 core'),
    ('12', f'Steel flat bar {f1(P.BALLAST_H)} × {f1(P.BALLAST_T)} × {f1(P.BALLAST_L)}', f'≈{bal_g} g', 1, 'ballast, silicone in'),
    ('13', 'Foam tape 0.5 × 10, black', 'EVA', '1.6 m', 'both lips'),
    ('14', 'EVA foam strip 1.5 × 8', 'EVA', '1.6 m', 'both press bands'),
    ('15', 'Rubber bumper Ø12 × 3', 'Black', 4, 'self-adhesive'),
    ('16', 'M2 × 5 self-tapping pan head', 'Steel', 2, 'hub PCB'),
    ('17', 'USB-C PSU 5 V 3 A (15 W) + USB-C cable', '', 1, 'any good brand'),
]
tx, ty = 226, 16
cols = [(0, 'NO'), (8, 'DESCRIPTION'), (86, 'MATERIAL / SPEC'), (122, 'QTY'), (132, 'NOTE / FILE')]
sh.rect(tx - 2, ty - 4, 186, 7 + len(BOM) * 5.0, 0.3)
for cx_, t in cols: sh.text(tx + cx_, ty, t, 2.2, weight='bold', fill=DIM)
sh.line(tx - 2, ty + 1.6, tx + 184, ty + 1.6, 0.3)
for i, row in enumerate(BOM):
    y = ty + 6 + i * 5.0
    for (cx_, _), val in zip(cols, row):
        txt = str(val)
        sh.text(tx + cx_, y, txt if len(txt) < 46 else txt[:45] + '…', 2.05 if cx_ != 132 else 1.8)
    if i < len(BOM) - 1: sh.line(tx - 2, y + 1.6, tx + 184, y + 1.6, 0.1, FAINT)
sh.note(18, 175, ['ASSEMBLY ORDER',
                  '1  Flash both boards first (USB-C UART on each board\'s side, sheet 8). Set each power switch to ON.',
                  '2  Glue magnets per sheet 3 polarity rule; feet (15) into the shell recesses; foam tape (13) on both lips; EVA (14) in both core recesses.',
                  '3  Hub (05) onto the core ribs with 2 × M2×5 (16), J1 into the right-hand slot. Ballast (12) into its bay with a bead of silicone.',
                  '4  Crimp the harness (sheet 8). Front shell face-down on a cloth, front board in face-down, ports to the RIGHT.',
                  '5  Push the front 1×10 housing onto pins 21–39; drop the core on (pegs locate, magnets snap); dress the wires into the window.',
                  '6  Jumper cap (10) on the rear board\'s pins 16–18. Push the rear 1×10 housing on; lay the rear board face-UP on the core,',
                  '   ports to the LEFT (it is the front board turned 180°). Rear shell on. Stand it on its feet; plug in USB-C.',
                  '7  Service: pull a shell off (magnets) to reach that board\'s side ports. Firmware updates normally go over Wi-Fi (OTA).'], 2.2, 3.3)
sheets.append(sh)

# =========================================================================== 7 schematic
sh = Sheet(7, 'SCHEMATIC: POWER HUB, SYNC LINK, ROLE SELECT', 'NTS', 'ONE USB-C POWERS BOTH BOARDS')
def block(x, y, w, h, title, lines=(), ttl=3.0, lx=3, ly=12):
    sh.rect(x, y, w, h, 0.45, rx=1.5)
    sh.rect(x, y, w, 7, 0.0, fill='#1d4f8a', rx=1.5)
    sh.text(x + 3, y + 5, title, ttl, weight='bold')
    for i, l in enumerate(lines): sh.text(x + lx, y + ly + i * 3.6, l, 2.1, fill=DIM)
def pin(x, y, name, side='r', fill=BG):
    sh.add(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="1.1" fill="{fill}" stroke="{INK}" stroke-width="0.35"/>')
    if name: sh.text(x + (2.5 if side == 'r' else -2.5), y + 0.9, name, 2.1, 'start' if side == 'r' else 'end')
def wire_(pts, col, w=0.7, dash=None):
    d = 'M' + ' L'.join(f'{x:.2f},{y:.2f}' for x, y in pts)
    da = f' stroke-dasharray="{dash}"' if dash else ''
    sh.add(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linejoin="round"{da}/>')
def dot(x, y): sh.add(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="0.9" fill="{INK}"/>')
def gnd(x, y):
    sh.line(x, y, x, y + 2.5, 0.35)
    for i, w in enumerate((3.2, 2.0, 0.8)): sh.line(x - w, y + 2.5 + i * 1.0, x + w, y + 2.5 + i * 1.0, 0.35)
def resistor(x, y0_, y1_, lab):   # vertical
    sh.line(x, y0_, x, y0_ + 2, 0.35); sh.line(x, y1_ - 2, x, y1_, 0.35)
    sh.rect(x - 1.4, y0_ + 2, 2.8, y1_ - y0_ - 4, 0.35)
    sh.text(x + 2.5, (y0_ + y1_) / 2 + 0.8, lab, 2.0)
def cap(x, y0_, y1_, lab):
    m = (y0_ + y1_) / 2
    sh.line(x, y0_, x, m - 0.8, 0.35); sh.line(x, m + 0.8, x, y1_, 0.35)
    sh.line(x - 3, m - 0.8, x + 3, m - 0.8, 0.5)
    sh.add(f'<path d="M{x - 3},{m + 1.6} Q{x},{m + 0.4} {x + 3},{m + 1.6}" fill="none" stroke="{INK}" stroke-width="0.5"/>')
    sh.text(x - 3.6, m - 2.2, '+', 2.2); sh.text(x + 4, m + 0.8, lab, 2.0)
def tvs(x, y0_, y1_, lab):
    m = (y0_ + y1_) / 2
    sh.line(x, y0_, x, m - 1.6, 0.35); sh.line(x, m + 1.6, x, y1_, 0.35)
    sh.add(f'<path d="M{x - 2},{m + 1.6} L{x + 2},{m + 1.6} L{x},{m - 1.6} Z" fill="none" stroke="{INK}" stroke-width="0.35"/>')
    sh.add(f'<path d="M{x - 2.6},{m - 2.2} L{x - 2},{m - 1.6} L{x + 2},{m - 1.6} L{x + 2.6},{m - 1.0}" fill="none" stroke="{INK}" stroke-width="0.35"/>')
    sh.text(x + 4, m + 0.8, lab, 2.0)
RED, BLK, YEL, GRN = '#ff5a5a', '#0b0b0b', '#ffd23f', '#5fd06a'
block(14, 40, 40, 24, 'PSU  (17)', ['USB-C, 5 V ⎓ 3 A', '15 W minimum'])
pin(54, 56, '', 'r')
sh.rect(62, 22, 150, 128, 0.35, col=DIM, rx=2)
sh.text(65, 27, 'POWER HUB  (05) — 30 × 15 PCB IN THE CORE, BOTTOM RIGHT', 2.4, weight='bold', fill=DIM)
# J1
sh.rect(70, 38, 22, 44, 0.45)
sh.text(81, 36, 'J1 USB-C', 2.3, 'middle', 'bold')
for y_, t in ((44, 'VBUS'), (54, 'CC1'), (64, 'CC2'), (76, 'GND')):
    pin(92, y_, t, 'l')
wire_([(55, 56), (64, 56), (64, 44), (70, 44)], '#e8e8e8', 1.2)
sh.text(58, 53, 'CABLE', 1.9, fill=DIM)
# CC pull-downs
wire_([(93, 54), (102, 54), (102, 58)], INK, 0.35); resistor(102, 58, 72, 'R1 5.1k')
wire_([(93, 64), (112, 64), (112, 74)], INK, 0.35)
sh.line(102, 72, 102, 84, 0.35); dot(102, 64) if False else None
resistor(112, 74, 84, 'R2 5.1k')
wire_([(93, 76), (96, 76), (96, 88)], INK, 0.35); gnd(96, 88)
gnd(102, 84); gnd(112, 84)
# VBUS -> F1 -> rail
wire_([(93, 44), (122, 44)], RED, 0.6)
sh.rect(122, 41.5, 14, 5, 0.45); sh.text(129, 39.5, 'F1 PTC 3 A', 2.0, 'middle')
sh.line(122, 44, 136, 44, 0.25)
wire_([(136, 44), (200, 44)], RED, 0.6)
sh.text(168, 41.5, '+5V_SYS', 2.2, 'middle', 'bold')
dot(150, 44); dot(164, 44)
wire_([(150, 44), (150, 58)], RED, 0.6); tvs(150, 58, 72, 'D1 SMAJ5.0A'); sh.line(150, 72, 150, 80, 0.35); gnd(150, 80)
wire_([(164, 44), (164, 90)], RED, 0.6); cap(164, 90, 104, 'C1 470 µF 10 V'); sh.line(164, 104, 164, 110, 0.35); gnd(164, 110)
# outputs
for (yy_, lab) in ((56, 'J2 → FRONT'), (118, 'J3 → REAR')):
    sh.rect(196, yy_ - 8, 14, 22, 0.45)
    sh.text(203, yy_ - 9.5, lab, 2.0, 'middle', 'bold')
wire_([(186, 44), (186, 52), (196, 52)], RED, 0.6); wire_([(186, 52), (186, 56), (196, 56)], RED, 0.6)
wire_([(186, 56), (186, 114), (196, 114)], RED, 0.6); wire_([(186, 114), (186, 118), (196, 118)], RED, 0.6)
dot(186, 44); dot(186, 52); dot(186, 56); dot(186, 114)
wire_([(178, 60), (196, 60)], BLK, 0.6); wire_([(178, 122), (196, 122)], BLK, 0.6)
wire_([(178, 60), (178, 128)], '#9fb7d6', 0.4); wire_([(178, 122), (178, 122)], BLK, 0.6)
gnd(178, 128); dot(178, 122)
for yy_ in (52, 56, 114, 118): pin(210, yy_, '+5V', 'l')
for yy_ in (60, 122): pin(210, yy_, 'GND', 'l')
# boards
BA = dict(x=258, y=22, name='FRONT BOARD  (04)', role='16–18 OPEN → FRONT (MASTER)')
BB = dict(x=258, y=150, name='REAR BOARD  (04)', role='16–18 JUMPERED → REAR (MIRROR)')
PIN_Y = {}
for B, tag in ((BA, 'A'), (BB, 'B')):
    x, y = B['x'], B['y']
    block(x, y, 116, 92, B['name'], ['ESP32-P4 + ESP32-C6, 10.1" 800×1280, GT9271 touch', 'side: USB-C UART (service only), switch ON', B['role']], lx=26, ly=12)
    order = [(21, 'GND'), (23, 'GPIO22 TX'), (25, 'GPIO21 RX'), (35, 'GND'), (37, '5V'), (39, '5V'), (16, 'GND'), (18, 'GPIO31')]
    for i, (n, lab) in enumerate(order):
        yy_ = y + 30 + i * 7.0
        pin(x, yy_, f'{n}  {lab}', 'r')
        PIN_Y[(tag, n)] = yy_
    sh.rect(x + 1.5, y + 26, 22.5, 58, 0.25, col=FAINT)
    sh.text(x + 12.75, y + 89, 'HEADER J', 1.8, 'middle', fill=FAINT)
# power wires hub -> boards
for (tag, j2y) in (('A', (52, 56, 60)), ('B', (114, 118, 122))):
    for n, yy_, col in ((37, j2y[0], RED), (39, j2y[1], RED), (35, j2y[2], BLK)):
        ty_ = PIN_Y[(tag, n)]
        xm = 222 if tag == 'A' else 226
        wire_([(211, yy_), (xm, yy_), (xm, ty_), (257, ty_)], col if col != BLK else '#101010', 0.7)
# sync crossover
xa = {23: 236, 25: 241, 21: 246}
wire_([(257, PIN_Y[('A', 23)]), (xa[23], PIN_Y[('A', 23)]), (xa[23], PIN_Y[('B', 25)]), (257, PIN_Y[('B', 25)])], YEL, 0.7)
wire_([(257, PIN_Y[('A', 25)]), (xa[25], PIN_Y[('A', 25)]), (xa[25], PIN_Y[('B', 23)]), (257, PIN_Y[('B', 23)])], GRN, 0.7)
wire_([(257, PIN_Y[('A', 21)]), (xa[21], PIN_Y[('A', 21)]), (xa[21], PIN_Y[('B', 21)]), (257, PIN_Y[('B', 21)])], '#101010', 0.7)
sh.text(241, 132, 'UART1', 2.0, 'middle', fill=DIM, rot=-90)
# role jumper on B, open on A
ya1, ya2 = PIN_Y[('B', 16)], PIN_Y[('B', 18)]
sh.add(f'<path d="M{BB["x"] - 1.2},{ya1} C{BB["x"] - 7},{ya1} {BB["x"] - 7},{ya2} {BB["x"] - 1.2},{ya2}" fill="none" stroke="#c99cff" stroke-width="1.2"/>')
sh.text(BB['x'] - 8, (ya1 + ya2) / 2 + 0.8, 'JUMPER (10)', 2.0, 'end', fill='#c99cff')
sh.text(BA['x'] - 3, (PIN_Y[('A', 16)] + PIN_Y[('A', 18)]) / 2 + 0.8, 'OPEN', 2.0, 'end', fill=DIM)
# optional buttons on A (right side)
bx0 = BA['x'] + 116
for i, (n, lab) in enumerate(((1, 'FEED'), (3, 'RAIN'), (5, 'VIEW'))):
    yy_ = BA['y'] + 34 + i * 10
    pin(bx0, yy_, f'{n}  {lab}*', 'l')
    wire_([(bx0 + 1, yy_), (bx0 + 7, yy_)], INK, 0.35, '1.2 0.8')
    sh.line(bx0 + 7, yy_, bx0 + 11, yy_ - 2.2, 0.4)
    sh.line(bx0 + 11.5, yy_, bx0 + 14, yy_, 0.35)
    wire_([(bx0 + 14, yy_), (bx0 + 16, yy_)], INK, 0.35, '1.2 0.8')
wire_([(bx0 + 16, BA['y'] + 34), (bx0 + 16, BA['y'] + 66)], INK, 0.35, '1.2 0.8')
pin(bx0, BA['y'] + 66, '7  GND*', 'l'); wire_([(bx0 + 1, BA['y'] + 66), (bx0 + 16, BA['y'] + 66)], INK, 0.35, '1.2 0.8')
sh.text(bx0 - 2, BA['y'] + 76, '* OPTIONAL: 3 BUTTONS', 1.9, 'end', fill=DIM)
sh.text(bx0 - 2, BA['y'] + 79.5, '(ONLY IF YOU ADD THEM)', 1.9, 'end', fill=DIM)
sh.note(14, 160, ['NOTES',
                  '• Each board takes +5 V on header pins 37 + 39 and GND on 35 (one 1×10 Dupont per board, pins 21–39 odd).',
                  '  VERIFY ON YOUR BOARDS before closing the case: with no USB-C on the board, 5 V on pins 37/39 must boot it.',
                  '  If it does not, power each board through its side USB-C UART port instead (short right-angle cables from J2/J3).',
                  '• Never connect a PC to a board\'s USB-C while the case is powered: unplug J1 first (two 5 V sources on one rail).',
                  '• Budget ≈ 4 W per board (backlight full) → 8 W total, 1.6 A at 5 V. F1 (3 A PTC) + D1 (TVS) protect the harness.',
                  '• J1 CC1/CC2 each 5.1 kΩ to GND: any USB-C charger then supplies 5 V (power-only receptacle, no USB data).',
                  '• Sync: UART1, 921 600 baud 8N1, crossed TX↔RX + GND. FRONT runs the colony and streams its state; REAR',
                  '  draws the same frame mirrored left↔right (ESP32-P4 PPA: rotate 90° + mirror in hardware, no CPU cost).',
                  '• Role: GPIO31 pulled up; jumper 16–18 grounds it on the REAR board, so both boards run identical firmware.',
                  '• Touch works on both faces; a touch on the rear is mirrored back in X and sent to the front over the same link.'], 2.15, 3.45)
sheets.append(sh)

# =========================================================================== 8 harness + stability
sh = Sheet(8, 'HARNESS & STABILITY', 'NTS / 1:2', 'STANDS ON ITS OWN — NUMBERS BELOW')
sh.add(f'<image x="14" y="14" width="132" height="88" href="{png64(os.path.join(HW, "renders", "07-internals.png"), photo=True)}"/>')
sh.rect(14, 14, 132, 88, 0.3)
sh.text(80, 106, 'HARNESS IN THE CORE (REAR HALF REMOVED)', 2.1, 'middle', fill=DIM)
sh.add(f'<image x="150" y="14" width="88" height="88" href="{png64(os.path.join(HW, "renders", "08-cutaway.png"), photo=True, crop=(320, 0, 1600, 1280))}"/>')
sh.rect(150, 14, 88, 88, 0.3)
sh.text(194, 106, 'CUTAWAY AT THE FRONT HEADER', 2.1, 'middle', fill=DIM)
# connector table
tx, ty = 16, 116
sh.text(tx, ty, '1 × 10 HOUSING (SAME ON BOTH BOARDS) — POSITION 1 = PIN 21 (TOP)', 2.4, weight='bold')
hdr = [(0, 'POS'), (10, 'PIN'), (20, 'SIGNAL'), (62, 'WIRE'), (84, 'GOES TO')]
for cx_, t in hdr: sh.text(tx + cx_, ty + 6, t, 2.0, weight='bold', fill=DIM)
GOES = {21: 'other board pin 21', 23: 'other board pin 25', 25: 'other board pin 23', 35: 'hub J2/J3 GND', 37: 'hub J2/J3 +5V', 39: 'hub J2/J3 +5V'}
for i in range(10):
    n = 21 + 2 * i
    y = ty + 11 + i * 4.2
    sig_, colour = P.HARNESS.get(n, ('— empty —', ''))
    vals = [str(i + 1), str(n), sig_, colour.upper() + (' 22 AWG' if n >= 35 and colour else (' 26 AWG' if colour else '')), GOES.get(n, '')]
    for (cx_, _), v in zip(hdr, vals): sh.text(tx + cx_, y, v, 2.0, fill=INK if colour else FAINT)
# cut list
ty2 = ty + 60
sh.text(tx, ty2, 'CUT LIST (MODEL ROUTE + 40 mm, ROUNDED UP)', 2.4, weight='bold')
for cx_, t in ((0, 'WIRE'), (128, 'GAUGE'), (150, 'ROUTE'), (168, 'CUT')): sh.text(tx + cx_, ty2 + 6, t, 2.0, weight='bold', fill=DIM)
for i, c in enumerate(CUT):
    y = ty2 + 11 + i * 4.2
    sh.text(tx, y, f'{c["colour"].upper():7s} {c["wire"]}', 1.95)
    sh.text(tx + 128, y, c['gauge'], 1.95); sh.text(tx + 150, y, f'{c["route_mm"]}', 1.95); sh.text(tx + 168, y, f'{c["cut_mm"]} mm', 1.95, weight='bold')
# stability diagram (right view, 1:2)
sv = View(sh, 'ga_right', 290, 132, 0.5, opacity=0.55)
com = ST['with_ballast']['com_height_mm']
cpt = sv.p(0, YM, com)
piv = sv.p(0, YM + P.TIP_PIVOT, 0)
piv2 = sv.p(0, YM - P.TIP_PIVOT, 0)
sh.add(f'<circle cx="{cpt[0]:.2f}" cy="{cpt[1]:.2f}" r="2.0" fill="none" stroke="#ffd23f" stroke-width="0.45"/>')
sh.add(f'<path d="M{cpt[0]:.2f},{cpt[1] - 2:.2f} A2,2 0 0 1 {cpt[0] + 2:.2f},{cpt[1]:.2f} L{cpt[0]:.2f},{cpt[1]:.2f} Z M{cpt[0]:.2f},{cpt[1] + 2:.2f} A2,2 0 0 1 {cpt[0] - 2:.2f},{cpt[1]:.2f} L{cpt[0]:.2f},{cpt[1]:.2f} Z" fill="#ffd23f"/>')
sh.line(*cpt, *piv, 0.35, '#ffd23f', '2 1')
sh.line(cpt[0], cpt[1], cpt[0], piv[1], 0.25, '#ffd23f', '1 1')
sh.text(cpt[0] + 3.5, cpt[1] - 2.5, f'CENTRE OF MASS, {f1(com)} UP', 2.2, fill='#ffd23f')
sh.text(piv[0] + 3, piv[1] + 4.5, f'PIVOT: OUTER FOOT EDGE, {f1(P.TIP_PIVOT)} FROM MID-PLANE', 2.0, fill='#ffd23f')
sh.add(f'<path d="M{cpt[0]:.2f},{cpt[1] + 14:.2f} A14,14 0 0 0 {cpt[0] + 14 * math.sin(math.radians(SB["tip_angle_deg"])):.2f},{cpt[1] + 14 * math.cos(math.radians(SB["tip_angle_deg"])):.2f}" fill="none" stroke="#ffd23f" stroke-width="0.3"/>')
sh.text(cpt[0] + 4, cpt[1] + 19, f'{SB["tip_angle_deg"]}°', 2.4, weight='bold', fill='#ffd23f')
top = sv.p(0, 0, SL)
sh.line(top[0] - 18, top[1] + 2, top[0] - 1, top[1] + 2, 0.5, '#ff8a6a'); sh.arrow(top[0] - 0.5, top[1] + 2, 0, 2.6, '#ff8a6a')
sh.text(top[0] - 19, top[1] + 2.8, f'{SB["push_to_tip_at_top_edge_N"]} N', 2.3, 'end', 'bold', '#ff8a6a')
scr = sv.p(0, 0, ZC)
sh.line(scr[0] - 18, scr[1], scr[0] - 1, scr[1], 0.5, '#ff8a6a'); sh.arrow(scr[0] - 0.5, scr[1], 0, 2.6, '#ff8a6a')
sh.text(scr[0] - 19, scr[1] + 0.8, f'{SB["push_to_tip_at_screen_centre_N"]} N', 2.3, 'end', 'bold', '#ff8a6a')
sh.label(290, 206, 'TIPPING, RIGHT VIEW 1:2')
# numbers table
nx, ny = 326, 30
sh.text(nx, ny, 'STABILITY ESTIMATE', 2.8, weight='bold')
rows = [('', 'WITH BALLAST', 'NO BALLAST'),
        ('MASS', f'{SB["mass_g"] / 1000:.2f} kg', f'{SN["mass_g"] / 1000:.2f} kg'),
        ('CENTRE OF MASS', f'{SB["com_height_mm"]} mm', f'{SN["com_height_mm"]} mm'),
        ('TIPS PAST', f'{SB["tip_angle_deg"]}°', f'{SN["tip_angle_deg"]}°'),
        ('PUSH AT TOP EDGE', f'{SB["push_to_tip_at_top_edge_N"]} N', f'{SN["push_to_tip_at_top_edge_N"]} N'),
        ('PUSH AT SCREEN CENTRE', f'{SB["push_to_tip_at_screen_centre_N"]} N', f'{SN["push_to_tip_at_screen_centre_N"]} N')]
for i, r in enumerate(rows):
    y = ny + 7 + i * 4.6
    sh.text(nx, y, r[0], 2.0, fill=DIM); sh.text(nx + 44, y, r[1], 2.1, weight='bold' if i else 'normal'); sh.text(nx + 66, y, r[2], 2.1, fill=DIM)
sh.note(nx, ny + 40, ['MASS BREAKDOWN (EST.)'] + [f'{it["part"][:24]:24s} {it["mass_g"]:5d} g' for it in ST['items']], 1.95, 3.0)
sh.note(326, 128, ['WHAT IT MEANS',
                   '• On a desk it stands fine: tilting it 13° and letting go',
                   '  brings it back.',
                   f'• A sideways push of ≈{SB["push_to_tip_at_top_edge_N"]} N at the top edge',
                   f'  (≈{SB["push_to_tip_at_top_edge_N"] / 9.81 * 1000:.0f} g of force) tips it. A cat or a child can.',
                   f'• Touch: tipping needs {SB["push_to_tip_at_screen_centre_N"]} N at the screen centre;',
                   '  normal taps are 0.5–1.5 N — fine, but don\'t lean on it.',
                   '• Masses are estimates: weigh your boards.',
                   'MORE STABLE, NO BASE:',
                   '• Museum putty / gel pads under the feet.',
                   '• CORE_D 30 (60 mm thick) ≈ +20 % tip force.',
                   '• Heavier ballast bar (BALLAST_*) lowers the CoM.'], 2.0, 3.25)
sheets.append(sh)

# =========================================================================== write
os.makedirs(DR, exist_ok=True)
for old in os.listdir(DR):
    if old.startswith('sheet-') and old.endswith('.svg'): os.remove(os.path.join(DR, old))
names = ['general-arrangement', 'face-shell-and-logo', 'core-frame', 'sections', 'waveshare-board', 'exploded-bom', 'schematic', 'harness-stability']
paths = []
for sh, n in zip(sheets, names):
    p = os.path.join(DR, f'sheet-{sh.num:02d}-{n}.svg')
    open(p, 'w').write(sh.svg(len(sheets)))
    paths.append(p)
    print('wrote', os.path.relpath(p, HW))
json.dump([os.path.basename(p) for p in paths], open(os.path.join(DR, '_views', 'sheets.json'), 'w'))
