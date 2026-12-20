"""Single source of truth for every ANTIVIUM Farm dimension (millimetres).

Double-sided "see-through" ant farm: two displays back to back in a thin white slab, so the colony
can be watched from either side like a glass ant farm. The rear display shows the mirror image of
the front one (see README, software), which is what you would see through real glass.

Coordinate system used by all scripts:
  X  left -> right (seen from the FRONT face), centred on the case
  Y  front -> back. The front glass face of the slab is Y = 0, the rear face is Y = SLAB_D
  Z  up (Z = 0 is the floor the base stands on)

Slab stack along Y (a sandwich of three printed parts):
  front face shell  0      .. 10.05   window lip, glass pocket, logo inlay
  core frame        10.05  .. 20.05   spacer between the two display backs, cables, tongue
  rear face shell   20.05  .. 30.1    the SAME printed part as the front, turned 180 deg about Z

Display reference: Raspberry Pi Touch Display 2, 10.1 inch (product brief RP-010276-MM,
published October 2026), native portrait, used here in landscape: 248.1 wide x 166.9 high.
Raspberry Pi marks those drawing values "approximate, for reference only": measure your panels
and adjust DISPLAY_* below before printing. Everything else is derived from them.
"""

# ---------------------------------------------------------------- display (landscape)
DISPLAY_W = 248.1        # glass outline width
DISPLAY_H = 166.9        # glass outline height
DISPLAY_T = 7.05         # glass + module + driver board (standoffs removed)
DISPLAY_R = 5.0          # glass corner radius
VIEW_W, VIEW_H = 217.6, 136.4      # viewing area (centred on glass)
ACTIVE_W, ACTIVE_H = 216.6, 135.4  # active pixels 1920 x 1200 (after rotation)

# ---------------------------------------------------------------- slab (the "ant farm")
SLAB_W = 280.0
SLAB_H = 220.0
LIP_T = 2.5              # front lip that retains the glass
GASKET_T = 0.5           # 0.5 mm black foam tape between lip and glass
SHELL_D = LIP_T + GASKET_T + DISPLAY_T     # 10.05, each face shell
CORE_D = 10.0            # gap between the two display backs (connectors + cables)
SLAB_D = 2 * SHELL_D + CORE_D              # 30.1
YM = SLAB_D / 2          # mid-plane of the slab
CORE_Y0, CORE_Y1 = SHELL_D, SHELL_D + CORE_D
FRAME_R = 10.0           # outer corner radius seen from the front
EDGE_FILLET = 1.5        # softened outer face edges

POCKET_CLR = 0.5         # clearance per side around the glass
POCKET_W = DISPLAY_W + 2 * POCKET_CLR   # 249.1
POCKET_H = DISPLAY_H + 2 * POCKET_CLR   # 167.9

OPEN_W = VIEW_W + 0.4    # window: viewing area + 0.2 per side
OPEN_H = VIEW_H + 0.4
OPEN_R = 1.5
WINDOW_CHAMFER = 1.5
BORDER_SIDE = (SLAB_W - OPEN_W) / 2     # 31.0
BORDER_BOTTOM = 31.0
OPEN_Z0 = BORDER_BOTTOM                 # bottom edge of the window, slab-local Z
BORDER_TOP = SLAB_H - OPEN_Z0 - OPEN_H  # 52.2, carries the logo
OPEN_ZC = OPEN_Z0 + OPEN_H / 2          # window / glass centre, slab-local Z

DISPLAY_Y0 = LIP_T + GASKET_T           # front of the front glass (3.0)
DISPLAY_Y1 = DISPLAY_Y0 + DISPLAY_T     # back of the front display (10.05) = core face

# core frame: window leaves an 8.5 mm press band over each display's back perimeter
PRESS_BAND = 8.5
CORE_WIN_W = DISPLAY_W - 2 * PRESS_BAND  # 231.1
CORE_WIN_H = DISPLAY_H - 2 * PRESS_BAND  # 149.9
CORE_WIN_R = 4.0
FOAM_T = 1.5             # EVA foam on the press band, compressed to 1.0 in its recess
FOAM_RECESS = 1.0

# hidden fastening: magnets (both faces of the core, back face of each shell)
MAGNET_D, MAGNET_T = 10.0, 3.0           # N52 disc 10 x 3
MAGNET_POCKET_D, MAGNET_POCKET_T = 10.2, 3.2
MAGNETS = [(-105, 202), (-45, 202), (45, 202), (105, 202),
           (-132.3, 60), (132.3, 60), (-132.3, 140), (132.3, 140)]   # (X, slab-local Z), symmetric in X
PEG_D, PEG_L = 3.9, 3.0                  # locating pegs on each shell, holes 4.2 x 3.5 in the core
PEG_HOLE_D, PEG_HOLE_L = 4.2, 3.5
PEGS = [(-125, 208), (125, 208)]

