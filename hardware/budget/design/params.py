"""ANTIVIUM Farm, budget edition: single source of truth for every dimension (millimetres).

Two bare 10.1" 1024 x 600 TFT panels (50-pin 24-bit TTL, F101T50 class, no touch) back to back in a
white slab that stands on its own. ONE controller drives both: an M5Stamp-P4 module (ESP32-P4NRW32,
16 MB flash, 32 MB PSRAM) on a single mainboard sends one RGB picture to both panels through
buffers. The rear panel's L/R scan pin mirrors that picture in hardware (see-through glass effect);
the firmware turns the mirror off while the logo shows so the logo reads correctly on both sides.

Two buttons only: POWER on the right side (hold 2 s on, hold 3 s off) and a recessed RESET pinhole
under the bottom (poke and hold 5 s for a new random farm). Everything is on the mainboard: no
wiring harness except the two panel FPCs and the two backlight leads.

Coordinate system used by all scripts:
  X  left -> right seen from the FRONT face, centred
  Y  front -> back. Front face Y = 0, rear face Y = SLAB_D
  Z  up. Z = 0 is the table; the slab stands on four rubber feet, so its bottom edge is at SLAB_Z0

Slab stack along Y (three printed parts, magnets between them):
  front face shell  0  .. 9    window lip, foam gasket, pocket holding the bare panel
  core frame        9  .. 37   panel back support, mainboard pocket along the bottom, ballast
  rear face shell   37 .. 46   the SAME printed part as the front, turned 180 deg about Z

Panel reference: F101T50 specification (module 235.00 x 143.00 x 5.40 max, active area 222.72 x
125.28, 50-pin TTL FPC, separate 2-wire LED backlight 9.6 V / 180 mA). The active area is assumed
centred and the FPC assumed to leave the long bottom edge at its centre: check the drawing of the
panel you buy and adjust PANEL_* before printing.
"""
import math

# ---------------------------------------------------------------- bare panel (landscape, seen from the front)
PANEL_W, PANEL_H, PANEL_T = 235.0, 143.0, 5.4
ACTIVE_W, ACTIVE_H = 222.72, 125.28          # 1024 x 600
ACTIVE_DX, ACTIVE_DZ = 0.0, 0.0              # active-area centre offset from the module centre (check)
PANEL_GLASS_T = 1.6                          # front polariser + glass, the rest is backlight + frame
FPC_W, FPC_T, FPC_X = 30.0, 0.15, 0.0        # 50-pin 0.5 mm FPC tail, leaves the bottom edge (front view X)
FPC_TAIL = 40.0                              # tail length beyond the panel edge (typical; check)
LED_LEAD_X = -32.0                           # backlight leads leave the bottom edge here (front view X)
PANEL_MASS = 230.0                           # g, estimate (spec says TBD): weigh yours

# ---------------------------------------------------------------- slab
SLAB_W = 264.0
SLAB_H = 200.0
LIP_T = 2.5              # front lip over the panel border
GASKET_T = 0.5           # black foam tape between lip and panel
BACK_CLR = 0.6           # EVA strip behind the panel (compressed)
SHELL_D = LIP_T + GASKET_T + PANEL_T + BACK_CLR     # 9.0
CORE_D = 28.0            # mainboard (24 wide) lies flat across the core
SLAB_D = 2 * SHELL_D + CORE_D                        # 46.0
YM = SLAB_D / 2
CORE_Y0, CORE_Y1 = SHELL_D, SHELL_D + CORE_D
FRAME_R = 10.0
EDGE_FILLET = 2.0

POCKET_CLR = 0.5
POCKET_W = PANEL_W + 2 * POCKET_CLR                  # 236.0
POCKET_H = PANEL_H + 2 * POCKET_CLR                  # 144.0
POCKET_R = 1.0
POCKET_Z0 = 24.0                                     # slab-local bottom of the panel pocket
PANEL_ZC = POCKET_Z0 + POCKET_H / 2                  # 96.0 panel centre, slab-local
OPEN_W = ACTIVE_W + 0.4                              # window = active area + 0.2 per side
OPEN_H = ACTIVE_H + 0.4
OPEN_R = 1.5
WINDOW_CHAMFER = 1.5
OPEN_XC = ACTIVE_DX
OPEN_ZC = PANEL_ZC + ACTIVE_DZ
OPEN_Z0 = OPEN_ZC - OPEN_H / 2                       # 33.2 bottom border
BORDER_SIDE = (SLAB_W - OPEN_W) / 2                  # 20.4
BORDER_BOTTOM = OPEN_Z0
BORDER_TOP = SLAB_H - OPEN_Z0 - OPEN_H               # 41.2, carries the logo

PANEL_Y0 = LIP_T + GASKET_T                          # 3.0 front of the front panel
PANEL_Y1 = PANEL_Y0 + PANEL_T                        # 8.4 back of the front panel

# core frame: the window leaves an 8 mm press band on each panel's back (EVA strip)
PRESS_BAND = 8.0
CORE_WIN_W = PANEL_W - 2 * PRESS_BAND                # 219.0
CORE_WIN_H = PANEL_H - 2 * PRESS_BAND                # 127.0
CORE_WIN_R = 4.0
FOAM_T, FOAM_RECESS = 1.0, 0.4

# magnets (shell back faces + both core faces) and locating pegs
MAGNET_D, MAGNET_T = 8.0, 3.0
MAGNET_POCKET_D, MAGNET_POCKET_T = 8.2, 3.2
SIDE_WALL_X = (POCKET_W / 2 + SLAB_W / 2) / 2        # 125.0
MAGNETS = [(-90, 184), (0, 184), (90, 184),
           (-SIDE_WALL_X, 60), (SIDE_WALL_X, 60), (-SIDE_WALL_X, 140), (SIDE_WALL_X, 140),
           (-SIDE_WALL_X, 12)]
