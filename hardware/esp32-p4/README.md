# ANTIVIUM Farm, ESP32-P4 edition

This is a freestanding, double-sided version of the ANTIVIUM habitat. Two Waveshare
**ESP32-P4-WIFI6-Touch-LCD-10.1** boards sit back to back in a thick white slab that stands on
its own, with no base. Each board is a 10.1" screen and a computer in one.

There is no Raspberry Pi, no operating system and no browser. Plug in the single USB-C cable and
both screens boot straight into ANTIVIUM. It works like an appliance: there is nothing else to
open, browse or type into.

The rear screen draws the mirror image of the front one, so from either side the colony looks as
if it is behind real glass.

The Raspberry Pi design in [`../`](../README.md) is unchanged. This edition sits beside it.

| | |
|---|---|
| ![hero](renders/01-hero.png) | ![rear](renders/04-rear.png) |
| ![internals](renders/07-internals.png) | ![exploded](renders/06-exploded.png) |

## What's here

| Path | What |
|---|---|
| `drawings/antivium-farm-esp32p4-blueprints.pdf` | 8 A3 sheets, also as `drawings/sheet-0N-*.svg` |
| `blender/antivium-farm-esp32p4.blend` | Full assembly. Select the empty `EXPLODE` and drag its `explode` property to pull it apart |
| `stl/` | Printable parts in print orientation (mm) |
| `stl/parts.json` | Volumes, the harness cut list, and the mass/stability estimate, all computed from the model |
| `renders/` | Hero, front, logo, rear, colony, exploded, internals, cutaway, profile |
| `design/` | `params.py` (every dimension), `build_model.py`, `extract_views.py`, `make_drawings.py`, `sheets_to_pdf.cjs` |

The drawing sheets:

1. General arrangement
2. Face shell and logo inlay
3. Core frame
4. Sections and details
5. The Waveshare board as modelled, with the 40-pin map
6. Exploded view and BOM
7. **Schematic** (power hub, sync link, role select, optional buttons)
8. **Harness and stability**

## How it is built

```
 front face                                                    rear face
 │ lip 2.5 │ gasket 0.5 │ BOARD 12 (glass 3.2 + housing) │ CORE 20 │ BOARD 12 │ 0.5 │ 2.5 │
 └───────── face shell 15 ─────────┘                          └──── face shell 15 ────┘
                                   280 × 220 × 50 mm, on four Ø12 rubber feet (222 tall)
```

- **Face shells (×2, the same part).** Each shell has:
  - a 217.58 × 136.36 window, which is the active area plus 0.2 mm per side;
  - a pocket that holds the whole board;
  - the logo inlaid flush in black on the top border, centred both ways;
  - two foot recesses.

  The rear shell is the same print turned 180° about the vertical axis, so its logo reads
  correctly from behind.
- **Core frame (20 mm).** The core presses both boards against their lips through EVA foam. It
  carries:
  - the header connectors and harness;
  - the power hub (bottom-right pocket, with the USB-C inlet in the right edge);
  - a 20 × 10 × 200 steel bar in the bottom border as ballast.

  The parts snap together with 32 N52 magnets and 4 locating pegs. No fasteners are visible on
  either face.
- **Boards.** The rear board is the front board turned 180° about the vertical axis. Because of
  that, the two 40-pin headers sit at X = +25.3 and X = −25.3 and never collide in the gap.

## Electrical (sheet 7)

```
USB-C 5 V 3 A ─► J1 ─► F1 3 A PTC ─► +5V ─┬─► front board  pins 37/39 (+5 V), 35 (GND)
 (CC1/CC2 5.1 k to GND)        D1 TVS, C1 470 µF └─► rear board   pins 37/39 (+5 V), 35 (GND)

front pin 23 GPIO22 TX ───────► rear pin 25 GPIO21 RX      UART1, 921 600 8N1
front pin 25 GPIO21 RX ◄─────── rear pin 23 GPIO22 TX
front pin 21 GND ─────────────── rear pin 21 GND
rear board only: jumper cap on pins 16–18 (GPIO31 → GND) = "I am the rear board"
```

- **Connectors.** Each board gets one 1 × 10 Dupont housing on the odd pins 21–39. The cut list
  on sheet 8 and in `stl/parts.json` comes from the routes in the model.
- **Role pin.** Both boards run identical firmware. GPIO31 decides the role:
  - open: front board, which runs the colony and streams its state;
  - grounded by the jumper: rear board, which mirrors it.
- **Power.** About 4 W per board at full backlight, so about 8 W in total. Use a 15 W (5 V 3 A)
  USB-C supply.
- **Optional buttons** (sheet 7, dashed): Feed, Rain and View on GPIO48/47/46, pins 1/3/5, with
  ground on pin 7. They are not modelled. If you choose them, add three holes along the top
  edge.

**Check this before you close the case:** with no cable in the board's own USB-C, 5 V on header
pins 37/39 must boot the board.
- If it does not, feed each board through its side USB-C UART port with short right-angle cables
  from the hub instead.
- Never plug a PC into a board while the case is powered: two 5 V sources would share one rail.

## Will it stand on its own? (sheet 8)

Yes, on a desk. These numbers come from the model. Board masses are an estimate: weigh yours.

