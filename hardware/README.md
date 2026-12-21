# ANTIVIUM Farm: the physical habitat

A desk object that looks like a classic glass-walled ant farm. Two 10.1" displays sit back to
back inside a white printed case, and one Raspberry Pi 5 in the base drives both. The front
panel shows ANTIVIUM. The rear panel shows the **mirror image**, so from behind you see the same
colony as if you were looking through glass. The ANTIVIUM logo is printed in black, flush,
centred on the top border of **both** faces.

> **Also see [`esp32-p4/`](esp32-p4/README.md):** a freestanding appliance edition with no base,
> no Pi and no OS. Two Waveshare ESP32-P4 10.1" boards sit back to back in a 50 mm slab and run
> on one USB-C cable.
>
> **And [`budget/`](budget/README.md): the under-$100 edition.** One ESP32-P4 module drives two
> bare 10.1" TTL panels (the rear one mirrored by its own scan pin). No touch, two buttons
> (hold POWER, poke-and-hold RESET), auto-save and resume. About $94 for a prototype.
> Its firmware is in [`../firmware/`](../firmware/README.md).

![Hero render](renders/01-hero.png)

| | |
|---|---|
| ![Rear](renders/04-rear.png) | ![Exploded](renders/06-exploded.png) |
| Rear face: the logo reads correctly; the screen is mirrored | Exploded: shell · panel · core · panel · shell, base, plate |
| ![Colony](renders/05-hero-colony.png) | ![Cutaway](renders/07-cutaway.png) |
| A colony running on the front panel | Cutaway: the sandwich, the tongue in the base socket, the Pi 5 and the ballast |

**Overall size:** 280 W × 110 D × 265 H mm (267 mm with feet). The slab is 280 × 220 × 30.1 mm.
The window is 218 × 136.8 mm.

## What's here

| Path | Contents |
|---|---|
| `drawings/antivium-farm-blueprints.pdf` | All 8 A3 blueprint sheets in one PDF |
| `drawings/sheet-0N-*.svg` | The same sheets as SVG: GA, face shell + logo, core frame, sections, base shell, base plate, exploded + BOM, wiring schematic |
| `blender/antivium-farm.blend` | Full assembly with textures packed. Select the empty **EXPLODE** and drag its `explode` property (Object Properties › Custom Properties) from 0 to 1 to pull it apart |
| `stl/` | Printable parts, in millimetres, already in print orientation. `parts.json` lists volumes, quantities and the measured cable routes |
| `renders/` | Product, rear, logo detail, colony, exploded and cutaway renders (Cycles) |
| `artwork/logo-inlay-150mm.svg` | The logo traced to 1:1 vector (150 × 25.5 mm), for laser, vinyl or a UV printer |
| `design/` | The generators. Everything above is built from `params.py` |

## How it is built

```
  FRONT ▸  [ face shell 01 ][ panel ][  core 03  ][ panel ][ face shell 01 ]  ◂ REAR
             10.05 mm         7.05    10 mm        7.05     10.05 mm   = 30.1 mm slab
                    └──────────── tongue 200 × 30.1 × 12 ────────────┘
                              ┌───── socket in base 04 ─────┐
                              │ Pi 5 + cooler on plate 05   │  USB-C in at the left end,
                              └─────────────────────────────┘  power button at the right end
```

- **Two identical face shells (part 01).** Each one carries the window, a 1.5 × 45° chamfer, a
  pocket that holds the panel's glass, and the logo recess. The rear shell is the same print
  turned 180° about the vertical axis. That puts its logo on the rear face, reading correctly
  from behind.
- **Core frame (part 03).** A 10 mm spacer between the two panel backs. 1.5 mm EVA in a 1 mm recess
  on each face presses both panels against their shell lips. A 100 mm channel carries the
  cables down into the tongue. The rear panel is mounted **upside-down**, so its connectors sit at
  the top and never collide with the front panel's connectors at the bottom.
- **No visible fasteners on either face.** Eight N52 Ø10 × 3 magnet pairs per side and two
  locating pegs hold each shell to the core. Two M3 × 25 bolts pass through the tongue, with the
  head and nut in hex pockets. Two M3 × 10 screws come up through the base ledges into heat-set
  inserts in the core. All of these are hidden inside the base socket.
- **Base (parts 04 and 05).** Its front and rear walls are plain, because both are viewing sides.
  USB-C power is on the left end and a 12 mm power button on the right end. Vents are on both ends,
  with intake slots under the Pi 5's Active Cooler. A 160 × 50 × 6 steel bar on the plate keeps
  the tall slab from tipping (recommended).