PEG_D, PEG_L = 3.9, 3.0
PEG_HOLE_D, PEG_HOLE_L = 4.2, 3.5
PEGS = [(-118, 188), (118, 188)]

# logo inlay (black, flush) on BOTH faces, centred on the top border
LOGO_DEPTH = 0.6
LOGO_ZC = OPEN_Z0 + OPEN_H + BORDER_TOP / 2

# ---------------------------------------------------------------- feet: the slab stands on its own
FOOT_D, FOOT_H, FOOT_RECESS = 12.0, 3.0, 1.0
SLAB_Z0 = FOOT_H - FOOT_RECESS                       # 2.0
FOOT_INSET_Y = 7.0
FOOT_X = 105.0
FEET = [(sx * FOOT_X, y) for sx in (-1, 1) for y in (FOOT_INSET_Y, SLAB_D - FOOT_INSET_Y)]
TIP_PIVOT = SLAB_D / 2 - (FOOT_INSET_Y - FOOT_D / 2)  # 22.0

# ---------------------------------------------------------------- mainboard (flat in the core's bottom pocket)
MB_X0, MB_X1 = -58.0, SLAB_W / 2 - 4.0              # 186 long; right edge at the core's right wall
MB_W = 24.0                                          # along Y, centred on YM
MB_T = 1.6
MB_Z = 11.0                                          # slab-local, top face
MB_POCKET = (MB_X0 - 2.0, SLAB_W / 2 - 3.5, 2.0, POCKET_Z0 + PRESS_BAND)   # X0, X1, Z0, Z1 slab-local, through the core
MB_SCREWS = [(-52.0, 0.0), (74.0, 0.0), (118.0, 0.0)]  # (X, Y-offset from YM), M2 x 5 into core ribs
# parts on the mainboard: X positions (front view), Y offset from YM (+ = toward the rear)
STAMP = (54.0, 0.0, 29.8, 22.0, 4.3)                 # centre X, Y offset, size X, size Y, height
ZIF_X = FPC_X                                        # front ZIF on the front edge, rear ZIF on the rear edge
ZIF_L, ZIF_D, ZIF_H = 30.5, 4.6, 2.0                 # 50-pin 0.5 mm FPC connector (back-flip)
USBC_W, USBC_H, USBC_L = 8.94, 3.26, 7.35            # USB-C receptacle (power + USB-Serial-JTAG)
USBC_DY = -5.5                                       # receptacle centre, Y offset from YM
USBC_CUT_W, USBC_CUT_H = 9.6, 4.0
BTN_DY = 6.5                                         # power button centre, Y offset from YM
BTN_CAP_D, BTN_HOLE_D, BTN_PROUD = 5.0, 5.4, 0.6     # printed plunger; stands 0.6 proud of the wall
RESET_X, RESET_DY = 86.0, 0.0                        # reset switch on the board's UNDERSIDE
RESET_HOLE_D = 1.6                                   # pinhole in the slab bottom (paperclip)

# ---------------------------------------------------------------- steel ballast (left of the mainboard)
BALLAST_L, BALLAST_T, BALLAST_H = 48.0, 16.0, 20.0
BALLAST_X0 = -112.0
BALLAST_Y0 = YM - BALLAST_T / 2
BALLAST_Z0 = 3.0
STEEL_DENSITY = 7.85

# ---------------------------------------------------------------- electrical (sheet 7)
PANEL_POWER = {'VDD': '3.3 V 150 mA', 'AVDD': '10.85 V', 'VGH': '19 V', 'VGL': '-8 V', 'VCOM': '3.2 V (trim)',
               'LED': '9.6 V 180 mA, 3 series x 9 parallel'}
GPIO = {   # Stamp-P4 GPIO -> signal (check the Stamp-P4 pin map before layout)
    'GPIO2': 'SW_PWR (LP GPIO, deep-sleep wake)', 'GPIO3': 'SW_RST (LP GPIO)',
    'GPIO8-23': 'RGB565 D0-D15 -> buffers -> both panels (R3-R7, G2-G7, B3-B7)',
    'GPIO26': 'PCLK', 'GPIO27': 'DE', 'GPIO28': 'HSYNC', 'GPIO29': 'VSYNC',
    'GPIO30': 'LR_REAR (rear panel L/R: low = mirrored farm, high = readable logo)',
    'GPIO31': 'PANEL_RST (both panels)', 'GPIO32': 'EN_3V3P (panel logic rail)',
    'GPIO33': 'EN_BIAS (AVDD / VGH / VGL)', 'GPIO41': 'BL_FRONT PWM', 'GPIO49': 'BL_REAR PWM',
    'GPIO24/25': 'USB D-/D+ (USB-Serial-JTAG: flashing over the power port)',
    'GPIO37/38': 'UART0 TX/RX test pads'}
TIMING = {'pclk_mhz': 45, 'h_active': 1024, 'v_active': 600, 'hbp': 160, 'hfp': 160, 'hsync': 20,
          'vbp': 23, 'vfp': 12, 'vsync': 3}   # about 52 Hz: plenty for ants, gentle on PSRAM bandwidth

# ---------------------------------------------------------------- masses for the stability estimate (g)
PLA_DENSITY = 1.24
PRINT_FILL = 0.62
TOTAL_H = SLAB_Z0 + SLAB_H
