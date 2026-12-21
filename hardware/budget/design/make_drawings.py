"""Compose the ANTIVIUM Farm budget edition blueprint sheets (A3 landscape SVG) and the combined PDF.

Inputs: params.py, logo_polys.json, hardware/drawings/_views (from extract_views.py),
        hardware/renders (from build_model.py), hardware/stl/parts.json
Output: hardware/budget/drawings/sheet-0N-*.svg and antivium-farm-budget-blueprints.pdf
        (PDF needs Node + Playwright: node hardware/budget/design/sheets_to_pdf.cjs)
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
DATE = '2026-12-21'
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
        self.text(x0 + 3, y0 + 9.2, 'BUDGET EDITION · TWO 10.1" TTL PANELS · ONE ESP32-P4 · TWO BUTTONS · NO TOUCH', 2.3, fill=DIM)
        self.text(x0 + 3, y0 + 17.6, self.title, 4.4, weight='bold')
        if self.subtitle: self.text(x0 + w - 3, y0 + 17.6, self.subtitle, 2.4, 'end', fill=DIM)
        for i, (k, v) in enumerate((('SHEET', f'{self.num} / {total}'), ('SCALE', self.scale), ('UNITS', 'mm'), ('REV / DATE', f'{REV}  {DATE}'))):
            self.text(x0 + 3 + i * 44, y0 + 25.6, k, 1.9, fill=FAINT)
            self.text(x0 + 3 + i * 44, y0 + 29.0, v, 2.6, weight='bold')
        self.text(x0 + 3, y0 + 33.8, 'THIRD-ANGLE PROJECTION · TOLERANCES ±0.2 UNLESS STATED · PANEL OUTLINE PER F101T50 SPEC;', 1.9, fill=DIM)
        self.text(x0 + 3, y0 + 36.6, 'ACTIVE AREA + FPC POSITION ASSUMED CENTRED: CHECK YOUR PANEL\'S DRAWING, UPDATE params.py FIRST', 1.9, fill=DIM)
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
SL = Z0 + P.SLAB_H
MBZ = Z0 + P.MB_Z
J1Z = MBZ + P.USBC_H / 2
BTNZ = MBZ + 1.75
J1Y, BTNY = YM + P.USBC_DY, YM + P.BTN_DY
BX0, BX1 = P.BALLAST_X0, P.BALLAST_X0 + P.BALLAST_L
PX0, PX1, PZ0, PZ1 = P.MB_POCKET
SW, SH_ = f1(P.SLAB_W), f1(P.SLAB_H)
bal_g = round(P.BALLAST_L * P.BALLAST_T * P.BALLAST_H / 1000 * P.STEEL_DENSITY)

# =========================================================================== 1 general arrangement
sh = Sheet(1, 'GENERAL ARRANGEMENT', '1:2', 'FREESTANDING · BOTH FACES IDENTICAL · 2 BUTTONS')
fv = View(sh, 'ga_front', 106, 140, 0.5)
tv = View(sh, 'ga_top', 106, 40, 0.5)
rv = View(sh, 'ga_right', 218, 140, 0.5)
bv = View(sh, 'ga_bottom', 106, 240, 0.5)
sh.dim(fv.p(L, 0, Z0), fv.p(R, 0, Z0), 'h', 10, SW)
sh.dim(fv.p(L, 0, 0), fv.p(L, 0, SL), 'v', -12, f'{f1(T)} ON FEET')
sh.dim(fv.p(R, 0, Z0), fv.p(R, 0, SL), 'v', 8, SH_)
sh.dim(fv.p(-ow, 0, Z0 + P.OPEN_Z0), fv.p(ow, 0, Z0 + P.OPEN_Z0), 'h', 5, f'{f1(P.OPEN_W)} WINDOW = ACTIVE AREA + 0.2/SIDE')
sh.dim(fv.p(-ow, 0, Z0 + P.OPEN_Z0), fv.p(-ow, 0, Z0 + P.OPEN_Z0 + oh), 'v', 9, f1(P.OPEN_H))
sh.dim(fv.p(L, 0, Z0 + 70), fv.p(-ow, 0, Z0 + 70), 'h', 0.01, f1(P.BORDER_SIDE), ext=False)
sh.dim(fv.p(ow + 30, 0, Z0), fv.p(ow + 30, 0, Z0 + P.OPEN_Z0), 'v', 0.01, f1(P.BORDER_BOTTOM), ext=False)
sh.dim(fv.p(ow + 30, 0, Z0 + P.OPEN_Z0 + oh), fv.p(ow + 30, 0, SL), 'v', 0.01, f1(P.BORDER_TOP), ext=False)
sh.dim(fv.p(-lw / 2, 0, lz + lh / 2), fv.p(lw / 2, 0, lz + lh / 2), 'h', -4, f'LOGO {f1(lw)}')
centreline(sh, *fv.p(0, 0, -6), *fv.p(0, 0, T + 8))
centreline(sh, *fv.p(-lw / 2 - 12, 0, lz), *fv.p(lw / 2 + 12, 0, lz))
fv.caption('FRONT VIEW (REAR IDENTICAL; ITS PICTURE IS THE MIRROR IMAGE)', 64)
sh.dim(tv.p(L, P.SLAB_D, 0), tv.p(R, P.SLAB_D, 0), 'h', -4, SW)
sh.dim(tv.p(R, 0, 0), tv.p(R, P.SLAB_D, 0), 'v', 6, f1(P.SLAB_D))
tv.caption('TOP VIEW', 19)
sh.dim(rv.p(0, 0, SL), rv.p(0, P.SLAB_D, SL), 'h', -6, f1(P.SLAB_D))
sh.dim(rv.p(0, 0, Z0), rv.p(0, P.SHELL_D, Z0), 'h', 9, f1(P.SHELL_D), size=2.2)
sh.dim(rv.p(0, P.SHELL_D, Z0), rv.p(0, P.CORE_Y1, Z0), 'h', 9, f1(P.CORE_D), size=2.2)
sh.dim(rv.p(0, P.CORE_Y1, Z0), rv.p(0, P.SLAB_D, Z0), 'h', 9, f1(P.SHELL_D), size=2.2)
sh.leader(*rv.p(0, J1Y, J1Z), *rv.p(0, P.SLAB_D + 30, 56), 'USB-C: 5 V 2 A IN + FIRMWARE')
sh.leader(*rv.p(0, BTNY, BTNZ), *rv.p(0, P.SLAB_D + 30, 40), 'POWER: HOLD 2 s ON / 3 s OFF')
sh.leader(*rv.p(0, P.FOOT_INSET_Y, 1), *rv.p(0, -18, -10), '4 × RUBBER FOOT Ø12')
rv.caption('RIGHT VIEW', 64)
sh.leader(*bv.p(P.RESET_X, YM, 0), *bv.p(P.RESET_X + 40, P.SLAB_D + 14, 0), f'RESET PINHOLE Ø{f1(P.RESET_HOLE_D)}: POKE + HOLD 5 s')
sh.leader(*bv.p(-40, YM, 0), *bv.p(-90, P.SLAB_D + 14, 0), 'DEBOSSED LABELS (READ FROM BELOW)')
sh.dim(bv.p(0, 0, 0), bv.p(P.RESET_X, 0, 0), 'h', -5, f1(P.RESET_X), size=2.2)
bv.caption('BOTTOM VIEW', 21)
sh.add(f'<image x="262" y="16" width="146" height="97.3" href="{png64(os.path.join(HW, "renders", "01-hero.png"), photo=True)}"/>')
sh.rect(262, 16, 146, 97.3, 0.3)
sh.text(264, 117, 'RENDER (Blender, Cycles) — not to scale', 2.2, fill=DIM)
sh.note(256, 184, [f'OVERALL {SW} W × {f1(P.SLAB_D)} D × {f1(T)} H ON ITS FEET — NO BASE',
                   f'SLAB: SHELL {f1(P.SHELL_D)} | CORE {f1(P.CORE_D)} | SHELL {f1(P.SHELL_D)}',
                   'TWO BARE 10.1" 1024 × 600 TTL PANELS BACK TO BACK,',
                   'DRIVEN BY ONE ESP32-P4 (M5STAMP-P4) THROUGH BUFFERS.',
                   'THE REAR PANEL SCANS RIGHT-TO-LEFT (L/R PIN) SO IT SHOWS',
                   'THE MIRROR IMAGE: LOOKS LIKE ONE GLASS ANT FARM.',
                   'NO OS, NO BROWSER, NO TOUCH. IT JUST STARTS.',
                   'POWER (RIGHT SIDE): HOLD 2 s ON, HOLD 3 s OFF (AUTO-SAVE).',
                   'RESET (PINHOLE UNDER): HOLD 5 s = NEW RANDOM FARM.',
                   'EVERY FARM STARTS WITH 6 WORKERS + 1 QUEEN.',
                   f'MASS ≈ {SB["mass_g"] / 1000:.2f} kg (EST.) · TIPS PAST {SB["tip_angle_deg"]}° (SHEET 8)',
                   'WHITE PLA/PETG · FLUSH BLACK LOGO ON BOTH FACES',
                   'NO VISIBLE FASTENERS: MAGNETS + LOCATING PEGS'], 2.3, 3.5)
sheets.append(sh)

# =========================================================================== 2 face shell + logo
sh = Sheet(2, 'PART 01 FACE SHELL (×2) · PART 02 LOGO', '1:2 / 1:1', 'WHITE + BLACK MULTI-MATERIAL')
bf = View(sh, 'shell_front', 100, 92, 0.5)
br = View(sh, 'shell_back', 272, 92, 0.5)
bb = View(sh, 'shell_bottom', 100, 180, 0.5)
sh.dim(bf.p(L, 0, Z0), bf.p(R, 0, Z0), 'h', 9, SW)
sh.dim(bf.p(L, 0, Z0), bf.p(L, 0, SL), 'v', -8, SH_)
sh.dim(bf.p(-ow, 0, Z0 + P.OPEN_Z0 + oh), bf.p(ow, 0, Z0 + P.OPEN_Z0 + oh), 'h', 6, f'WINDOW {f1(P.OPEN_W)} × {f1(P.OPEN_H)} R{f1(P.OPEN_R)}')
sh.dim(bf.p(-pw, 0, Z0 + P.POCKET_Z0), bf.p(pw, 0, Z0 + P.POCKET_Z0), 'h', -2.5, f'POCKET {f1(P.POCKET_W)} × {f1(P.POCKET_H)} R{f1(P.POCKET_R)} (HIDDEN)', size=2.2)
sh.dim(bf.p(R, 0, Z0), bf.p(R, 0, Z0 + P.OPEN_Z0), 'v', 6, f1(P.OPEN_Z0))
sh.dim(bf.p(R, 0, Z0 + P.OPEN_Z0), bf.p(R, 0, Z0 + P.OPEN_Z0 + oh), 'v', 6, f1(P.OPEN_H))
sh.dim(bf.p(R, 0, Z0 + P.OPEN_Z0 + oh), bf.p(R, 0, SL), 'v', 6, f1(P.BORDER_TOP))
sh.dim(bf.p(R, 0, lz), bf.p(R, 0, SL), 'v', 14, f1(SL - lz))
centreline(sh, *bf.p(0, 0, Z0 - 14), *bf.p(0, 0, SL + 6))
centreline(sh, *bf.p(-lw / 2 - 8, 0, lz), *bf.p(lw / 2 + 8, 0, lz))
sh.leader(*bf.p(-ow + 1, 0, Z0 + P.OPEN_Z0 + oh - 1), *bf.p(-ow + 30, 0, Z0 + P.OPEN_Z0 + oh - 22), 'WINDOW EDGE 1.5 × 45° CHAMFER')
bf.caption('FACE (PRINT FACE DOWN)', 60)
mx, mz = P.MAGNETS[3]
sh.leader(*br.p(mx, P.SHELL_D, Z0 + mz), *br.p(mx - 18, P.SHELL_D, Z0 + 240), f'8× Ø{f1(P.MAGNET_POCKET_D)} × {f1(P.MAGNET_POCKET_T)} MAGNET POCKET')
px_, pz_ = P.PEGS[1]
sh.leader(*br.p(px_, P.SHELL_D, Z0 + pz_), *br.p(px_ + 24, P.SHELL_D, Z0 + 232), f'2× PEG Ø{f1(P.PEG_D)} × {f1(P.PEG_L)}')
sh.leader(*br.p(P.FPC_X, P.SHELL_D, Z0 + P.POCKET_Z0 - 2), *br.p(P.FPC_X + 60, P.SHELL_D, Z0 - 18), f'FPC SLOT {f1(P.FPC_W + 4)} WIDE (PANEL TAIL DROPS TO THE MAINBOARD)')
sh.leader(*br.p(P.LED_LEAD_X, P.SHELL_D, Z0 + P.POCKET_Z0 - 2), *br.p(P.LED_LEAD_X - 50, P.SHELL_D, Z0 - 18), 'BACKLIGHT LEAD NOTCH')
sh.dim(br.p(-90, 0, Z0 + 184), br.p(90, 0, Z0 + 184), 'h', -12, '180', size=2.3)
sxw = P.SIDE_WALL_X
sh.dim(br.p(sxw, 0, Z0 + 60), br.p(sxw, 0, Z0 + 140), 'v', -12, '80', size=2.3)
sh.dim(br.p(sxw, 0, Z0), br.p(sxw, 0, Z0 + 60), 'v', -12, '60', size=2.3)
sh.dim(br.p(-sxw, 0, Z0 + 60), br.p(sxw, 0, Z0 + 60), 'h', 0.01, f1(2 * sxw), size=2.3, ext=False)
br.caption('BACK FACE (MATES WITH CORE)', 60)
sh.dim(bb.p(-P.FOOT_X, 0, 0), bb.p(P.FOOT_X, 0, 0), 'h', -5, f'{f1(2 * P.FOOT_X)}  2× Ø{f1(P.FOOT_D + 0.4)} × {f1(P.FOOT_RECESS)} FOOT RECESS')
sh.dim(bb.p(R, 0, 0), bb.p(R, P.SHELL_D, 0), 'v', 5, f1(P.SHELL_D))
sh.dim(bb.p(P.FOOT_X, 0, 0), bb.p(P.FOOT_X, P.FOOT_INSET_Y, 0), 'v', 14, f1(P.FOOT_INSET_Y), size=2.2)
bb.caption('BOTTOM VIEW (STANDS ON THIS EDGE)', 15)
lx, ly = 300, 186
logo_path(sh, lx, ly, 1.0)
sh.dim((lx - lw / 2, ly - lh / 2), (lx + lw / 2, ly - lh / 2), 'h', -5, f'{f1(lw)}')
sh.dim((lx + lw / 2, ly - lh / 2), (lx + lw / 2, ly + lh / 2), 'v', 5, f'{f1(lh)}')
sh.label(lx, ly + 22, 'PART 02 LOGO INLAY 1:1')
sh.note(22, 216, [f'TRACED FROM dist/brand/antivium-approved.png ({LOGO["px_per_mm"]:.2f} px/mm), ART UNCHANGED · AREA {LOGO["area_mm2"]:.0f} mm² · DEPTH {P.LOGO_DEPTH} (3 × 0.2 LAYERS), FLUSH',
                  'PRINT FACE-DOWN: FIRST 3 LAYERS BLACK, SAME ORIGIN AS PART 01. ONE PART SERVES BOTH FACES: THE REAR COPY IS TURNED 180° ABOUT THE',
                  'VERTICAL AXIS, SO ITS LOGO READS CORRECTLY FROM BEHIND. EACH SHELL CARRIES TWO OF THE FOUR FEET.',
                  f'THE POCKET HOLDS THE WHOLE BARE PANEL ({f1(P.PANEL_T)} + 0.5 GASKET + 0.6 EVA) · SOLID VOLUME {PARTS["antivium-budget-face-shell-white.stl"]["solid_volume_cm3"]} cm³ EACH · NO SUPPORTS',
                  'PANEL OUTLINE AND ACTIVE AREA FROM THE F101T50 SPEC, ACTIVE AREA ASSUMED CENTRED: CHECK YOUR PANEL\'S DRAWING BEFORE PRINTING.'], 2.2, 3.2)
sheets.append(sh)

# =========================================================================== 3 core frame
sh = Sheet(3, 'PART 03 CORE FRAME', '1:2 / 1:1', 'WHITE · SPACER, MAINBOARD BAY, BALLAST, BUTTONS')
cf = View(sh, 'core_front', 110, 96, 0.5)
cb = View(sh, 'core_bottom', 110, 200, 0.5)
cr = View(sh, 'core_right', 232, 150, 1.0)
cw, chh = P.CORE_WIN_W / 2, P.CORE_WIN_H
sh.dim(cf.p(-cw, 0, ZC + chh / 2), cf.p(cw, 0, ZC + chh / 2), 'h', -4, f'WINDOW {f1(P.CORE_WIN_W)} × {f1(P.CORE_WIN_H)} R{f1(P.CORE_WIN_R)}')
sh.dim(cf.p(-cw, 0, ZC + chh / 2), cf.p(-cw, 0, ZC - chh / 2), 'v', -10, f1(P.CORE_WIN_H))
sh.leader(*cf.p(20, 0, Z0 + PZ0 + 6), *cf.p(30, 0, Z0 - 22), f'MAINBOARD BAY {f1(PX1 - PX0)} × {f1(PZ1 - PZ0 - 1)}, THROUGH; 3 RIBS + Ø1.6 FOR M2 × 5')
sh.leader(*cf.p(BX0 + 20, 0, Z0 + 14), *cf.p(-60, 0, Z0 - 32), f'BALLAST BAY {f1(P.BALLAST_L + 1)} × {f1(P.BALLAST_H + 1)} (OPEN TO REAR)')
sh.leader(*cf.p(90, 0, Z0 + 184), *cf.p(150, 0, Z0 + 205), f'8× Ø{f1(P.MAGNET_POCKET_D)} × {f1(P.MAGNET_POCKET_T)} EACH FACE (AS PART 01)')
sh.leader(*cf.p(118, 0, Z0 + 188), *cf.p(150, 0, Z0 + 192), f'2× Ø{f1(P.PEG_HOLE_D)} × {f1(P.PEG_HOLE_L)} EACH FACE')
sh.leader(*cf.p(P.PANEL_W / 2, 0, ZC - 30), *cf.p(150, 0, ZC + 30), f'FOAM RECESS {f1(P.FOAM_RECESS)} BOTH FACES, {f1(P.PANEL_W + 1)} × {f1(P.PANEL_H + 1)}')
sh.dim(cf.p(L, 0, SL), cf.p(R, 0, SL), 'h', -6, f'{SW} × {SH_} R{f1(P.FRAME_R)}, {f1(P.CORE_D)} THICK')
cf.caption('FRONT FACE (REAR FACE SAME)', 66)
sh.leader(*cb.p(P.RESET_X, YM, 0), *cb.p(P.RESET_X + 36, P.CORE_Y1 + 12, 0), f'Ø{f1(P.RESET_HOLE_D)} PINHOLE + 1.0 × 45° COUNTERSINK')
sh.leader(*cb.p(-40, YM, 0), *cb.p(-80, P.CORE_Y1 + 12, 0), 'DEBOSSED 1.2 DEEP, MIRRORED (READS FROM BELOW)')
sh.dim(cb.p(R, P.CORE_Y0, 0), cb.p(R, P.CORE_Y1, 0), 'v', 5, f1(P.CORE_D))
cb.caption('BOTTOM VIEW', 18)
sh.dim(cr.p(0, P.CORE_Y0, Z0), cr.p(0, P.CORE_Y1, Z0), 'h', 6, f1(P.CORE_D), size=2.2)
sh.dim(cr.p(0, P.CORE_Y1, Z0), cr.p(0, P.CORE_Y1, J1Z), 'v', 5, f1(J1Z - Z0), size=2.0)
sh.leader(*cr.p(0, J1Y, J1Z), *cr.p(0, P.CORE_Y0 - 14, 52), f'USB-C SLOT {f1(P.USBC_CUT_W)} × {f1(P.USBC_CUT_H)} + 0.8 CHAMFER')
sh.leader(*cr.p(0, BTNY, BTNZ), *cr.p(0, P.CORE_Y1 + 12, 46), f'BUTTON Ø{f1(P.BTN_HOLE_D)} + Ø7.4 C-BORE INSIDE')
cr.caption('RIGHT END 1:1', 46)
sh.add(f'<image x="268" y="16" width="140" height="93.3" href="{png64(os.path.join(HW, "renders", "07-internals.png"), photo=True)}"/>')
sh.rect(268, 16, 140, 93.3, 0.3)
sh.text(338, 113, 'REAR SHELL + REAR PANEL REMOVED (RENDER, NTS)', 2.0, 'middle', fill=DIM)
gx, gy = 268, 196
sh.text(gx, gy - 6, 'MAGNET POLARITY (ALL 32 MAGNETS)', 2.6, weight='bold')
for i, (lab, pol) in enumerate((('SHELL 01 (FRONT)', 'S'), ('CORE 03 FRONT', 'N'), ('CORE 03 REAR', 'N'), ('SHELL 01 (REAR)', 'S'))):
    x = gx + i * 35
    sh.rect(x, gy, 28, 9, 0.3, fill='#1d4f8a')
    sh.text(x + 14, gy + 6, 'S → CORE' if pol == 'S' else 'N OUT', 2.3, 'middle', 'bold')
    sh.text(x + 14, gy + 13, lab, 1.9, 'middle', fill=DIM)
sh.note(gx, gy + 20, ['CORE: EVERY MAGNET N-POLE OUTWARD (BOTH FACES).',
                      'SHELLS: EVERY MAGNET S-POLE TOWARD THE CORE.',
                      'CHECK AGAINST A MARKED MAGNET BEFORE GLUING.'], 2.1, 3.1)
sh.note(22, 238, ['THE CORE PRESSES EACH PANEL\'S BACK THROUGH THE EVA STRIP IN THE 0.4 RECESS, PRELOADING IT AGAINST ITS LIP. THE MAINBOARD LIES FLAT ACROSS THE',
                  'BAY (COMPONENTS UP), J2 ON THE FRONT EDGE FOR THE FRONT PANEL\'S FPC, J3 ON THE REAR EDGE FOR THE REAR PANEL\'S. THE SHELLS CLOSE THE BAY.',
                  f'PRINT FRONT FACE DOWN; THE BAY, BALLAST AND MAGNET POCKETS OPEN UPWARD · RIBS RUN FULL DEPTH, NO SUPPORTS · SOLID VOLUME {PARTS["antivium-budget-core-frame.stl"]["solid_volume_cm3"]} cm³'], 2.2, 3.3)
sheets.append(sh)

# =========================================================================== 4 sections
sh = Sheet(4, 'SECTIONS & DETAILS', 'AS SHOWN', f'A–A X = −100 · B–B X = {f1(P.FPC_X)} (FPC) · C–C X = {f1(P.RESET_X)} (RESET) · D–D X = {f1(P.SLAB_W / 2 - 6)}')
sa = SectionView(sh, 'sec_A', 36, 146, 0.5, cu=YM, cv=T / 2)
sh.label(36, 210, 'SECTION A–A 1:2')
sh.dim(sa.p(0, 0), sa.p(P.SLAB_D, 0), 'h', 6, f1(P.SLAB_D))
sh.dim(sa.p(P.SLAB_D, 0), sa.p(P.SLAB_D, SL), 'v', 5, f1(T))
zt = Z0 + P.POCKET_Z0 + P.POCKET_H
dD = SectionView(sh, 'sec_A', 140, 70, 2.0, cu=YM, cv=zt + 6, clip=(-6, zt - 20, P.SLAB_D + 6, SL + 2))
sh.label(140, 128, 'DETAIL D 2:1 (TOP EDGE: LIP, PANEL, MAGNET)')
yy = zt - 16
for (a, b, t) in ((0, P.LIP_T, f1(P.LIP_T)), (P.PANEL_Y0, P.PANEL_Y1, f'PANEL {f1(P.PANEL_T)}'), (P.CORE_Y0, P.CORE_Y1, f'CORE {f1(P.CORE_D)}'),
                  (P.SLAB_D - P.PANEL_Y1, P.SLAB_D - P.PANEL_Y0, f'PANEL {f1(P.PANEL_T)}'), (P.SLAB_D - P.LIP_T, P.SLAB_D, f1(P.LIP_T))):
    sh.dim(dD.p(a, yy), dD.p(b, yy), 'h', 0.01, t, size=1.9, ext=False)
sh.leader(*dD.p(P.PANEL_Y0 + 0.8, zt - 6), *dD.p(-7, zt - 8), f'GLASS + POLARISER {f1(P.PANEL_GLASS_T)}')
sh.leader(*dD.p(P.PANEL_Y1 - 1.5, zt - 10), *dD.p(-7, zt), 'BACKLIGHT FRAME')
sh.leader(*dD.p(P.LIP_T + 0.25, zt - 1), *dD.p(-7, zt + 8), 'GASKET 0.5')
mz = Z0 + P.MAGNETS[0][1]
sh.leader(*dD.p(P.CORE_Y0 + 1.5, mz), *dD.p(P.SLAB_D + 10, mz + 6), 'MAGNETS Ø8 × 3')
dF = SectionView(sh, 'sec_A', 326, 52, 2.0, cu=YM, cv=14, clip=(-6, -1, P.SLAB_D + 6, 30))
sh.label(326, 90, 'DETAIL F 2:1 (BALLAST, FEET)')
sh.leader(*dF.p(YM, P.BALLAST_Z0 + Z0 + 10), *dF.p(-9, 24), f'STEEL BAR {f1(P.BALLAST_H)} × {f1(P.BALLAST_T)}')
sh.leader(*dF.p(P.FOOT_INSET_Y, 1.5), *dF.p(-9, 5), 'FOOT Ø12 × 3 IN 1.0 RECESS')
sh.dim(dF.p(P.FOOT_INSET_Y - P.FOOT_D / 2, -0.5), dF.p(P.SLAB_D - P.FOOT_INSET_Y + P.FOOT_D / 2, -0.5), 'h', 6, f'STANCE {f1(2 * P.TIP_PIVOT)}', size=2.1)
sB = SectionView(sh, 'sec_B', 112, 196, 2.0, cu=YM, cv=24, clip=(-6, 0, P.SLAB_D + 6, 44))
sh.label(112, 246, 'SECTION B–B 2:1 (BOTH PANEL FPCs INTO J2 / J3)')
sh.leader(*sB.p(5.5, 28), *sB.p(-10, 40), 'FRONT PANEL FPC')
sh.leader(*sB.p(P.SLAB_D - 5.5, 28), *sB.p(P.SLAB_D + 10, 40), 'REAR PANEL FPC')
sh.leader(*sB.p(YM - P.MB_W / 2 + 2, MBZ + 1), *sB.p(-10, 8), 'J2 50-PIN 0.5 mm FLIP-LOCK')
sh.leader(*sB.p(YM, MBZ - 0.8), *sB.p(-10, 1), f'MAINBOARD {f1(P.MB_T)} ON RIBS')
sC = SectionView(sh, 'sec_C', 234, 212, 2.0, cu=YM, cv=12, clip=(-6, -1, P.SLAB_D + 6, 26))
sh.label(236, 244, 'SECTION C–C 2:1 (RESET)')
sh.leader(*sC.p(YM, 1), *sC.p(P.SLAB_D + 8, 4), f'Ø{f1(P.RESET_HOLE_D)} PINHOLE → SW2 (BOARD UNDERSIDE)')
sD = SectionView(sh, 'sec_D', 326, 146, 2.0, cu=YM, cv=14, clip=(-6, -1, P.SLAB_D + 6, 30))
sh.label(326, 184, 'SECTION D–D 2:1 (USB-C + POWER)')
sh.leader(*sD.p(J1Y, J1Z), *sD.p(-9, 26), 'J1 USB-C')
sh.leader(*sD.p(BTNY, BTNZ), *sD.p(P.SLAB_D - 6, 34), 'SW1 + PRINTED PLUNGER')
legend = [('url(#h_print)', 'PRINTED PLA/PETG'), ('#8fc3ee', 'GLASS'), ('url(#h_metal)', 'PANEL FRAME / METAL'),
          ('url(#h_foam)', 'FOAM'), ('url(#h_pcb)', 'PCB / FPC / CONNECTOR'), ('#0a1a2e', 'STEEL / MAGNET / RUBBER')]
for i, (fill, t) in enumerate(legend):
    x = 300 + (i % 2) * 54; y = 204 + (i // 2) * 8
    sh.rect(x, y, 6, 4, 0.25, fill=fill); sh.text(x + 8, y + 3.2, t, 2.2)
sheets.append(sh)

# =========================================================================== 5 panel + mainboard reference
sh = Sheet(5, 'PANEL (04) · MAINBOARD (05)', '1:2 / 1:1', 'AS MODELLED · F101T50-CLASS ×2 · MAINBOARD ×1')
pf = View(sh, 'panel_front', 78, 66, 0.45)
pb = View(sh, 'panel_back', 78, 160, 0.45)
PZ = Z0 + P.PANEL_ZC
sh.dim(pf.p(-P.PANEL_W / 2, 0, PZ - P.PANEL_H / 2), pf.p(P.PANEL_W / 2, 0, PZ - P.PANEL_H / 2), 'h', 14, f'MODULE {f1(P.PANEL_W)} × {f1(P.PANEL_H)} × {f1(P.PANEL_T)} MAX')
sh.dim(pf.p(-P.PANEL_W / 2, 0, PZ - P.PANEL_H / 2), pf.p(-P.PANEL_W / 2, 0, PZ + P.PANEL_H / 2), 'v', -6, f1(P.PANEL_H))
sh.dim(pf.p(-P.ACTIVE_W / 2, 0, PZ + P.ACTIVE_H / 2), pf.p(P.ACTIVE_W / 2, 0, PZ + P.ACTIVE_H / 2), 'h', -7, f'ACTIVE {f1(P.ACTIVE_W)} × {f1(P.ACTIVE_H)} (ASSUMED CENTRED)')
sh.leader(*pf.p(P.FPC_X, 0, PZ - P.PANEL_H / 2 - 10), *pf.p(P.FPC_X + 70, 0, PZ - P.PANEL_H / 2 - 24), f'50-PIN FPC {f1(P.FPC_W)} WIDE, ~{f1(P.FPC_TAIL)} TAIL')
sh.leader(*pf.p(P.LED_LEAD_X, 0, PZ - P.PANEL_H / 2 - 4), *pf.p(P.LED_LEAD_X - 40, 0, PZ - P.PANEL_H / 2 - 24), 'LED LEADS (2 WIRES)')
pf.caption('PANEL FRONT', 46)
pb.caption('PANEL BACK', 46)
mt = View(sh, 'mb_top', 262, 46, 1.0)
mf = View(sh, 'mb_front', 262, 82, 1.0)
sh.dim(mt.p(P.MB_X0, YM - P.MB_W / 2, MBZ), mt.p(P.MB_X1, YM - P.MB_W / 2, MBZ), 'h', 16, f'{f1(P.MB_X1 - P.MB_X0)} × {f1(P.MB_W)} × {f1(P.MB_T)} FR-4, 2 LAYER')
for x, lab in ((P.ZIF_X, 'J2/J3 FPC'), (P.STAMP[0], 'U1 STAMP-P4'), (-7, 'U2-U4 BUFFERS'), (-44, 'U5 TPS65150'), (P.MB_X1 - 3, 'J1 + SW1')):
    a = mt.p(x, YM + P.MB_W / 2, MBZ)
    sh.line(a[0], a[1] - 1, a[0], 22 + (8 if lab.startswith('U2') else 0), 0.18, DIM)
    sh.text(a[0], 20.5 + (8 if lab.startswith('U2') else 0), lab, 1.9, 'middle', fill=DIM)
mt.caption('MAINBOARD TOP 1:1', 24)
mf.caption('FRONT EDGE 1:1 (SW2 ON THE UNDERSIDE, OVER THE PINHOLE)', 13)
# 50-pin table
PINS = {1: 'VLED-*', 2: 'VLED-*', 3: 'VLED+*', 4: 'VLED+*', 5: 'GND', 6: 'VCOM', 7: 'VDD 3V3', 8: 'MODE = H (DE)', 9: 'DE', 10: 'VSYNC',
        11: 'HSYNC', 12: 'B7', 13: 'B6', 14: 'B5', 15: 'B4', 16: 'B3', 17: 'B2→B7', 18: 'B1→B7', 19: 'B0→B7', 20: 'G7', 21: 'G6', 22: 'G5',
        23: 'G4', 24: 'G3', 25: 'G2', 26: 'G1→G7', 27: 'G0→G7', 28: 'R7', 29: 'R6', 30: 'R5', 31: 'R4', 32: 'R3', 33: 'R2→R7', 34: 'R1→R7',
        35: 'R0→R7', 36: 'GND', 37: 'DCLK', 38: 'GND', 39: 'L/R', 40: 'U/D = L', 41: 'VGH 19 V', 42: 'VGL −8 V', 43: 'AVDD 10.85 V',
        44: 'RESET', 45: 'NC', 46: 'VCOM', 47: 'DITHB = H', 48: 'GND', 49: 'NC', 50: 'NC'}
x0, y0 = 170, 112
sh.text(x0, y0 - 5, 'J2 / J3 — 50-PIN PANEL FPC (F101T50 / AT070TN92 ORDER)', 2.6, weight='bold')
for i in range(50):
    c, r = divmod(i, 17)
    x, y = x0 + c * 40, y0 + r * 4.3
    n = i + 1
    hot = n in (39, 44, 37, 9, 10, 11)
    sh.rect(x, y - 2.8, 6.5, 3.6, 0.25, fill='#2c6db3' if hot else 'none')
    sh.text(x + 3.25, y, str(n), 1.9, 'middle', 'bold')
    sh.text(x + 8, y, PINS[n], 1.85, fill=INK if hot else DIM)
sh.note(x0, y0 + 76, ['RGB565 FROM THE P4, LOW BITS TIED TO EACH COLOUR\'S MSB (→): FULL-SCALE WHITE = 255.',
                      'L/R (39): FRONT PANEL TIED HIGH (NORMAL). REAR PANEL FROM GPIO30 VIA U4:',
                      '  LOW = MIRRORED SCAN WHILE THE FARM SHOWS, HIGH WHILE THE LOGO SHOWS.',
                      '* THIS PANEL HAS SEPARATE LED LEADS; PINS 1–4 ARE NC. CHECK YOUR PANEL\'S SHEET:',
                      '  SOME 50-PIN PANELS PUT THE LED ON 1–4 INSTEAD OF A SEPARATE CABLE.'], 2.0, 3.1)
sheets.append(sh)

# =========================================================================== 6 exploded + BOM
sh = Sheet(6, 'EXPLODED ASSEMBLY & BILL OF MATERIALS', 'NTS', 'PROTOTYPE COSTS, USD, ONE UNIT')
ix, iy, iw = 14, 14, 200
ih = iw * 1440 / 1920
sh.add(f'<image x="{ix}" y="{iy}" width="{iw}" height="{ih:.2f}" href="{png64(os.path.join(HW, "renders", "06-exploded.png"), photo=True)}"/>')
sh.rect(ix, iy, iw, ih, 0.3)
anchors = json.load(open(os.path.join(HW, 'renders', 'exploded-anchors.json')))
BALLOONS = [('magnet', 11, 34, 26), ('front_logo', 2, 52, 20), ('front_shell', 1, 92, 22), ('core', 3, 106, 18),
            ('rear_panel', 4, 132, 20), ('rear_shell', 1, 170, 20), ('front_panel', 4, 70, 70), ('gasket', 13, 22, 66),
            ('foam', 14, 96, 86), ('foot', 15, 24, 112), ('ballast', 12, 64, 118), ('fpc', 4, 92, 104),
            ('mainboard', 5, 124, 140), ('stamp', 6, 150, 150), ('reset', 8, 164, 132), ('usbc', 7, 198, 140), ('button', 9, 202, 122)]
for key, n, bx_, by_ in BALLOONS:
    if key not in anchors: continue
    ax, ay = ix + anchors[key][0] / 1920 * iw, iy + anchors[key][1] / 1440 * ih
    sh.line(ax, ay, bx_, by_, 0.25, '#0b2546')
    sh.add(f'<circle cx="{ax:.2f}" cy="{ay:.2f}" r="0.7" fill="#0b2546"/>')
    sh.add(f'<circle cx="{bx_:.2f}" cy="{by_:.2f}" r="3.4" fill="{BG}" stroke="{INK}" stroke-width="0.35"/>')
    sh.text(bx_, by_ + 1.1, str(n), 3.0, 'middle', 'bold')
BOM = [
    ('01', 'Face shell (window, pocket, feet recesses)', 'White PLA/PETG', 2, '} 700 g', '14.00'),
    ('02', f'Logo inlay {f1(lw)} × {f1(lh)} × 0.6', 'Black PLA/PETG', 2, '} filament', ''),
    ('03', 'Core frame (bay, ballast, buttons)', 'White PLA/PETG', 1, '}', ''),
    ('04', '10.1" 1024×600 TTL panel, 50-pin, F101T50 class', 'no touch', 2, '14–30 each', '40.00'),
    ('05', f'Mainboard PCB {f1(P.MB_X1 - P.MB_X0)} × {f1(P.MB_W)}, 2-layer (sheet 7)', 'FR-4 1.6', 1, 'share of 5', '2.00'),
    ('06', '  U1 M5Stamp-P4 (ESP32-P4NRW32, 32 MB PSRAM)', 'module', 1, 'no Wi-Fi', '12.95'),
    ('07', '  Buffers, bias, backlight, buck, J1–J5, passives', 'sheet 7', 1, 'LCSC prices', '8.00'),
    ('08', '  SW2 6×6 tact switch, through-hole, underside', '', 1, 'RESET', '(in 07)'),
    ('09', '  SW1 side-push switch + printed plunger', '', 1, 'POWER', '(in 07)'),
    ('10', 'Screw M2 × 5 self-tapping', 'Steel', 3, 'mainboard', '0.30'),
    ('11', 'Neodymium magnet Ø8 × 3 N35', 'Nickel', 32, '8/shell, 16 core', '3.50'),
    ('12', f'Steel flat bar {f1(P.BALLAST_H)} × {f1(P.BALLAST_T)} × {f1(P.BALLAST_L)}', f'≈{bal_g} g', 1, 'ballast', '3.00'),
    ('13', 'Foam tape 0.5 × 10, black', 'EVA', '1.6 m', 'both lips', '1.00'),
    ('14', 'EVA foam strip 1 × 8', 'EVA', '1.6 m', 'press bands', '1.00'),
    ('15', 'Rubber bumper Ø12 × 3', 'Black', 4, 'self-adhesive', '0.70'),
    ('16', 'USB-C power supply 5 V 2–3 A + cable', '', 1, 'optional', '8.00'),
]
tx, ty = 222, 16
cols = [(0, 'NO'), (8, 'DESCRIPTION'), (98, 'SPEC'), (120, 'QTY'), (130, 'NOTE'), (164, 'USD')]
sh.rect(tx - 2, ty - 4, 190, 9 + (len(BOM) + 3) * 5.0, 0.3)
for cx_, t in cols: sh.text(tx + cx_, ty, t, 2.2, weight='bold', fill=DIM)
sh.line(tx - 2, ty + 1.6, tx + 188, ty + 1.6, 0.3)
for i, row in enumerate(BOM):
    y = ty + 6 + i * 5.0
    for (cx_, _), val in zip(cols, row):
        txt = str(val)
        sh.text(tx + cx_, y, txt if len(txt) < 52 else txt[:51] + '…', 2.0 if cx_ not in (130,) else 1.8)
    sh.line(tx - 2, y + 1.6, tx + 188, y + 1.6, 0.1, FAINT)
tot = sum(float(r[5]) for r in BOM if r[5] and r[5][0].isdigit())
y = ty + 6 + len(BOM) * 5.0 + 1
sh.text(tx + 8, y, 'TOTAL, WITH $20 PANELS AND A NEW PSU', 2.3, weight='bold'); sh.text(tx + 164, y, f'{tot:.2f}', 2.3, weight='bold')
sh.text(tx + 8, y + 5, 'WITHOUT THE PSU (ANY USB-C PHONE CHARGER, 10 W+)', 2.1, fill=DIM); sh.text(tx + 164, y + 5, f'{tot - 8:.2f}', 2.1, fill=DIM)
sh.text(tx + 8, y + 10, 'RANGE WITH $14–30 PANELS: ≈ $' + f'{tot - 8 - 12:.0f}–{tot + 20:.0f}' + '. FIRST BUILD ADDS PCB / PCBA SETUP + SHIPPING.', 1.9, fill=DIM)
MBP_ = [('U1', 'M5Stamp-P4 module (ESP32-P4NRW32)', 'M5Stack C147'), ('U2–U4', '74LVC16244A, TSSOP-48', 'Nexperia / TI'),
        ('U5', 'TPS65150 LCD bias, HTSSOP-24', 'TI'), ('U6, U7', 'TPS61169 WLED boost, SC-70', 'TI'), ('U8', 'SY8089 3.3 V 2 A buck, SOT-23-5', 'Silergy'),
        ('J1', 'USB-C 16-pin receptacle, top mount', 'HRO TYPE-C-31-M-12'), ('J2, J3', 'FPC 50-pin 0.5 mm, flip-lock, bottom contact', 'Hirose FH12 or eq.'),
        ('J4, J5', 'JST-SH 2-pin, side entry', 'SM02B-SRSS-TB'), ('L1 / L2, L3 / L4', '4.7 µH / 10 µH / 2.2 µH, 1.5 A', '4 × 4 mm'),
        ('D1 / D2, D3', 'SMAJ5.0A TVS / SS34 Schottky', ''), ('F1', 'PTC 2 A hold, 1206', ''), ('RV1', '10 k trimmer (VCOM)', '3362P'),
        ('R1, R2 / RSET ×2', '5.1 k (CC) / 1.13 Ω 1 % (180 mA LED)', '0402 / 0805'), ('SW1 / SW2', 'side-push tact / 6 × 6 tact, through-hole', ''),
        ('C, R', 'bulk 10 µF ×8, 1 µF ×12, 100 nF ×20, 22 Ω ×40, 10 k ×4, 100 k ×2', '0402 / 0603')]
mx0, my0 = 222, 128
sh.rect(mx0 - 2, my0 - 4, 190, 7 + len(MBP_) * 4.4, 0.3)
sh.text(mx0, my0, 'MAINBOARD PARTS (05–09)', 2.2, weight='bold', fill=DIM); sh.line(mx0 - 2, my0 + 1.6, mx0 + 188, my0 + 1.6, 0.3)
for i, (ref, desc, mpn) in enumerate(MBP_):
    y = my0 + 6 + i * 4.4
    sh.text(mx0, y, ref, 1.9, weight='bold'); sh.text(mx0 + 30, y, desc, 1.9); sh.text(mx0 + 150, y, mpn, 1.75, fill=DIM)
sh.note(18, 178, ['ASSEMBLY ORDER',
                  '1  Mainboard: order assembled (JLCPCB / PCBWay) or hand-solder. Flash it over its own USB-C before closing the case (sheet 8).',
                  '2  Glue magnets per the sheet 3 polarity rule; feet (15) into the shell recesses; foam tape (13) on both lips; EVA (14) in both core recesses.',
                  '3  Ballast (12) into its bay with a bead of silicone. Mainboard into the bay, components up, J1 into the right-hand slot; 3 × M2×5 (10).',
                  '4  Front shell face-down on a cloth; front panel in face-down, FPC tail down through the slot. Lower the core on (pegs locate, magnets snap).',
                  '5  Open J2\'s latch, slide the front FPC in (contacts DOWN), close it; plug the front backlight lead into J4.',
                  '6  Rear panel face-UP onto the core, its FPC into J3 and its lead into J5. Rear shell on. Stand it on its feet, plug in USB-C.',
                  '7  First power: hold POWER 2 s. Trim RV1 (VCOM) for the least flicker on a grey screen, through the bay before closing the rear shell.'], 2.2, 3.3)
sheets.append(sh)

# =========================================================================== 7 schematic
sh = Sheet(7, 'SCHEMATIC: ONE ESP32-P4, TWO PANELS', 'NTS', 'MAINBOARD (05) — ALL ON ONE 2-LAYER PCB')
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

RED, BLU, GRN, YEL, ORG = '#ff6b6b', '#6fb7ff', '#6fdc8c', '#ffd23f', '#ffa24c'
def net(x, y, t, side='r', col=DIM): sh.text(x + (1.5 if side == 'r' else -1.5), y + 0.8, t, 2.0, 'start' if side == 'r' else 'end', 'bold', col)
def chip(x, y, w, h, ref, name, left=(), right=(), top=None):
    sh.rect(x, y, w, h, 0.45, rx=1)
    sh.text(x + w / 2, y - 1.6, ref, 2.4, 'middle', 'bold')
    sh.text(x + w / 2, y + h + 3.4, name, 1.9, 'middle', fill=DIM)
    for i, t in enumerate(left):
        yy = y + 4 + i * 4
        sh.line(x - 3, yy, x, yy, 0.35); sh.text(x + 1.2, yy + 0.7, t, 1.75)
    for i, t in enumerate(right):
        yy = y + 4 + i * 4
        sh.line(x + w, yy, x + w + 3, yy, 0.35); sh.text(x + w - 1.2, yy + 0.7, t, 1.75, 'end')
# --- power input
sh.rect(14, 16, 118, 70, 0.3, col=DIM, rx=2); sh.text(17, 21, 'POWER IN · USB-C (ALSO FLASHING)', 2.3, weight='bold', fill=DIM)
chip(20, 30, 18, 30, 'J1', 'USB-C 16P', right=('VBUS', 'CC1', 'CC2', 'D+', 'D−', 'GND'))
wire_([(41, 34), (54, 34)], RED, 0.6); sh.rect(54, 32, 10, 4, 0.4); sh.text(59, 30.6, 'F1 2 A PTC', 1.8, 'middle')
wire_([(64, 34), (126, 34)], RED, 0.6); net(100, 31, '+5V', 'r', RED)
dot(72, 34); tvs(72, 34, 48, 'D1 SMAJ5.0A'); gnd(72, 48)
dot(88, 34); cap(88, 34, 48, 'C1 220µ'); gnd(88, 48)
wire_([(41, 38), (46, 38), (46, 52)], INK, 0.35); resistor(46, 52, 62, ''); sh.text(43, 66, 'R1', 1.8)
wire_([(41, 42), (52, 42), (52, 52)], INK, 0.35); resistor(52, 52, 62, ''); sh.text(53.5, 66, 'R2 5.1k', 1.8)
gnd(46, 62); gnd(52, 62)
wire_([(41, 46), (110, 46)], BLU, 0.4); net(110, 46, 'USB_DP → GPIO25', 'r', BLU)
wire_([(41, 50), (100, 50)], BLU, 0.4); net(100, 50, 'USB_DM → GPIO24', 'r', BLU)
gnd(41, 54) if False else None
sh.note(18, 76, ['5.1k ON CC1/CC2: ANY USB-C CHARGER GIVES 5 V. BUDGET 1.6 A PEAK', '(BACKLIGHTS 0.8 A, PANELS 0.4 A, P4 0.3 A) → 5 V 2 A SUPPLY.'], 1.85, 2.8)
# --- Stamp-P4
sh.rect(14, 90, 118, 118, 0.3, col=DIM, rx=2); sh.text(17, 95, 'U1 M5STAMP-P4 (ESP32-P4NRW32) — ALWAYS POWERED', 2.3, weight='bold', fill=DIM)
chip(46, 102, 40, 62, 'U1', 'STAMP-P4: 16 MB FLASH, 32 MB PSRAM, NO RADIO',
     left=('5V IN', 'GND', '3V3 OUT', 'GPIO2 LP', 'GPIO3 LP', 'GPIO24', 'GPIO25', 'GPIO37 TX', 'GPIO38 RX', 'GPIO41', 'GPIO49', 'GPIO32', 'GPIO33', 'GPIO31', 'GPIO30'),
     right=('GPIO8-23', '', 'GPIO26', 'GPIO27', 'GPIO28', 'GPIO29'))
for i, (t, c) in enumerate((('+5V', RED), ('GND', INK), ('+3V3 (ALWAYS ON)', ORG), ('SW_PWR', YEL), ('SW_RST', YEL), ('USB_DM', BLU), ('USB_DP', BLU),
                            ('TEST PAD', DIM), ('TEST PAD', DIM), ('BL_FRONT PWM', GRN), ('BL_REAR PWM', GRN), ('EN_3V3P', ORG), ('EN_BIAS', ORG),
                            ('PANEL_RST', DIM), ('LR_REAR', DIM))):
    net(43, 102 + 4 + i * 4, t, 'l', c)
for i, t in ((0, 'D0-D15 (16) → U2, U3'), (2, 'PCLK → U4'), (3, 'DE → U4'), (4, 'HSYNC → U4'), (5, 'VSYNC → U4')):
    net(89, 102 + 4 + i * 4, t, 'r', INK)
sh.note(89, 136, ['D0-4 = B3-B7', 'D5-10 = G2-G7', 'D11-15 = R3-R7', '', '30, 31 ALSO → U4', '(BUFFERED, SO A', 'POWERED-DOWN PANEL', 'IS NEVER BACK-FED)'], 1.8, 2.7)
# buttons
for i, (ref, net_, lab) in enumerate((('SW1', 'SW_PWR', 'POWER (RIGHT SIDE)'), ('SW2', 'SW_RST', 'RESET (PINHOLE UNDER)'))):
    x = 20 + i * 14
    sh.text(x, 176 - 2, ref, 2.0, weight='bold')
    resistor(x + 2, 178, 186, ''); sh.text(x + 4, 183, '10k', 1.6)
    sh.line(x + 2, 186, x + 2, 189, 0.35); sh.circle = None
    sh.add(f'<path d="M{x + 0.5},{189} L{x + 3.5},{191.5}" stroke="{INK}" stroke-width="0.4"/>'); sh.line(x + 2, 192, x + 2, 194, 0.35); gnd(x + 2, 194)
sh.text(20, 203, 'PULL-UPS TO +3V3 · 100 nF ACROSS EACH · SW_PWR WAKES THE P4 FROM DEEP SLEEP (EXT1)', 1.7, fill=DIM)
# --- buffers
sh.rect(136, 16, 120, 120, 0.3, col=DIM, rx=2); sh.text(139, 21, 'RGB FAN-OUT · 3 × 74LVC16244 ON +3V3P', 2.3, weight='bold', fill=DIM)
for j, (ref, ins, outs) in enumerate((('U2', 'D0-D15', 'FRONT D0-D15 → J2'), ('U3', 'D0-D15', 'REAR D0-D15 → J3'), ('U4', 'TIMING, LR, RST', 'J2 + J3 TIMING, L/R, RESET'))):
    y = 30 + j * 34
    sh.rect(160, y, 40, 24, 0.45, rx=1); sh.text(180, y - 1.6, ref, 2.4, 'middle', 'bold')
    sh.text(180, y + 10, '74LVC16244', 2.0, 'middle'); sh.text(180, y + 14.5, 'OE = GND', 1.7, 'middle', fill=DIM)
    for k in range(4):
        sh.line(150, y + 4 + k * 5, 160, y + 4 + k * 5, 0.35); sh.line(200, y + 4 + k * 5, 210, y + 4 + k * 5, 0.35)
    sh.text(149, y + 13, ins, 1.8, 'end'); sh.text(211, y + 13, outs, 1.8)
sh.note(140, 130, ['22 Ω SERIES ON EVERY OUTPUT (PCLK: 33 Ω). LVC HAS Ioff: WITH +3V3P OFF THE', 'OUTPUTS FLOAT, SO NOTHING FEEDS AN UNPOWERED PANEL.'], 1.8, 2.7)
# --- panel rails
sh.rect(260, 16, 146, 120, 0.3, col=DIM, rx=2); sh.text(263, 21, 'PANEL RAILS (SWITCHED: OFF = DEEP SLEEP)', 2.3, weight='bold', fill=DIM)
chip(268, 30, 26, 20, 'U8', 'SY8089 1.4 MHz BUCK', left=('VIN +5V', 'EN', 'GND'), right=('SW', 'FB'))
sh.text(300, 34.5, 'L4 2.2µH → +3V3P  (0.4 A)', 1.9, fill=ORG); sh.text(300, 38.5, 'EN ← EN_3V3P, 100k TO GND', 1.8, fill=DIM)
sh.text(300, 42.5, 'FEEDS: PANEL VDD ×2, U2–U4', 1.8, fill=DIM)
chip(268, 62, 26, 32, 'U5', 'TPS65150 LCD BIAS', left=('VIN +5V', 'EN1/EN2', 'GND', 'VCOM IN'), right=('SW', 'DRVP', 'DRVN', 'VCOM'))
for i, (t, c) in enumerate((('AVDD 10.85 V (L1 4.7µH BOOST)', RED), ('VGH 19 V (CHARGE PUMP ×2)', RED), ('VGL −8 V (NEG. PUMP)', BLU), ('VCOM 3.2 V ← RV1 TRIM (BOTH PANELS)', YEL))):
    sh.text(300, 66 + i * 4, t, 1.85, fill=c)
sh.text(300, 84, 'EN ← EN_BIAS, 100k TO GND · POWER-UP: AVDD → VGL → VGH', 1.75, fill=DIM)
for j, (ref, side, pin_) in enumerate((('U6', 'FRONT', 'GPIO41'), ('U7', 'REAR', 'GPIO49'))):
    y = 104 + j * 14
    sh.rect(268, y, 26, 10, 0.45, rx=1); sh.text(281, y + 6.3, ref, 2.2, 'middle', 'bold')
    sh.text(300, y + 3.6, f'TPS61169 BOOST, CTRL ← {pin_} PWM 20 kHz', 1.85, fill=GRN)
    sh.text(300, y + 7.6, f'L 10µH, D SS34, RSET 1.13 Ω → 180 mA → J{4 + j} {side} LED (9.6 V)', 1.75, fill=DIM)
# --- panel connectors
sh.rect(136, 140, 270, 68, 0.3, col=DIM, rx=2); sh.text(139, 145, 'J2 FRONT PANEL · J3 REAR PANEL — 50-PIN 0.5 mm FPC (PIN TABLE SHEET 5)', 2.3, weight='bold', fill=DIM)
for j, (ref, src, lr) in enumerate((('J2', 'U2 + U4', 'L/R = +3V3P (NORMAL SCAN)'), ('J3', 'U3 + U4', 'L/R = LR_REAR VIA U4: 0 = MIRROR'))):
    x = 146 + j * 132
    sh.rect(x, 152, 118, 46, 0.45, rx=1); sh.text(x + 59, 150.4, ref + (' FRONT' if not j else ' REAR'), 2.4, 'middle', 'bold')
    for i, t in enumerate((f'R3-7 G2-7 B3-7, DCLK, DE, HS, VS ← {src}', 'VDD ← +3V3P · AVDD, VGH, VGL, VCOM ← U5', 'MODE = +3V3P (DE MODE) · U/D = GND · DITHB = +3V3P',
                           lr, 'RESET ← PANEL_RST VIA U4', 'LOW COLOUR BITS TIED TO THE COLOUR MSB', '0.1 µF + 1 µF ON EVERY RAIL AT THE CONNECTOR')):
        sh.text(x + 3, 158 + i * 5, t, 1.85, fill=YEL if 'L/R' in t else INK)
# --- power budget + bring-up
sh.rect(14, 210, 192, 33, 0.3, col=DIM, rx=2); sh.text(17, 215, 'POWER BUDGET AT 5 V (TYPICAL / PEAK)', 2.3, weight='bold', fill=DIM)
PB = [('ESP32-P4 + PSRAM, RGB OUT 45 MHz', '0.22 A', '0.30 A'), ('2 × PANEL LOGIC + 3 BUFFERS (+3V3P)', '0.25 A', '0.40 A'),
      ('TPS65150 BIAS (AVDD/VGH/VGL)', '0.08 A', '0.12 A'), ('2 × BACKLIGHT 180 mA @ 9.6 V, η 85 %', '0.82 A', '0.82 A'),
      ('TOTAL', '1.37 A', '1.64 A'), ('OFF (DEEP SLEEP, RAILS DOWN)', '≈ 0.4 mA', '')]
for i, (a, b, c) in enumerate(PB):
    y = 220.5 + i * 3.9
    bold = 'bold' if a == 'TOTAL' else None
    sh.text(20, y, a, 1.85, weight=bold); sh.text(150, y, b, 1.85, 'end', weight=bold); sh.text(190, y, c, 1.85, 'end', weight=bold)
    if a == 'TOTAL': sh.line(18, y - 2.9, 200, y - 2.9, 0.2, FAINT)
sh.rect(14, 246, 192, 38, 0.3, col=DIM, rx=2); sh.text(17, 251, 'FIRST POWER-UP CHECKS (NO PANELS FITTED, THEN WITH)', 2.3, weight='bold', fill=DIM)
sh.note(20, 256.5, ['1  +5V AND +3V3 PRESENT; P4 ENUMERATES ON USB (USB-SERIAL-JTAG).',
                   '2  HOLD POWER: +3V3P = 3.3 V, AVDD = 10.85 V, VGH = 19 V, VGL = −8 V.',
                   '3  SCOPE PCLK = 45 MHz AT J2/J3; LR_REAR TOGGLES WITH THE FIRMWARE FLAG.',
                   '4  FIT PANELS. TRIM RV1 UNTIL A MID-GREY HAS NO FLICKER (VCOM ≈ 3.2 V).',
                   '5  REAR IMAGE MIRRORED? IF NOT, INVERT LR_REAR IN board.c.',
                   '6  SPARKLE ON EDGES? FLIP pclk_active_neg IN board.c.'], 1.85, 4.4)
sheets.append(sh)

# =========================================================================== 8 power, buttons, stability
sh = Sheet(8, 'POWER SEQUENCE · BUTTONS · STABILITY', 'NTS / 1:2', 'HOW IT TURNS ON, OFF AND RESETS')
# timing diagram
x0, y0, sc = 22, 30, 1.0
sh.text(x0, y0 - 8, 'PANEL POWER-UP / POWER-DOWN (FIRMWARE: main/board.c)', 2.6, weight='bold')
TR = [('POWER HELD', [(0, 0), (8, 1), (30, 0), (78, 0), (78, 1), (100, 1), (102, 0)], YEL), ('EN_3V3P (GPIO32)', [(0, 0), (28, 0), (28, 1), (100, 1), (126, 1), (126, 0)], ORG),
      ('EN_BIAS (GPIO33)', [(0, 0), (38, 0), (38, 1), (120, 1), (120, 0)], ORG), ('PANEL_RST (GPIO31)', [(0, 0), (68, 0), (68, 1), (114, 1), (114, 0)], INK),
      ('RGB BUS', [(0, 0), (0, 1)], DIM), ('BACKLIGHT', [(0, 0), (70, 0), (90, 1), (100, 1), (108, 0)], GRN)]
for i, (lab, pts, col) in enumerate(TR):
    y = y0 + i * 12
    sh.text(x0, y + 1, lab, 2.0, fill=col)
    ox = x0 + 42
    d = []
    for k, (t, v) in enumerate(pts):
        X, Y = ox + t * 1.3, y + 3 - v * 6
        if not k: d.append(f'M{X:.1f},{Y:.1f}')
        elif col == GRN: d.append(f'L{X:.1f},{Y:.1f}')          # backlight: a ramp
        else: d.append(f'H{X:.1f} V{Y:.1f}')                    # logic: steps
    end = ox + 135 * 1.3
    sh.add(f'<path d="{" ".join(d)} H{end:.1f}" fill="none" stroke="{col}" stroke-width="0.5"/>')
for k, (t, lab) in enumerate(((28, 'HELD 2 s → WAKE'), (38, '+10 ms'), (68, '+30 ms'), (90, 'LOGO FADES IN'), (100, 'HELD 3 s → SAVE'), (126, 'DEEP SLEEP'))):
    X = x0 + 42 + t * 1.3
    sh.line(X, y0 - 4, X, y0 + 70 + (k % 2) * 4, 0.15, FAINT, '1 1'); sh.text(X, y0 + 74 + (k % 2) * 4, lab, 1.7, 'middle', fill=DIM)
sh.note(x0, y0 + 86, ['THE P4 STAYS POWERED: "OFF" IS DEEP SLEEP (≈ 0.4 mA) WITH EVERY PANEL RAIL OFF.',
                      'THE RGB BUS RUNS WHENEVER THE P4 IS AWAKE; THE BUFFERS (ON +3V3P) GATE IT.',
                      'FADES ARE DONE WITH THE BACKLIGHT PWM, NOT IN THE PICTURE.'], 2.0, 3.1)
# button UX
bx, by = 22, 150
sh.text(bx, by - 6, 'TWO BUTTONS — EVERYTHING THE OWNER CAN DO', 2.6, weight='bold')
def state(x, y, w, t, sub=''):
    sh.rect(x, y, w, 12, 0.45, rx=3, fill='#1d4f8a'); sh.text(x + w / 2, y + 5.5, t, 2.4, 'middle', 'bold')
    if sub: sh.text(x + w / 2, y + 9.6, sub, 1.7, 'middle', fill=DIM)
def arrow_(x1, y1, x2, y2, t, dy=-1.5):
    sh.line(x1, y1, x2, y2, 0.35, YEL); sh.arrow(x2, y2, math.degrees(math.atan2(y2 - y1, x2 - x1)), 2.2, YEL)
    sh.text((x1 + x2) / 2, (y1 + y2) / 2 + dy, t, 1.8, 'middle', fill=YEL)
state(bx, by + 8, 34, 'OFF', 'deep sleep, screens dark')
state(bx + 66, by + 8, 34, 'LOGO', '2.5 s, both sides')
state(bx + 132, by + 8, 34, 'FARM', 'runs + autosaves')
arrow_(bx + 34, by + 12, bx + 66, by + 12, 'HOLD POWER 2 s')
arrow_(bx + 100, by + 12, bx + 132, by + 12, 'AUTOMATIC')
sh.add(f'<path d="M{bx + 149},{by + 20} C{bx + 149},{by + 40} {bx + 17},{by + 40} {bx + 17},{by + 21}" fill="none" stroke="{YEL}" stroke-width="0.35"/>')
sh.arrow(bx + 17, by + 20.5, -90, 2.2, YEL)
sh.text(bx + 83, by + 37, 'HOLD POWER 3 s: SCREENS DIM WHILE HELD, THEN SAVE + OFF (LET GO EARLY = CANCEL)', 1.8, 'middle', fill=YEL)
sh.add(f'<path d="M{bx + 160},{by + 8} C{bx + 160},{by - 4} {bx + 83},{by - 4} {bx + 83},{by + 7}" fill="none" stroke="{YEL}" stroke-width="0.35"/>')
sh.arrow(bx + 83, by + 7.5, 90, 2.2, YEL)
sh.text(bx + 122, by - 1, 'HOLD RESET 5 s (BAR FROM 1 s) → BRAND-NEW RANDOM FARM', 1.8, 'middle', fill=YEL)
sh.note(bx, by + 46, ['• A FARM JUST STARTS: 6 WORKERS + 1 QUEEN ON BARE SOIL. NO MENUS, NO FEED/RAIN/SPEED.',
                      '• FOOD SEEDS AND RAIN ARRIVE ON THEIR OWN (SEEDS EVERY 2–6 h, RAIN EVERY 6–18 h).',
                      '• SAVED EVERY 60 s AND AT EVERY POWER-OFF; A POWER CUT LOSES AT MOST A MINUTE.',
                      '• UNPLUGGED WHILE ON? IT COMES BACK ON BY ITSELF WHEN POWER RETURNS.',
                      '• A SHORT TAP OF POWER DOES NOTHING; RESET IS IGNORED WHILE OFF.',
                      '• FIRMWARE: USB-C → PC, idf.py flash (USB-SERIAL-JTAG, NO BUTTONS NEEDED).'], 2.0, 3.2)
# stability
sv = View(sh, 'ga_right', 300, 150, 0.5, opacity=0.55)
com = SB['com_height_mm']
cpt = sv.p(0, YM, com)
piv = sv.p(0, YM + P.TIP_PIVOT, 0)
sh.add(f'<circle cx="{cpt[0]:.2f}" cy="{cpt[1]:.2f}" r="2.0" fill="none" stroke="#ffd23f" stroke-width="0.45"/>')
sh.add(f'<path d="M{cpt[0]:.2f},{cpt[1] - 2:.2f} A2,2 0 0 1 {cpt[0] + 2:.2f},{cpt[1]:.2f} L{cpt[0]:.2f},{cpt[1]:.2f} Z M{cpt[0]:.2f},{cpt[1] + 2:.2f} A2,2 0 0 1 {cpt[0] - 2:.2f},{cpt[1]:.2f} L{cpt[0]:.2f},{cpt[1]:.2f} Z" fill="#ffd23f"/>')
sh.line(*cpt, *piv, 0.35, '#ffd23f', '2 1')
sh.line(cpt[0], cpt[1], cpt[0], piv[1], 0.25, '#ffd23f', '1 1')
sh.text(cpt[0] + 3.5, cpt[1] - 2.5, f'CoM {f1(com)} UP', 2.2, fill='#ffd23f')
sh.text(piv[0] + 3, piv[1] + 4.5, f'PIVOT {f1(P.TIP_PIVOT)} FROM MID-PLANE', 2.0, fill='#ffd23f')
sh.text(cpt[0] + 4, cpt[1] + 19, f'{SB["tip_angle_deg"]}°', 2.4, weight='bold', fill='#ffd23f')
top = sv.p(0, 0, SL)
sh.line(top[0] - 18, top[1] + 2, top[0] - 1, top[1] + 2, 0.5, '#ff8a6a'); sh.arrow(top[0] - 0.5, top[1] + 2, 0, 2.6, '#ff8a6a')
sh.text(top[0] - 19, top[1] + 2.8, f'{SB["push_to_tip_at_top_edge_N"]} N', 2.3, 'end', 'bold', '#ff8a6a')
sh.label(300, 220, 'TIPPING, RIGHT VIEW 1:2')
nx, ny = 330, 30
sh.text(nx, ny, 'STABILITY ESTIMATE', 2.8, weight='bold')
rows = [('', 'BALLAST', 'NONE'),
        ('MASS', f'{SB["mass_g"] / 1000:.2f} kg', f'{SN["mass_g"] / 1000:.2f} kg'),
        ('CENTRE OF MASS', f'{SB["com_height_mm"]} mm', f'{SN["com_height_mm"]} mm'),
        ('TIPS PAST', f'{SB["tip_angle_deg"]}°', f'{SN["tip_angle_deg"]}°'),
        ('PUSH, TOP EDGE', f'{SB["push_to_tip_at_top_edge_N"]} N', f'{SN["push_to_tip_at_top_edge_N"]} N'),
        ('PUSH, SCREEN CTR', f'{SB["push_to_tip_at_screen_centre_N"]} N', f'{SN["push_to_tip_at_screen_centre_N"]} N')]
for i, r in enumerate(rows):
    y = ny + 7 + i * 4.6
    sh.text(nx, y, r[0], 2.0, fill=DIM); sh.text(nx + 34, y, r[1], 2.1, weight='bold' if i else 'normal'); sh.text(nx + 54, y, r[2], 2.1, fill=DIM)
sh.note(nx, ny + 40, ['WHAT IT MEANS',
                      f'• ≈{SB["push_to_tip_at_top_edge_N"] / 9.81 * 1000:.0f} g of sideways force at the top',
                      '  edge tips it: fine on a desk, not',
                      '  near a cat. Nobody needs to touch it.',
                      '• Masses are estimates: weigh panels.',
                      'MORE STABLE, SAME LOOK:',
                      '• Museum putty / gel pads under feet.',
                      '• A longer steel bar (BALLAST_L 90).',
                      '• CORE_D 34 (52 mm thick) ≈ +25 %.'], 2.0, 3.2)
sheets.append(sh)

# =========================================================================== write
os.makedirs(DR, exist_ok=True)
for old in os.listdir(DR):
    if old.startswith('sheet-') and old.endswith('.svg'): os.remove(os.path.join(DR, old))
names = ['general-arrangement', 'face-shell-and-logo', 'core-frame', 'sections', 'panel-and-mainboard', 'exploded-bom', 'schematic', 'power-buttons-stability']
paths = []
for sh, n in zip(sheets, names):
    p = os.path.join(DR, f'sheet-{sh.num:02d}-{n}.svg')
    open(p, 'w').write(sh.svg(len(sheets)))
    paths.append(p)
    print('wrote', os.path.relpath(p, HW))
json.dump([os.path.basename(p) for p in paths], open(os.path.join(DR, '_views', 'sheets.json'), 'w'))
