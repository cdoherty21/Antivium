# ANTIVIUM Farm: budget edition (under $100)

A freestanding, double-sided ant farm that is only a picture frame. Two bare 10.1" 1024 × 600
TTL panels sit back to back in a white printed slab. **One** ESP32-P4 module (M5Stamp-P4) drives
both panels from a single RGB bus. The rear panel's own L/R scan pin mirrors its picture, so from
behind you see the same colony as if through glass. No touch, no OS, no browser, no Wi-Fi.
It runs on one USB-C cable and has two buttons.

![Hero render](renders/01-hero.png)

| | |
|---|---|
| ![Rear](renders/04-rear.png) | ![Exploded](renders/06-exploded.png) |
| Rear face: the logo reads correctly; the colony is the mirror image | Exploded: shell · panel · core + mainboard · panel · shell |
| ![Internals](renders/07-internals.png) | ![Bottom](renders/10-bottom.png) |
| Inside the core: the mainboard lies flat in the bottom bay | Underside: USB-C label, the reset pinhole, four feet |

**Overall size:** 264 W × 46 D × 202 H mm on its feet. The window is 223.12 × 125.68 mm (the
active area plus 0.2 mm a side). It is about 1.35 kg and stands on its own; there is no base.

## Using it: two buttons, nothing else

| You do | It does |
|---|---|
| Plug in USB-C | Nothing visible. It waits, asleep. (If it was on when the power was cut, it turns itself back on.) |
| **Hold POWER 2 s** (right side) | The ANTIVIUM logo fades in on both faces for 2.5 s, then the saved farm continues exactly where it stopped. The first time, a new farm starts. |
| **Hold POWER 3 s** while on | The screens dim while you hold. At 3 s it saves and goes dark. Let go early to cancel. |
| **Poke and hold RESET 5 s** (pinhole underneath; a paper clip works) | After 1 s a progress bar appears along the bottom. At 5 s the farm is wiped and a brand-new random farm starts. Let go early to cancel. |
| Short taps | Ignored, so a bump never turns it off. RESET does nothing while it is off. |

There are no feed, rain or speed controls. Seeds arrive by themselves every 2–6 hours and rain
every 6–18 hours, timed from the farm's own seed. The farm saves every 60 s and at every
power-off, so a power cut loses at most a minute.

### Starting colony: 6 workers + 1 queen

Every new farm starts with **six workers and a queen** on bare soil. In the simulation, digging is
limited by how many tunnel faces are open, not by the number of ants, so six workers fill the
first tunnel without crowding and keep visible motion on both faces. Brood is sped up for the
display: an egg becomes a new worker in **8 days** (2 egg, 3 larva, 3 pupa), so the crew grows
from 6 to about 14 by day 8 and about 30 by day 30.

### The first day

The six ants start spread out along the surface and pace it while they take turns digging. As the
tunnels grow, more of them fit below, and after about half a day they all work in the nest
together. The soil they carry up builds a **dome over the entrance** that grows with the nest and
stops at a set size around day 23. Seeds and eggs settle in loose heaps.

### One fixed view of the whole farm

The screen always shows the **entire farm at one zoom**; it never zooms out. The tunnels can
never leave that map. Later digs aim for the emptiest soil, so the nest fills the whole frame
evenly instead of a few long runs. It takes about four weeks:

| Day | Tunnel segments | Workers |
|---|---|---|
| 1 | ≈30: entrance, starter tunnel, nursery | 6 |
| 7 | ≈180: a wide shallow nest with the first deep branches | 6 |
| 15 | ≈350: about half the farm | 14 |
| 30 | ≈620: the whole farm evenly dug | 30 |

When there is no room left, the ants stop digging and look again every hour. They keep hauling,
foraging, tending brood and roaming the whole nest, and the colony keeps growing toward the
display cap of 80. The queen is drawn over twice a worker's length, with a banded
abdomen, so she is easy to find. A day counter stays in the top right. Both panels are fed the same
picture, so on the rear face it reads backwards, like writing on the front of the glass.

Five-second midday clips: [day 1](../../media/antivium-day-01.mp4), [day 5](../../media/antivium-day-05.mp4), [day 15](../../media/antivium-day-15.mp4) and [day 30](../../media/antivium-day-30.mp4).

## Cost (one prototype, USD)

| Item | USD |
|---|---|
| 2 × 10.1" 1024×600 50-pin TTL panel, no touch (F101T50 class) | 40.00 (about $14–30 each) |
| M5Stamp-P4 module (ESP32-P4, 16 MB flash, 32 MB PSRAM) | 12.95 |
| Mainboard PCB share + buffers, bias, backlight, buck, passives (JLCPCB/LCSC prices) | 10.00 |
| Filament (white + black), about 700 g | 14.00 |
| 32 magnets, steel ballast bar, screws, foam, feet | 9.50 |
| USB-C 5 V 2–3 A supply + cable (optional: any phone charger, 10 W or more) | 8.00 |
| **Total** | **$94.45** ($86.45 without the supply) |

The range is about **$74–114**, depending mostly on what the panels cost. The first build also pays
one-off PCB and PCBA setup fees and shipping, typically $25–40. In volume the panels and the
assembled board fall well below these prices. The itemised BOM, with the full mainboard parts
list, is on sheet 6.

## What's here

