/*
 * Phần nóng cài bằng C (R8): bộ giải Sudoku 9x9 bằng mặt nạ bit (MRV + chữ số duy nhất),
 * và tìm kiếm tập chạm có cắt tỉa cho bài toán câu đố ít gợi ý (T6).
 * Biên dịch: cc -O2 -shared -fPIC -o libsudoku_native.so sudoku_native.c
 * Thuật toán giống hệt bản Python trong backtrack.py và minclues.py.
 */
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <time.h>

/* ------------------------------------------------------------------ bộ giải 9x9 */

static int ROW[81], COL[81], BOX[81];
static int UNITS[27][9];
static int inited = 0;

static void init_tables(void) {
    if (inited) return;
    for (int i = 0; i < 81; i++) {
        ROW[i] = i / 9; COL[i] = i % 9; BOX[i] = (i / 27) * 3 + (i % 9) / 3;
    }
    for (int u = 0; u < 9; u++)
        for (int j = 0; j < 9; j++) {
            UNITS[u][j] = u * 9 + j;           /* hàng */
            UNITS[9 + u][j] = j * 9 + u;       /* cột */
            UNITS[18 + u][j] = ((u / 3) * 3 + j / 3) * 9 + (u % 3) * 3 + j % 3; /* khối */
        }
    inited = 1;
}

typedef struct {
    uint8_t cell[81];
    uint16_t rm[9], cm[9], bm[9];
    int found;
    int limit;
    long nodes;
    uint8_t sol[2][81];
    const uint8_t *ref;      /* chế độ tìm lời giải khác ref ít ô khác nhất */
    int best_diff;
    uint8_t best[81];
} State;

#define ALL 0x1FF

static inline uint16_t cand(State *s, int i) {
    return (uint16_t)(ALL & ~(s->rm[ROW[i]] | s->cm[COL[i]] | s->bm[BOX[i]]));
}

static inline void place(State *s, int i, int d) {
    uint16_t b = (uint16_t)(1u << (d - 1));
    s->cell[i] = (uint8_t)d; s->rm[ROW[i]] |= b; s->cm[COL[i]] |= b; s->bm[BOX[i]] |= b;
}

static inline void unplace(State *s, int i) {
    uint16_t b = (uint16_t)~(1u << (s->cell[i] - 1));
    s->cell[i] = 0; s->rm[ROW[i]] &= b; s->cm[COL[i]] &= b; s->bm[BOX[i]] &= b;
}

/* chữ số duy nhất + ô một ứng viên tới điểm bất động; trả về số ô đã đặt hoặc -1 nếu mâu thuẫn */
static int singles(State *s, int *stack) {
    int n = 0, changed = 1;
    while (changed) {
        changed = 0;
        for (int u = 0; u < 27; u++) {
            uint16_t once = 0, twice = 0, used = 0;
            for (int j = 0; j < 9; j++) {
                int i = UNITS[u][j];
                if (s->cell[i]) used |= (uint16_t)(1u << (s->cell[i] - 1));
                else {
                    uint16_t m = cand(s, i);
                    if (!m) return -1 - n;
                    twice |= once & m; once |= m;
                }
            }
            if ((once | used) != ALL) return -1 - n;
            uint16_t single = once & ~twice;
            if (!single) continue;
            for (int j = 0; j < 9; j++) {
                int i = UNITS[u][j];
                if (s->cell[i]) continue;
                uint16_t m = cand(s, i) & single;
                if (!m) continue;
                if (m & (m - 1)) return -1 - n;
                place(s, i, __builtin_ctz(m) + 1);
                stack[n++] = i;
                changed = 1;
            }
        }
    }
    return n;
}

static int rec(State *s) {
    int stack[81];
    s->nodes++;
    int n = singles(s, stack);
    int stop = 0;
    if (n < 0) {
        n = -1 - n;
    } else {
        int best = -1, bc = 10; uint16_t bm = 0;
        for (int i = 0; i < 81; i++) {
            if (s->cell[i]) continue;
            uint16_t m = cand(s, i);
            int c = __builtin_popcount(m);
            if (c < bc) { bc = c; best = i; bm = m; if (c <= 1) break; }
        }
        if (best < 0) {
            if (s->ref) {
                int d = 0;
                for (int i = 0; i < 81; i++) d += s->cell[i] != s->ref[i];
                if (d > 0 && d < s->best_diff) { s->best_diff = d; memcpy(s->best, s->cell, 81); }
            } else {
                memcpy(s->sol[s->found < 2 ? s->found : 1], s->cell, 81);
            }
            s->found++;
            stop = s->found >= s->limit;
        } else if (bc > 0) {
            while (bm && !stop) {
                int d = __builtin_ctz(bm) + 1; bm &= bm - 1;
                place(s, best, d);
                stop = rec(s);
                unplace(s, best);
            }
        }
    }
    for (int k = n - 1; k >= 0; k--) unplace(s, stack[k]);
    return stop;
}

/* Giải lưới 81 ô (0 = trống). Trả về số lời giải tìm được (≤ limit), -1 nếu gợi ý tự mâu thuẫn.
 * out: 2*81 byte cho tối đa hai lời giải; nodes: số nút duyệt. */
