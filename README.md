# ANTIVIUM

A black-and-white digital ant habitat. The entire application and its approved
artwork are in `dist/`; no CDN, online font, account, or API is needed for the
local build.

## Desktop shortcut

Save [`desktop/ANTIVIUM.html`](desktop/ANTIVIUM.html) to your desktop and double-click it. It opens
the newest farm from this repository in your browser (whichever of the branches listed at the top
of its script changed the app last). While it is open it checks for a new version every 15 minutes,
saves the farm, updates and carries on. It keeps a copy so it also opens offline. The farm is saved
in that browser, separately from farms on a hosted or local-server address.

## Backups

A farm is saved only in the browser it was started in, so clearing that browser's data erases it.
Open the ☰ menu and choose **Download a backup** to keep a copy as a file. **Load a backup** (in the
same menu and on the start screen) brings it back in any browser. Files are checked before loading
and a damaged one never replaces the current farm.

## Public page

https://cdoherty21.github.io/Antivium/ serves the `gh-pages` branch, which holds a copy of `dist/`.
It does not update by itself: copy `dist/` there to publish a new version.

## Run offline

From this folder run `python3 -m http.server 8765 --bind 127.0.0.1 --directory dist`
on Raspberry Pi OS or Linux. On Windows use `py -m http.server 8765 --bind 127.0.0.1 --directory dist`.
Open **http://127.0.0.1:8765/** in Chromium or another modern browser. Keep the
terminal open while viewing. Use Chromium full screen for a desk display. Use
the same browser profile and local address each time so your local save is
available; the private hosted version's save remains on the hosted address.
This build has not been performance-tested on physical Raspberry Pi hardware.

## Colony pace

The colony runs at desk-display pace while its tab is visible and unpaused.
Watch for soil and seed trips first, then check back hours later for changes
to the nest. There is no catch-up or fast-forward. The view always shows the whole
farm: the nest fills that fixed map evenly over about four weeks, and new workers
hatch 8 days after an egg is laid. A day counter stays in the top right.
See [nest behavior](docs/nest-behavior.md) and the 5-second midday clips of
[day 1](media/antivium-day-01.mp4), [day 5](media/antivium-day-05.mp4), [day 15](media/antivium-day-15.mp4) and [day 30](media/antivium-day-30.mp4).

## Artwork

The start screen displays the approved PNG unchanged. Locally bundled SVG
files provide white-on-transparent and black-on-transparent (inverted)
versions, a wordmark crop, and a square app icon using only the original ant.
Run `node scripts/brand-assets.cjs` to regenerate these variants from the
approved file. The old internal save keys remain for compatibility.

Run `node --test tests/*.test.cjs` to verify the application.

## Physical habitat

[`hardware/`](hardware/README.md) has a double-sided desk enclosure for this app: two 10.1"
Raspberry Pi Touch Display 2 panels back to back in a white printed case, driven by one
Raspberry Pi 5. The rear screen mirrors the front so the colony looks like it is behind glass.
It includes blueprints (PDF/SVG), a wiring schematic, a Blender model, printable STLs and the
generators.

[`hardware/esp32-p4/`](hardware/esp32-p4/README.md) is a freestanding appliance version with no
Pi and no OS: two Waveshare ESP32-P4 10.1" boards back to back in a 50 mm slab, powered by one
USB-C cable, with its own schematic, blueprints, Blender model and stability estimate.

[`hardware/budget/`](hardware/budget/README.md) is the **under-$100 edition**. One ESP32-P4
module drives two bare 10.1" TTL panels. There is no touch and there are only two buttons: hold
POWER to turn it on or off, and poke and hold the recessed RESET for a new random farm. It saves
and resumes by itself, and every farm starts with 6 workers and a queen. Its firmware is in
[`firmware/`](firmware/README.md): a C port of this app that follows the same rules and
random numbers, with PC tests (`make -C firmware/host test`).

## Appliance mode (preview of the device in a browser)

Open `index.html?appliance` for the front face or `index.html?appliance&side=rear` for the
mirrored rear face. There is no menu and no controls. Hold **P** to act as the power button (2 s
on, 3 s off) and **R** to act as the recessed reset (5 s, new random farm).
