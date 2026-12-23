/* Host harness for the ANTIVIUM firmware core: runs the real appliance loop on a PC.
 *   antivium-host test                 self-checks: buttons, save/load, reset, corruption
 *   antivium-host frames SEED H,H.. DIR  render the panel image at those farm ages (PPM)
 *   antivium-host bench                time the per-frame work */
#define _POSIX_C_SOURCE 200809L
#include "../core/device.h"
#include "../core/save.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>

/* ------------------------------------------------------------------ fake hardware */
typedef struct {
    int32_t lcg;
    uint8_t *store; size_t store_len; int writes, erases;
    bool on_flag, panels, slept, mirrored; double light; int presents;
    const uint16_t *last;
} host_t;
static double h_random(void *c) { host_t *h = c; h->lcg = (int32_t)(1664525u * (uint32_t)h->lcg + 1013904223u); return (double)(uint32_t)h->lcg / 4294967296.0; }
static void h_power(void *c, bool on) { ((host_t *)c)->panels = on; }
static void h_light(void *c, double l) { ((host_t *)c)->light = l; }
static void h_present(void *c, const uint16_t *p, bool m) { host_t *h = c; h->last = p; h->mirrored = m; h->presents++; }
static bool h_write(void *c, const uint8_t *r, size_t n) { host_t *h = c; free(h->store); h->store = malloc(n); memcpy(h->store, r, n); h->store_len = n; h->writes++; return true; }
static size_t h_read(void *c, uint8_t *b, size_t cap) { host_t *h = c; if (!h->store || h->store_len > cap) return 0; memcpy(b, h->store, h->store_len); return h->store_len; }
static void h_erase(void *c) { host_t *h = c; free(h->store); h->store = 0; h->store_len = 0; h->erases++; }
static void h_flag(void *c, bool on) { ((host_t *)c)->on_flag = on; }
static void h_sleep(void *c) { ((host_t *)c)->slept = true; }

static farm_t FARM, SCRATCH, OTHER;
static uint8_t FRAME[VIEW_W * VIEW_H], GROUND[VIEW_W * VIEW_H];
static uint16_t PANEL[PANEL_W * PANEL_H];
static uint8_t SAVEBUF[SAVE_MAX], SAVEBUF2[SAVE_MAX];

static device_io_t io_for(host_t *h) {
    return (device_io_t){h, h_power, h_light, h_present, h_write, h_read, h_erase, h_flag, h_sleep, h_random};
}
static void boot(device_t *d, host_t *h, bool was_on) {
    h->slept = false;
    device_init(d, io_for(h), was_on, &FARM, &SCRATCH, FRAME, GROUND, PANEL, SAVEBUF, sizeof SAVEBUF);
}
static void run(device_t *d, bool power, bool reset, double seconds) {
    for (double t = 0; t < seconds - 1e-9; t += 1.0 / 30) device_tick(d, power, reset, 1.0 / 30);
}
static void write_ppm(const char *path, const uint16_t *p) {
    FILE *f = fopen(path, "wb"); if (!f) { perror(path); exit(1); }
    fprintf(f, "P6\n%d %d\n255\n", PANEL_W, PANEL_H);
    for (int i = 0; i < PANEL_W * PANEL_H; i++) {
        uint16_t v = p[i]; uint8_t rgb[3] = {(uint8_t)((v >> 11) * 255 / 31), (uint8_t)(((v >> 5) & 63) * 255 / 63), (uint8_t)((v & 31) * 255 / 31)};
        fwrite(rgb, 1, 3, f);
    }
    fclose(f);
}

/* ------------------------------------------------------------------ self-checks */
static int failures;
#define CHECK(cond, ...) do { if (cond) printf("  ok   " __VA_ARGS__); else { printf("  FAIL " __VA_ARGS__); failures++; } printf("\n"); } while (0)

