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

## Menu

A faint ☰ icon in the top-right corner opens a full-screen menu with two
pages, **Settings** (live colony stats, the Pi saver frame-rate switch, save
and start menu) and **Controls** (zoom, Overview, Home, Feed, Rain, Heat mat,
Pause, and hiding the icon itself). Press Escape or ✕ to close it.

## Colony pace

The colony runs at desk-display pace while its tab is visible and unpaused.
Watch for soil and seed trips first, then check back hours later for changes
to the nest. There is no catch-up or fast-forward. See [nest behavior](docs/nest-behavior.md).

## A month-long arc

A new colony starts with 10 workers (choose 1–10 on the start screen). The
whole arc takes about a month of running time, with the biggest changes in
the first days:

- **Digging** is brisk at first and eases off: the pause after each finished
  branch grows with colony age (up to a day). Roughly a quarter of the nest is
  dug on day 1 and most of it in the first two weeks; it completes around
  weeks 3–5.
- **Population** grows in brood waves about every 6 days (egg, larva and pupa
  take 1.5, 1.7 and 1.3 days at 24 °C). Nurses can tend more brood as the
  workforce grows, so a colony goes from 10 to about 300 workers in a month.
- **Foraging** trips leave by day: foragers climb out, walk off either edge of
  the screen and return minutes later with seeds, insect bits (fed to the
  larvae) or plant matter. Good hauls strengthen the entrance trail and send
  more foragers out.
- **Population cap**: up to 300 workers, lower if this device strains. The
  game watches its own frame time and the queen stops adding workers when a
  frame's work passes about 55% of its budget.

## A finished nest

Tunnels grow only inside the soil visible on the Home view of the screen the
colony runs on. When no new branch fits, the nest is complete and stops
expanding; Settings shows it as "complete". A finished colony keeps living:
foraging, brood care, undertaking, occasional rain showers that cave in a
tunnel end for workers to re-dig, and slow widening of rooms where the soil
allows. Each colony's seed gives it its own layout and its own lean toward
broad or deep. Older saves that already spread past Home keep their tunnels
but grow no further out.

## Saving and backups

The colony saves every three minutes and whenever the page is hidden or
closed, to spare Raspberry Pi SD cards. Settings > Backup exports the colony
as a JSON file and imports one back.

## Biology

Workers eat, age and die; the living carry the dead to a refuse pile on the
surface. Seeds blow in on their own, and foragers fetch them by day, recruiting
nestmates along a fading trail. Soil temperature follows this device's clock,
and the optional heat mat speeds brood development. Unfed colonies go hungry,
stop raising larvae, and lose workers. See [nest behavior](docs/nest-behavior.md#biology).

## Raspberry Pi

Ant poses are drawn once and reused, the soil texture is cached, and the
default Pi saver mode caps drawing at 30 fps. Because the nest stops growing,
planning, drawing and saving costs stay bounded however long it runs. On a desktop CPU a frame with 80
workers fell from about 11 ms to about 0.5 ms. Brand variants are small cropped
PNGs (≈230 KB total, down from 1.07 MB). Physical Pi hardware is still untested.

## Artwork

The start screen displays the approved PNG unchanged. Locally bundled PNG
crops of those exact pixels provide white-on-transparent and
black-on-transparent versions, a wordmark, and a square app icon using only
the original ant.
Run `node scripts/brand-assets.cjs` to regenerate these variants from the
approved file. The old internal save keys remain for compatibility.

Run `node --test tests/*.test.cjs` to verify the application.