| | with ballast | without |
|---|---|---|
| mass | 2.41 kg | 2.10 kg |
| centre of mass | 103 mm up | 116 mm up |
| tips over past | **13.1°** | 11.7° |
| sideways push to tip it, at the top edge | **2.6 N** (≈ 260 g) | 2.2 N |
| push at the screen centre | 5.6 N | 4.9 N |

- **Touch.** Normal touch taps are 0.5–1.5 N, so using the touchscreen is fine. Leaning on it is
  not.
- **Pets and children.** A cat or a child can knock it over.
- **More stability without a base:**
  - put museum putty or gel pads under the feet;
  - set `CORE_D = 30` (60 mm thick), which gives about 20 % more tip force;
  - use a heavier `BALLAST_*` bar.

  Change the value in `params.py` and rebuild.

## Bill of materials (sheet 6)

| Part | Qty | Note |
|---|---|---|
| Face shell, white PLA/PETG | 2 | 311 cm³ solid each |
| Logo inlay, black | 2 | same plate as the shell, first 3 layers |
| Core frame, white | 1 | 433 cm³ solid |
| Waveshare ESP32-P4-WIFI6-Touch-LCD-10.1 | 2 | buy both in one order so they have the same P4 chip revision |
| Power hub (sheet 7) | 1 | 30 × 15 PCB or protoboard with: J1 6-pin USB-C, 2 × 5.1 kΩ, PTC 3 A 1812, SMAJ5.0A, 470 µF 10 V |
| Dupont 1 × 10 housings + crimps | 2 | |
| Silicone wire, 22 AWG red/black and 26 AWG yellow/green/black | | cut list on sheet 8 |
| Jumper cap, 2.54 mm | 1 | |
| N52 magnets, Ø10 × 3 | 32 | |
| Steel flat bar, 20 × 10 × 200 | 1 | ≈ 314 g |
| Foam tape 0.5 × 10 and EVA strip 1.5 × 8 | 1.6 m each | |
| Rubber bumpers, Ø12 × 3 | 4 | |
| M2 × 5 self-tapping screws | 2 | |
| USB-C PSU, 5 V 3 A | 1 | |

**Rough prototype cost:** about $200.
- The two boards are $150–180 at current Waveshare and reseller prices.
- Filament, magnets, steel, hub parts, wire and PSU come to about $35.

Getting under $100 means a custom board with bare panels in volume. That is a later step.

## Printing

- **Material:** white PLA or PETG; the logo in black.
- **Settings:** 0.2 mm layers, 4 perimeters, 25 % gyroid infill.
- **Bed:** at least 290 × 230 mm (the parts are 280 × 220).
- **Orientation:**
  - shells print face down; the logo is the first three layers, in black;
  - the core prints front face down;
  - every pocket opens upward, so no supports are needed.

## Assembly (sheet 6, abridged)

1. Flash both boards with the ANTIVIUM firmware over their side USB-C UART port. Then set each
   board's power switch to **ON**.
2. Glue in the magnets, following the polarity rule on sheet 3. Fit the feet, the lip foam tape
   and the EVA strip in the core recesses.
3. Screw the hub onto the core ribs with the two M2 × 5 screws; J1 goes into the right-hand slot.
   Fix the ballast bar with a bead of silicone.
4. Lay the front shell face down and put the front board in face down, ports to the right. Fit
   its 1 × 10 housing, then drop the core on.
5. Fit the jumper cap on the rear board's pins 16–18, then its 1 × 10 housing. Lay it face up on
   the core with its ports to the left, then put the rear shell on.
6. Stand it on its feet and plug in.

**Service:** pull one shell off to reach that board's side ports; the magnets let go. Firmware
updates normally go over Wi-Fi (ESP32-C6, OTA).

## Firmware (next step, not in this folder)

The web app in `dist/` can't run on an ESP32. ANTIVIUM has to be ported to C on ESP-IDF 5.5 or
later. The app is small (about 750 lines of HTML and JS, Canvas 2D pixel art, seeded RNG), so a port is
realistic:

- **Display:** the screen and touch drivers are the board support package.
- **Rotation and mirroring:** the ESP32-P4's PPA rotates the 800 × 1280 portrait frame to
  landscape in hardware, and on the rear board it also mirrors it.
- **Sync:** the front board sends colony state over UART1, and the rear board renders the same
  frame mirrored.
- **Rear touches:** a touch on the rear screen is mirrored in X and sent to the front board.
- **Saves:** go to NVS flash instead of localStorage.

A desktop SDL build of the same C code would let it be tested without hardware.

## Before you print: check these

- Measure the glass, the back housing, the header position, how high the header pins sit above
  the housing, and the port notch. Update `GLASS_*`, `HOUSING_*`, `HDR_*` and `NOTCH_*` in
  `params.py`.
  - The outline comes from Waveshare's drawing.
  - The header and side-port positions are scaled from that drawing (±1 mm).
- Confirm the 5 V header power-in described in "Electrical".
- Weigh a board and set `BOARD_MASS`. The stability numbers update when you rebuild.

## Regenerating everything

```
python hardware/esp32-p4/design/build_model.py [--no-render] [--samples 64]   # needs the bpy module
python hardware/esp32-p4/design/extract_views.py
python hardware/esp32-p4/design/make_drawings.py
node   hardware/esp32-p4/design/sheets_to_pdf.cjs                            # needs Playwright
```

The scripts share the logo (`../design/logo_polys.json`) and the app screenshots
(`../blender/textures/`) with the Raspberry Pi design.