int sudoku_solve(const uint8_t *grid, int limit, uint8_t *out, long *nodes) {
    init_tables();
    State s; memset(&s, 0, sizeof s);
    s.limit = limit < 1 ? 1 : limit;
    for (int i = 0; i < 81; i++) {
        int d = grid[i];
        if (!d) continue;
        if (d > 9) return -1;
        uint16_t b = (uint16_t)(1u << (d - 1));
        if ((s.rm[ROW[i]] | s.cm[COL[i]] | s.bm[BOX[i]]) & b) return -1;
        place(&s, i, d);
    }
    rec(&s);
    if (out) memcpy(out, s.sol, 2 * 81);
    if (nodes) *nodes = s.nodes;
    return s.found;
}

/* Lời giải của grid khác ref ít ô nhất trong `limit` lời giải đầu; trả về số ô khác (0 nếu không có). */
static int closest_other(const uint8_t *grid, const uint8_t *ref, int limit, uint8_t *out) {
    init_tables();
    State s; memset(&s, 0, sizeof s);
    s.limit = limit; s.ref = ref; s.best_diff = 1000;
    for (int i = 0; i < 81; i++) if (grid[i]) place(&s, i, grid[i]);
    rec(&s);
    if (s.best_diff == 1000) return 0;
    memcpy(out, s.best, 81);
    return s.best_diff;
}

/* ------------------------------------------------------------------ tập chạm (T6) */
/*
 * Cấu trúc theo McGuire và cộng sự (2014): bảng tối đa MAXS tập không thể tránh; với mỗi ô c có
 * vectơ bit HIT[c] trên chỉ số tập (bit t = 1 nếu ô c thuộc tập t). Tập chưa bị chạm ở độ sâu d là
 * vectơ UNHIT[d]; chọn thêm ô c: UNHIT[d+1] = UNHIT[d] & ~HIT[c] (W phép AND, không cấp phát).
 */
#define MAXS 4096
#define W (MAXS / 64)
#define MAXK 40

typedef struct { uint64_t lo, hi; } Set81;

static inline int popc(Set81 a) { return __builtin_popcountll(a.lo) + __builtin_popcountll(a.hi); }

typedef struct {
    uint8_t grid[81];
    Set81 sets[MAXS]; int nsets;
    uint64_t hit[81][W];
    uint64_t unhit[MAXK + 2][W];
    int words;               /* số từ đang dùng = ceil(nsets/64) */
    int k;
    long nodes, checks, dropped;
    double deadline;
    int timed_out;
    Set81 result; int have_result;
} Search;

static double now_sec(void) {
    struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec + ts.tv_nsec * 1e-9;
}

static inline int cell_in(Set81 a, int i) {
    return i < 64 ? (int)((a.lo >> i) & 1) : (int)((a.hi >> (i - 64)) & 1);
}

/* thêm tập; trả về chỉ số hoặc -1 nếu bảng đầy */
static int add_set(Search *S, Set81 x) {
    if (S->nsets >= MAXS) { S->dropped++; return -1; }
    int t = S->nsets++;
    S->sets[t] = x;
    for (int i = 0; i < 81; i++) if (cell_in(x, i)) S->hit[i][t >> 6] |= 1ull << (t & 63);
    S->words = (S->nsets + 63) / 64;
    return t;
}

/* 1 nếu chosen xác định duy nhất lưới; ngược lại trả về 0 và *out = tập không thể tránh mới */
static int check(Search *S, Set81 chosen, Set81 *outset) {
    uint8_t g[81], out[162]; long nd;
    S->checks++;
    for (int i = 0; i < 81; i++) g[i] = cell_in(chosen, i) ? S->grid[i] : 0;
    int f = sudoku_solve(g, 2, out, &nd);
    for (int t = 0; t < f && t < 2; t++) {
        if (memcmp(out + 81 * t, S->grid, 81) != 0) {
            Set81 d = {0, 0};
            for (int i = 0; i < 81; i++)
                if (out[81 * t + i] != S->grid[i]) { if (i < 64) d.lo |= 1ull << i; else d.hi |= 1ull << (i - 64); }
            /* thu nhỏ: xóa G trên d, tìm cách điền lại khác G ít ô khác nhất; lặp tới khi không giảm */
            for (int it = 0; it < 4; it++) {
                uint8_t h[81], o2[81];
                for (int i = 0; i < 81; i++) h[i] = cell_in(d, i) ? 0 : S->grid[i];
                int c = closest_other(h, S->grid, 256, o2);
                if (c == 0 || c >= popc(d)) break;
                d.lo = d.hi = 0;
                for (int i = 0; i < 81; i++)
                    if (o2[i] != S->grid[i]) { if (i < 64) d.lo |= 1ull << i; else d.hi |= 1ull << (i - 64); }
            }
            *outset = d;
            return 0;
        }
    }
    return 1;
}

