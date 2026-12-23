/* C port of the ANTIVIUM colony: dist/colony.js (excavation plans), dist/queen.js (routing, laying)
 * and the simulation half of dist/index.html (workers, brood, queen). Kept line-for-line close to
 * the JS so the two can be compared; JS `undefined` becomes -1 and `null` parents become -1. */
#include "farm.h"
#include "appliance.h"
#include <math.h>
#include <string.h>

#define PI 3.14159265358979323846
#define DAY 86400.0
static const double SCOOP_MIN = 65, SCOOP_MAX = 135, EGG_REST = 20 * 60;
static const double EGG_DAYS = 2, LARVA_DAYS = 3, PUPA_DAYS = 3;
static const double Q_WALK = 11, Q_TURN = 4.5, Q_RESTS = 7, Q_LAYS = 2.4, Q_DROP = 1.35;

static double clampd(double v, double a, double b) { return v < a ? a : v > b ? b : v; }
static double maxd(double a, double b) { return a > b ? a : b; }
static double mind(double a, double b) { return a < b ? a : b; }
static double jround(double v) { return floor(v + 0.5); }          /* Math.round */

/* ------------------------------------------------------------------ seeded generators (exact JS integer maths) */
static double mix(int32_t *state, int32_t start, bool *set) {
    if (!*set) { *state = start; *set = true; }
    int32_t z = *state = (int32_t)((uint32_t)*state + 0x6d2b79f5u);
    z = (int32_t)((uint32_t)(z ^ (int32_t)((uint32_t)z >> 15)) * (uint32_t)(z | 1));
    z ^= (int32_t)((uint32_t)z + (uint32_t)(z ^ (int32_t)((uint32_t)z >> 7)) * (uint32_t)(z | 61));
    return (double)((uint32_t)(z ^ (int32_t)((uint32_t)z >> 14))) / 4294967296.0;
}
static double plan_random(farm_t *A) { return mix(&A->colony.rng, A->seed ^ 0x28d56a31, &A->colony.rng_set); }
static double work_random(farm_t *A) { return mix(&A->worker_rng, A->seed ^ 0x4c295a63, &A->worker_rng_set); }
static double work_range(farm_t *A, double a, double b) { return a + (b - a) * work_random(A); }
static double scoop_seconds(double unit) { return SCOOP_MIN + (SCOOP_MAX - SCOOP_MIN) * clampd(unit, 0, 1); }
/* 3.5 times as many pellets per segment than the original pace: the fixed map fills in about four weeks. */
static int pellet_count(const job_t *j) {
    return (int)jround(3.5 * (j->kind != K_NONE && j->kind != K_SHAFT ? 12 + (int)jround(j->r * .32) : 5 + (int)jround(j->r / 4.0)));
}
const char *farm_brood_stage(double age) {
    return age < EGG_DAYS * DAY ? "egg" : age < (EGG_DAYS + LARVA_DAYS) * DAY ? "larva" :
           age < (EGG_DAYS + LARVA_DAYS + PUPA_DAYS) * DAY ? "pupa" : "adult";
}

/* ------------------------------------------------------------------ paths */
static void path_clear(path_t *p) { p->n = p->head = 0; }
static int path_len(const path_t *p) { return p->n - p->head; }
static int path_first(const path_t *p) { return p->v[p->head]; }
static int path_shift(path_t *p) { return p->v[p->head++]; }

static int32_t seen_stamp[MAX_NODES], seen_pos[MAX_NODES], stamp_now;
int farm_route(const farm_t *A, int from, int to, path_t *out) {
    /* queen.js route(): climb from `from` to the root, then from `to` until the two branches meet */
    static int16_t left[MAX_NODES], right[MAX_NODES];
    int nl = 0, nr = 0;
    if (++stamp_now == 0x7fffffff) { memset(seen_stamp, 0, sizeof seen_stamp); stamp_now = 1; }
    for (int i = from; i >= 0 && i < A->nnodes && seen_stamp[i] != stamp_now; i = A->map[i].parent) {
        seen_stamp[i] = stamp_now; seen_pos[i] = nl; left[nl++] = (int16_t)i;
    }
    for (int i = to; i >= 0 && i < A->nnodes; i = A->map[i].parent) {
        if (seen_stamp[i] == stamp_now) {
            int k = seen_pos[i], n = 0;
            if (k + nr > MAX_PATH) return 0;
            for (int a = 1; a <= k; a++) out->v[n++] = left[a];
            for (int b = nr - 1; b >= 0; b--) out->v[n++] = right[b];
            out->n = (int16_t)n; out->head = 0;
            return 1;
        }
        if (nr >= MAX_NODES) return 0;
        right[nr++] = (int16_t)i;
        if (nr > A->nnodes) return 0;   /* cycle guard (the map is a tree, so never in practice) */
    }
    return 0;
}

/* ------------------------------------------------------------------ view bookkeeping (index.html measure/cut/unlockFor) */
void farm_reindex(farm_t *A) { A->ground_rev++; }
/* The mound's half width (index.html mound): it grows with the soil dug out, up to FARM_MOUND_W. */
double farm_mound_w(const farm_t *A) {
    double s = 0; for (int i = 0; i < A->nnodes; i++) { if (A->map[i].kind == K_FILLED) continue; double r = A->map[i].r ? A->map[i].r : 7; s += r * r; }
    double w = sqrt(s * FARM_MOUND_K); return w < FARM_MOUND_W ? w : FARM_MOUND_W;
}
/* A loose heap (index.html heapSpot): item i of a pile whose bottom row holds `base`. Rows narrow upward
   and every item is nudged a little, so seeds, eggs and soil settle naturally instead of in a grid. */
uint32_t farm_heap_spot(int i, int base, double sx, double sy, int salt, double out[2]) {
    int row = 0, w = base;
    while (i >= w) { i -= w; row++; w = w > 1 ? w - 1 : 1; }
    uint32_t h = (uint32_t)(i * 7 + row * 13 + salt) * 2654435761u;
    out[0] = (i - (w - 1) / 2.0) * sx + ((int)(h % 7) - 3) * .4 + ((row * 29 + salt) % 5 - 2) * .5;
    out[1] = -row * sy + ((int)((h >> 3) % 5) - 2) * .35;
    return h;
}
static void cut(farm_t *A, int idx) { (void)idx; A->ground_rev++; }

