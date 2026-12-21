#include "device.h"
#include "save.h"
#include <string.h>

void device_init(device_t *d, device_io_t io, bool was_on, farm_t *farm, farm_t *scratch,
                 uint8_t *frame_px, uint8_t *ground_px, uint16_t *panel, uint8_t *savebuf, size_t savecap) {
    memset(d, 0, sizeof *d);
    d->io = io; d->farm = farm; d->scratch = scratch; d->panel = panel; d->savebuf = savebuf; d->savecap = savecap;
    d->shown = -1;
    farm_set_viewport(VIEW_W, VIEW_H);
    view_init(&d->view, frame_px, ground_px);
    app_init(&d->app, was_on);
}

static void new_farm(device_t *d) {
    farm_new(d->farm, APP_WORKERS, d->io.random, d->io.ctx);
    view_init(&d->view, d->view.frame.px, d->view.ground.px);
}

static void load_or_create(device_t *d) {
    size_t n = d->io.store_read_latest(d->io.ctx, d->savebuf, d->savecap);
    uint32_t seq = 0;
    if (n && save_check(d->savebuf, n, &seq) && save_unpack(d->farm, d->scratch, d->savebuf, n)) {
        d->seq = seq;
        view_init(&d->view, d->view.frame.px, d->view.ground.px);
    } else new_farm(d);
}

static void save(device_t *d) {
    size_t n = save_pack(d->farm, ++d->seq, d->savebuf, d->savecap);
    if (n) d->io.store_write(d->io.ctx, d->savebuf, n);
}

void device_tick(device_t *d, bool power, bool reset, double dt) {
    unsigned ev = app_step(&d->app, power, reset, dt);
    d->events = ev;
    if (ev & EV_WAKE) { d->io.panels_power(d->io.ctx, true); load_or_create(d); d->io.set_on_flag(d->io.ctx, true); d->shown = -1; }
    if (ev & EV_RESET) { d->io.store_erase(d->io.ctx); new_farm(d); save(d); d->shown = -1; }
    if (ev & EV_SAVE) save(d);
    if (ev & EV_SLEEP) {
        d->io.backlight(d->io.ctx, 0);
        d->io.set_on_flag(d->io.ctx, false);
        d->io.panels_power(d->io.ctx, false);
        d->shown = -1;
        d->io.sleep(d->io.ctx);              /* on the device this does not return */
        return;
    }
    const app_t *m = &d->app;
    if (m->scene == SCENE_FARM) {
        farm_advance(d->farm, dt);                      /* index.html: the colony runs only while it is on screen */
        view_update_camera(&d->view, d->farm);
        view_draw(&d->view, d->farm);
        panel_from_view(d->panel, &d->view.frame);
        panel_reset_bar(d->panel, m->bar);
        d->io.present(d->io.ctx, d->panel, true);       /* rear panel scans right-to-left: a true mirror image */
        d->shown = SCENE_FARM;
    } else if (m->scene == SCENE_LOGO && d->shown != SCENE_LOGO) {
        panel_logo(d->panel);
        d->io.present(d->io.ctx, d->panel, false);      /* logo reads correctly from both sides */
        d->shown = SCENE_LOGO;
    }
    d->io.backlight(d->io.ctx, m->scene == SCENE_DARK ? 0 : m->light);
}
