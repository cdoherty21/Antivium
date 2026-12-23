/* Canvas-faithful drawing of the farm: see render.h. Every drawing routine mirrors a function in
 * dist/index.html or dist/queen.js (dot, line, disk, insect, renderGround, drawRooms, paintQueen, paint). */
#include "render.h"
#include "logo_bitmap.h"
#include <tgmath.h>   /* type-generic: float maths on the single-precision FPU */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>

#define PI 3.14159265358979323846
#define TAU (2 * PI)
#define W FARM_W
#define Y FARM_GROUND
#define H FARM_H
#define SS 5                       /* vertical sub-scanlines per pixel for anti-aliasing */
typedef float real;         /* build with -fsingle-precision-constant on the device */

static real clampd(real v, real a, real b) { return v < a ? a : v > b ? b : v; }
static real maxd(real a, real b) { return a > b ? a : b; }
static real mind(real a, real b) { return a < b ? a : b; }
static real jround(real v) { return floor(v + 0.5); }

/* ------------------------------------------------------------------ 2D canvas state */
typedef struct { real a, b, c, d, e, f; } mat_t;        /* canvas setTransform(a,b,c,d,e,f) */
static mat_t M;
static gray_t *G;
static uint8_t ink = 0;
enum { OVER, LIGHTEN };
static int mode = OVER;

static void translate(real x, real y) { M.e += M.a * x + M.c * y; M.f += M.b * x + M.d * y; }
static void rotate(real r) {
    real s = sin(r), c = cos(r), a = M.a, b = M.b;
    M.a = a * c + M.c * s; M.b = b * c + M.d * s; M.c = M.c * c - a * s; M.d = M.d * c - b * s;
}
static void scale(real x, real y) { M.a *= x; M.b *= x; M.c *= y; M.d *= y; }
static void apply(real x, real y, real *X, real *Yo) { *X = M.a * x + M.c * y + M.e; *Yo = M.b * x + M.d * y + M.f; }