static int test(void) {
    host_t h = {.lcg = 7}; device_t d;
    printf("power button\n");
    boot(&d, &h, false);
    run(&d, true, false, 0.5); run(&d, false, false, 0.2);
    CHECK(h.slept && !h.panels, "a short press goes straight back to sleep");
    boot(&d, &h, false);
    run(&d, true, false, 2.1);
    CHECK(h.panels && h.on_flag && d.app.state == ST_LOGO, "holding 2 s powers the panels and shows the logo");
    CHECK(h.presents == 1 && !h.mirrored && PANEL[0] == 0xffff, "logo frame is white and not mirrored");
    run(&d, true, false, 3.2);
    CHECK(d.app.state == ST_FARM && h.mirrored, "the farm starts on its own; rear panel mirrored");
    CHECK(FARM.nants == APP_WORKERS && FARM.seed > 0, "new farm: %d workers + queen, seed %d", FARM.nants, FARM.seed);
    run(&d, false, false, 121);
    CHECK(h.writes == 2, "autosaves every 60 s (%d saves in 2 min)", h.writes);
    int32_t seed = FARM.seed; double age = FARM.time;
    run(&d, true, false, 1.5);
    CHECK(fabs(h.light - .5) < .05 && !h.slept, "holding power dims the screens (light %.2f)", h.light);
    run(&d, false, false, 0.5);
    CHECK(h.light == 1 && !h.slept, "letting go early cancels");
    run(&d, true, false, 3.1);
    CHECK(h.slept && !h.on_flag && !h.panels && h.writes == 3, "holding 3 s saves, powers down, sleeps");

    printf("load\n");
    boot(&d, &h, false); run(&d, true, false, 2.1);
    CHECK(FARM.seed == seed && fabs(FARM.time - age) < 10, "waking restores the same farm (seed %d, %.0f s old, saved at %.0f s)", FARM.seed, FARM.time, age);
    boot(&d, &h, true); device_tick(&d, false, false, 1.0 / 30);
    CHECK(d.app.state == ST_LOGO && FARM.seed == seed, "after a power cut it boots straight back to the logo and the farm");

    printf("reset button\n");
    run(&d, false, false, 4); run(&d, false, true, 3);
    CHECK(d.app.bar > .45 && d.app.bar < .55 && FARM.seed == seed, "holding reset shows the bar (%.2f), farm untouched", d.app.bar);
    run(&d, false, false, .2);
    CHECK(d.app.bar < 0 && FARM.seed == seed, "letting go early cancels");
    run(&d, false, true, 5.1);
    CHECK(FARM.seed != seed && FARM.time < 1 && h.erases == 1 && d.app.state == ST_LOGO, "holding 5 s starts a brand-new random farm (seed %d)", FARM.seed);
    run(&d, false, true, 6);
    CHECK(d.app.state == ST_FARM && h.erases == 1, "the still-held button does not reset again");

    printf("save format\n");
    farm_new(&FARM, APP_WORKERS, h_random, &h);
    farm_advance(&FARM, 72 * 3600.0);
    size_t n = save_pack(&FARM, 41, SAVEBUF, sizeof SAVEBUF); uint32_t seq = 0;
    CHECK(n > 0 && save_check(SAVEBUF, n, &seq) && seq == 41, "a 3-day farm packs to %zu bytes (%d nodes)", n, FARM.nnodes);
    CHECK(save_unpack(&OTHER, &SCRATCH, SAVEBUF, n), "and unpacks");
    farm_advance(&FARM, 6 * 3600.0); farm_advance(&OTHER, 6 * 3600.0);
    size_t a = save_pack(&FARM, 1, SAVEBUF, sizeof SAVEBUF), b = save_pack(&OTHER, 1, SAVEBUF2, sizeof SAVEBUF2);
    CHECK(a == b && !memcmp(SAVEBUF, SAVEBUF2, a), "the loaded farm carries on exactly like the original (6 h later)");
    int bad = 0;
    for (size_t k = SAVE_HEADER; k < a; k += a / 97 + 1) { SAVEBUF[k] ^= 0x10; bad += !save_unpack(&OTHER, &SCRATCH, SAVEBUF, a); SAVEBUF[k] ^= 0x10; }
    CHECK(bad == (int)((a - SAVE_HEADER + a / 97) / (a / 97 + 1)), "every damaged copy is rejected (%d)", bad);
    CHECK(!save_unpack(&OTHER, &SCRATCH, SAVEBUF, a - 1), "a truncated copy is rejected");
    farm_new(&FARM, APP_WORKERS, h_random, &h); farm_advance(&FARM, 30 * 86400.0);
    n = save_pack(&FARM, 2, SAVEBUF, sizeof SAVEBUF);
    CHECK(n > 0, "a month-old farm: %zu bytes, %d nodes, %d ants, %d eggs", n, FARM.nnodes, FARM.nants, FARM.neggs);
    CHECK(save_unpack(&OTHER, &SCRATCH, SAVEBUF, n), "and it loads again");
    printf("fixed map\n");
    int outside = 0;
    for (int i = 0; i < FARM.nnodes; i++) {
        const node_t *p = &FARM.map[i]; if (p->kind == K_FILLED) continue;
        double x = p->x * FARM_W, y = FARM_GROUND + p->y * FARM_DEEP, r = p->r ? p->r : 7;
        outside += x - r < FARM_MAP_LEFT || x + r > FARM_MAP_RIGHT || y + r > FARM_MAP_BOTTOM;
    }
    CHECK(!outside, "after a month every tunnel is inside the %.0f x %.0f map", FARM_MAP_W, FARM_MAP_H);
    int cells = 0, near = 0;     /* 50-unit soil cells with a tunnel or chamber within 45 units */
    for (double cx = FARM_MAP_LEFT + 25; cx < FARM_MAP_RIGHT; cx += 50)
        for (double cy = FARM_GROUND + 25; cy < FARM_MAP_BOTTOM; cy += 50) {
            cells++;
            for (int i = 0; i < FARM.nnodes; i++) {
                const node_t *p = &FARM.map[i]; if (p->kind == K_FILLED) continue;
                if (hypot(p->x * FARM_W - cx, FARM_GROUND + p->y * FARM_DEEP - cy) - (p->r ? p->r : 7) < 45) { near++; break; }
            }
        }
    CHECK(near >= cells * 9 / 10, "and it is evenly dug: %d of %d soil cells have a tunnel nearby", near, cells);
    { view_t v; view_init(&v, FRAME, GROUND); cam_t home = v.cam; view_update_camera(&v, &FARM);
      CHECK(!memcmp(&home, &v.cam, sizeof home) && fabs(v.cam.z - FARM_MAP_ZOOM) < 1e-12,
            "the camera never moves: whole map at zoom %.2f", v.cam.z); }
    farm_advance(&FARM, 1);
    { view_t v; view_init(&v, FRAME, GROUND); view_update_camera(&v, &FARM); view_draw(&v, &FARM); int black = 0;
      for (int y = 12; y < 26; y++) for (int x = VIEW_W - 14 - 70; x < VIEW_W - 14; x++) black += FRAME[y * VIEW_W + x] == 0;
      CHECK(farm_day(&FARM) == 31 && black > 150, "the day counter is in the top right (day %d after 30 full days)", farm_day(&FARM)); }
    printf("a full nest keeps changing\n");
    int refilled = 0, stage = FARM.colony.stage, was = FARM.colony.fill_node, stuck = 0; bool resumed = false;
    for (long i = 0; i < 2 * 1728000; i++) {
        farm_step(&FARM, .05); int f = FARM.colony.fill_node;
        if (f != was && was >= 0) refilled++;
        if (f >= 0 && FARM.colony.fill_left == 2 && !resumed) {      /* power cut in the middle of a refill */
            size_t m = save_pack(&FARM, 3, SAVEBUF, sizeof SAVEBUF);
            resumed = save_unpack(&OTHER, &SCRATCH, SAVEBUF, m) && OTHER.colony.fill_node == f && OTHER.colony.fill_left == 2;
        }
        was = f;
    }
    int filled = 0;
    for (int i = 0; i < FARM.nnodes; i++) { const node_t *p = &FARM.map[i]; filled += p->kind == K_FILLED; stuck += p->parent >= 0 && FARM.map[p->parent].kind == K_FILLED; }
    for (int k = 0; k < FARM.nants; k++) stuck += FARM.ants[k].node >= 0 && FARM.map[FARM.ants[k].node].kind == K_FILLED;
    CHECK(refilled > 5 && FARM.colony.stage - stage > 5, "days 31-32: %d spots refilled, %d new digs", refilled, FARM.colony.stage - stage);
    CHECK(!stuck && FARM.nnodes - filled > 400, "nothing is cut off and the nest stays full (%d spots open)", FARM.nnodes - filled);
    CHECK(resumed, "a save in the middle of a refill carries on");
    printf("opening\n");
    farm_new(&FARM, APP_WORKERS, h_random, &h);
    int l = 0, r = 0, diggers = 0; long bunched = 0, steps = 36000; bool dug[MAX_ANTS] = {0};
    for (int k = 0; k < FARM.nants; k++) { double d = (FARM.ants[k].x - FARM.roots[0]) * FARM_W; l += d < -20; r += d > 20; }
    CHECK(l == 3 && r == 3, "the ants start spread out on both sides of the entrance");
    for (long i = 0; i < steps; i++) {
        farm_step(&FARM, .05); int near_door = 0;
        for (int k = 0; k < FARM.nants; k++) {
            const ant_t *u = &FARM.ants[k]; if (u->job.type == J_DIG) dug[k] = true;
            near_door += u->y == 0 && fabs(u->x - FARM.roots[0]) * FARM_W < 12;
        }
        bunched += near_door >= 3;
    }
    for (int k = 0; k < FARM.nants; k++) diggers += dug[k];
    CHECK(diggers >= 3 && bunched * 10 < steps, "they pace the surface and take turns: %d diggers in 30 min, bunched %.1f%% of the time", diggers, 100.0 * bunched / steps);
    printf(failures ? "%d FAILED\n" : "all passed\n", failures);
    return failures ? 1 : 0;
}

