/* Reference clips: 5 real-time seconds of the device's own screen at midday on chosen days.
   clips SEED DAY > raw RGB24, 1024x600, 30 fps (see `make clips`). */
#include "../core/device.h"
#include <stdio.h>
#include <stdlib.h>
static int32_t lcg;
static double rnd(void *c) { (void)c; lcg = (int32_t)(1664525u * (uint32_t)lcg + 1013904223u); return (double)(uint32_t)lcg / 4294967296.0; }
int main(int argc, char **argv) {
    static farm_t A; static view_t v; static uint8_t frame[VIEW_W * VIEW_H], ground[VIEW_W * VIEW_H], rgb[PANEL_W * PANEL_H * 3];
    static uint16_t panel[PANEL_W * PANEL_H];
    lcg = argc > 1 ? atoi(argv[1]) : 7; int day = argc > 2 ? atoi(argv[2]) : 1;
    farm_new(&A, APP_WORKERS, rnd, 0); view_init(&v, frame, ground);
    for (long i = 0, n = (long)(day * 2 - 1) * 43200 * 20; i < n; i++) farm_step(&A, .05);
    for (int f = 0; f < 150; f++) {
        farm_step(&A, 1 / 30.0); view_update_camera(&v, &A); view_draw(&v, &A); panel_from_view(panel, &v.frame);
        for (int i = 0; i < PANEL_W * PANEL_H; i++) {
            uint16_t p = panel[i]; rgb[3 * i] = (uint8_t)((p >> 11) * 255 / 31); rgb[3 * i + 1] = (uint8_t)((p >> 5 & 63) * 255 / 63); rgb[3 * i + 2] = (uint8_t)((p & 31) * 255 / 31);
        }
        fwrite(rgb, 1, sizeof rgb, stdout);
    }
    return 0;
}