/* ------------------------------------------------------------------ colony.js: excavation plans */
static void point(const node_t *p, double *x, double *y) { *x = p->x * FARM_W; *y = p->y * FARM_DEEP; }
static double soil(int32_t seed, double x, double y) {
    return sin(x * .031 + y * .021 + seed % 79) * cos(y * .048 - x * .012 + seed % 41);
}
static bool clear_ray(const farm_t *A, int anchor, const double pts[][2], int npts, double r) {
    double px, py; point(&A->map[anchor], &px, &py);
    const node_t *an = &A->map[anchor];
    for (int k = 0; k < npts; k++) {
        double x = pts[k][0], y = pts[k][1];
        for (int i = 0; i < A->nnodes; i++) {
            if (i == anchor || A->map[i].kind == K_FILLED) continue;
            double ax, ay; point(&A->map[i], &ax, &ay);
            if (hypot(ax - an->x * FARM_W, ay - an->y * FARM_DEEP) < 17) continue;
            double dx = x - px, dy = y - py, dd = dx * dx + dy * dy;
            double f = clampd(((ax - px) * dx + (ay - py) * dy) / (dd ? dd : 1), 0, 1);
            double existing = A->map[i].r ? A->map[i].r : 7;
            if (hypot(ax - px - dx * f, ay - py - dy * f) < existing + 9) return false;
            if (hypot(ax - pts[npts - 1][0], ay - pts[npts - 1][1]) < existing + r + 4) return false;
        }
        px = x; py = y;
    }
    return true;
}

#define EDGE 12
#define DEPTH (FARM_MAP_BOTTOM - FARM_GROUND)
static bool in_map(double x, double y, double r) {
    return x - r >= FARM_MAP_LEFT + EDGE && x + r <= FARM_MAP_RIGHT - EDGE && y + r <= DEPTH - EDGE;
}
/* Free soil around a point: the distance to the nearest tunnel wall, capped. */
static double emptiness(const farm_t *A, double X, double Y) {
    double d = 60;
    for (int i = 0; i < A->nnodes; i++) {
        if (A->map[i].kind == K_FILLED) continue;
        double x, y; point(&A->map[i], &x, &y);
        d = mind(d, hypot(x - X, y - Y) - (A->map[i].r ? A->map[i].r : 7));
    }
    return maxd(0, d);
}

static void frontier_remove(plan_t *c, int idx) {
    memmove(&c->frontier[idx], &c->frontier[idx + 1], (size_t)(c->nfrontier - idx - 1) * sizeof(tip_t));
    c->nfrontier--;
}

/* A full map keeps changing (colony.js renew): workers refill an old dead end with soil, one load at a
   time, and the colony then digs a new branch. A filled spot is ignored until a later dig reuses it. */
#define RENEW_FROM 300
static int without(int32_t *v, int n, int32_t x) { int k = 0; for (int i = 0; i < n; i++) if (v[i] != x) v[k++] = v[i]; return k; }
static void start_fill(farm_t *A, int i) {
    plan_t *c = &A->colony; const node_t *p = &A->map[i]; int r = p->r ? p->r : 7;
    int total = p->kind == K_TUNNEL ? 3 : (int)maxd(5, jround(r * .8));
    c->nrooms = without(c->rooms, c->nrooms, i); c->npantries = without(c->pantries, c->npantries, i); c->ndumps = without(c->dumps, c->ndumps, i);
    for (int k = c->nfrontier - 1; k >= 0; k--) if (c->frontier[k].id == i) frontier_remove(c, k);
    c->fill_node = i; c->fill_loads = c->fill_left = c->fill_total = total; c->fill_r = r; c->fill_h = p->height;
}
static bool renew(farm_t *A) {
    plan_t *c = &A->colony; static int16_t kids[MAX_NODES], ends[MAX_NODES]; int n = 0;
    if (A->nnodes < RENEW_FROM) return false;
    memset(kids, 0, (size_t)A->nnodes * sizeof kids[0]);
    for (int i = 0; i < A->nnodes; i++) if (A->map[i].parent >= 0) kids[A->map[i].parent]++;
    for (int i = 0; i < A->nnodes; i++) {
        if (A->map[i].parent < 0 || kids[i] || A->map[i].kind == K_NURSERY) continue;
        bool recent = false; for (int k = c->nfrontier > 6 ? c->nfrontier - 6 : 0; k < c->nfrontier; k++) recent |= c->frontier[k].id == i;
        if (!recent) ends[n++] = (int16_t)i;
    }
    if (!n) return false;
    start_fill(A, ends[(int)floor(plan_random(A) * n)]); return true;
}
static void refill(farm_t *A, int i) {      /* a worker has tipped one load of soil in: the walls close in */
    plan_t *c = &A->colony; if (c->fill_node < 0 || c->fill_node != i) return;
    if (c->fill_left > 0) c->fill_left--;
    node_t *p = &A->map[i]; double part = c->fill_left / (double)c->fill_total;
    p->r = (int16_t)maxd(6, jround(c->fill_r * part)); if (c->fill_h) p->height = (int16_t)maxd(5, jround(c->fill_h * part));
}
static void finish_fill(farm_t *A) {
    plan_t *c = &A->colony; int i = c->fill_node, up = A->map[i].parent; node_t *p = &A->map[i];
    *p = (node_t){.x = p->x, .y = p->y, .parent = -1, .kind = K_FILLED};
    int n = 0; for (int k = 0; k < c->nspoil; k++) if (c->spoil[k].node != i) c->spoil[n++] = c->spoil[k];
    c->nspoil = n; c->fill_node = -1; A->ground_rev++;
    if (up < 0) return;
    bool kids = false; for (int k = 0; k < A->nnodes; k++) kids |= A->map[k].parent == up;
    if (A->map[up].kind == K_TUNNEL && !kids) { start_fill(A, up); return; }     /* back to a room or a fork */
    bool have = false; for (int k = 0; k < c->nfrontier; k++) have |= c->frontier[k].id == up;
    if (c->nfrontier < 18 && !have) c->frontier[c->nfrontier++] = (tip_t){up, PI / 2, 0, 0};
}
static bool path_has(const path_t *p, int i) { for (int k = p->head; k < p->n; k++) if (p->v[k] == i) return true; return false; }
/* Is any worker in, or on its way through, this part of the nest? */
static bool busy(const farm_t *A, int i) {
    for (int k = 0; k < A->nants; k++) {
        const ant_t *u = &A->ants[k]; const ajob_t *j = &u->job;
        if (u->node == i || (j->type != J_NONE && (j->to == i || j->parent == i || j->spoil == i || path_has(&j->path, i))) ||
            (u->brood.stage != B_NONE && (u->brood.origin == i || path_has(&u->brood.path, i)))) return true;
    }
    return false;
}