/* ------------------------------------------------------------------ frames */
static int frames(int seed, char *hours, const char *dir) {
    host_t h = {.lcg = seed};
    farm_new(&FARM, APP_WORKERS, h_random, &h);
    view_t v; view_init(&v, FRAME, GROUND);
    double t = 0;
    for (char *tok = strtok(hours, ","); tok; tok = strtok(0, ",")) {
        double hr = atof(tok); long steps = lround((hr * 3600 - t) / .05);
        for (long i = 0; i < steps; i++) farm_step(&FARM, .05);
        t = hr * 3600;
        view_update_camera(&v, &FARM); view_draw(&v, &FARM); panel_from_view(PANEL, &v.frame);
        char path[512]; snprintf(path, sizeof path, "%s/farm-%s-%sh.ppm", dir, seed == 7 ? "s7" : "sx", tok); write_ppm(path, PANEL);
        printf("%s  nodes %d  zoom %.3f\n", path, FARM.nnodes, v.cam.z);
    }
    panel_logo(PANEL); { char path[512]; snprintf(path, sizeof path, "%s/logo.ppm", dir); write_ppm(path, PANEL); }
    panel_reset_bar(PANEL, .6); { char path[512]; snprintf(path, sizeof path, "%s/logo-bar.ppm", dir); write_ppm(path, PANEL); }
    return 0;
}