| Path | Contents |
|---|---|
| `drawings/antivium-farm-budget-blueprints.pdf` | All 8 A3 sheets in one PDF |
| `drawings/sheet-0N-*.svg` | 1 GA · 2 face shell + logo · 3 core frame · 4 sections · 5 panel pinout + mainboard · 6 exploded + BOM · 7 schematic · 8 power sequence, buttons, stability |
| `blender/antivium-farm-budget.blend` | The full assembly, textures packed. Drag the **EXPLODE** empty's `explode` property from 0 to 1 |
| `stl/` | Printable parts in mm: face shell (print 2, white + black logo bodies), core frame, power plunger. `parts.json` has volumes |
| `renders/` | Hero, front, rear, logo, exploded, internals, cutaway, profile, bottom and mainboard renders (Cycles) |
| `design/` | The generators. `params.py` holds every dimension |

The firmware is in [`../../firmware/`](../../firmware/README.md).

## How it is built

```
  FRONT ▸ [ face shell 01 ][ panel 04 ][   core 03   ][ panel 04 ][ face shell 01 ] ◂ REAR
              9 mm (incl.     ≈5.4       28 mm: mainboard   ≈5.4        9 mm
              glass pocket)              bay, ballast, buttons                    = 46 mm slab
```

- **Two identical face shells (01).** Each has the window, a glass pocket, 16 magnet pockets and
  a flush black logo inlay (02) centred on the top border. The rear shell is the same print
  turned round, so its logo reads correctly from behind.
- **Core frame (03).** A 28 mm spacer with an EVA press band on each face. The mainboard (05)
  lies flat across the bottom bay with components up. USB-C exits on the right end, beside the
  POWER plunger. The reset switch is on the underside of the board, directly over a Ø1.6 mm
  pinhole in the floor. A 20 × 16 × 48 mm steel bar sits low in its own pocket as ballast.
- **Panels (04).** Both FPC tails fold down through slots into J2 and J3 on the mainboard, and each
  backlight lead plugs into J4 or J5. Both panels are identical parts; only the L/R pin differs.
- **Mainboard (05), 186 × 24 mm, 2 layers.** One Stamp-P4 puts out 16-bit RGB565 at 45 MHz.
  Three 74LVC16244 buffers fan it out to both connectors. A TPS65150 makes AVDD 10.85 V, VGH 19 V
  and VGL −8 V, with VCOM trimmed by RV1, shared by both panels. Two TPS61169 drive the
  backlights at 180 mA with 20 kHz PWM. An SY8089 makes the switched +3V3P panel rail. The
  buffers sit on +3V3P, so when it is off nothing can back-feed an unpowered panel.
- **"Off" is deep sleep** (about 0.4 mA) with every panel rail off. POWER is on an LP GPIO, so it
  wakes the chip.

### Assembly

1. Order the mainboard assembled (JLCPCB/PCBWay) or hand-solder it. Flash it over its own USB-C
   before closing the case (see the firmware README).
2. Glue the magnets following the polarity rule on sheet 3. Fit the feet, the foam tape on both
   lips, and the EVA bands.
3. Bed the ballast in its pocket with silicone. Put the mainboard in the bay, components up,
   with J1 in the right-hand slot. Fix it with 3 × M2 × 5 screws.
4. Lay the front shell face-down on a cloth and the front panel in it face-down, FPC down through
   the slot. Lower the core on: the pegs locate it and the magnets snap it home.
5. Open J2's latch, slide the front FPC in (contacts down) and close the latch. Plug the backlight
   lead into J4.
6. Put the rear panel face-up on the core, its FPC into J3 and its lead into J5. Fit the rear
   shell. Stand it on its feet and plug in USB-C.
7. First power-up: hold POWER 2 s. Before closing the rear, trim RV1 (VCOM) through the bay until
   a grey screen flickers least.

## Check before you build

- **Panel drawing.** The model and the pin table follow the common F101T50 / AT070TN92-order
  50-pin layout, with the backlight on separate leads (pins 1–4 NC). Some 50-pin panels put the
  LED on pins 1–4 instead. Check your panel's sheet against sheet 5. The active area and FPC
  position are assumed centred; set them in `params.py` if yours differ, and regenerate.
- **VCOM.** Trim it once with RV1. A wrong VCOM shows as flicker or a faint burn-in.
- **Pixel clock edge.** `pclk_active_neg` in `firmware/main/board.c` is set for the usual panel.
  If edges sparkle, flip it.
- **Rear mirror.** The rear panel's L/R pin comes from GPIO30 through U4. If the rear picture is
  not mirrored, invert `LR_REAR` in `board.c`.
- **USB pins and chip revision.** USB-Serial-JTAG is on GPIO24/25 (D− and D+). The Stamp-P4 uses
  early (v1.x) silicon, which ESP-IDF 5.4 targets by default.
- **Stability.** The estimate is 1.35 kg, centre of mass 101 mm up, and it tips past 12.3°. That is
  about **1.4 N** (≈147 g sideways) at the top edge: fine on a desk, but not near a cat. For more
  margin, use museum putty or gel pads under the feet, a longer steel bar (`BALLAST_L` 90 mm), or
  a 34 mm core (about +25 %). The masses are estimates; weigh your panels.
- **Not built yet.** The firmware compiles for the ESP32-P4 and its logic is tested on a PC.
  This mechanical and electrical design has not been assembled or measured on real hardware.

## Regenerating

```bash
# Blender 4.x/5.x Python (bpy) with Pillow; run from the repo root
python hardware/budget/design/build_model.py            # .blend, STLs and renders (add --no-render to skip renders)
python hardware/budget/design/extract_views.py          # orthographic views + sections for the drawings
python hardware/budget/design/make_drawings.py          # the 8 SVG sheets
node   hardware/budget/design/sheets_to_pdf.cjs         # one PDF (Playwright + Chromium)
```
