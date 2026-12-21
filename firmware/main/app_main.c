/* ANTIVIUM budget edition: two 10.1" panels, one ESP32-P4, two buttons, no touch, no OS.
 * Everything the appliance does is in core/device.c; this file wires it to the board. */
#include <string.h>
#include "board.h"
#include "device.h"
#include "save.h"
#include "storage.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "antivium";
static device_t dev;
static int back;                     /* which frame buffer the next frame is drawn into */

static void io_panels(void *c, bool on) { board_panels_power(on); }
static void io_light(void *c, double l) { board_backlight(l); }
static void io_present(void *c, const uint16_t *p, bool mirrored) {
    board_rear_mirror(mirrored);
    board_show((uint16_t *)p);
    back ^= 1; dev.panel = board_framebuffer(back);
}
static bool io_write(void *c, const uint8_t *r, size_t n) {
    int64_t t = esp_timer_get_time(); bool ok = storage_write(r, n);
    ESP_LOGI(TAG, "saved %u bytes in %lld ms%s", (unsigned)n, (esp_timer_get_time() - t) / 1000, ok ? "" : " (FAILED)");
    return ok;
}
static size_t io_read(void *c, uint8_t *b, size_t cap) { return storage_read_latest(b, cap); }
static void io_forget(void *c) { storage_forget(); }
static void io_flag(void *c, bool on) { board_set_was_on(on); }
static void io_sleep(void *c) { board_deep_sleep(); }
static double io_random(void *c) { return esp_random() / 4294967296.0; }

static void *psram(size_t n) {
    void *p = heap_caps_calloc(1, n, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!p) { ESP_LOGE(TAG, "out of PSRAM (%u)", (unsigned)n); abort(); }
    return p;
}

void app_main(void) {
    board_init();
    storage_init();
    device_io_t io = {NULL, io_panels, io_light, io_present, io_write, io_read, io_forget, io_flag, io_sleep, io_random};
    device_init(&dev, io, board_was_on(), psram(sizeof(farm_t)), psram(sizeof(farm_t)),
                heap_caps_malloc(VIEW_W * VIEW_H, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),   /* frame: hot, keep in SRAM */
                psram(VIEW_W * VIEW_H), board_framebuffer(0), psram(SAVE_MAX), SAVE_MAX);
    ESP_LOGI(TAG, "ready (%s)", dev.app.state == ST_OFF ? "off: hold POWER 2 s" : "was on: resuming");

    int64_t last = esp_timer_get_time(); double idle = 0;
    for (;;) {
        int64_t now = esp_timer_get_time();
        double dt = (now - last) / 1e6; last = now;
        if (dt > .25) dt = .25;                                   /* index.html frame(): same clamp */
        bool power = board_power_pressed(), reset = board_reset_pressed();
        device_tick(&dev, power, reset, dt);
        /* Plugged in while "off" with nobody pressing: go back to sleep rather than idling awake. */
        if (dev.app.state == ST_OFF && !power && dev.app.hold == 0) { if ((idle += dt) > .3) board_deep_sleep(); }
        else idle = 0;
        if (dev.app.scene != SCENE_FARM) vTaskDelay(pdMS_TO_TICKS(16));   /* farm frames are paced by the panels' vsync */
    }
}