/* ------------------------------------------------------------------ anti-aliased polygon fill (even-odd) */
static float cov[VIEW_W + 2];
static void add_span(real xa, real xb, float w, int x0, int x1) {
    if (xa < x0) xa = x0;
    if (xb > x1 + 1) xb = x1 + 1;
    if (xb <= xa) return;
    int ia = (int)xa, ib = (int)xb;
    if (ia == ib) { cov[ia] += (float)(xb - xa) * w; return; }
    cov[ia] += (float)(ia + 1 - xa) * w;
    for (int i = ia + 1; i < ib; i++) cov[i] += w;
    if (ib <= x1) cov[ib] += (float)(xb - ib) * w;
}
static void fill_poly(const real *p, int n) {        /* p: n device-space points */
    real minx = p[0], maxx = p[0], miny = p[1], maxy = p[1];
    for (int i = 1; i < n; i++) {
        minx = mind(minx, p[2 * i]); maxx = maxd(maxx, p[2 * i]); miny = mind(miny, p[2 * i + 1]); maxy = maxd(maxy, p[2 * i + 1]);
    }
    int y0 = (int)maxd(0, floor(miny)), y1 = (int)mind(G->h - 1, ceil(maxy) - 1);
    int x0 = (int)maxd(0, floor(minx)), x1 = (int)mind(G->w - 1, floor(maxx));
    if (y0 > y1 || x0 > x1) return;
    for (int y = y0; y <= y1; y++) {
        for (int x = x0; x <= x1; x++) cov[x] = 0;
        bool any = false;
        for (int s = 0; s < SS; s++) {
            real sy = y + (s + .5) / SS, xs[72]; int nx = 0;
            for (int i = 0, j = n - 1; i < n; j = i++) {
                real ay = p[2 * j + 1], by = p[2 * i + 1];
                if ((ay <= sy && by > sy) || (by <= sy && ay > sy)) {
                    real ax = p[2 * j], bx = p[2 * i];
                    if (nx < 72) xs[nx++] = ax + (sy - ay) * (bx - ax) / (by - ay);
                }
            }
            for (int i = 1; i < nx; i++) { real v = xs[i]; int k = i; while (k > 0 && xs[k - 1] > v) { xs[k] = xs[k - 1]; k--; } xs[k] = v; }
            for (int k = 0; k + 1 < nx; k += 2) { add_span(xs[k], xs[k + 1], 1.0f / SS, x0, x1); any = true; }
        }
        if (!any) continue;
        uint8_t *row = G->px + (size_t)y * G->w;
        for (int x = x0; x <= x1; x++) {
            float a = cov[x]; if (a <= 0) continue; if (a > 1) a = 1;
            if (mode == LIGHTEN) { int v = (int)(a * ink + .5f); if (v > row[x]) row[x] = (uint8_t)v; }
            else row[x] = (uint8_t)(row[x] + (ink - row[x]) * a + .5f);
        }
    }
}
static void fill_rect(real x, real y, real w, real h) {       /* ctx.fillRect under the current transform */
    if (!(w > 0) || !(h > 0)) return;
    real p[8]; apply(x, y, &p[0], &p[1]); apply(x + w, y, &p[2], &p[3]); apply(x + w, y + h, &p[4], &p[5]); apply(x, y + h, &p[6], &p[7]);
    fill_poly(p, 4);
}
static int segments(real r) { real d = r * sqrt(fabs(M.a * M.d - M.b * M.c)); int n = (int)ceil(d * 1.3) + 8; return n < 12 ? 12 : n > 64 ? 64 : n; }
static void fill_circle(real x, real y, real r) {
    real p[128]; int n = segments(r);
    for (int k = 0; k < n; k++) apply(x + cos(k * TAU / n) * r, y + sin(k * TAU / n) * r, &p[2 * k], &p[2 * k + 1]);
    fill_poly(p, n);
}
static void fill_capsule(real x0, real y0, real x1, real y1, real r) {   /* one round-capped stroke segment */
    real dx = x1 - x0, dy = y1 - y0;
    if (dx == 0 && dy == 0) { fill_circle(x0, y0, r); return; }
    real t = atan2(dy, dx), p[136]; int n = segments(r) / 2 + 1, m = 0;
    for (int k = 0; k <= n; k++) { real a = t - PI / 2 + PI * k / n; apply(x1 + cos(a) * r, y1 + sin(a) * r, &p[2 * m], &p[2 * m + 1]); m++; }
    for (int k = 0; k <= n; k++) { real a = t + PI / 2 + PI * k / n; apply(x0 + cos(a) * r, y0 + sin(a) * r, &p[2 * m], &p[2 * m + 1]); m++; }
    fill_poly(p, m);
}

/* index.html dot / line / disk */
static void dot(real x, real y, real s) { fill_rect(jround(x), jround(y), s, s); }
static void line(real x, real y, real X, real Z, real w) {
    int n = (int)ceil(hypot(X - x, Z - y)); if (!n) n = 1;
    for (int i = 0; i <= n; i++) dot(x + (X - x) * i / n, y + (Z - y) * i / n, w);
}
static void disk(real x, real y, real w, real h);
/* A seed on the mound (index.html grain): a pale grain with a dark rim, readable on soil and on sky. */
static void grain(real x, real y, bool flat) {
    ink = 0;
    if (flat) { disk(x, y, 2, 1); ink = 255; fill_rect(jround(x) - 1, jround(y), 3, 1); }
    else { disk(x, y, 1, 2); ink = 255; fill_rect(jround(x), jround(y) - 1, 1, 3); }
    ink = 0;
}
static void disk(real x, real y, real w, real h) {
    if (h == 0) return;                                   /* JS: 0/0 -> NaN -> fillRect draws nothing */
    for (int j = (int)-h; j <= h; j++) {
        real k = jround(w * sqrt(1 - (real)j * j / (h * h)));
        fill_rect(jround(x) - k, jround(y) + j, k * 2 + 1, 1);
    }
}

