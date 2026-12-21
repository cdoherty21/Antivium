/* Board support for the ANTIVIUM budget mainboard: one ESP32-P4 RGB bus fanned out to both panels. */
#include "board.h"
#include <math.h>
#include "driver/gpio.h"
#include "driver/ledc.h"
#include "driver/rtc_io.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_panel_rgb.h"
#include "esp_log.h"
#include "esp_sleep.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "nvs.h"
#include "nvs_flash.h"

static const char *TAG = "board";
static esp_lcd_panel_handle_t panel;
static SemaphoreHandle_t vsync;
static void *fbs[2];
static bool mirrored = false;

static bool IRAM_ATTR on_vsync(esp_lcd_panel_handle_t p, const esp_lcd_rgb_panel_event_data_t *e, void *ctx) {
    BaseType_t woken = pdFALSE;
    xSemaphoreGiveFromISR(vsync, &woken);
    return woken == pdTRUE;
}

static void out(int pin, int level) {
    gpio_config_t c = {.pin_bit_mask = 1ULL << pin, .mode = GPIO_MODE_OUTPUT};
    gpio_config(&c); gpio_set_level(pin, level);
}

void board_init(void) {
    /* Rails off and panels held in reset until something is shown. */
    out(PIN_PANEL_RST, 0); out(PIN_EN_BIAS, 0); out(PIN_EN_3V3P, 0); out(PIN_LR_REAR, 1);
    gpio_config_t in = {.pin_bit_mask = (1ULL << PIN_SW_PWR) | (1ULL << PIN_SW_RST), .mode = GPIO_MODE_INPUT, .pull_up_en = GPIO_PULLUP_ENABLE};
    if (rtc_gpio_is_valid_gpio(PIN_SW_PWR)) rtc_gpio_deinit(PIN_SW_PWR);   /* back from deep sleep: hand the pin to the digital matrix */
    gpio_config(&in);

    ledc_timer_config_t t = {.speed_mode = LEDC_LOW_SPEED_MODE, .duty_resolution = LEDC_TIMER_10_BIT, .timer_num = LEDC_TIMER_0,
                             .freq_hz = 20000, .clk_cfg = LEDC_AUTO_CLK};
    ESP_ERROR_CHECK(ledc_timer_config(&t));
    for (int i = 0; i < 2; i++) {
        ledc_channel_config_t ch = {.gpio_num = i ? PIN_BL_REAR : PIN_BL_FRONT, .speed_mode = LEDC_LOW_SPEED_MODE,
                                    .channel = i ? LEDC_CHANNEL_1 : LEDC_CHANNEL_0, .timer_sel = LEDC_TIMER_0, .duty = 0};
        ESP_ERROR_CHECK(ledc_channel_config(&ch));
    }

    esp_lcd_rgb_panel_config_t cfg = {
        .clk_src = LCD_CLK_SRC_DEFAULT,
        .timings = {
            .pclk_hz = LCD_PCLK_HZ, .h_res = 1024, .v_res = 600,
            .hsync_pulse_width = LCD_HSW, .hsync_back_porch = LCD_HBP, .hsync_front_porch = LCD_HFP,
            .vsync_pulse_width = LCD_VSW, .vsync_back_porch = LCD_VBP, .vsync_front_porch = LCD_VFP,
            .flags = {.pclk_active_neg = 1},   /* panel latches on the rising edge: change data on the falling one */
        },
        .data_width = 16,
        .bits_per_pixel = 16,
        .num_fbs = 2,
        .bounce_buffer_size_px = 1024 * 10,    /* SRAM bounce buffers keep the bus fed during flash writes */
        .dma_burst_size = 64,
        .hsync_gpio_num = PIN_HSYNC, .vsync_gpio_num = PIN_VSYNC, .de_gpio_num = PIN_DE, .pclk_gpio_num = PIN_PCLK,
        .disp_gpio_num = -1,
        .flags = {.fb_in_psram = 1},
    };
    for (int i = 0; i < 16; i++) cfg.data_gpio_nums[i] = PIN_D0 + i;
    ESP_ERROR_CHECK(esp_lcd_new_rgb_panel(&cfg, &panel));
    vsync = xSemaphoreCreateBinary();
    esp_lcd_rgb_panel_event_callbacks_t cb = {.on_vsync = on_vsync};
    ESP_ERROR_CHECK(esp_lcd_rgb_panel_register_event_callbacks(panel, &cb, NULL));
    ESP_ERROR_CHECK(esp_lcd_panel_reset(panel));
    ESP_ERROR_CHECK(esp_lcd_panel_init(panel));
    ESP_ERROR_CHECK(esp_lcd_rgb_panel_get_frame_buffer(panel, 2, &fbs[0], &fbs[1]));
    ESP_LOGI(TAG, "RGB bus up: 1024x600 RGB565, two frame buffers in PSRAM");
}