static double now(void) { struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); return ts.tv_sec + ts.tv_nsec * 1e-9; }
static int bench(void) {
    host_t h = {.lcg = 7};
    farm_new(&FARM, APP_WORKERS, h_random, &h);
    farm_advance(&FARM, 40 * 86400.0);
    view_t v; view_init(&v, FRAME, GROUND); view_update_camera(&v, &FARM);
    double t0 = now(); view_draw(&v, &FARM); double g = now() - t0;
    t0 = now(); int n = 200;
    for (int i = 0; i < n; i++) { farm_step(&FARM, 1.0 / 30); FARM.ground_rev = v.ground_rev; view_draw(&v, &FARM); panel_from_view(PANEL, &v.frame); }
    double f = (now() - t0) / n;
    printf("40-day farm: %d nodes, %d ants. ground redraw %.2f ms, frame (sim+ants+scale) %.2f ms on this PC\n", FARM.nnodes, FARM.nants, g * 1e3, f * 1e3);
    return 0;
}

int main(int argc, char **argv) {
    if (argc > 1 && !strcmp(argv[1], "test")) return test();
    if (argc > 4 && !strcmp(argv[1], "frames")) return frames(atoi(argv[2]), argv[3], argv[4]);
    if (argc > 1 && !strcmp(argv[1], "bench")) return bench();
    fprintf(stderr, "usage: %s test | frames SEED H1,H2,... DIR | bench\n", argv[0]);
    return 2;
}