/* ------------------------------------------------------------------ insects (index.html insect, big = false) */
/* Worker size: about two fifths of the queen's length (index.html ANT). */
#define ANT_SCALE 1.0
static void insect(real x, real y, real a, real f, real t, bool load) {
    mat_t save = M;
    translate(jround(x), jround(y)); rotate(a); if (cos(a) < 0) scale(1, -1);
    scale(ANT_SCALE, ANT_SCALE);
    ink = 0;
    for (int side = -1; side <= 1; side += 2) for (int j = -1; j <= 1; j++) {
        real phase = f + (((j == 0) != (side == 1)) ? PI : 0), k = j * 2 + side * .7;
        real end = k + j * 3 + cos(phase) * 1.25, h = 4.6 - maxd(0, sin(phase)) * 1.7;
        line(k, 0, k + j * 1.4, -1.7 + side * .6, 1); line(k + j * 1.4, -1.7 + side * .6, end, h, 1); line(end, h, end + j * 1.3 + .5, h, 1);
    }
    disk(-6, -1, 3, 2); disk(-2, 0, 1, 1); disk(.5, -.4, 2, jround(1.5)); disk(5, -1, 2, 2);
    line(2, 0, 4, -1, 2);
    for (int i = -1; i <= 1; i += 2) {
        real h = sin(t * 4 + i) * .7;
        line(5, -2, 7 + i, -5 + h, 1); line(7 + i, -5 + h, 11 + i, -5 + i * 1.6 + h, 1);
    }
    if (load) { ink = 0; disk(9, 0, jround(1.8), jround(1.8)); ink = 255; dot(9, 0, 1); }
    M = save;
}
static void paint_egg(real x, real y) { ink = 0; disk(x, y, 3, 2); ink = 255; disk(x, y, 2, 1); }

