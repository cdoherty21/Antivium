"""ANTIVIUM Farm, ESP32-P4 edition: single source of truth for every dimension (millimetres).

Two Waveshare ESP32-P4-WIFI6-Touch-LCD-10.1 boards back to back in a thick white slab that stands
on its own (no base). Each board is a complete computer: 10.1" 800 x 1280 IPS panel, GT9271 touch,
ESP32-P4 (2 x RISC-V 360 MHz, 32 MB PSRAM, 32 MB flash) and an ESP32-C6 for Wi-Fi 6 / BLE.
There is no Raspberry Pi, no operating system and no browser: each board boots straight into the
ANTIVIUM firmware. The rear board draws the mirror image (see-through glass ant farm).

Coordinate system used by all scripts:
  X  left -> right seen from the FRONT face, centred
  Y  front -> back. Front face Y = 0, rear face Y = SLAB_D
  Z  up. Z = 0 is the table; the slab stands on four rubber feet, so its bottom edge is at SLAB_Z0

Slab stack along Y (three printed parts, magnets between them):
  front face shell  0  .. 15   window lip, gasket, pocket holding the whole board (glass + housing)
  core frame        15 .. 35   spacer: header connectors, harness, power hub, steel ballast
  rear face shell   35 .. 50   the SAME printed part as the front, turned 180 deg about Z

Board reference: Waveshare outline drawing for the ESP32-P4-WIFI6-Touch-LCD-10.1 (glass 250.20 x
169.00 R7, 3.20 thick, 12.00 overall; back housing 245.20 x 164.00 R4.5; active area 217.18 x 135.96
centred). Header position and side-connector heights are scaled from the same drawing (+/- 1 mm):
measure your boards and adjust the BOARD_* / HDR_* / SIDE_* values before printing.
"""
import math

# ---------------------------------------------------------------- Waveshare board (landscape, from the front)
GLASS_W, GLASS_H, GLASS_R, GLASS_T = 250.2, 169.0, 7.0, 3.2
BOARD_T = 12.0                       # glass front to back of housing
HOUSING_W, HOUSING_H, HOUSING_R = 245.2, 164.0, 4.5
ACTIVE_W, ACTIVE_H = 217.18, 135.96  # 1280 x 800 after rotation, centred on the glass
CAM_HOLE_R, CAM_HOLE_FROM_TOP = 3.5, 8.5
# connector notch: right edge seen from the front (the drawing's back view has it on the left)
NOTCH_D = 8.0
NOTCH_Z0, NOTCH_Z1 = -41.0, 45.0     # relative to glass centre
# side features on the notch edge, Z relative to glass centre (scaled from the side view)
SIDE = [('LED / mic hole', 40.5, 'hole'), ('Power switch (leave ON)', 31.5, 'switch'),
        ('BOOT button', 17.8, 'button'), ('RESET button', 10.0, 'hole'), ('Status LED', 2.6, 'hole'),
        ('USB-C UART (power, flash, log)', -14.4, 'usbc'), ('USB-C OTG', -30.3, 'usbc'), ('Hole', -40.5, 'hole')]
# 2 x 20 header, front-view coordinates relative to glass centre (it faces backwards)
HDR_X, HDR_Z = 25.3, 9.9             # centre of the pin field
HDR_PITCH = 2.54
HDR_RECESS = 0.5                     # header top sits this far below the back surface (measure)
HDR_PIN_UP = 6.0                     # pin length above the header body
def hdr_xz(pin):
    """Front-board header pin -> (X, Z rel. glass centre). Pin 1 at the top; odd pins on the
    outer column (toward the connector notch), even pins toward the board centre."""
    row, col = (pin - 1) // 2, (pin - 1) % 2
    x = HDR_X + (HDR_PITCH / 2 if col == 0 else -HDR_PITCH / 2)
    z = HDR_Z + 9.5 * HDR_PITCH - row * HDR_PITCH
    return x, z
# rear-face mounting holes (M2.5, 4 deep), front-view X/Z relative to glass centre
BOARD_HOLES = [(sx * 118.1, sz * 67.5) for sx in (-1, 1) for sz in (-1, 1)] + \
              [(sx * 97.6, sz * 77.5) for sx in (-1, 1) for sz in (-1, 1)] + \
              [(118.1, 54.5), (118.1, -54.5), (-118.1, 54.5), (-118.1, -54.5)]

# ---------------------------------------------------------------- slab
SLAB_W = 280.0
SLAB_H = 220.0
LIP_T = 2.5              # front lip over the glass border
GASKET_T = 0.5           # black foam tape between lip and glass
SHELL_D = LIP_T + GASKET_T + BOARD_T       # 15.0
CORE_D = 20.0            # header connectors (14 mm Dupont housings) + harness + ballast
SLAB_D = 2 * SHELL_D + CORE_D              # 50.0
YM = SLAB_D / 2
CORE_Y0, CORE_Y1 = SHELL_D, SHELL_D + CORE_D
FRAME_R = 10.0
EDGE_FILLET = 2.0

POCKET_CLR = 0.5
POCKET_W = GLASS_W + 2 * POCKET_CLR        # 251.2
POCKET_H = GLASS_H + 2 * POCKET_CLR        # 170.0
POCKET_R = GLASS_R + POCKET_CLR

