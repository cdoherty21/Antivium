/* The whole ANTIVIUM appliance as one platform-independent loop. The ESP-IDF app (main/) and the host
 * test harness (host/) each supply a device_io_t and call device_tick() with the live button levels. */
#ifndef ANTIVIUM_DEVICE_H
#define ANTIVIUM_DEVICE_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "appliance.h"
#include "farm.h"
#include "render.h"

typedef struct {
    void *ctx;
    void (*panels_power)(void *ctx, bool on);                 /* panel rails in sequence (3V3P, bias, reset) */
    void (*backlight)(void *ctx, double level);               /* 0..1 both panels; the fades are done here */
    void (*present)(void *ctx, const uint16_t *panel, bool rear_mirrored);  /* show this frame; rear L/R pin level */
    bool (*store_write)(void *ctx, const uint8_t *rec, size_t len);         /* append one save record */
    size_t (*store_read_latest)(void *ctx, uint8_t *buf, size_t cap);       /* newest valid record, 0 = none */
    void (*store_erase)(void *ctx);                           /* the RESET button: forget every save */
    void (*set_on_flag)(void *ctx, bool on);                  /* "was on" survives power cuts (NVS) */
    void (*sleep)(void *ctx);                                 /* deep sleep until POWER is pressed */
    double (*random)(void *ctx);                              /* uniform [0,1): hardware RNG on the device */
} device_io_t;

typedef struct {
    device_io_t io;
    app_t app;
    farm_t *farm, *scratch;           /* two farm_t (PSRAM on the device) */
    view_t view;
    uint16_t *panel;                  /* PANEL_W x PANEL_H RGB565 to draw into */
    uint8_t *savebuf; size_t savecap; /* >= SAVE_MAX */
    uint32_t seq;
    int shown;                        /* scene last drawn into the panel buffer, -1 none */
    unsigned events;                  /* EV_* bits of the last tick, for tests and logs */
} device_t;

/* Buffers: frame/ground VIEW_W*VIEW_H bytes each, panel PANEL_W*PANEL_H*2 bytes, savebuf SAVE_MAX bytes. */
void device_init(device_t *d, device_io_t io, bool was_on, farm_t *farm, farm_t *scratch,
                 uint8_t *frame_px, uint8_t *ground_px, uint16_t *panel, uint8_t *savebuf, size_t savecap);
void device_tick(device_t *d, bool power, bool reset, double dt);

#endif