/* ------------------------------------------------------------------ queen sprite (queen.js paint into a 48x30 canvas) */
static int8_t qpx[30][48];          /* -1 transparent, 0 black, 1 white */
static int8_t qink;
static void qrect(int x, int y, int w, int h) {
    for (int j = y; j < y + h; j++) for (int i = x; i < x + w; i++) { int X = i + 24, Yy = j + 15; if (X >= 0 && X < 48 && Yy >= 0 && Yy < 30) qpx[Yy][X] = qink; }
}
static void qstroke(const int (*pts)[2], int n) {
    for (int i = 1; i < n; i++) {
        int x = pts[i - 1][0], y = pts[i - 1][1], X = pts[i][0], Z = pts[i][1];
        int dx = abs(X - x), dy = -abs(Z - y), sx = x < X ? 1 : -1, sy = y < Z ? 1 : -1, e = dx + dy;
        for (;;) {
            qrect(x, y, 1, 1);
            if (x == X && y == Z) break;
            int d = e * 2;
            if (d >= dy) { e += dy; x += sx; }
            if (d <= dx) { e += dx; y += sy; }
        }
    }
}
static void qrows(const int (*data)[3], int n, int dx, int dy) { for (int k = 0; k < n; k++) qrect(data[k][1] + dx, data[k][0] + dy, data[k][2] - data[k][1] + 1, 1); }
static const int ABDOMEN[][3] = {{-6,-14,-8},{-5,-16,-6},{-4,-18,-5},{-3,-19,-4},{-2,-19,-4},{-1,-20,-4},{0,-20,-4},{1,-19,-5},{2,-18,-6},{3,-16,-7},{4,-14,-9}};
static const int BANDS[][3] = {{-4,-15,-15},{-3,-16,-16},{-2,-16,-16},{-1,-16,-16},{0,-16,-16},{1,-16,-16},{2,-15,-15},{-5,-11,-11},{-4,-11,-11},{-3,-12,-12},{-2,-12,-12},{-1,-12,-12},{0,-12,-12},{1,-12,-12},{2,-11,-11},{3,-11,-11},{-4,-7,-7},{-3,-7,-7},{-2,-8,-8},{-1,-8,-8},{0,-8,-8},{1,-8,-8},{2,-7,-7}};
static const int CHEST[][3] = {{-4,0,3},{-3,-1,5},{-2,-2,5},{-1,-2,6},{0,-2,5},{1,-1,4}};
static const int HEAD[][3] = {{-5,9,11},{-4,8,12},{-3,7,13},{-2,7,13},{-1,7,13},{0,8,13},{1,9,12}};
#define QN(a) (int)(sizeof a / sizeof a[0])
static void queen_line(const int (*p)[2], int n, int dx, int dy) {
    int q[5][2]; for (int i = 0; i < n; i++) { q[i][0] = p[i][0] + dx; q[i][1] = p[i][1] + dy; }
    qstroke((const int (*)[2])q, n);
}
static void queen_body(int dx, int dy, real step, int feel, bool walking, int lower) {
    for (int side = 0; side <= 1; side++) for (int j = 0; j < 3; j++) {
        int hip = j * 3 - 1 + side; real f = step + ((j + side) % 2) * PI;
        int sweep = walking ? (int)jround(cos(f) * 2) : 0, lift = walking ? (int)jround(maxd(0, sin(f)) * 2) : 0;
        int knee = hip + (j - 1) * 3 + side, foot = hip + (j - 1) * 6 + side * 2 + sweep, ground = (side ? 8 : 7) - lift;
        const int pts[4][2] = {{hip, 0}, {knee, 3 - side}, {foot, ground}, {foot + (j == 0 ? -1 : 1), ground}};
        queen_line(pts, 4, dx, dy);
    }
    qrows(ABDOMEN, QN(ABDOMEN), dx, dy + lower);
    { const int pts[3][2] = {{-5, lower}, {-3, -1}, {0, -1}}; queen_line(pts, 3, dx, dy); }
    qrows(CHEST, QN(CHEST), dx, dy); qrows(HEAD, QN(HEAD), dx, dy); qrect(5 + dx, -2 + dy, 3, 2);
    { const int pts[4][2] = {{11, -5}, {11, -8}, {13, -10 + feel}, {16, -10 + feel}}; queen_line(pts, 4, dx, dy); }
    { const int pts[4][2] = {{13, -3}, {15, -6}, {18, -6}, {19, -5 - feel}}; queen_line(pts, 4, dx, dy); }
}
static void queen_sprite(real step, real time, bool walking, int lower) {
    memset(qpx, -1, sizeof qpx);
    int feel = (int)jround(sin(time * 2.4) * .7);
    qink = 1;                           /* a white rim keeps her apart from soil, brood and workers */
    for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) if (dx || dy) queen_body(dx, dy, step, feel, walking, lower);
    qink = 0; queen_body(0, 0, step, feel, walking, lower);
    qink = 1; qrows(BANDS, QN(BANDS), 0, lower); qrect(10, -3, 1, 1); qrect(1, -3, 2, 1);
}
/* drawImage(queenCanvas, dx, dy, w, h) with imageSmoothingEnabled = false, under the current transform */
static void draw_queen_image(real dx, real dy, real w, real h) {
    real p[8]; apply(dx, dy, &p[0], &p[1]); apply(dx + w, dy, &p[2], &p[3]); apply(dx + w, dy + h, &p[4], &p[5]); apply(dx, dy + h, &p[6], &p[7]);
    real minx = p[0], maxx = p[0], miny = p[1], maxy = p[1];
    for (int i = 1; i < 4; i++) { minx = mind(minx, p[2 * i]); maxx = maxd(maxx, p[2 * i]); miny = mind(miny, p[2 * i + 1]); maxy = maxd(maxy, p[2 * i + 1]); }
    real det = M.a * M.d - M.b * M.c; if (fabs(det) < 1e-12) return;
    real ia = M.d / det, ib = -M.b / det, ic = -M.c / det, id = M.a / det;
    for (int y = (int)maxd(0, floor(miny)); y <= (int)mind(G->h - 1, ceil(maxy)); y++)
        for (int x = (int)maxd(0, floor(minx)); x <= (int)mind(G->w - 1, ceil(maxx)); x++) {
            real X = x + .5 - M.e, Yy = y + .5 - M.f, lx = ia * X + ic * Yy, ly = ib * X + id * Yy;
            int sx = (int)floor((lx - dx) * 48 / w), sy = (int)floor((ly - dy) * 30 / h);
            if (sx < 0 || sx >= 48 || sy < 0 || sy >= 30 || qpx[sy][sx] < 0) continue;
            G->px[(size_t)y * G->w + x] = qpx[sy][sx] ? 255 : 0;
        }
}

