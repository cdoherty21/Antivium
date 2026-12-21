#define _POSIX_C_SOURCE 200809L
/* Host check: run the C colony with the same creation randomness as tests' headless web app and print
 * the same summary lines, so the two can be diffed. Usage: simdump SEED H1,H2,... */
#include "../core/farm.h"
#include "../core/appliance.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

static int32_t lcg;
static double lcg_random(void *ctx) { (void)ctx; lcg = (int32_t)(1664525u * (uint32_t)lcg + 1013904223u); return (double)(uint32_t)lcg / 4294967296.0; }
static const char *KIND[] = {"-", "tunnel", "entrance", "nursery", "pantry", "spoil", "rest", "shaft"};
static const char *JOB[] = {"-", "join", "relocate", "dig", "collect", "haul", "seed", "pickseed", "returnseed", "cache", "rest", "inspect"};
static const char *QS[] = {"entrance", "travel", "orient", "rest", "lay"};
static void num(double v) { char b[32]; snprintf(b, sizeof b, "%.6f", v); /* JS toFixed(6) then Number() */
    char *e = b + strlen(b) - 1; while (*e == '0') *e-- = 0; if (*e == '.') *e = 0; if (!strcmp(b, "-0")) strcpy(b, "0"); printf("%s", b); }
static void num3(double v) { char b[32]; snprintf(b, sizeof b, "%.3f", v); char *e = b + strlen(b) - 1; while (*e == '0') *e-- = 0; if (*e == '.') *e = 0; printf("%s", b); }

int main(int argc, char **argv) {
    static farm_t A;
    lcg = argc > 1 ? atoi(argv[1]) : 7;
    farm_set_viewport(1024, 600);   /* the headless web app runs at 1024x600 CSS px */
    farm_new(&A, APP_WORKERS, lcg_random, 0);
    char *list = strdup(argc > 2 ? argv[2] : "1"); double t = 0;
    for (char *tok = strtok(list, ","); tok; tok = strtok(0, ",")) {
        double h = atof(tok); long steps = lround((h * 3600 - t) / .05);
        for (long i = 0; i < steps; i++) farm_step(&A, .05);
        t = h * 3600;
        printf("{\"h\":%s,\"time\":", tok); num3(A.time);
        printf(",\"seed\":%d,\"nodes\":%d,\"food\":%d,\"rain\":", A.seed, A.nnodes, A.food); num3(A.rain);
        printf(",\"eggs\":%d,\"ants\":%d,\"stage\":%d,\"last\":[", A.neggs, A.nants, A.has_colony ? A.colony.stage : 0);
        for (int i = A.nnodes > 3 ? A.nnodes - 3 : 0; i < A.nnodes; i++) {
            node_t *p = &A.map[i]; printf("%s[", i > (A.nnodes > 3 ? A.nnodes - 3 : 0) ? "," : ""); num(p->x); printf(","); num(p->y);
            printf(",%d,\"%s\"]", p->r, KIND[p->kind]);
        }
        ant_t *u = &A.ants[0]; printf("],\"ant0\":["); num(u->x); printf(","); num(u->y); printf(",\"%s\"],\"queen\":[", JOB[u->job.type]);
        num(A.queen.x); printf(","); num(A.queen.y); printf(",\"%s\"]}\n", QS[A.queen.state]);
    }
    return 0;
}