OPEN_W = ACTIVE_W + 0.4                    # window = active area + 0.2 per side
OPEN_H = ACTIVE_H + 0.4
OPEN_R = 1.5
WINDOW_CHAMFER = 1.5
BORDER_SIDE = (SLAB_W - OPEN_W) / 2        # 31.2
BORDER_BOTTOM = 31.0
OPEN_Z0 = BORDER_BOTTOM
BORDER_TOP = SLAB_H - OPEN_Z0 - OPEN_H     # 52.6, carries the logo
OPEN_ZC = OPEN_Z0 + OPEN_H / 2             # window = glass centre, slab-local Z

GLASS_Y0 = LIP_T + GASKET_T                # 3.0 front of the front glass
HOUSING_Y0 = GLASS_Y0 + GLASS_T            # 6.2
BOARD_Y1 = GLASS_Y0 + BOARD_T              # 15.0 back of the front board = core face

# core frame: window leaves an 8 mm press band on each board's back housing
PRESS_BAND = 8.0
CORE_WIN_W = HOUSING_W - 2 * PRESS_BAND    # 229.2
CORE_WIN_H = HOUSING_H - 2 * PRESS_BAND    # 148.0
CORE_WIN_R = 4.0
FOAM_T, FOAM_RECESS = 1.5, 1.0             # EVA strip on the press band, compressed to 1.0
NOTCH_RELIEF = (HOUSING_W / 2 - NOTCH_D - 1.5, HOUSING_W / 2 + 1.5, NOTCH_Z0 - 2, NOTCH_Z1 + 2)  # |X| range, Z range

# magnets (shell back faces + both core faces) and locating pegs
MAGNET_D, MAGNET_T = 10.0, 3.0
MAGNET_POCKET_D, MAGNET_POCKET_T = 10.2, 3.2
SIDE_WALL_X = (POCKET_W / 2 + SLAB_W / 2) / 2          # 132.8, centre of the shell side wall
MAGNETS = [(-105, 202), (-45, 202), (45, 202), (105, 202),
           (-SIDE_WALL_X, 60), (SIDE_WALL_X, 60), (-SIDE_WALL_X, 140), (SIDE_WALL_X, 140)]
PEG_D, PEG_L = 3.9, 3.0
PEG_HOLE_D, PEG_HOLE_L = 4.2, 3.5
PEGS = [(-125, 208), (125, 208)]

# logo inlay (black, flush) on BOTH faces
LOGO_DEPTH = 0.6
LOGO_ZC = OPEN_Z0 + OPEN_H + BORDER_TOP / 2

# ---------------------------------------------------------------- feet: the slab stands on its own
FOOT_D, FOOT_H, FOOT_RECESS = 12.0, 3.0, 1.0           # Ø12 x 3 rubber bumpers in 1 mm recesses
SLAB_Z0 = FOOT_H - FOOT_RECESS                          # 2.0, slab bottom above the table
FOOT_INSET_Y = 7.0                                      # from each face
FOOT_X = 110.0
FEET = [(sx * FOOT_X, y) for sx in (-1, 1) for y in (FOOT_INSET_Y, SLAB_D - FOOT_INSET_Y)]
TIP_PIVOT = SLAB_D / 2 - (FOOT_INSET_Y - FOOT_D / 2)   # 24.0 from the mid-plane to the outer foot edge

# ---------------------------------------------------------------- steel ballast in the core's bottom border
BALLAST_L, BALLAST_T, BALLAST_H = 200.0, 10.0, 20.0     # 20 x 10 flat bar on edge, 200 long
BALLAST_X0 = -110.0
BALLAST_Y0 = YM - BALLAST_T / 2 + 2.0                   # slightly toward the rear (open side)
BALLAST_Z0 = 3.0                                        # slab-local
STEEL_DENSITY = 7.85                                    # g/cm3

# ---------------------------------------------------------------- power hub (core, bottom-right corner)
HUB_W, HUB_D, HUB_T = 30.0, 15.0, 1.6                   # PCB X x Y, lies flat (XY plane)
HUB_X1 = SLAB_W / 2 - 4.0                               # PCB right edge; the receptacle overhangs into the wall slot
HUB_Z = 12.0                                            # slab-local, PCB top face
USBC_Y = YM
USBC_W, USBC_H, USBC_L = 8.94, 3.26, 7.35               # USB-C receptacle body
USBC_CUT_W, USBC_CUT_H = 9.6, 4.0                       # slot in the core's right wall
HUB_POCKET = (SLAB_W / 2 - 42, SLAB_W / 2 - 3.5, 3.0, 26.0)   # X0, X1, Z0, Z1 slab-local, open to the rear face

# ---------------------------------------------------------------- harness (one 1 x 10 Dupont housing per board)
DUPONT_L = 14.0                                         # female crimp housing length
HARNESS = {   # header pin -> (signal, wire colour)
    21: ('GND (sync ref)', 'black'), 23: ('GPIO22  UART1 TX', 'yellow'), 25: ('GPIO21  UART1 RX', 'green'),
    35: ('GND', 'black'), 37: ('+5 V', 'red'), 39: ('+5 V', 'red')}
ROLE_JUMPER = (16, 18)                                  # rear board only: GND - GPIO31 -> "I am the rear board"
BUTTON_PINS = {1: 'GPIO48  FEED', 3: 'GPIO47  RAIN', 5: 'GPIO46  VIEW', 7: 'GND'}   # optional, front board

# ---------------------------------------------------------------- masses for the stability estimate (g)
BOARD_MASS = 600.0       # estimate per board: 3.2 mm glass alone is ~340 g; weigh yours
PLA_DENSITY = 1.24
PRINT_FILL = 0.62        # effective solid fraction: 4 perimeters, 25 % gyroid
TOTAL_H = SLAB_Z0 + SLAB_H