/* ------------------------------------------------------------------ camera (colony.js home): the whole fixed map, always */
static void world_xy(real nx, real ny, real *x, real *y) { *x = nx * W; *y = Y + ny * FARM_DEEP; }
static void reset_view(view_t *v) {
    v->cam = (cam_t){(FARM_MAP_LEFT + FARM_MAP_RIGHT) / 2, (FARM_MAP_TOP + FARM_MAP_BOTTOM) / 2,
                     mind(VIEW_W / FARM_MAP_W, VIEW_H / FARM_MAP_H), true};
}
void view_init(view_t *v, uint8_t *frame_px, uint8_t *ground_px) {
    memset(v, 0, sizeof *v);
    v->frame = (gray_t){VIEW_W, VIEW_H, frame_px}; v->ground = (gray_t){VIEW_W, VIEW_H, ground_px};
    v->ground_key[0] = NAN; reset_view(v);
}
void view_update_camera(view_t *v, const farm_t *A) { (void)A; if (!v->cam.home) reset_view(v); }
static void camera_transform(const view_t *v) {
    const cam_t *c = &v->cam; M = (mat_t){c->z, 0, 0, c->z, VIEW_W / 2.0 - c->x * c->z, VIEW_H / 2.0 - c->y * c->z};
}

/* ------------------------------------------------------------------ ground (index.html renderGround) */
/* The mound over the entrance (index.html mound): the soil the ants have carried up. It grows with
   the nest and stops at a size that suits the whole-farm view. */
