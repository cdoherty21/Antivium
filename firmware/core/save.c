#include "save.h"
#include <string.h>

uint32_t save_crc32_update(uint32_t c, const uint8_t *p, size_t n) {
    static uint32_t table[256]; static bool ready;
    if (!ready) { for (uint32_t i = 0; i < 256; i++) { uint32_t k = i; for (int b = 0; b < 8; b++) k = k & 1 ? 0xedb88320u ^ (k >> 1) : k >> 1; table[i] = k; } ready = true; }
    while (n--) c = table[(c ^ *p++) & 255] ^ (c >> 8);
    return c;
}
uint32_t save_crc32(const uint8_t *p, size_t n) { return save_crc32_update(0xffffffffu, p, n) ^ 0xffffffffu; }

/* ---- little-endian field writer / reader */
typedef struct { uint8_t *p; size_t n, cap; bool bad; } wr_t;
typedef struct { const uint8_t *p; size_t n, len; bool bad; } rd_t;
static void wbytes(wr_t *w, const void *v, size_t k) { if (w->n + k > w->cap) { w->bad = true; return; } memcpy(w->p + w->n, v, k); w->n += k; }
static void w32(wr_t *w, uint32_t v) { uint8_t b[4] = {(uint8_t)v, (uint8_t)(v >> 8), (uint8_t)(v >> 16), (uint8_t)(v >> 24)}; wbytes(w, b, 4); }
static void w16(wr_t *w, int v) { uint8_t b[2] = {(uint8_t)v, (uint8_t)(v >> 8)}; wbytes(w, b, 2); }
static void w8(wr_t *w, int v) { uint8_t b = (uint8_t)v; wbytes(w, &b, 1); }
static void wd(wr_t *w, double v) { uint64_t u; memcpy(&u, &v, 8); w32(w, (uint32_t)u); w32(w, (uint32_t)(u >> 32)); }
static const uint8_t *rbytes(rd_t *r, size_t k) { if (r->n + k > r->len) { r->bad = true; static uint8_t z[8]; return z; } const uint8_t *q = r->p + r->n; r->n += k; return q; }
static uint32_t r32(rd_t *r) { const uint8_t *b = rbytes(r, 4); return b[0] | b[1] << 8 | b[2] << 16 | (uint32_t)b[3] << 24; }
static int16_t r16(rd_t *r) { const uint8_t *b = rbytes(r, 2); return (int16_t)(b[0] | b[1] << 8); }
static uint8_t r8(rd_t *r) { return *rbytes(r, 1); }
static double rd(rd_t *r) { uint64_t lo = r32(r), hi = r32(r), u = lo | hi << 32; double v; memcpy(&v, &u, 8); return v; }
static int32_t rcount(rd_t *r, int32_t max) { int32_t v = (int32_t)r32(r); if (v < 0 || v > max) { r->bad = true; return 0; } return v; }

static void wpath(wr_t *w, const path_t *p) { int k = p->n - p->head; w16(w, k); for (int i = 0; i < k; i++) w16(w, p->v[p->head + i]); }
static void rpath(rd_t *r, path_t *p) { int k = r16(r); if (k < 0 || k > MAX_PATH) { r->bad = true; k = 0; } p->head = 0; p->n = (int16_t)k; for (int i = 0; i < k; i++) p->v[i] = r16(r); }

#define WI(v) w32(w, (uint32_t)(v))
#define WD(v) wd(w, v)
#define RI(v) (v) = (int32_t)r32(r)
#define RD(v) (v) = rd(r)