static int dfs(Search *S, Set81 chosen, Set81 forb, int depth) {
    S->nodes++;
    if ((S->nodes & 65535) == 0 && now_sec() > S->deadline) { S->timed_out = 1; return 1; }
    uint64_t *U = S->unhit[depth];
    for (;;) {
        int any = 0;
        for (int w = 0; w < S->words; w++) if (U[w]) { any = 1; break; }
        if (any) break;
        Set81 d;
        if (check(S, chosen, &d)) { S->result = chosen; S->have_result = 1; return 1; }
        int t = add_set(S, d);
        if (t < 0) {
            /* bảng đầy: không thể ghi nhận tập mới, coi nút này thất bại (vẫn đúng đắn: chỉ bỏ sót
               khi lẽ ra phải thêm ô; tìm kiếm khi đó không còn đầy đủ) */
            return 0;
        }
        /* d rời mọi tập ô đã chọn ở tổ tiên nên chưa bị chạm ở mọi độ sâu 0..depth */
        for (int e = 0; e <= depth; e++) S->unhit[e][t >> 6] |= 1ull << (t & 63);
    }
    int remaining = S->k - depth;
    if (remaining <= 0) return 0;
    /* duyệt tập chưa bị chạm theo chỉ số (tập nhỏ trước): cắt tỉa tập bị cấm hết, chọn tập khả dụng
       nhỏ nhất trong 64 tập đầu, và tính cận dưới tham lam các tập rời nhau */
    int best = -1, bestc = 1000, seen = 0, lb = 0;
    Set81 used = {0, 0};
    for (int w = 0; w < S->words; w++) {
        uint64_t m = U[w];
        while (m) {
            int t = (w << 6) + __builtin_ctzll(m); m &= m - 1;
            Set81 a = S->sets[t];
            a.lo &= ~forb.lo; a.hi &= ~forb.hi;
            if (!a.lo && !a.hi) return 0;
            if (seen < 64) {
                int c = popc(a);
                if (c < bestc) { bestc = c; best = t; }
                seen++;
            }
            if (!(a.lo & used.lo) && !(a.hi & used.hi)) {
                used.lo |= a.lo; used.hi |= a.hi;
                if (++lb > remaining) return 0;
            }
        }
    }
    Set81 b = S->sets[best];
    b.lo &= ~forb.lo; b.hi &= ~forb.hi;
    /* thứ tự ô trong nhánh: ô chạm nhiều tập chưa bị chạm nhất trước (tham lam) */
    int cells[81], score[81], nc = 0;
    for (int i = 0; i < 81; i++) {
        if (!cell_in(b, i)) continue;
        int sc = 0;
        for (int w = 0; w < S->words; w++) sc += __builtin_popcountll(U[w] & S->hit[i][w]);
        int j = nc++;
        while (j > 0 && score[j - 1] < sc) { cells[j] = cells[j - 1]; score[j] = score[j - 1]; j--; }
        cells[j] = i; score[j] = sc;
    }
    Set81 f = forb;
    uint64_t *V = S->unhit[depth + 1];
    for (int q = 0; q < nc; q++) {
        int i = cells[q];
        for (int w = 0; w < S->words; w++) V[w] = U[w] & ~S->hit[i][w];
        Set81 c2 = chosen;
        if (i < 64) c2.lo |= 1ull << i; else c2.hi |= 1ull << (i - 64);
        if (dfs(S, c2, f, depth + 1)) return 1;
        if (i < 64) f.lo |= 1ull << i; else f.hi |= 1ull << (i - 64);
    }
    return 0;
}

/* Tìm tập gợi ý cỡ ≤ k xác định duy nhất grid.
 * sets: mảng 2*nsets uint64 (lo, hi) các tập không thể tránh ban đầu (nên sắp theo cỡ tăng).
 * Trả về: 1 tìm thấy (out_mask = lo, hi), 0 duyệt hết không có, -1 hết giờ, -2 bảng tập bị đầy
 * (khi không tìm thấy thì không khẳng định được là không tồn tại).
 * stats: [nodes, checks, tổng số tập cuối cùng]. */
int hitting_search(const uint8_t *grid, int k, const uint64_t *sets, int nsets, double time_limit,
                   uint64_t *out_mask, long *stats) {
    init_tables();
    if (k > MAXK) k = MAXK;
    Search *S = (Search *)calloc(1, sizeof(Search));
    if (!S) return -3;
    memcpy(S->grid, grid, 81);
    S->k = k;
    for (int t = 0; t < nsets && t < MAXS; t++) { Set81 x = {sets[2 * t], sets[2 * t + 1]}; add_set(S, x); }
    for (int t = 0; t < S->nsets; t++) S->unhit[0][t >> 6] |= 1ull << (t & 63);
    S->deadline = now_sec() + time_limit;
    Set81 z = {0, 0};
    dfs(S, z, z, 0);
    stats[0] = S->nodes; stats[1] = S->checks; stats[2] = S->nsets;
    int ret;
    if (S->have_result) { out_mask[0] = S->result.lo; out_mask[1] = S->result.hi; ret = 1; }
    else if (S->timed_out) ret = -1;
    else ret = S->dropped ? -2 : 0;
    free(S);
    return ret;
}