typedef struct { real x, w, h; } mound_t;
static mound_t mound(const farm_t *A) { real w = farm_mound_w(A); return (mound_t){W * A->roots[0], w, w * .36}; }
static real mound_at(mound_t m, real x) { if (m.w <= 0) return 0; real t = (x - m.x) / m.w; return fabs(t) >= 1 ? 0 : m.h * pow(1 - t * t, .6); }
static void render_ground(view_t *v, const farm_t *A) {
    G = &v->ground; memset(G->px, 255, (size_t)G->w * G->h);
    camera_transform(v);
    const cam_t *c = &v->cam;
    real left = c->x - VIEW_W / (2 * c->z), right = c->x + VIEW_W / (2 * c->z), top = c->y - VIEW_H / (2 * c->z), bottom = c->y + VIEW_H / (2 * c->z);
    mode = OVER; ink = 0;
    fill_rect(left - 2, Y, right - left + 4, maxd(0, bottom - Y + 2));
    int stride = (int)maxd(5, ceil(7 / c->z / 5) * 5);
    real size = maxd(1, jround(.82 / c->z));
    ink = 255;
    for (int y = (int)maxd(Y, floor(top / stride) * stride); y < bottom + stride; y += stride)
        for (int x = (int)floor(left / stride) * stride; x < right + stride; x += stride) {
            uint32_t n = ((uint32_t)(x + 91) * 1597334677u) ^ ((uint32_t)(y + 27) * 3812015801u) ^ (uint32_t)A->seed;
            if ((n >> 4) % 5 != 0) dot(x + (int)(n % (uint32_t)stride), y + (int)((n >> 8) % (uint32_t)stride), size);
        }
    mode = LIGHTEN; ink = 255;
    real margin = 40;
    for (int i = 0; i < A->nnodes; i++) {           /* the 13 px round-capped tunnel stroke */
        const node_t *p = &A->map[i]; if (p->parent < 0) continue;
        real x, y, px, py; world_xy(p->x, p->y, &x, &y); world_xy(A->map[p->parent].x, A->map[p->parent].y, &px, &py);
        if (mind(x, px) > right + margin || maxd(x, px) < left - margin || mind(y, py) > bottom + margin || maxd(y, py) < top - margin) continue;
        fill_capsule(px, py, x, y, 6.5);
    }
    for (int i = 0; i < A->nnodes; i++) {           /* chambers: round, or flattened and lobed */
        const node_t *p = &A->map[i]; if (p->kind == K_FILLED) continue;
        real x, y, r = p->r ? p->r : 7; world_xy(p->x, p->y, &x, &y);
        if (x - r > right + margin || x + r < left - margin || y - r > bottom + margin || y + r < top - margin) continue;
        if (!p->shape) { fill_circle(x, y, r); continue; }
        real phase = (p->shape % 607) / 96.6, pts[48];
        for (int k = 0; k < 24; k++) {
            real a = k * TAU / 24, j = 1 + .09 * sin(a * 3 + phase) + .05 * sin(a * 5 - phase);
            apply(jround(x + cos(a) * r * j), jround(y + sin(a) * p->height * j), &pts[2 * k], &pts[2 * k + 1]);
        }
        fill_poly(pts, 24);
    }
    mode = OVER;
    mound_t m = mound(A);
    if (m.w > 2) {
        real pts[2 * 36]; int n = 0;
        apply(m.x - m.w, Y + 1, &pts[0], &pts[1]); n++;
        for (int k = 0; k <= 32; k++) { real x = m.x - m.w + k * m.w / 16; apply(x, Y - mound_at(m, x), &pts[2 * n], &pts[2 * n + 1]); n++; }
        apply(m.x + m.w, Y + 1, &pts[2 * n], &pts[2 * n + 1]); n++;
        ink = 0; fill_poly(pts, n);
        ink = 255;
        for (int y = (int)floor((Y - m.h) / stride) * stride; y < Y; y += stride)
            for (int x = (int)floor((m.x - m.w) / stride) * stride; x < m.x + m.w; x += stride) {
                uint32_t h = ((uint32_t)(x + 91) * 1597334677u) ^ ((uint32_t)(y + 27) * 3812015801u) ^ (uint32_t)A->seed;
                int X = x + (int)(h % (uint32_t)stride), Z = y + (int)((h >> 8) % (uint32_t)stride);
                if ((h >> 4) % 5 != 0 && Z < Y && Z > Y - mound_at(m, X) + 1.5) dot(X, Z, size);
            }
        real c = mind(4, 2 + m.h * .15), q[8];          /* the crater: an open funnel down to the entrance */
        apply(m.x - 3.5, Y + 3, &q[0], &q[1]); apply(m.x + 3.5, Y + 3, &q[2], &q[3]);
        apply(m.x + c, Y - m.h - 1, &q[4], &q[5]); apply(m.x - c, Y - m.h - 1, &q[6], &q[7]);
        fill_poly(q, 4);
    }
}