static void grow(farm_t *A, int food) {
    plan_t *c = &A->colony; const node_t *map = A->map;
#define RAND() plan_random(A)
#define RANGE(a, b) ((a) + ((b) - (a)) * RAND())
    bool needs_brood = true;
    for (int k = 0; k < c->nrooms; k++) if (map[c->rooms[k]].kind == K_NURSERY) { needs_brood = false; break; }
    bool needs_food = c->npantries == 0;
    if (!needs_food) { needs_food = true; for (int k = 0; k < c->npantries; k++) if (map[c->pantries[k]].seeds < 10) { needs_food = false; break; } }
    bool needs_dump = c->ndumps == 0 && c->stage >= 3;
    double root_x, root_y; point(&map[c->root], &root_x, &root_y);
    double left = root_x, right = root_x, deepest = 0;
    for (int i = 0; i < A->nnodes; i++) { if (map[i].kind == K_FILLED) continue; double px, py; point(&map[i], &px, &py); left = mind(left, px); right = maxd(right, px); deepest = maxd(deepest, py); }
    double width = right - left; bool young = c->stage < 9;
    bool probe_down = c->stage >= 5 && RAND() < (young ? .16 : .26);
    bool shallow_fork = young && !probe_down;
    double left_weight = clampd((right + left - 2 * root_x) / 250, -.55, .55);
    int fork_sites[MAX_FRONTIER], nfork = 0, all_sites[MAX_FRONTIER];
    for (int k = 0; k < c->nfrontier; k++) {
        all_sites[k] = k;
        const tip_t *t = &c->frontier[k];
        if (t->id != c->root && t->id != c->last_tip && t->uses == 1) fork_sites[nfork++] = k;
    }
    bool wants_fork = nfork > 0 && (c->since_fork >= 3 || RAND() < (shallow_fork ? .72 : .48));
    /* Later digs also branch from anywhere in the nest toward the emptiest soil (colony.js). */
    static int16_t kids[MAX_NODES];
    memset(kids, 0, (size_t)A->nnodes * sizeof kids[0]);
    for (int i = 0; i < A->nnodes; i++) if (map[i].parent >= 0) kids[map[i].parent]++;
    bool infill_from = c->stage >= 4;
    /* t < 0: an infill anchor that is not on the frontier */
    struct { int t, id; double pts[2][2]; int kind; double r, b, score; bool ok; } best = {0};
    for (int trial = 0; trial < 64; trial++) {
        bool forking = wants_fork && trial < 48;
        const int *sites = forking ? fork_sites : all_sites; int ns = forking ? nfork : c->nfrontier;
        if (trial == 48 && best.ok && wants_fork) break;
        int ti = sites[(int)floor(RAND() * ns)];
        tip_t spot = c->frontier[ti], *t = &spot; bool aimed = false; double aim = 0;
        if (infill_from && trial % 4 == 3) {
            double tx = RANGE(FARM_MAP_LEFT + EDGE, FARM_MAP_RIGHT - EDGE), ty = RANGE(30, DEPTH - EDGE);
            int near = -1; double nd = INFINITY;
            for (int i = 0; i < A->nnodes; i++) {
                if (i == c->root || map[i].kind == K_FILLED || kids[i] > (map[i].kind == K_TUNNEL ? 1 : 2)) continue;
                double px, py; point(&map[i], &px, &py);
                double d = hypot(px - tx, py - ty);
                if (d < nd) { nd = d; near = i; }
            }
            if (near >= 0) {
                double px, py; point(&map[near], &px, &py);
                spot = (tip_t){near, atan2(ty - py, tx - px), 0, 0}; ti = -1; aimed = true; aim = spot.angle;
            }
        }
        double x, y; point(&map[t->id], &x, &y);
        int kind;
        if (needs_brood) kind = K_NURSERY; else if (needs_food) kind = K_PANTRY;
        else if (needs_dump && RAND() < .65) kind = K_SPOIL;
        else if (RAND() < .45) kind = K_SHAFT; else if (RAND() < .55) kind = K_REST; else if (RAND() < .5) kind = K_PANTRY; else kind = K_SPOIL;
        double r = kind == K_NURSERY ? RANGE(30, 34) : kind == K_SHAFT ? RANGE(7, 9) : RANGE(12, 22);
        int side = RAND() < .5 + left_weight * .5 ? -1 : 1;
        double sideways = side == 1 ? RANGE(-.43, .64) : RANGE(2.5, 3.57);
        double a;
        if (aimed) a = aim + RANGE(-.35, .35);
        else if (t->id == c->root) a = RANGE(.64, 2.52);
        else if (forking || (!probe_down && trial % 4 != 0)) a = sideways;
        else if (probe_down && trial % 3 != 0) a = RANGE(.67, 2.47);
        else a = clampd(t->angle + RANGE(-1.28, 1.28), -.43, PI + .43);
        double length = t->id == c->root ? RANGE(43, 69) : RANGE(35, 91);
        double b = a + RANGE(-.77, .77);
        double X = x + length * (cos(a) * .5 + cos(b) * .5), Y = y + length * (sin(a) * .5 + sin(b) * .5);
        double pts[2][2] = {{x + cos(a) * length * .5, y + sin(a) * length * .5}, {X, Y}};
        if (pts[0][1] < 14 || Y < r + 9 || !in_map(pts[0][0], pts[0][1], 7) || !in_map(X, Y, r) || !clear_ray(A, t->id, pts, 2, r)) continue;
        double room = emptiness(A, X, Y);
        double spread = maxd(0, maxd(left - X, X - right));
        double score = RANGE(-1.3, 1.3) + soil(A->seed, X, Y) * 1.05 +
            (probe_down ? maxd(0, Y - deepest) * .038 :
             fabs(X - x) * (width < 210 ? .031 : .02) + mind(55, spread) * .024 - maxd(0, Y - y) * .014) -
            (shallow_fork ? maxd(0, Y - 114) * .021 : 0) - t->uses * .6 +
            mind(1, t->recent * .25) + (kind == K_PANTRY && food > 0 ? .55 : 0) + (kind == K_SPOIL && c->nspoil > 5 ? .45 : 0) + room * .05;
        if (!best.ok || score > best.score) {
            best.ok = true; best.t = ti; best.id = t->id; memcpy(best.pts, pts, sizeof pts); best.kind = kind; best.r = jround(r); best.b = b; best.score = score;
        }
    }
    if (!best.ok) {
        /* The lowest tip may have untouched soil directly below it: a narrow escape shaft. */
        int ti = 0;
        for (int k = 1; k < c->nfrontier; k++) if (!(map[c->frontier[ti].id].y >= map[c->frontier[k].id].y)) ti = k;
        double x, y; point(&map[c->frontier[ti].id], &x, &y);
        double r = needs_brood ? 30 : 8, X = x + RANGE(-11, 11);
        double pts[2][2] = {{x, y + 34}, {X, y + 68}};
        if (in_map(X, y + 68, r) && clear_ray(A, c->frontier[ti].id, pts, 2, r)) {
            best.ok = true; best.t = ti; best.id = c->frontier[ti].id; memcpy(best.pts, pts, sizeof pts);
            best.kind = needs_brood ? K_NURSERY : K_SHAFT; best.r = r; best.b = PI / 2;
        }
    }
    if (!best.ok) {                        /* no room left to dig: close off an old branch, or look again in an hour */
        c->njobs = 0; if (renew(A)) return;
        c->waiting = true; c->wait_until = A->time + 3600; return;
    }
    if (best.t >= 0) {
        tip_t *t = &c->frontier[best.t];
        c->since_fork = t->uses > 0 ? 0 : c->since_fork + 1;
        t->uses++; t->recent = 0;
        if (t->uses >= 2) frontier_remove(c, best.t);
    } else c->since_fork = c->since_fork + 1;
    c->anchor = best.id;
    int anchor_id = best.id;
    double x, y; point(&map[anchor_id], &x, &y);
    int parent = -1;
    c->njobs = 0;
    for (int k = 0; k < 2; k++) {
        double X = best.pts[k][0], Y = best.pts[k][1];
        int n = (int)ceil(hypot(X - x, Y - y) / FARM_STEP);
        for (int s = 1; s <= n && c->njobs < MAX_JOBS; s++) {
            job_t *j = &c->jobs[c->njobs];
            *j = (job_t){0};
            j->key = (int16_t)c->njobs; j->x = (x + (X - x) * s / n) / FARM_W; j->y = (y + (Y - y) * s / n) / FARM_DEEP;
            j->parent = parent; j->r = (int16_t)jround(RANGE(6, 9)); j->done = -1; j->claim = -1; j->kind = K_NONE;
            parent = c->njobs++;
        }
        x = X; y = Y;
    }
    if (!c->njobs) {                       /* zero-length plan (cannot happen with the JS ranges): retry later */
        c->jobs[0] = (job_t){.x = best.pts[1][0] / FARM_W, .y = best.pts[1][1] / FARM_DEEP, .parent = -1, .r = 7, .done = -1, .claim = -1};
        c->njobs = 1;
    }
    job_t *end = &c->jobs[c->njobs - 1];
    end->kind = (uint8_t)best.kind; end->r = (int16_t)best.r; end->angle = best.b;
    if (best.kind != K_SHAFT) {
        end->height = (int16_t)jround(best.r * RANGE(.66, .84));
        end->shape = (int32_t)floor(RANGE(1, 0x7fffffff));
    }
    c->laid = true;
#undef RAND
#undef RANGE
}

