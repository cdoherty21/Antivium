/* ANTIVIUM renderer: draws the farm exactly the way dist/index.html draws its canvas, into an 8-bit grey
 * frame at the web app's logical resolution, then scales it to the 1024x600 panels as RGB565.
 * Portable C11; the caller owns every buffer. */
#ifndef ANTIVIUM_RENDER_H
#define ANTIVIUM_RENDER_H
#include <stdbool.h>
#include <stdint.h>
#include "farm.h"

#define PANEL_W 1024
#define PANEL_H 600
/* index.html size(): pixel = max(1.2, min(innerWidth/540, innerHeight/355)) -> 606 x 355 on a 1024x600 panel */
#define VIEW_W 606
#define VIEW_H 355

typedef struct { int w, h; uint8_t *px; } gray_t;          /* 0 = black, 255 = white */
typedef struct { double x, y, z; bool home; } cam_t;

typedef struct {
    gray_t frame, ground;              /* VIEW_W x VIEW_H each */
    cam_t cam;
    uint32_t ground_rev;               /* farm ground_rev the ground buffer was drawn for */
    double ground_key[4];              /* camera the ground buffer was drawn for */
    double fitted[3];                  /* bounds the camera was last fitted to */
    double T;                          /* wall-clock seconds, for nothing but the queen's antennae */
} view_t;

void view_init(view_t *v, uint8_t *frame_px, uint8_t *ground_px);
/* Appliance camera: Home until the tunnels outgrow it, then always "Overview" (fit the whole nest). */
void view_update_camera(view_t *v, const farm_t *A);
/* Draw the farm into v->frame. */
void view_draw(view_t *v, const farm_t *A);

/* Panel output (RGB565, PANEL_W x PANEL_H, row-major). */
void panel_from_view(uint16_t *panel, const gray_t *frame);        /* nearest-neighbour, like image-rendering:pixelated */
void panel_logo(uint16_t *panel);                                  /* white screen with the centred logo */
void panel_reset_bar(uint16_t *panel, double bar);                 /* bar 0..1: the RESET progress bar */
static inline uint16_t rgb565_gray(uint8_t g) { return (uint16_t)(((g >> 3) << 11) | ((g >> 2) << 5) | (g >> 3)); }

#endif