/* ------------------------------------------------------------------ the frame (index.html frame, farm branch) */
static int path_left(const path_t *p) { return p->n - p->head; }
/* The day counter, always in the top right (index.html paintDay): 5x7 pixel letters at twice view size. */
static void paint_day(int day) {
    static const uint8_t GLYPH[13][7] = {{14,17,19,21,25,17,14}, {4,12,4,4,4,4,14}, {14,17,1,2,4,8,31}, {14,17,1,6,1,17,14}, {2,6,10,18,31,2,2}, {31,16,30,1,1,17,14}, {6,8,16,30,17,17,14}, {31,1,2,4,8,8,8}, {14,17,17,14,17,17,14}, {14,17,17,15,1,2,12}, {30,17,17,17,17,17,30}, {14,17,17,31,17,17,17}, {17,17,10,4,4,4,4}};      /* 0-9, D, A, Y */
    char text[16]; int n = snprintf(text, sizeof text, "DAY %d", day), width = n * 12 - 2, x0 = VIEW_W - 14 - width, y0 = 12;
    M = (mat_t){1, 0, 0, 1, 0, 0};
    ink = 255; fill_rect(x0 - 4, y0 - 4, width + 8, 22); ink = 0;
    for (int i = 0; i < n; i++) {
        int g = text[i] == 'D' ? 10 : text[i] == 'A' ? 11 : text[i] == 'Y' ? 12 : text[i] - '0';
        if (g >= 0) for (int j = 0; j < 7; j++) for (int k = 0; k < 5; k++) if (GLYPH[g][j] >> (4 - k) & 1) fill_rect(x0 + i * 12 + k * 2, y0 + j * 2, 2, 2);
    }
}
void view_draw(view_t *v, const farm_t *A) {
    const cam_t *c = &v->cam;
    double key[4] = {c->x, c->y, c->z, 0};
    if (v->ground_rev != A->ground_rev || memcmp(key, v->ground_key, sizeof key)) {
        render_ground(v, A); v->ground_rev = A->ground_rev; memcpy(v->ground_key, key, sizeof key);
    }
    G = &v->frame; memcpy(G->px, v->ground.px, (size_t)G->w * G->h);
    camera_transform(v); mode = OVER;
    /* drawRooms */
    ink = 0;
    /* the rooms, and last the one being refilled: its store shrinks with it */
    if (A->has_colony) for (int k = 0; k < A->colony.nrooms + (A->colony.fill_node >= 0); k++) {
        const plan_t *c = &A->colony; bool closing = k == c->nrooms; int id = closing ? c->fill_node : c->rooms[k];
        const node_t *room = &A->map[id]; real x, y; world_xy(room->x, room->y, &x, &y);
        int count = room->deposits ? room->deposits : room->seeds;
        if (closing) count = (count * c->fill_left + c->fill_total - 1) / c->fill_total;
        real floor_y = y + (room->height ? room->height : room->r ? room->r : 7) * .62; double d[2];
        for (int i = 0; i < count; i++) {
            uint32_t h = farm_heap_spot(i, 5, 3.6, 2.6, id, d);
            if (room->kind == K_PANTRY) { if (h & 4) disk(x + d[0], floor_y + d[1], 2, 1); else disk(x + d[0], floor_y + d[1], 1, 2); }
            else dot(x + d[0], floor_y + d[1], 2);
        }
    }
    if (A->rain > 0) for (int i = 0; i < FARM_MAP_W / 6; i++) {     /* rain across the whole map's sky */
        real x = FARM_MAP_LEFT + fmod(i * 67, FARM_MAP_W), y = FARM_MAP_TOP + fmod(i * 39 + A->time * 95, FARM_MAP_SKY);
        line(x, y, x - 1, y + 3, 1);
    }
    mound_t mnd = mound(A);
    for (int i = 0; i < A->food; i++) {         /* the seed heap beside the mound */
        double d[2]; uint32_t h = farm_heap_spot(i, 12, 3, 2.2, 1, d); real X = mnd.x + mnd.w + 20 + d[0];
        grain(X, Y - mound_at(mnd, X) - 2 + d[1], h & 4);
    }
    for (int k = 0; k < A->nants; k++) {
        const ant_t *u = &A->ants[k]; real x, y; world_xy(u->x, u->y, &x, &y);
        int left = u->job.type ? path_left(&u->job.path) : 0;
        real q = u->job.type == J_DIG && !left && fmod(A->time, 4) < 1.35 ? sin(A->time * 13) * .65 : 0;
        real lane = left && u->y > .004 ? 1.9 : 0;
        real px = x + cos(u->angle) * q - sin(u->angle) * lane;
        real py = y - (5.5 * ANT_SCALE + mound_at(mnd, x)) * maxd(0, 1 - u->y * FARM_DEEP / 10) + q + cos(u->angle) * lane;
        insect(px, py, u->angle, u->step, A->time, u->brood.stage == B_NONE && (u->job.type == J_HAUL || u->job.type == J_FILL));
        if (u->brood.stage == B_CARRY) paint_egg(px + cos(u->angle) * 8 * ANT_SCALE, py + sin(u->angle) * 8 * ANT_SCALE);
        if (u->job.type == J_RETURNSEED || u->job.type == J_CACHE) { ink = 0; disk(px + cos(u->angle) * 8 * ANT_SCALE, py + sin(u->angle) * 8 * ANT_SCALE, 2, 1); }
    }
    /* paintQueen */
    const queen_t *qn = &A->queen;
    if (qn->room >= 0) for (int i = 0; i < A->neggs; i++) {
        const egg_t *e = &A->eggs[i]; if (e->state == E_CARRIED) continue;
        const node_t *p = &A->map[qn->room]; real ex, ey;
        world_xy(p->x + e->dx / W, p->y + e->dy / FARM_DEEP, &ex, &ey);
        const char *stage = e->state == E_STORED ? farm_brood_stage(A->time - e->stored_at) : "egg";
        if (stage[0] == 'e') paint_egg(ex, ey);
        else { ink = 0; disk(ex, ey, stage[0] == 'l' ? 4 : 5, 2); ink = 255; dot(ex - 1, ey, 1); }
    }
    real x, y; world_xy(qn->x, qn->y, &x, &y);
    real surface = (12 + mound_at(mnd, x)) * maxd(0, 1 - qn->y * FARM_DEEP / 10);
    queen_sprite(qn->step, A->time, qn->walk, (int)farm_queen_pose(qn));
    mat_t save = M;
    translate(x, y - surface); M.e = jround(M.e); M.f = jround(M.f);     /* whole screen pixels keep her fine lines */
    rotate(qn->angle); if (cos(qn->angle) < 0) scale(1, -1);
    draw_queen_image(-32, -20, 64, 40);     /* 1 sprite pixel = 1 screen pixel at zoom 0.75 */
    M = save;
    paint_day(farm_day(A));
}

