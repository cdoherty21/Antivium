/* ANTIVIUM colony simulation: a C port of dist/colony.js, dist/queen.js and the simulation part of
 * dist/index.html. Portable C11, no allocation after farm_new(), no platform calls.
 *
 * World units match the web app: the soil is FARM_W x FARM_DEEP "pixels" below a FARM_GROUND sky band.
 * Node and ant positions are normalised exactly like the JS (x in 0..1 of FARM_W, y in 0..1 of FARM_DEEP).
 */
#ifndef ANTIVIUM_FARM_H
#define ANTIVIUM_FARM_H
#include <stdbool.h>
#include <stdint.h>

#define FARM_W 540
#define FARM_GROUND 88
#define FARM_DEEP 312
#define FARM_H (FARM_GROUND + FARM_DEEP)
#define FARM_STEP 14
/* The fixed map (colony.js MAP): the device's 606 x 355 view at zoom 0.75, centred on the farm.
 * Tunnels never leave it, so the whole farm is always on screen at one zoom. */
#define FARM_MAP_ZOOM   0.75
#define FARM_MAP_W      (606 / FARM_MAP_ZOOM)
#define FARM_MAP_H      (355 / FARM_MAP_ZOOM)
#define FARM_MAP_SKY    72
#define FARM_MAP_LEFT   (FARM_W / 2.0 - FARM_MAP_W / 2)
#define FARM_MAP_RIGHT  (FARM_W / 2.0 + FARM_MAP_W / 2)
#define FARM_MAP_TOP    (FARM_GROUND - FARM_MAP_SKY)
#define FARM_MAP_BOTTOM (FARM_GROUND - FARM_MAP_SKY + FARM_MAP_H)

#define MAX_NODES 8192      /* digging stops when the tree is full (many months of growth) */
#define MAX_ANTS 80         /* CLOCK.displayPopulation */
#define MAX_EGGS 8          /* RULES.maxEggs */
#define MAX_JOBS 48
#define MAX_FRONTIER 24
#define MAX_LIST 2048
#define MAX_PATH 1024
#define MAX_PILES 100

enum { K_NONE = 0, K_TUNNEL, K_ENTRANCE, K_NURSERY, K_PANTRY, K_SPOIL, K_REST, K_SHAFT, K_FILLED };
enum { J_NONE = 0, J_JOIN, J_RELOCATE, J_DIG, J_COLLECT, J_HAUL, J_SEED, J_PICKSEED, J_RETURNSEED, J_CACHE, J_REST, J_INSPECT, J_PATROL, J_LOAD, J_FILL };
enum { A_ARRIVE = 0, A_READY };
enum { B_NONE = 0, B_APPROACH, B_CARRY, B_CENTER, B_RETURN };
enum { Q_ENTRANCE = 0, Q_TRAVEL, Q_ORIENT, Q_REST, Q_LAY };
enum { E_FRESH = 0, E_CARRIED, E_STORED };

typedef struct { int16_t n, head; int16_t v[MAX_PATH]; } path_t;   /* v[head..n) is the remaining route */

typedef struct {
    double x, y;
    int32_t parent;          /* -1: a surface entrance */
    int32_t shape;           /* 0: round chamber or tunnel */
    int16_t r, height;
    uint8_t kind, seeds, deposits, pad;
} node_t;

typedef struct {
    double x, y, activity, angle;
    int32_t parent;          /* -1: the plan anchor, else an earlier job index */
    int32_t done, claim;     /* -1: not yet */
    int32_t shape;
    int16_t key, r, height, pellets;
    uint8_t kind, hauled;
} job_t;

typedef struct { int32_t id; double angle; int32_t uses; double recent; } tip_t;
typedef struct { int32_t node, worker; } spoil_t;

typedef struct {
    int32_t root, stage, anchor, last_tip, since_fork, strategy;
    int32_t rng; bool rng_set, laid, waiting;
    double wait_until;       /* waiting: the map had no room left; look again at this time */
    int32_t fill_node, fill_loads, fill_left, fill_total, fill_r, fill_h;   /* the branch being refilled; fill_node -1: none */
    int32_t njobs, nfrontier, nspoil, npantries, ndumps, nrooms;
    job_t jobs[MAX_JOBS];
    tip_t frontier[MAX_FRONTIER];
    spoil_t spoil[64];
    int32_t pantries[MAX_LIST], dumps[MAX_LIST], rooms[MAX_LIST];
} plan_t;

typedef struct {
    uint8_t type, rest, pellet_pace, pad;
    int32_t slot, parent, spoil, to;
    double wait, x;
    path_t path;
} ajob_t;

typedef struct { uint8_t stage; int32_t egg, origin; path_t path; } brood_t;

typedef struct {
    double x, y, angle, step, v, wait, heading;
    int32_t root, node, worker, steps;
    uint8_t state;
    ajob_t job;              /* job.type == J_NONE: no job */
    brood_t brood;           /* brood.stage == B_NONE: not carrying */
} ant_t;

typedef struct {
    double x, y, angle, step, wait, lay_time;
    int32_t room, node;
    uint8_t state, walk;
    path_t route;
} queen_t;

typedef struct { int32_t id; uint8_t state; double dx, dy, stored_at; } egg_t;

typedef struct {
    double time, rain, next_seeds, next_rain;
    int32_t seed, food, next_egg_id;
    int32_t worker_rng, nature_rng; bool worker_rng_set, nature_rng_set;
    double roots[1];
    int32_t nants, nnodes, npiles, neggs;
    bool has_colony;
    plan_t colony;
    queen_t queen;
    egg_t eggs[MAX_EGGS];
    double piles[MAX_PILES];
    ant_t ants[MAX_ANTS];
    node_t map[MAX_NODES];
    uint32_t ground_rev;     /* not saved */     /* bumps whenever the ground image must be redrawn */
} farm_t;

/* Uniform [0,1) source for the few non-seeded choices made when a farm is created. */
typedef double (*farm_random_fn)(void *ctx);

void farm_new(farm_t *A, int workers, farm_random_fn rnd, void *ctx);
void farm_step(farm_t *A, double dt);         /* one simulation step; call with dt <= 0.05 */
void farm_advance(farm_t *A, double seconds); /* split into <= 0.05 s steps like the web app */
#define FARM_MOUND_W 46      /* the mound stops growing at this half width (world units) */
#define FARM_MOUND_K .05
int farm_day(const farm_t *A);                 /* 1 on the first day */
double farm_mound_w(const farm_t *A);
uint32_t farm_heap_spot(int i, int base, double sx, double sy, int salt, double out[2]);
void farm_reindex(farm_t *A);                 /* after loading: redraw the ground */
const char *farm_brood_stage(double age);     /* "egg" | "larva" | "pupa" | "adult" */
int farm_route(const farm_t *A, int from, int to, path_t *out);   /* 1: found */
double farm_queen_pose(const queen_t *q);

#endif