# tongue under the slab that locks into the base socket (all three layers)
TONGUE_W = 200.0
TONGUE_H = 12.0
TONGUE_D = SLAB_D
BOLT_X = 70.0            # 2 x M3 x 25 through-bolts along Y, nut and head in hex pockets
BOLT_Z = -6.0            # slab-local
HEX_AF, HEX_DEPTH = 6.4, 4.0
CHANNEL_W = 100.0        # cable channel down through the core and its tongue
CHANNEL_Y0, CHANNEL_Y1 = CORE_Y0 + 2.0, CORE_Y1   # open to the rear face of the core: no bridging
TONGUE_INSERT_X = 92.0   # M3 inserts in the core tongue, screws come up through the base ledges
TONGUE_INSERT_Y = YM

INSERT_M3_D = 4.0        # hole for M3 x 5.7 heat-set insert
INSERT_M3_L = 6.0
M3_CLEAR = 3.4
M3_CSK_D = 6.6           # countersink head diameter

# logo inlay (black filament, flush with the white face) on BOTH faces
LOGO_W = 150.0           # traced logo width on the top border
LOGO_DEPTH = 0.6         # three 0.2 mm layers
LOGO_ZC = OPEN_Z0 + OPEN_H + BORDER_TOP / 2   # vertically centred on the top border

# ---------------------------------------------------------------- base (houses the Pi 5)
BASE_W = 280.0
BASE_D = 110.0
BASE_H = 45.0            # including bottom plate
BASE_R = 8.0
BASE_WALL = 3.0
BASE_TOP_T = 3.0
PLATE_T = 3.0
BASE_Y0 = YM - BASE_D / 2   # slab centred on the base: both faces look the same
BASE_Y1 = YM + BASE_D / 2
SLAB_Z0 = BASE_H         # slab bottom sits on the base top

SOCKET_CLR = 0.3
SOCKET_W = TONGUE_W + 2 * SOCKET_CLR
SOCKET_D = TONGUE_D + 2 * SOCKET_CLR
SOCKET_Y0, SOCKET_Y1 = -SOCKET_CLR, TONGUE_D + SOCKET_CLR
SOCKET_DEPTH = TONGUE_H + 0.5   # below the base top surface
SOCKET_WALL = 3.0
LEDGE_LEN = 14.0          # screw ledges at each socket end
LEDGE_T = 3.0

PLATE_SCREWS = [(-128, BASE_Y0 + 9), (128, BASE_Y0 + 9),
                (-128, BASE_Y1 - 9), (128, BASE_Y1 - 9),
                (0, BASE_Y0 + 9), (0, BASE_Y1 - 9)]
BOSS_D = 8.0

# Raspberry Pi 5 (board 85 x 56, mounting holes 58 x 49, 3.5 mm from edges).
# Board-local coords follow the Raspberry Pi drawing: u along the long edge from the microSD end,
# w up from the USB-C/HDMI edge. The board is turned so the USB-C/HDMI edge faces the LEFT end
# wall (power comes in at the end, leaving both viewing sides clean), USB/Ethernet face the
# front wall inside (reach them with the base plate removed).
PI_L, PI_W, PI_T = 85.0, 56.0, 1.6
PI_STANDOFF = 6.0
PI_XL = -BASE_W / 2 + BASE_WALL + 2.5             # USB-C edge (w = 0)
PI_YR = BASE_Y1 - BASE_WALL - 4.0                  # microSD end (u = 0)
def pi_xy(u, w):
    """Raspberry Pi drawing coordinates -> world X, Y."""
    return PI_XL + w, PI_YR - u
PI_X0, PI_X1 = PI_XL, PI_XL + PI_W
PI_Y0, PI_Y1 = PI_YR - PI_L, PI_YR
PI_CX, PI_CY = (PI_X0 + PI_X1) / 2, (PI_Y0 + PI_Y1) / 2
PI_HOLES = [pi_xy(u, w) for u, w in ((3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5))]
PI_PCB_Z = PLATE_T + PI_STANDOFF        # underside of the PCB
def gpio_xy(pin):
    col, row = (pin - 1) // 2, (pin - 1) % 2
    return pi_xy(7.1 + col * 2.54, 51.23 + row * 2.54)

USBC_Y = pi_xy(11.2, 0)[1]
USBC_CUT_W, USBC_CUT_H = 13.0, 7.5       # on the left end wall
USBC_CUT_ZC = PI_PCB_Z + PI_T + 1.6

BUTTON_D = 12.2           # 12 mm momentary push button, right end wall, centred
BUTTON_Y = YM
BUTTON_Z = 24.0

FOOT_D, FOOT_H = 12.0, 3.0
FOOT_POS = [(-120, BASE_Y0 + 14), (120, BASE_Y0 + 14), (-120, BASE_Y1 - 14), (120, BASE_Y1 - 14)]

# ballast bay (right of the Pi): steel flat bar. Recommended: the slab carries two panels.
BALLAST_X0, BALLAST_X1 = -60.0, 122.0
BALLAST_Y0, BALLAST_Y1 = BASE_Y0 + 22.0, BASE_Y1 - 22.0

TOTAL_H = SLAB_Z0 + SLAB_H     # 265