## Bill of materials

Sheet 7 has the full numbered BOM. In summary:

**Printed (white PLA or PETG, logo in black):** 2 × face shell, 2 × logo inlay (printed as part of
the shell), 1 × core frame, 1 × base shell, 1 × base plate. The solid volume is about 1,030 cm³.
At 3 walls and 15 % infill, expect roughly 0.6–0.8 kg of filament.

**Electronics**

| Qty | Part |
|---|---|
| 2 | Raspberry Pi Touch Display 2, 10.1" (1200 × 1920, DSI). Each comes with a mini–mini FFC, a GPIO power cable and screws |
| 1 | Raspberry Pi 5 (4 GB or 8 GB). Pi 5 or CM5 is required: the 10.1" panel needs a Pi 5 |
| 1 | Raspberry Pi 5 Active Cooler |
| 1 | Raspberry Pi 27 W USB-C power supply (5.1 V 5 A) |
| 1 | microSD card, 32 GB A2, with Raspberry Pi OS (64-bit, desktop) |
| 1 + 1 | 22-pin 0.5 mm mini–mini DSI FFC: **300 mm** (front) and **500 mm** (rear). The model measures the routes at 195 mm and 299 mm |
| 2 | Panel power leads (supplied). Extend the rear pair to about 400 mm |
| 1 | 12 mm momentary push button (normally open) + 2-pin header soldered to the Pi 5 J2 pads |

**Hardware:** 32 × N52 Ø10 × 3 magnets · 2 × M3 × 25 SHCS + 2 × M3 nuts · 8 × M3 heat-set inserts
(Ø4.0 hole, 5.7 long) · 2 × M3 × 10 SHCS · 6 × M3 × 6 countersunk · 4 × M2.5 heat-set inserts
(Ø3.6 hole) + 4 × M2.5 × 6 · 1.6 m foam tape 0.5 × 10 · 1.6 m EVA strip 1.5 × 8 · 4 × Ø12 × 3 rubber
feet · 1 × steel flat bar 160 × 50 × 6 (about 380 g).

## Printing

**Bed size: you need a bed of at least 300 mm.** Every printed part is 280 mm long, for example
Prusa XL, Bambu Lab H2D or Creality K1 Max. On a 256 mm bed you can either scale `SLAB_W` in
`params.py` and regenerate, or split the parts.

| Part | Qty | Orientation | Notes |
|---|---|---|---|
| `antivium-face-shell-white.stl` + `antivium-face-shell-logo-black.stl` | 2 | Face down | Load both STLs as one multi-material object (same origin). The logo is the first 3 layers (0.6 mm) in black, so it comes out flush and sharp on the bed side. Use a smooth PEI or glass plate for a clean face |
| `antivium-core-frame.stl` | 1 | Front face down | The channel opens to the top, so no supports are needed |
| `antivium-base.stl` | 1 | Top face down | No supports needed |
| `antivium-base-plate.stl` | 1 | Flat, as exported | The label is debossed on the underside |

Settings: 0.2 mm layers, 3 walls, 5 top/bottom layers, 15 % gyroid infill, white PLA or PETG.
PETG copes better with a warm desk. Without a multi-material printer, print the shell white,
then fill the 0.6 mm logo recess with black paint or epoxy and sand it flush, or apply the SVG
artwork as vinyl.

## Assembly

1. **Inserts.** Heat-set 2 × M3 into the core tongue, 6 × M3 into the base bosses and
   4 × M2.5 into the plate standoffs.
2. **Magnets.** Glue them in with CA or epoxy. **Polarity rule:** every magnet in the core has
   **N facing outward** (both faces). Every magnet in a shell has **S facing the core**. The two
   shells are identical, so this one rule covers both sides. Check each magnet against a marked
   reference magnet before the glue sets.
3. **Seals.** Run 0.5 mm foam tape around both shell lips and lay 1.5 mm EVA in both core
   recesses.
4. **Front side.** Lay the front shell face-down on a cloth. Drop the front panel in face-down
   with its connectors toward the tongue. Plug in the 300 mm FFC and the power lead.
5. **Core.** Lay the cables in the channel and lower the core on. The pegs locate it and the
   magnets snap it in place.
6. **Rear side.** Plug the 500 mm FFC and the extended power lead into the rear panel. Lay the
   panel face-up on the core with its connectors at the **top**. Route its cables down the left
   side of the core cavity (X ≈ −40) into the channel. Fit the rear shell and fasten
   2 × M3 × 25 + nuts through the tongue.
