/* Stamp-P4 pin map for the ANTIVIUM budget mainboard (see hardware/budget/design/params.py GPIO). */
#ifndef ANTIVIUM_BOARD_H
#define ANTIVIUM_BOARD_H
#include <stdbool.h>
#include <stdint.h>

#define PIN_SW_PWR     2     /* LP GPIO: power button to GND, 10k pull-up to the always-on 3V3; deep-sleep wake */
#define PIN_SW_RST     3     /* recessed reset button to GND, 10k pull-up */
#define PIN_D0         8     /* GPIO8..23 = RGB565 D0..D15 (B3-B7, G2-G7, R3-R7) into the 74LVC16244 buffers */
#define PIN_PCLK       26
#define PIN_DE         27
#define PIN_HSYNC      28
#define PIN_VSYNC      29
#define PIN_LR_REAR    30    /* rear panel L/R: 0 = mirrored scan (farm), 1 = normal (logo) */
#define PIN_PANEL_RST  31    /* both panels' RESET, active low */
#define PIN_EN_3V3P    32    /* SY8089 enable: panels' 3.3 V logic rail (100k pull-down) */
#define PIN_EN_BIAS    33    /* TPS65150 enable: AVDD / VGH / VGL (100k pull-down) */
#define PIN_BL_FRONT   41    /* TPS61169 CTRL, PWM dimming */
#define PIN_BL_REAR    49

/* F101T50-class 10.1" 1024x600 TTL panels, DE mode (MODE pin high). */
#define LCD_PCLK_HZ    45000000
#define LCD_HBP 160
#define LCD_HFP 160
#define LCD_HSW 20
#define LCD_VBP 23
#define LCD_VFP 12
#define LCD_VSW 3

void board_init(void);
bool board_power_pressed(void);
bool board_reset_pressed(void);
void board_panels_power(bool on);         /* full power-up / power-down sequence */
void board_backlight(double level);       /* 0..1, perceptual */
void board_rear_mirror(bool mirrored);
uint16_t *board_framebuffer(int i);       /* the RGB driver's two PSRAM frame buffers */
void board_show(uint16_t *fb);            /* flip to fb at the next vertical blank and wait for it */
void board_deep_sleep(void);              /* until the power button is pressed; never returns */
bool board_was_on(void);                  /* NVS flag */
void board_set_was_on(bool on);
#endif
