/* ANTIVIUM appliance behaviour: the C twin of dist/appliance.js.
 * Two buttons (POWER hold 2 s on / 3 s off, RESET hold 5 s), boot logo, autosave, automatic weather. */
#ifndef ANTIVIUM_APPLIANCE_H
#define ANTIVIUM_APPLIANCE_H
#include <stdbool.h>
#include "farm.h"

#define APP_WORKERS      6        /* starting workers for every new farm */
#define APP_HOLD_ON      2.0      /* s: power held to turn on */
#define APP_HOLD_OFF     3.0      /* s: power held to turn off (screens fade while held) */
#define APP_RESET_SHOW   1.0      /* s: reset held before the progress bar appears */
#define APP_RESET_HOLD   5.0      /* s: reset held to wipe the farm */
#define APP_LOGO         2.5      /* s: logo on every boot */
#define APP_FADE         0.6      /* s: each dip to dark between scenes */
#define APP_AUTOSAVE     60.0     /* s: between automatic saves */

typedef enum { ST_OFF = 0, ST_LOGO, ST_FARM } app_state_t;
typedef enum { SCENE_DARK = 0, SCENE_LOGO, SCENE_FARM } app_scene_t;
enum { EV_WAKE = 1, EV_SLEEP = 2, EV_SAVE = 4, EV_RESET = 8, EV_ENTER_FARM = 16 };

typedef struct {
    app_state_t state; app_scene_t scene;
    double t, hold, reset_hold, since_save, light, bar;   /* bar < 0: hidden */
    bool wait_power, wait_reset, booted;
} app_t;

void app_init(app_t *m, bool was_on);
/* Advance by dt seconds with the current button levels; returns an EV_* bit set.
 * When EV_SAVE and EV_SLEEP arrive together, save first. */
unsigned app_step(app_t *m, bool power, bool reset, double dt);

/* Automatic food and rain from the farm's own seed (called by farm_step). */
int farm_nature(farm_t *A);   /* returns 1 = seeds dropped, 2 = rain started, 3 = both */

#endif