static int pick_job(farm_t *A, int node, int worker, path_t *path, int *parent_out) {
    plan_t *c = &A->colony; static path_t tmp;
    int best = -1; double score = INFINITY;
    for (int k = 0; k < c->njobs; k++) {
        job_t *j = &c->jobs[k];
        if (j->done >= 0 || j->claim >= 0) continue;
        int parent = j->parent < 0 ? c->anchor : c->jobs[j->parent].done;
        if (parent < 0) continue;
        if (!farm_route(A, node, parent, &tmp)) continue;
        double cost = path_len(&tmp) + (j->kind == K_NURSERY ? -2 : 0) - mind(3, j->activity) * .4;
        if (cost < score) { score = cost; best = k; *path = tmp; *parent_out = parent; }
    }
    if (best >= 0) c->jobs[best].claim = worker;
    return best;
}

static int excavate(farm_t *A, job_t *job, int parent, int worker) {
    plan_t *c = &A->colony;
    if (job->claim != worker || job->done >= 0) return -1;
    int index = parent + 1; while (index < A->nnodes && A->map[index].kind != K_FILLED) index++;     /* reuse a refilled spot */
    if (index >= MAX_NODES) return -1;
    node_t *p = &A->map[index];
    *p = (node_t){0};
    p->x = job->x; p->y = job->y; p->parent = parent; p->r = job->r; p->kind = job->kind ? job->kind : K_TUNNEL;
    if (job->height) { p->height = job->height; p->shape = job->shape; }
    if (index == A->nnodes) A->nnodes++;
    job->done = index; job->claim = -1;
    if (c->strategy == 2)
        for (int k = 0; k < c->njobs; k++) if (c->jobs[k].parent == job->key) c->jobs[k].activity = job->activity * .45 + 1;
    if (!job->hauled && c->nspoil < 64) c->spoil[c->nspoil++] = (spoil_t){index, -1};
    if (job->kind && job->kind != K_SHAFT && c->nrooms < MAX_LIST) c->rooms[c->nrooms++] = index;
    if (job->kind == K_PANTRY && c->npantries < MAX_LIST) c->pantries[c->npantries++] = index;
    if (job->kind == K_SPOIL && c->ndumps < MAX_LIST) c->dumps[c->ndumps++] = index;
    return index;
}