static void write_farm(wr_t *w, const farm_t *A) {
    const plan_t *c = &A->colony; const queen_t *q = &A->queen;
    WD(A->time); WD(A->rain); WD(A->next_seeds); WD(A->next_rain);
    WI(A->seed); WI(A->food); WI(A->next_egg_id); WI(A->worker_rng); WI(A->nature_rng);
    w8(w, A->worker_rng_set | A->nature_rng_set << 1 | A->has_colony << 2); WD(A->roots[0]);
    /* plan */
    WI(c->root); WI(c->stage); WI(c->anchor); WI(c->last_tip); WI(c->since_fork); WI(c->strategy); WI(c->rng);
    w8(w, c->rng_set | c->laid << 1 | c->waiting << 2); WD(c->wait_until);
    WI(c->fill_node); WI(c->fill_loads); WI(c->fill_left); WI(c->fill_total); WI(c->fill_r); WI(c->fill_h);
    WI(c->njobs);
    for (int i = 0; i < c->njobs; i++) {
        const job_t *j = &c->jobs[i];
        WD(j->x); WD(j->y); WD(j->activity); WD(j->angle); WI(j->parent); WI(j->done); WI(j->claim); WI(j->shape);
        w16(w, j->key); w16(w, j->r); w16(w, j->height); w16(w, j->pellets); w8(w, j->kind); w8(w, j->hauled);
    }
    WI(c->nfrontier);
    for (int i = 0; i < c->nfrontier; i++) { WI(c->frontier[i].id); WD(c->frontier[i].angle); WI(c->frontier[i].uses); WD(c->frontier[i].recent); }
    WI(c->nspoil); for (int i = 0; i < c->nspoil; i++) { WI(c->spoil[i].node); WI(c->spoil[i].worker); }
    WI(c->npantries); for (int i = 0; i < c->npantries; i++) WI(c->pantries[i]);
    WI(c->ndumps); for (int i = 0; i < c->ndumps; i++) WI(c->dumps[i]);
    WI(c->nrooms); for (int i = 0; i < c->nrooms; i++) WI(c->rooms[i]);
    /* queen, eggs, piles */
    WD(q->x); WD(q->y); WD(q->angle); WD(q->step); WD(q->wait); WD(q->lay_time); WI(q->room); WI(q->node); w8(w, q->state); w8(w, q->walk); wpath(w, &q->route);
    WI(A->neggs); for (int i = 0; i < A->neggs; i++) { WI(A->eggs[i].id); w8(w, A->eggs[i].state); WD(A->eggs[i].dx); WD(A->eggs[i].dy); WD(A->eggs[i].stored_at); }
    WI(A->npiles); for (int i = 0; i < A->npiles; i++) WD(A->piles[i]);
    /* ants */
    WI(A->nants);
    for (int i = 0; i < A->nants; i++) {
        const ant_t *u = &A->ants[i];
        WD(u->x); WD(u->y); WD(u->angle); WD(u->step); WD(u->v); WD(u->wait); WD(u->heading);
        WI(u->root); WI(u->node); WI(u->worker); WI(u->steps); w8(w, u->state);
        const ajob_t *j = &u->job;
        w8(w, j->type); w8(w, j->rest); w8(w, j->pellet_pace); WI(j->slot); WI(j->parent); WI(j->spoil); WI(j->to); WD(j->wait); WD(j->x); wpath(w, &j->path);
        w8(w, u->brood.stage); WI(u->brood.egg); WI(u->brood.origin); wpath(w, &u->brood.path);
    }
    /* tunnels and chambers */
    WI(A->nnodes);
    for (int i = 0; i < A->nnodes; i++) {
        const node_t *p = &A->map[i];
        WD(p->x); WD(p->y); WI(p->parent); WI(p->shape); w16(w, p->r); w16(w, p->height); w8(w, p->kind); w8(w, p->seeds); w8(w, p->deposits);
    }
}

