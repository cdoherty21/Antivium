#include "appliance.h"
#include <math.h>

#define EPS 1e-6
static double clampd(double v, double a, double b) { return v < a ? a : v > b ? b : v; }

void app_init(app_t *m, bool was_on) {
    *m = (app_t){0};
    m->state = was_on ? ST_LOGO : ST_OFF;
    m->scene = was_on ? SCENE_LOGO : SCENE_DARK;
    m->light = was_on ? 1 : 0;
    m->bar = -1;
    m->booted = was_on;
}

unsigned app_step(app_t *m, bool power, bool reset, double dt) {
    unsigned ev = 0;
    if (!power) m->wait_power = false;
    if (!reset) m->wait_reset = false;
    bool press_power = power && !m->wait_power, press_reset = reset && !m->wait_reset;
    if (m->booted) { m->booted = false; ev |= EV_WAKE; }
    switch (m->state) {
    case ST_OFF:
        m->scene = SCENE_DARK; m->light = 0; m->bar = -1;
        if (press_power) {
            m->hold += dt;
            if (m->hold >= APP_HOLD_ON - EPS) {
                m->hold = 0; m->wait_power = true; m->state = ST_LOGO; m->t = 0; m->scene = SCENE_LOGO; ev |= EV_WAKE;
            }
        } else if (m->hold > 0) { m->hold = 0; ev |= EV_SLEEP; }     /* short press: back to deep sleep */
        break;
    case ST_LOGO: {
        m->t += dt; m->bar = -1;
        double end = APP_LOGO, f = APP_FADE / 2;
        if (m->t < end) { m->scene = SCENE_LOGO; m->light = clampd(m->t / f, 0, 1); }
        else if (m->t < end + f) { m->scene = SCENE_LOGO; m->light = clampd(1 - (m->t - end) / f, 0, 1); }
        else if (m->t < end + 2 * f) {
            if (m->scene != SCENE_FARM) ev |= EV_ENTER_FARM;
            m->scene = SCENE_FARM; m->light = clampd((m->t - end - f) / f, 0, 1);
        } else { m->state = ST_FARM; m->scene = SCENE_FARM; m->light = 1; m->since_save = 0; }
        break;
    }
    case ST_FARM:
        m->since_save += dt;
        if (press_power) {
            m->hold += dt; m->reset_hold = 0; m->bar = -1;
            m->light = clampd(1 - m->hold / APP_HOLD_OFF, 0, 1);
            if (m->hold >= APP_HOLD_OFF - EPS) {
                m->hold = 0; m->wait_power = true; m->state = ST_OFF; m->scene = SCENE_DARK; m->light = 0;
                return ev | EV_SAVE | EV_SLEEP;
            }
        } else {
            m->hold = 0; m->light = 1;
            if (press_reset) {
                m->reset_hold += dt;
                m->bar = m->reset_hold < APP_RESET_SHOW ? -1 :
                         clampd((m->reset_hold - APP_RESET_SHOW) / (APP_RESET_HOLD - APP_RESET_SHOW), 0, 1);
                if (m->reset_hold >= APP_RESET_HOLD - EPS) {
                    m->reset_hold = 0; m->bar = -1; m->wait_reset = true;
                    m->state = ST_LOGO; m->t = 0; m->scene = SCENE_LOGO; m->light = 0;
                    return ev | EV_RESET;
                }
            } else { m->reset_hold = 0; m->bar = -1; }
        }
        if (m->since_save >= APP_AUTOSAVE - EPS) { m->since_save = 0; ev |= EV_SAVE; }
        break;
    }
    return ev;
}

/* ------------------------------------------------------------------ weather (dist/appliance.js nature) */
static double nature_random(farm_t *A) {
    if (!A->nature_rng_set) { A->nature_rng = A->seed ^ 0x1b873593; A->nature_rng_set = true; }
    int32_t z = A->nature_rng = (int32_t)((uint32_t)A->nature_rng + 0x6d2b79f5u);
    z = (int32_t)((uint32_t)(z ^ (int32_t)((uint32_t)z >> 15)) * (uint32_t)(z | 1));
    z ^= (int32_t)((uint32_t)z + (uint32_t)(z ^ (int32_t)((uint32_t)z >> 7)) * (uint32_t)(z | 61));
    return (double)((uint32_t)(z ^ (int32_t)((uint32_t)z >> 14))) / 4294967296.0;
}
static double between(farm_t *A, double lo, double hi) { return lo + (hi - lo) * nature_random(A); }

int farm_nature(farm_t *A) {
    if (!isfinite(A->next_seeds)) A->next_seeds = A->time + between(A, 20 * 60, 40 * 60);
    if (!isfinite(A->next_rain)) A->next_rain = A->time + between(A, 3600, 3 * 3600);
    int ev = 0;
    if (A->time >= A->next_seeds) {
        int add = (int)lround(between(A, 5, 10));
        A->food = A->food + add > 50 ? 50 : A->food + add;
        A->next_seeds = A->time + between(A, 2 * 3600, 6 * 3600); ev |= 1;
    }
    if (A->time >= A->next_rain) {
        double len = between(A, 120, 300);
        if (len > A->rain) A->rain = len;
        A->next_rain = A->time + between(A, 6 * 3600, 18 * 3600); ev |= 2;
    }
    return ev;
}