static void plan_advance(farm_t *A, int food) {
    plan_t *c = &A->colony;
    if (A->nnodes >= MAX_NODES - MAX_JOBS) return;     /* the farm is full: the colony keeps living, stops digging */
    if (c->strategy != 2) {
        c->strategy = 2; c->nfrontier = 0;
        int cand[16], nc = 0; cand[nc++] = c->root;
        for (int k = c->nrooms > 8 ? c->nrooms - 8 : 0; k < c->nrooms; k++) cand[nc++] = c->rooms[k];
        for (int k = 0; k < nc; k++) {
            bool dup = false; for (int m = 0; m < c->nfrontier; m++) dup |= c->frontier[m].id == cand[k];
            if (!dup && cand[k] < A->nnodes) c->frontier[c->nfrontier++] = (tip_t){cand[k], PI / 2, 0, 0};
        }
        grow(A, food); return;
    }
    if (c->fill_node >= 0) { if (c->fill_loads <= 0 && !busy(A, c->fill_node)) finish_fill(A); return; }
    for (int k = 0; k < c->njobs; k++) if (c->jobs[k].done < 0) return;
    if (c->waiting) { if (A->time < c->wait_until) return; c->waiting = false; }
    if (c->njobs) {
        job_t *end = &c->jobs[c->njobs - 1];
        c->stage++; c->last_tip = end->done;
        if (c->nfrontier < MAX_FRONTIER) c->frontier[c->nfrontier++] = (tip_t){end->done, end->angle, 0, 3};
        if (c->nfrontier > 18) {
            int down = 0;
            for (int k = 1; k < c->nfrontier; k++) if (!(A->map[c->frontier[down].id].y >= A->map[c->frontier[k].id].y)) down = k;
            tip_t keep[MAX_FRONTIER]; int nk = 0; keep[nk++] = c->frontier[down];
            for (int k = c->nfrontier - 16; k < c->nfrontier; k++) if (k != down) keep[nk++] = c->frontier[k];
            memcpy(c->frontier, keep, (size_t)nk * sizeof(tip_t)); c->nfrontier = nk;
        }
    }
    grow(A, food);
}

/* ------------------------------------------------------------------ queen.js */
int farm_day(const farm_t *A) { return (int)floor(A->time / 86400) + 1; }
double farm_queen_pose(const queen_t *q) {
    double t = q->lay_time;
    return q->state == Q_LAY ? jround(4 * mind(1, mind(t / .7, maxd(0, (Q_LAYS - t) / .85)))) : 0;
}

/* ------------------------------------------------------------------ index.html: creation */
void farm_new(farm_t *A, int workers, farm_random_fn rnd, void *ctx) {
    memset(A, 0, sizeof *A);
#define RAND_IN(lo, hi) ((lo) + rnd(ctx) * ((hi) - (lo)))
    A->seed = (int32_t)floor(RAND_IN(1, 1e8));
    A->next_seeds = A->next_rain = NAN;
    A->roots[0] = RAND_IN(.47, .53);
    if (workers > MAX_ANTS) workers = MAX_ANTS;
    for (int i = 0; i < workers; i++) {
        int sign = i % 2 ? 1 : -1;      /* spread along the surface on both sides of the entrance */
        ant_t *u = &A->ants[A->nants++];
        u->x = clampd(A->roots[0] + sign * (.06 + .11 * (i / 2 % 4) + RAND_IN(0, .05)), .035, .965); u->y = 0;
        u->root = 0; u->angle = sign == 1 ? PI : 0; u->state = A_ARRIVE; u->step = RAND_IN(0, 6); u->v = RAND_IN(23, 35);
        u->node = -1; u->wait = 0; u->heading = PI / 2 + RAND_IN(-.6, .6); u->steps = 0; u->worker = -1;
    }
#undef RAND_IN
    queen_t *q = &A->queen;
    q->x = clampd(A->roots[0] + (A->roots[0] < .5 ? .085 : -.085), .04, .96); q->y = 0;
    q->angle = A->roots[0] < .5 ? PI : 0; q->state = Q_ENTRANCE; q->room = -1; q->node = -1;
    farm_reindex(A);
}

/* ------------------------------------------------------------------ index.html: movement */
static double steer(ant_t *u, double a, double dt) {
    double diff = atan2(sin(a - u->angle), cos(a - u->angle));
    u->angle += clampd(diff, -9 * dt, 9 * dt);
    return fabs(diff);
}
static bool go(ant_t *u, double px, double py, double dt) {
    double dx = (px - u->x) * FARM_W, dy = (py - u->y) * FARM_DEEP, dist = hypot(dx, dy);
    if (dist < .7) { u->x = px; u->y = py; return true; }
    double diff = steer(u, atan2(dy, dx), dt);
    if (u->y == 0 && py == 0) u->angle = dx < 0 ? PI : 0;
    else if (diff > 1.1) return false;
    int t = u->job.type;
    double step = mind(dist, u->v * dt * ((t == J_HAUL || t == J_FILL || t == J_CACHE || t == J_RETURNSEED) ? 0.72 : 1) * (.87 + .13 * cos(2 * u->step)));
    u->x += (px - u->x) * step / dist; u->y += (py - u->y) * step / dist; u->step += step * .76;
    return false;
}
static bool go_node(farm_t *A, ant_t *u, int node, double dt) { return go(u, A->map[node].x, A->map[node].y, dt); }

static int root_entrance(const farm_t *A) {
    for (int i = 0; i < A->nnodes; i++) if (A->map[i].parent < 0 && A->map[i].x == A->roots[0]) return i;
    return -1;
}

static void prepare_colony(farm_t *A) {
    if (A->has_colony) return;
    int i = root_entrance(A);
    if (i < 0) {
        bool any = false; for (int k = 0; k < A->nants; k++) any |= A->ants[k].state != A_ARRIVE;
        if (!any) return;
        node_t *p = &A->map[A->nnodes]; *p = (node_t){0};
        p->x = A->roots[0]; p->y = 0; p->parent = -1; p->r = 7; p->kind = K_ENTRANCE;
        i = A->nnodes++; cut(A, i);
    }
    plan_t *c = &A->colony; memset(c, 0, sizeof *c);
    c->root = c->anchor = i; c->last_tip = -1; c->strategy = 0; c->fill_node = -1;
    A->has_colony = true;
    if (A->queen.room >= 0 && A->queen.room < A->nnodes) { A->map[A->queen.room].kind = K_NURSERY; c->rooms[c->nrooms++] = A->queen.room; }
    for (int id = 0; id < A->nants; id++) {
        ant_t *u = &A->ants[id];
        u->worker = id;
        if (u->brood.stage == B_NONE && u->state != A_ARRIVE) {
            if (u->node < 0 || u->node >= A->nnodes) u->node = i;
            static path_t p; memset(&u->job, 0, sizeof u->job);
            if (farm_route(A, u->node, i, &p)) {
                u->job.type = J_JOIN; u->job.path.v[0] = (int16_t)u->node;
                memcpy(&u->job.path.v[1], &p.v[p.head], (size_t)path_len(&p) * sizeof(int16_t));
                u->job.path.n = (int16_t)(1 + path_len(&p)); u->job.path.head = 0;
            } else u->job.type = J_RELOCATE;
        }
    }
}