static void read_farm(rd_t *r, farm_t *A, uint32_t version) {
    plan_t *c = &A->colony; queen_t *q = &A->queen; uint8_t f;
    RD(A->time); RD(A->rain); RD(A->next_seeds); RD(A->next_rain);
    RI(A->seed); RI(A->food); RI(A->next_egg_id); RI(A->worker_rng); RI(A->nature_rng);
    f = r8(r); A->worker_rng_set = f & 1; A->nature_rng_set = f >> 1 & 1; A->has_colony = f >> 2 & 1; RD(A->roots[0]);
    RI(c->root); RI(c->stage); RI(c->anchor); RI(c->last_tip); RI(c->since_fork); RI(c->strategy); RI(c->rng);
    f = r8(r); c->rng_set = f & 1; c->laid = f >> 1 & 1; c->waiting = f >> 2 & 1; RD(c->wait_until);
    c->fill_node = -1; if (version >= 3) { RI(c->fill_node); RI(c->fill_loads); RI(c->fill_left); RI(c->fill_total); RI(c->fill_r); RI(c->fill_h); }
    c->njobs = rcount(r, MAX_JOBS);
    for (int i = 0; i < c->njobs; i++) {
        job_t *j = &c->jobs[i];
        RD(j->x); RD(j->y); RD(j->activity); RD(j->angle); RI(j->parent); RI(j->done); RI(j->claim); RI(j->shape);
        j->key = r16(r); j->r = r16(r); j->height = r16(r); j->pellets = r16(r); j->kind = r8(r); j->hauled = r8(r);
    }
    c->nfrontier = rcount(r, MAX_FRONTIER);
    for (int i = 0; i < c->nfrontier; i++) { RI(c->frontier[i].id); RD(c->frontier[i].angle); RI(c->frontier[i].uses); RD(c->frontier[i].recent); }
    c->nspoil = rcount(r, 64); for (int i = 0; i < c->nspoil; i++) { RI(c->spoil[i].node); RI(c->spoil[i].worker); }
    c->npantries = rcount(r, MAX_LIST); for (int i = 0; i < c->npantries; i++) RI(c->pantries[i]);
    c->ndumps = rcount(r, MAX_LIST); for (int i = 0; i < c->ndumps; i++) RI(c->dumps[i]);
    c->nrooms = rcount(r, MAX_LIST); for (int i = 0; i < c->nrooms; i++) RI(c->rooms[i]);
    RD(q->x); RD(q->y); RD(q->angle); RD(q->step); RD(q->wait); RD(q->lay_time); RI(q->room); RI(q->node); q->state = r8(r); q->walk = r8(r); rpath(r, &q->route);
    A->neggs = rcount(r, MAX_EGGS);
    for (int i = 0; i < A->neggs; i++) { RI(A->eggs[i].id); A->eggs[i].state = r8(r); RD(A->eggs[i].dx); RD(A->eggs[i].dy); RD(A->eggs[i].stored_at); }
    A->npiles = rcount(r, MAX_PILES); for (int i = 0; i < A->npiles; i++) RD(A->piles[i]);
    A->nants = rcount(r, MAX_ANTS);
    for (int i = 0; i < A->nants; i++) {
        ant_t *u = &A->ants[i];
        RD(u->x); RD(u->y); RD(u->angle); RD(u->step); RD(u->v); RD(u->wait); RD(u->heading);
        RI(u->root); RI(u->node); RI(u->worker); RI(u->steps); u->state = r8(r);
        ajob_t *j = &u->job;
        j->type = r8(r); j->rest = r8(r); j->pellet_pace = r8(r); RI(j->slot); RI(j->parent); RI(j->spoil); RI(j->to); RD(j->wait); RD(j->x); rpath(r, &j->path);
        u->brood.stage = r8(r); RI(u->brood.egg); RI(u->brood.origin); rpath(r, &u->brood.path);
    }
    A->nnodes = rcount(r, MAX_NODES);
    for (int i = 0; i < A->nnodes; i++) {
        node_t *p = &A->map[i];
        RD(p->x); RD(p->y); RI(p->parent); RI(p->shape); p->r = r16(r); p->height = r16(r); p->kind = r8(r); p->seeds = r8(r); p->deposits = r8(r);
    }
}

/* Every index a later step dereferences must point inside the arrays: a damaged but CRC-valid
 * record (e.g. from an older firmware) must never crash the farm. */
