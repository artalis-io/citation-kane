/*
 * Typographic fidelity of a payload (typography.h).
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "typography.h"

#include <string.h>

#include "../core/sha256.h"

/* TY_TABLE: units with an exponent (superscript) and chemical formulas (subscript), each
 * located in the corpus's PDFs with its digit raised or lowered (the receipt) */
static const struct {
    const char *w;
    uint8_t kind;
} TABLE[] = {
    {"m2", TY_SUPER},  {"m3", TY_SUPER},  {"cm2", TY_SUPER}, {"cm3", TY_SUPER}, {"mm2", TY_SUPER},
    {"mm3", TY_SUPER}, {"dm2", TY_SUPER}, {"dm3", TY_SUPER}, {"km2", TY_SUPER}, {"Nm3", TY_SUPER},
    {"CO2", TY_SUB},   {"SO2", TY_SUB},   {"NO2", TY_SUB},   {"SF6", TY_SUB},   {"CH4", TY_SUB},
    {"NH3", TY_SUB},   {"NF3", TY_SUB},   {"SO3", TY_SUB},
};

#define TABLE_N (sizeof TABLE / sizeof TABLE[0])

static bool ws(unsigned char c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\f';
}

static bool line_break(unsigned char c) {
    return c == '\n' || c == '\r' || c == '\f';
}

static bool ascii_letter(unsigned char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
}

static bool digit(unsigned char c) {
    return c >= '0' && c <= '9';
}

/* a mark that never opens a printed line: the break before it is a baseline change */
static bool closing_mark(const unsigned char *t, size_t n, size_t i) {
    static const char marks[] = ",.;:)/-!?";
    if (i >= n)
        return false;
    if (memchr(marks, t[i], sizeof marks - 1))
        return true;
    /* ” (E2 80 9D) and ’ (E2 80 99) */
    return i + 2 < n && t[i] == 0xE2 && t[i + 1] == 0x80 && (t[i + 2] == 0x9D || t[i + 2] == 0x99);
}

static uint8_t lookup(const unsigned char *t, size_t b, size_t e) {
    for (size_t k = 0; k < TABLE_N; k++)
        if (strlen(TABLE[k].w) == e - b && memcmp(TABLE[k].w, t + b, e - b) == 0)
            return (uint8_t)k;
    return TY_NO_ENTRY;
}

/* the field's tokens: whitespace runs split them, inside spans (payload.c's walk) */
typedef struct {
    void (*token)(void *ctx, size_t b, size_t e);
    void (*brk)(void *ctx, size_t lb, size_t le, size_t rb, size_t re, bool line);
    void *ctx;
} walker;

static void walk(const unsigned char *t, size_t n, const am_text_ref *r, const walker *w) {
    bool have = false, line = false;
    size_t lb = 0, le = 0;
    uint32_t count = r->count < AM_SPANS_MAX ? r->count : AM_SPANS_MAX;
    for (uint32_t k = 0; k < count; k++) {
        size_t b = (size_t)r->spans[k].begin, e = (size_t)r->spans[k].end;
        if (e > n)
            e = n;
        size_t p = b;
        while (p < e) {
            if (ws(t[p])) {
                line |= line_break(t[p]);
                p++;
                continue;
            }
            size_t q = p;
            while (q < e && !ws(t[q]))
                q++;
            if (have && w->brk)
                w->brk(w->ctx, lb, le, p, q, line);
            w->token(w->ctx, p, q);
            have = true;
            line = false;
            lb = p;
            le = q;
            p = q;
        }
        if (have)
            line = true;
    }
}

typedef struct {
    const unsigned char *t;
    size_t n;
    ty_payload *out;
} read_ctx;

static void read_token(void *ctx, size_t b, size_t e) {
    read_ctx *c = ctx;
    const unsigned char *t = c->t;
    size_t d = e;
    while (d > b && digit(t[d - 1]))
        d--;
    size_t l = d;
    while (l > b && ascii_letter(t[l - 1]))
        l--;
    if (d == e || e - d > 2 || l == d)
        return; /* no letters followed by one or two digits */
    if (l > b && t[l - 1] >= 0x80)
        return; /* the letters go on in an accented letter: a word, not a symbol */
    size_t s = e;
    bool brk = false;
    while (s < c->n && ws(t[s]))
        brk |= line_break(t[s++]);
    if (!brk || s >= c->n)
        return; /* the digit stays on its line: plain in the print */
    uint8_t entry = lookup(t, l, e);
    bool mark = closing_mark(t, c->n, s);
    if (entry == TY_NO_ENTRY && !mark)
        return; /* a word break after a token the table does not hold, as before */
    ty_site site = {d, e, s, TY_UNDECIDED, 0, entry};
    if (entry != TY_NO_ENTRY && mark) {
        site.kind = TABLE[entry].kind;
        site.glued = 1;
    }
    ty_payload *o = c->out;
    if (site.kind == TY_UNDECIDED)
        o->ambiguous = true;
    if (o->n == TY_SITES_MAX) {
        o->overflow = true;
        o->ambiguous = true;
        return;
    }
    o->s[o->n++] = site;
}

static void no_token(void *ctx, size_t b, size_t e) {
    (void)ctx;
    (void)b;
    (void)e;
}

/* an established site's break must be the field's own next break, to the mark: where the
 * field goes on elsewhere (a span boundary over removed text), the glued rendering is not
 * established */
static void check_break(void *ctx, size_t lb, size_t le, size_t rb, size_t re, bool line) {
    (void)lb;
    (void)re;
    (void)line;
    read_ctx *c = ctx;
    for (uint32_t k = 0; k < c->out->n; k++) {
        ty_site *s = &c->out->s[k];
        if (s->end == le && s->kind != TY_UNDECIDED && s->right != rb) {
            s->kind = TY_UNDECIDED;
            s->glued = 0;
            c->out->ambiguous = true;
        }
    }
}