static bool send_to(farm_t *A, ant_t *u, int node, int type) {
    static path_t p;
    if (!farm_route(A, u->node, node, &p)) return false;
    memset(&u->job, 0, sizeof u->job);
    u->job.type = (uint8_t)type; u->job.path = p; u->job.slot = u->job.parent = u->job.spoil = u->job.to = -1;
    return true;
}
static bool step_path(farm_t *A, ant_t *u, path_t *p, double dt) {
    if (!path_len(p)) return true;
    if (go_node(A, u, path_first(p), dt)) u->node = path_shift(p);
    return false;
}
static int haul_target(farm_t *A, int from) {
    plan_t *c = &A->colony; static path_t p; int best = -1; double distance = INFINITY;
    for (int k = 0; k < c->ndumps; k++)
        if (farm_route(A, from, c->dumps[k], &p) && path_len(&p) < distance) { best = c->dumps[k]; distance = path_len(&p); }
    if (farm_route(A, from, c->root, &p) && path_len(&p) <= distance) return c->root;
    return best >= 0 ? best : c->root;
}
static bool claim_scooping(farm_t *A, ajob_t *j, double dt) {
    if (!j->pellet_pace) { j->wait = scoop_seconds(work_random(A)); j->pellet_pace = 1; }
    j->wait -= dt * (A->rain > 0 ? 1.12 : 1);
    return j->wait <= 0;
}
static bool seek_food(farm_t *A, ant_t *u) {
    plan_t *c = &A->colony; int pantry = -1;
    for (int k = 0; k < c->npantries; k++) if (A->map[c->pantries[k]].seeds < 10) { pantry = c->pantries[k]; break; }
    if (A->food <= 0 || pantry < 0) return false;
    for (int k = 0; k < A->nants; k++) {
        int t = A->ants[k].job.type;
        if (t == J_SEED || t == J_PICKSEED || t == J_RETURNSEED || t == J_CACHE) return false;
    }
    if (!send_to(A, u, c->root, J_SEED)) return false;
    u->job.to = pantry; return true;
}

/* brood care (index.html offerBrood / tickBrood) */
static void room_point(const farm_t *A, double dx, double dy, double *x, double *y) {
    const node_t *p = &A->map[A->queen.room]; *x = p->x + dx / FARM_W; *y = p->y + dy / FARM_DEEP;
}
static egg_t *egg_by_id(farm_t *A, int id) { for (int k = 0; k < A->neggs; k++) if (A->eggs[k].id == id) return &A->eggs[k]; return 0; }
static void offer_brood(farm_t *A, ant_t *u) {
    if (u->root != 0 || A->queen.room < 0) return;
    for (int k = 0; k < A->nants; k++) if (A->ants[k].brood.stage != B_NONE) return;
    egg_t *egg = 0; for (int k = 0; k < A->neggs; k++) if (A->eggs[k].state == E_FRESH) { egg = &A->eggs[k]; break; }
    if (!egg) return;
    static path_t p; if (!farm_route(A, u->node, A->queen.room, &p)) return;
    u->brood.egg = egg->id; u->brood.origin = u->node; u->brood.path = p; u->brood.stage = B_APPROACH;
}
static void tick_brood(farm_t *A, ant_t *u, double dt) {
    brood_t *b = &u->brood; egg_t *e = egg_by_id(A, b->egg); int room = A->queen.room;
    if (path_len(&b->path)) { if (go_node(A, u, path_first(&b->path), dt)) u->node = path_shift(&b->path); return; }
    double x, y;
    if (b->stage == B_APPROACH) {
        if (e) { room_point(A, e->dx, e->dy, &x, &y); if (go(u, x, y, dt)) { e->state = E_CARRIED; b->stage = B_CARRY; } }
    } else if (b->stage == B_CARRY) {
        int n = 0; for (int k = 0; k < A->neggs; k++) n += A->eggs[k].state == E_STORED;
        double s[2]; farm_heap_spot(n, 5, 4.2, 3.4, 7, s);     /* a loose heap on the nursery floor */
        double dx = 14 + s[0], dy = 17 + s[1];
        room_point(A, dx, dy, &x, &y);
        if (go(u, x, y, dt)) { if (e) { e->dx = dx; e->dy = dy; e->state = E_STORED; e->stored_at = A->time; } b->stage = B_CENTER; }
    } else if (b->stage == B_CENTER) {
        if (go_node(A, u, room, dt)) { u->node = room; if (!farm_route(A, room, b->origin, &b->path)) path_clear(&b->path); b->stage = B_RETURN; }
    } else { u->node = b->origin; b->stage = B_NONE; }
}

/* Until the tunnels have room for everyone, workers take turns (index.html roomBelow / below / patrol):
   two fit below at first (one digs while the other carries), then one more for every three segments
   dug. The rest pace the surface nearby. */
static int room_below(const farm_t *A) { return 2 + (A->nnodes - 1) / 3; }
static int below(const farm_t *A, const ant_t *u) {
    int n = 0;
    for (int k = 0; k < A->nants; k++) {
        const ant_t *a = &A->ants[k]; if (a == u) continue;
        if (a->y > 0 || (a->job.type != J_NONE && a->job.type != J_PATROL && (a->job.type == J_DIG || a->job.path.n - a->job.path.head > 0))) n++;
    }
    return n;
}
static void patrol(farm_t *A, ant_t *u) {
    double side = work_random(A) < .5 ? -1 : 1, d = work_range(A, 40, 330);
    memset(&u->job, 0, sizeof u->job);
    u->job.type = J_PATROL; u->job.slot = u->job.parent = u->job.spoil = u->job.to = -1;
    u->job.x = clampd(A->roots[0] * FARM_W + side * d, FARM_MAP_LEFT + 30, FARM_MAP_RIGHT - 30) / FARM_W;
    u->job.wait = work_range(A, 2, 8);
}
static bool crowded(const farm_t *A) { return A->nants > room_below(A); }
static void assign(farm_t *A, ant_t *u) {
    plan_t *c = &A->colony;
    offer_brood(A, u); if (u->brood.stage != B_NONE) return;
    bool pace = u->node == c->root && u->y == 0 && crowded(A);
    if (pace && below(A, u) >= room_below(A)) { patrol(A, u); return; }
    spoil_t *back = 0; for (int k = 0; k < c->nspoil; k++) if (c->spoil[k].worker < 0) { back = &c->spoil[k]; break; }
#define HAUL() (back && send_to(A, u, back->node, J_COLLECT) ? (u->job.spoil = back->node, back->worker = u->worker, true) : false)
    if ((A->nants == 1 || u->worker % 3 == 0 || c->nspoil > 7) && HAUL()) return;
    if (u->worker % 3 == 2 && seek_food(A, u)) return;
    /* A full nest: carry soil from the mound down to the branch being closed, a few workers at a time. */
    if (c->fill_node >= 0 && c->fill_loads > 0) {
        int n = 0; for (int k = 0; k < A->nants; k++) n += A->ants[k].job.type == J_LOAD || A->ants[k].job.type == J_FILL;
        if (n < 4 && send_to(A, u, c->root, J_LOAD)) { u->job.to = c->fill_node; c->fill_loads--; return; }
    }
    static path_t p; int parent;
    int jk = pick_job(A, u->node, u->worker, &p, &parent);
    if (jk >= 0) {
        memset(&u->job, 0, sizeof u->job);
        u->job.type = J_DIG; u->job.path = p; u->job.slot = c->jobs[jk].key; u->job.parent = parent;
        u->job.wait = scoop_seconds(work_random(A)); u->job.pellet_pace = 1; u->job.to = u->job.spoil = -1;
        return;
    }
    if (HAUL() || seek_food(A, u)) return;
#undef HAUL
    if (pace) { patrol(A, u); return; }
    /* While digging they stay near the newest rooms; in a finished nest they roam all of it. */
    int nb = c->njobs ? (c->nrooms < 5 ? c->nrooms : 5) : c->nrooms;
    if (nb && work_random(A) < .24) {
        int target = c->rooms[c->nrooms - nb + (int)floor(work_random(A) * nb)];
        double wait = work_range(A, 4, 17);
        if (send_to(A, u, target, J_INSPECT)) { u->job.wait = wait; return; }
    }
    memset(&u->job, 0, sizeof u->job);
    u->job.type = J_REST; u->job.wait = work_range(A, 3, 19); u->job.slot = u->job.parent = u->job.spoil = u->job.to = -1;
}