static bool sane(const farm_t *A) {
    const plan_t *c = &A->colony; int n = A->nnodes;
#define IDX(v) ((v) >= 0 && (v) < n)
    for (int i = 0; i < n; i++) if (A->map[i].parent >= i || A->map[i].parent < -1 || A->map[i].kind > K_FILLED) return false;
    if (A->has_colony) {
        if (!IDX(c->root) || !IDX(c->anchor)) return false;
        if (c->fill_node >= n || c->fill_node < -1 || (c->fill_node >= 0 && (c->fill_total < 1 || A->map[c->fill_node].parent < 0))) return false;
        for (int i = 0; i < c->njobs; i++) {
            const job_t *j = &c->jobs[i];
            if (j->parent >= i || j->parent < -1 || j->done >= n || j->done < -1 || j->key != i) return false;
        }
        for (int i = 0; i < c->nfrontier; i++) if (!IDX(c->frontier[i].id)) return false;
        for (int i = 0; i < c->nspoil; i++) if (!IDX(c->spoil[i].node)) return false;
        for (int i = 0; i < c->npantries; i++) if (!IDX(c->pantries[i])) return false;
        for (int i = 0; i < c->ndumps; i++) if (!IDX(c->dumps[i])) return false;
        for (int i = 0; i < c->nrooms; i++) if (!IDX(c->rooms[i])) return false;
    }
    if (A->queen.room >= n || A->queen.room < -1) return false;
    for (int i = A->queen.route.head; i < A->queen.route.n; i++) if (!IDX(A->queen.route.v[i])) return false;
    for (int k = 0; k < A->nants; k++) {
        const ant_t *u = &A->ants[k];
        if (u->node >= n || u->node < -1) return false;
        for (int i = 0; i < u->job.path.n; i++) if (!IDX(u->job.path.v[i])) return false;
        for (int i = 0; i < u->brood.path.n; i++) if (!IDX(u->brood.path.v[i])) return false;
        if ((u->job.type == J_HAUL || u->job.type == J_CACHE || u->job.type == J_SEED || u->job.type == J_PICKSEED || u->job.type == J_RETURNSEED || u->job.type == J_LOAD || u->job.type == J_FILL) && u->job.to >= n) return false;
        if (u->brood.stage != B_NONE && (!IDX(u->brood.origin) || A->queen.room < 0)) return false;
    }
#undef IDX
    return true;
}

size_t save_pack(const farm_t *A, uint32_t seq, uint8_t *out, size_t cap) {
    if (cap < SAVE_HEADER + 4) return 0;
    wr_t w = {out + SAVE_HEADER, 0, cap - SAVE_HEADER, false};
    w32(&w, SAVE_VERSION);
    write_farm(&w, A);
    if (w.bad) return 0;
    uint32_t crc = save_crc32(out + SAVE_HEADER, w.n);
    wr_t h = {out, 0, SAVE_HEADER, false};
    w32(&h, SAVE_MAGIC); w32(&h, seq); w32(&h, (uint32_t)w.n); w32(&h, crc);
    return SAVE_HEADER + w.n;
}

size_t save_check(const uint8_t *rec, size_t avail, uint32_t *seq) {
    if (avail < SAVE_HEADER) return 0;
    rd_t h = {rec, 0, SAVE_HEADER, false};
    uint32_t magic = r32(&h), s = r32(&h), len = r32(&h), crc = r32(&h);
    if (magic != SAVE_MAGIC || len < 4 || len > avail - SAVE_HEADER) return 0;
    if (save_crc32(rec + SAVE_HEADER, len) != crc) return 0;
    if (seq) *seq = s;
    return len;
}

bool save_unpack(farm_t *A, farm_t *tmp, const uint8_t *rec, size_t avail) {
    size_t len = save_check(rec, avail, 0);
    if (!len) return false;
    rd_t r = {rec + SAVE_HEADER, 0, len, false};
    uint32_t version = r32(&r);
    if (version < 2 || version > SAVE_VERSION) return false;
    memset(tmp, 0, sizeof *tmp);             /* read into scratch: never leave a half-read farm behind */
    read_farm(&r, tmp, version);
    if (r.bad || r.n != len || !sane(tmp)) return false;
    memcpy(A, tmp, sizeof *A);
    farm_reindex(A);
    return true;
}