7. **Base.** Fit the button in the right end and wire it to J2. Fit the Pi 5 and cooler on the
   plate, then the ballast and the feet.
8. **Join.** Seat the tongue in the socket and feed the cables through. Drive 2 × M3 × 10 up
   through the ledges. Connect the front FFC to **CAM/DISP 0** and the rear FFC to **CAM/DISP 1**.
   Connect power: front to **GPIO 2 (5 V) / 6 (GND)**, rear to **GPIO 4 (5 V) / 14 (GND)**.
   Close with 6 × M3 × 6.

## Wiring

Sheet 8 is the schematic. Both panels take 5 V from the Pi's GPIO header, which is fed straight
from the USB-C input. Power budget: Pi 5 ≈ 12 W peak with the cooler, plus 2 × 5.1 W for the
panels, totals ≈ 22 W of the PSU's 27 W. Raspberry Pi documents multiple Touch Display 2 panels
on a Pi 5, which has two MIPI ports.

## Software

Raspberry Pi OS (Bookworm or later, Wayland/labwc). Copy this repository to the Pi. Then:

1. **Rotate the panels to landscape.** Use Screen Configuration, or `wlr-randr`. Run `wlr-randr`
   on its own to list the output names; they are usually `DSI-1` and `DSI-2`. The rear panel is
   mounted upside-down, so it needs the opposite rotation:
   ```sh
   wlr-randr --output DSI-1 --transform 90     # front
   wlr-randr --output DSI-2 --transform 270    # rear
   ```
2. **Turn off screen blanking:** `sudo raspi-config` → Display Options → Screen Blanking → No.
3. **Kiosk + mirrored rear.** Add these lines to `~/.config/labwc/autostart` (create it if it
   doesn't exist):
   ```sh
   python3 -m http.server 8765 --bind 127.0.0.1 --directory "$HOME/Antivium/dist" &
   chromium --kiosk --noerrdialogs --disable-infobars http://127.0.0.1:8765/ &
   sleep 8 && wl-mirror --fullscreen-output DSI-2 --transform flipX DSI-1 &
   ```
   [wl-mirror](https://github.com/Ferdi265/wl-mirror) copies the front output to the rear and
   flips it left-to-right, which is what makes the rear look like glass. Install it with
   `sudo apt install wl-mirror` if your OS release packages it, or build it from source. On
   older images the browser command is `chromium-browser`. Run **one** copy of the app only. Two
   browser windows would grow two different colonies.

> **Untested on hardware.** This setup was written from documentation and has not yet been run
> on a real Pi with two panels. If the rear image is upside-down, swap 90/270 for DSI-2. If it
> is mirrored the wrong way, use `--transform flipY`. If Chromium opens on the rear panel, move
> it to DSI-1 before wl-mirror starts. A built-in "mirrored view" mode in the ANTIVIUM app would
> remove the need for wl-mirror. The app itself has also not been performance-tested on a Pi
> (see the main README).

## Before you print: check these

- **Display dimensions are from Raspberry Pi's product brief (RP-010276-MM), which marks them
  reference only.** The brief gives a 248.1 × 166.9 × 7.05 mm module and a 217.6 × 136.4 viewing
  area. Measure your panels and update `DISPLAY_*` in `params.py`. The pocket has 0.5 mm of
  clearance.
- Check FFC lengths and connector positions against your panels before buying cables.
- J2 (the power button pads) sits next to the RTC battery connector on the Pi 5. Check your
  board revision.
- Magnet pockets are 10.2 × 3.2 mm for Ø10 × 3 magnets. Print one shell corner as a test first.

## Regenerating everything

All geometry comes from `design/params.py`. Change it, then rebuild in this order (needs Python
3.13, plus `pip install bpy opencv-python-headless shapely pillow`, plus Node with Playwright for
the PDF):

```sh
python hardware/design/logo_trace.py            # logo PNG → polygons + 1:1 SVG
python hardware/design/build_model.py            # .blend, STLs, renders  (--no-render, --samples N, --scale %, --only 01-hero,06-exploded)
python hardware/design/extract_views.py          # orthographic line views + sections for the drawings
python hardware/design/make_drawings.py          # 8 SVG sheets
node   hardware/design/sheets_to_pdf.cjs         # combined PDF
```

`build_model.py` and `extract_views.py` also run inside Blender:
`blender -b -P hardware/design/build_model.py -- --no-render`.