static void tick(farm_t *A, ant_t *u, double dt) {
    if (u->brood.stage != B_NONE) { tick_brood(A, u, dt); return; }
    if (!A->has_colony) {
        if (u->state == A_ARRIVE && go(u, A->roots[0], 0, dt)) {
            u->state = A_READY; prepare_colony(A); u->node = A->colony.root; u->job.type = J_NONE;
        }
        return;
    }
    plan_t *c = &A->colony;
    if (u->state == A_ARRIVE && u->y == 0 && crowded(A)) { u->state = A_READY; u->node = c->root; patrol(A, u); return; }
    if (u->state == A_ARRIVE) { if (go_node(A, u, c->root, dt)) { u->node = c->root; u->state = A_READY; } return; }
    if (u->job.type == J_NONE) {
        static path_t p;
        if (u->node < 0 || u->node >= A->nnodes || !farm_route(A, u->node, c->root, &p)) {
            memset(&u->job, 0, sizeof u->job); u->job.type = J_RELOCATE; return;
        }
        assign(A, u); return;
    }
    ajob_t *j = &u->job;
    if (j->type == J_RELOCATE) { if (go(u, u->x, 0, dt)) { u->state = A_ARRIVE; j->type = J_NONE; } return; }
    if (j->type == J_PATROL) {      /* walk out along the surface, pause, then come back for a turn */
        if (j->wait > 0) { if (go(u, j->x, 0, dt)) j->wait -= dt; return; }
        if (go_node(A, u, c->root, dt)) { u->node = c->root; j->type = J_NONE; }
        return;
    }
    if (j->type == J_PICKSEED) {
        if (go(u, j->x, 0, dt)) { if (A->food > 0) { A->food--; j->type = J_RETURNSEED; } else j->type = J_NONE; }
        return;
    }
    if (j->type == J_RETURNSEED) {
        if (go_node(A, u, c->root, dt)) { int to = j->to; u->node = c->root; if (send_to(A, u, to, J_CACHE)) u->job.to = to; }
        return;
    }
    if (!step_path(A, u, &j->path, dt)) return;
    if (j->type == J_DIG) {
        job_t *goal = j->slot >= 0 && j->slot < c->njobs ? &c->jobs[j->slot] : 0;
        if (!goal || goal->claim != u->worker) { j->type = J_NONE; return; }
        double dx = (goal->x - u->x) * FARM_W, dy = (goal->y - u->y) * FARM_DEEP; steer(u, atan2(dy, dx), dt);
        if (claim_scooping(A, j, dt)) {
            goal->pellets++;
            if (goal->pellets >= pellet_count(goal)) {
                goal->hauled = 1;
                int idx = excavate(A, goal, j->parent, u->worker);
                if (idx >= 0) cut(A, idx);
            } else goal->claim = -1;
            int target = haul_target(A, u->node);
            if (send_to(A, u, target, J_HAUL)) { u->job.to = target; u->job.rest = 1; }
        }
    } else if (j->type == J_COLLECT) {
        int target = haul_target(A, u->node), sp = j->spoil, n = 0;
        for (int k = 0; k < c->nspoil; k++) if (c->spoil[k].node != sp) c->spoil[n++] = c->spoil[k];
        c->nspoil = n;
        if (send_to(A, u, target, J_HAUL)) u->job.to = target;
    } else if (j->type == J_HAUL) {
        if (j->to == c->root) {
            double x = A->roots[0] + (u->worker % 2 ? -1 : 1) * (6 + (A->npiles % 9) * 2) / (double)FARM_W;
            if (A->npiles < MAX_PILES) A->piles[A->npiles++] = x;
        } else if (j->to >= 0) { node_t *d = &A->map[j->to]; d->deposits = d->deposits + 1 > 12 ? 12 : d->deposits + 1; }
        A->ground_rev++;
        /* A digger back on the surface hands its turn to a waiting worker while the tunnels are small. */
        if (j->rest && j->to == c->root && crowded(A)) patrol(A, u);
        else if (j->rest) { memset(j, 0, sizeof *j); j->type = J_REST; j->wait = work_range(A, 2, 9); j->slot = j->parent = j->spoil = j->to = -1; }
        else j->type = J_NONE;
    } else if (j->type == J_LOAD) {
        int to = j->to; if (send_to(A, u, to, J_FILL)) u->job.to = to; else j->type = J_NONE;
    } else if (j->type == J_FILL) {
        refill(A, j->to); A->ground_rev++;
        double wait = work_range(A, 2, 6);
        if (send_to(A, u, A->map[j->to].parent, J_INSPECT)) u->job.wait = wait; else j->type = J_NONE;
    } else if (j->type == J_SEED) {
        if (A->food > 0) {
            int to = j->to >= 0 ? j->to : (c->npantries ? c->pantries[c->npantries - 1] : -1);
            memset(j, 0, sizeof *j); j->type = J_PICKSEED; j->to = to; j->slot = j->parent = j->spoil = -1;
            double d[2]; farm_heap_spot(A->food - 1, 12, 3, 2.2, 1, d);      /* index.html seedX */
            j->x = (FARM_W * A->roots[0] + farm_mound_w(A) + 20 + d[0]) / FARM_W;
        } else j->type = J_NONE;
    } else if (j->type == J_REST || j->type == J_INSPECT) {
        j->wait -= dt; if (j->wait <= 0) j->type = J_NONE;
    } else if (j->type == J_CACHE) {
        if (j->to >= 0) { node_t *d = &A->map[j->to]; d->seeds = d->seeds + 1 > 14 ? 14 : d->seeds + 1; }
        j->type = J_NONE;
    } else j->type = J_NONE;
}