/* ------------------------------------------------------------------ panel output */
void panel_from_view(uint16_t *panel, const gray_t *f) {
    static uint16_t xmap[PANEL_W]; static uint16_t lut[256]; static bool ready;
    if (!ready) { for (int x = 0; x < PANEL_W; x++) xmap[x] = (uint16_t)(x * f->w / PANEL_W); for (int g = 0; g < 256; g++) lut[g] = rgb565_gray((uint8_t)g); ready = true; }
    for (int y = 0; y < PANEL_H; y++) {
        const uint8_t *src = f->px + (size_t)(y * f->h / PANEL_H) * f->w; uint16_t *dst = panel + (size_t)y * PANEL_W;
        if (y && y * f->h / PANEL_H == (y - 1) * f->h / PANEL_H) { memcpy(dst, dst - PANEL_W, PANEL_W * 2); continue; }
        for (int x = 0; x < PANEL_W; x++) dst[x] = lut[src[xmap[x]]];
    }
}
void panel_logo(uint16_t *panel) {
    for (int i = 0; i < PANEL_W * PANEL_H; i++) panel[i] = 0xffff;
    for (int y = 0; y < LOGO_H; y++) for (int x = 0; x < LOGO_W; x++) {
        int i = y * LOGO_W + x, g = (LOGO_DATA[i >> 1] >> ((i & 1) ? 0 : 4)) & 15;
        panel[(size_t)(LOGO_Y + y) * PANEL_W + LOGO_X + x] = rgb565_gray((uint8_t)(g * 17));
    }
}
void panel_reset_bar(uint16_t *panel, double bar) {
    /* #bar: left 6vw, bottom 2.4vh, height max(4px, .9vh), width 88vw * bar, 2 px black outline */
    if (bar < 0) return;
    int x0 = 61, h = 5, y0 = PANEL_H - 14 - h, w = (int)jround(.88 * PANEL_W * clampd(bar, 0, 1));
    for (int y = y0 - 2; y < y0 + h + 2; y++) for (int x = x0 - 2; x < x0 + w + 2; x++) {
        bool inside = x >= x0 && x < x0 + w && y >= y0 && y < y0 + h;
        panel[(size_t)y * PANEL_W + x] = inside ? 0xffff : 0x0000;
    }
}
