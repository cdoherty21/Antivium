# ANTIVIUM

A black-and-white digital ant habitat. The entire application and its approved
artwork are in `dist/`; no CDN, online font, account, or API is needed for the
local build.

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
to the nest. There is no catch-up or fast-forward. See [nest behavior](docs/nest-behavior.md).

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