/* ------------------------------------------------------------------ queen */
static bool queen_go(queen_t *q, double px, double py, double dt) {
    double dx = (px - q->x) * FARM_W, dy = (py - q->y) * FARM_DEEP, dist = hypot(dx, dy);
    if (dist < .55) { q->x = px; q->y = py; return true; }
    if (q->y == 0 && py == 0) q->angle = dx < 0 ? PI : 0;       /* level on the surface */
    double angle = atan2(dy, dx), diff = atan2(sin(angle - q->angle), cos(angle - q->angle));
    q->angle += clampd(diff, -Q_TURN * dt, Q_TURN * dt);
    if (fabs(diff) > .66) return false;
    double m = mind(dist, Q_WALK * dt);
    q->x += (px - q->x) * m / dist; q->y += (py - q->y) * m / dist; q->step += m * .38; q->walk = 1;
    return false;
}
static void tick_queen(farm_t *A, double dt) {
    queen_t *q = &A->queen; q->walk = 0;
    if (q->room < 0) {
        int root = root_entrance(A);
        if (root >= 0) for (int i = root + 1; i < A->nnodes; i++) {
            node_t *p = &A->map[i];
            if (p->kind != K_NURSERY) continue;
            static path_t path;
            if (!farm_route(A, root, i, &path)) continue;
            q->room = i; q->route.v[0] = (int16_t)root;
            memcpy(&q->route.v[1], &path.v[path.head], (size_t)path_len(&path) * sizeof(int16_t));
            q->route.n = (int16_t)(1 + path_len(&path)); q->route.head = 0;
            p->r = p->r > 30 ? p->r : 30; cut(A, i); break;
        }
    }
    if (q->state == Q_ENTRANCE) {
        /* Until her nursery is dug she strolls to one side, leaving the entrance to the diggers. */
        double x = A->roots[0] + (path_len(&q->route) ? 0 : (A->roots[0] < .5 ? 1 : -1) * ((int)floor(A->time / 40) % 2 ? .17 : .11));
        if (queen_go(q, x, 0, dt) && path_len(&q->route)) { q->node = path_shift(&q->route); q->state = Q_TRAVEL; }
    } else if (q->state == Q_TRAVEL) {
        if (path_len(&q->route)) { const node_t *n = &A->map[path_first(&q->route)]; if (queen_go(q, n->x, n->y, dt)) q->node = path_shift(&q->route); }
        if (!path_len(&q->route)) { q->state = Q_ORIENT; q->wait = 90; }
    } else if (q->state == Q_ORIENT) {
        double diff = atan2(sin(-q->angle), cos(-q->angle));
        q->angle += clampd(diff, -Q_TURN * dt, Q_TURN * dt);
        if (fabs(diff) < .06) { q->angle = 0; q->state = Q_REST; }
    } else if (q->state == Q_REST) {
        q->wait -= dt;
        bool busy = false; for (int k = 0; k < A->neggs; k++) busy |= A->eggs[k].state == E_FRESH || A->eggs[k].state == E_CARRIED;
        if (q->wait <= 0 && A->neggs < MAX_EGGS && !busy) { q->state = Q_LAY; q->lay_time = 0; }
    } else if (q->state == Q_LAY) {
        double before = q->lay_time; q->lay_time = before + dt;
        if (before < Q_DROP && q->lay_time >= Q_DROP && A->neggs < MAX_EGGS) {
            int id = ++A->next_egg_id;      /* fresh eggs cluster beside the queen */
            A->eggs[A->neggs++] = (egg_t){id, E_FRESH, -24 + (id % 3 - 1) * 3, 11 + (id % 2) * 2, 0};
        }
        if (q->lay_time >= Q_LAYS - 1e-9) { q->state = Q_REST; q->wait = Q_RESTS; q->lay_time = 0; }
        if (q->state == Q_REST) q->wait = EGG_REST;
    }
}

static void mature_brood(farm_t *A) {
    queen_t *q = &A->queen;
    if (A->nants >= MAX_ANTS || q->room < 0) return;
    int e = -1;
    for (int k = 0; k < A->neggs; k++)
        if (A->eggs[k].state == E_STORED && !strcmp(farm_brood_stage(A->time - A->eggs[k].stored_at), "adult")) { e = k; break; }
    if (e < 0) return;
    memmove(&A->eggs[e], &A->eggs[e + 1], (size_t)(A->neggs - e - 1) * sizeof(egg_t)); A->neggs--;
    const node_t *p = &A->map[q->room];
    int worker = -1; for (int k = 0; k < A->nants; k++) { int w = A->ants[k].worker >= 0 ? A->ants[k].worker : k; if (w > worker) worker = w; }
    ant_t *u = &A->ants[A->nants++]; memset(u, 0, sizeof *u);
    u->x = p->x; u->y = p->y; u->root = 0; u->node = q->room; u->worker = worker + 1; u->state = A_READY; u->v = work_range(A, 23, 35);
}

void farm_step(farm_t *A, double dt) {
    A->time += dt; A->rain = maxd(0, A->rain - dt);
    farm_nature(A);
    prepare_colony(A);
    if (A->has_colony) plan_advance(A, A->food);
    tick_queen(A, dt);
    for (int k = 0; k < A->nants; k++) tick(A, &A->ants[k], dt);
    mature_brood(A);
}

void farm_advance(farm_t *A, double seconds) {
    int steps = (int)ceil(seconds / .05); if (steps < 1) steps = 1;
    for (int i = 0; i < steps; i++) farm_step(A, seconds / steps);
}