void cik_ty_read(const unsigned char *t, size_t n, const am_text_ref *r, ty_payload *out) {
    memset(out, 0, sizeof *out);
    read_ctx c = {t, n, out};
    walker w = {read_token, NULL, &c};
    walk(t, n, r, &w);
    walker v = {no_token, check_break, &c};
    if (out->n)
        walk(t, n, r, &v);
}

/* ---- rendering ---------------------------------------------------------------------------- */

typedef struct {
    const unsigned char *t;
    const pl_payload *p;
    const ty_payload *y;
    uint32_t next; /* the next payload join, in text order */
    uint32_t site; /* the next site, in text order */
    char *out;
    size_t cap, len;
} render_ctx;

static void emit(render_ctx *c, unsigned char b) {
    if (c->len < c->cap)
        c->out[c->len] = (char)b;
    c->len++;
}

/* the superscript or subscript of digit d, UTF-8 */
static void emit_script(render_ctx *c, uint8_t kind, unsigned char d) {
    unsigned v = (unsigned)(d - '0');
    if (kind == TY_SUPER && (v == 1 || v == 2 || v == 3)) {
        emit(c, 0xC2);
        emit(c, v == 1 ? 0xB9 : v == 2 ? 0xB2 : 0xB3);
    } else if (kind == TY_SUPER) {
        emit(c, 0xE2);
        emit(c, 0x81);
        emit(c, (unsigned char)(0xB0 + v));
    } else {
        emit(c, 0xE2);
        emit(c, 0x82);
        emit(c, (unsigned char)(0x80 + v));
    }
}

static const ty_site *established_at(const ty_payload *y, size_t end) {
    for (uint32_t k = 0; k < y->n; k++)
        if (y->s[k].end == end && y->s[k].kind != TY_UNDECIDED)
            return &y->s[k];
    return NULL;
}

static void render_token(void *ctx, size_t b, size_t e) {
    render_ctx *c = ctx;
    const ty_site *s = established_at(c->y, e);
    size_t at = s && s->at >= b ? (size_t)s->at : e;
    for (size_t i = b; i < at; i++)
        emit(c, c->t[i]);
    for (size_t i = at; i < e; i++)
        emit_script(c, s->kind, c->t[i]);
}

static void render_break(void *ctx, size_t lb, size_t le, size_t rb, size_t re, bool line) {
    (void)lb;
    (void)re;
    render_ctx *c = ctx;
    uint8_t reason = PL_SPACE;
    if (line && c->next < c->p->n && c->p->j[c->next].left == le && c->p->j[c->next].right == rb)
        reason = c->p->j[c->next++].reason;
    const ty_site *s = established_at(c->y, le);
    if (s && s->glued && s->right == rb && reason == PL_SPACE)
        return; /* the script and the mark after it: no space in the print */
    switch (reason) {
    case PL_KEEP_HYPHEN:
    case PL_NONE:
        break;
    case PL_DROP_HYPHEN:
        c->len--;
        break;
    default:
        emit(c, ' ');
    }
}

size_t cik_ty_render(const unsigned char *t, size_t n, const am_text_ref *r, const pl_payload *p,
                     const ty_payload *y, char *out, size_t cap) {
    static const pl_payload none = {0};
    static const ty_payload nosite = {0};
    render_ctx c = {t, p ? p : &none, y ? y : &nosite, 0, 0, out, cap, 0};
    walker w = {render_token, render_break, &c};
    walk(t, n, r, &w);
    return c.len;
}

/* ---- identity ----------------------------------------------------------------------------- */

static void put(cik_sha256 *s, const void *p, size_t n) {
    uint8_t len[8];
    for (unsigned i = 0; i < 8; i++)
        len[i] = (uint8_t)((uint64_t)n >> (56 - 8 * i));
    cik_sha256_update(s, len, 8);
    cik_sha256_update(s, p, n);
}

static void put_u64(cik_sha256 *s, uint64_t v) {
    uint8_t b[8];
    for (unsigned i = 0; i < 8; i++)
        b[i] = (uint8_t)(v >> (56 - 8 * i));
    put(s, b, 8);
}

void cik_ty_bind(const ty_payload y[4], uint8_t record[32]) {
    bool any = false;
    for (unsigned k = 0; k < 4; k++)
        any |= y[k].n != 0 || y[k].overflow;
    if (!any)
        return;
    cik_sha256 s;
    cik_sha256_init(&s);
    put(&s, TY_TABLE, sizeof TY_TABLE - 1);
    put(&s, record, 32);
    for (unsigned k = 0; k < 4; k++) {
        put_u64(&s, y[k].n);
        put_u64(&s, y[k].overflow);
        for (uint32_t m = 0; m < y[k].n && m < TY_SITES_MAX; m++) {
            const ty_site *x = &y[k].s[m];
            put_u64(&s, x->at);
            put_u64(&s, x->end);
            put_u64(&s, x->right);
            put_u64(&s, x->kind);
            put_u64(&s, x->glued);
            put_u64(&s, x->entry);
        }
    }
    cik_sha256_final(&s, record);
}

const char *cik_ty_entry(uint8_t k) {
    return k < TABLE_N ? TABLE[k].w : "";
}

const char *cik_ty_kind_name(uint8_t kind) {
    switch (kind) {
    case TY_SUPER:
        return "SUPER";
    case TY_SUB:
        return "SUB";
    default:
        return "UNDECIDED";
    }
}