bool board_power_pressed(void) { return gpio_get_level(PIN_SW_PWR) == 0; }
bool board_reset_pressed(void) { return gpio_get_level(PIN_SW_RST) == 0; }

void board_panels_power(bool on) {
    if (on) {
        gpio_set_level(PIN_PANEL_RST, 0);
        gpio_set_level(PIN_EN_3V3P, 1);    vTaskDelay(pdMS_TO_TICKS(10));   /* logic and the 74LVC16244 buffers */
        gpio_set_level(PIN_EN_BIAS, 1);    vTaskDelay(pdMS_TO_TICKS(30));   /* TPS65150: AVDD, then VGL, then VGH */
        gpio_set_level(PIN_PANEL_RST, 1);  vTaskDelay(pdMS_TO_TICKS(20));
    } else {
        board_backlight(0);                vTaskDelay(pdMS_TO_TICKS(20));
        gpio_set_level(PIN_PANEL_RST, 0);
        gpio_set_level(PIN_EN_BIAS, 0);    vTaskDelay(pdMS_TO_TICKS(20));
        gpio_set_level(PIN_EN_3V3P, 0);
    }
}

void board_backlight(double level) {
    level = level < 0 ? 0 : level > 1 ? 1 : level;
    uint32_t duty = (uint32_t)lround(pow(level, 2.2) * 1023);   /* the web app fades a black overlay: match it perceptually */
    for (int ch = 0; ch < 2; ch++) { ledc_set_duty(LEDC_LOW_SPEED_MODE, ch, duty); ledc_update_duty(LEDC_LOW_SPEED_MODE, ch); }
}

void board_rear_mirror(bool m) {
    if (m == mirrored) return;
    mirrored = m;
    gpio_set_level(PIN_LR_REAR, m ? 0 : 1);   /* scenes only change while the screens are dark, so no torn frame shows */
}

uint16_t *board_framebuffer(int i) { return fbs[i & 1]; }

void board_show(uint16_t *fb) {
    xSemaphoreTake(vsync, 0);
    ESP_ERROR_CHECK(esp_lcd_panel_draw_bitmap(panel, 0, 0, 1024, 600, fb));   /* one of our frame buffers: a flip, not a copy */
    xSemaphoreTake(vsync, pdMS_TO_TICKS(100));
}

void board_deep_sleep(void) {
    board_backlight(0);
    while (board_power_pressed()) vTaskDelay(pdMS_TO_TICKS(10));    /* the hold that turned it off must not wake it */
    vTaskDelay(pdMS_TO_TICKS(50));
    ESP_ERROR_CHECK(esp_sleep_enable_ext1_wakeup_io(1ULL << PIN_SW_PWR, ESP_EXT1_WAKEUP_ANY_LOW));
    rtc_gpio_pullup_en(PIN_SW_PWR); rtc_gpio_pulldown_dis(PIN_SW_PWR);
    ESP_LOGI(TAG, "off: deep sleep until POWER");
    esp_deep_sleep_start();
}

static nvs_handle_t nvs(void) {
    static nvs_handle_t h; static bool open;
    if (!open) {
        esp_err_t e = nvs_flash_init();
        if (e == ESP_ERR_NVS_NO_FREE_PAGES || e == ESP_ERR_NVS_NEW_VERSION_FOUND) { nvs_flash_erase(); e = nvs_flash_init(); }
        ESP_ERROR_CHECK(e);
        ESP_ERROR_CHECK(nvs_open("antivium", NVS_READWRITE, &h));
        open = true;
    }
    return h;
}
bool board_was_on(void) { uint8_t v = 0; nvs_get_u8(nvs(), "on", &v); return v == 1; }
void board_set_was_on(bool on) { nvs_set_u8(nvs(), "on", on ? 1 : 0); nvs_commit(nvs()); }
