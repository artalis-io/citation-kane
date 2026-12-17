/*
 * Payload fidelity (payload.h).
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "payload.h"

#include <string.h>

#include "../core/sha256.h"

/* ---- the lexicon ------------------------------------------------------------------------- */

static int cmp_bytes(const unsigned char *a, size_t an, const char *b) {
    size_t bn = strlen(b), m = an < bn ? an : bn;
    int c = memcmp(a, b, m);
    if (c)
        return c;
    return an < bn ? -1 : an > bn ? 1 : 0;
}

cik_status cik_pl_lexicon_load(const cik_alloc *a, const unsigned char *bytes, size_t len,
                               pl_lexicon *out) {
    memset(out, 0, sizeof *out);
    static const char magic[] = "cik-lexicon/1\n";
    if (!bytes || len < sizeof magic - 1 || memcmp(bytes, magic, sizeof magic - 1) ||
        bytes[len - 1] != '\n')
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "lexicon: not a cik-lexicon/1 file");
    size_t lines = 0;
    for (size_t i = 0; i < len; i++)
        lines += bytes[i] == '\n';
    if (lines < 4)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "lexicon: header incomplete");
    out->bytes = cik_malloc(a, len);
    out->form = cik_calloc(a, lines, sizeof *out->form);
    out->issues = cik_calloc(a, lines, sizeof *out->issues);
    if (!out->bytes || !out->form || !out->issues) {
        cik_pl_lexicon_free(a, out);
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "lexicon: out of memory");
    }
    memcpy(out->bytes, bytes, len);
    cik_sha256 s;
    cik_sha256_init(&s);
    cik_sha256_update(&s, bytes, len);
    cik_sha256_final(&s, out->digest);
    size_t line = 0, p = 0;
    while (p < len) {
        size_t e = p;
        while (bytes[e] != '\n')
            e++;
        out->bytes[e] = '\0';
        if (line == 1 && (e - p < 14 || memcmp(bytes + p, "inputs sha256:", 14)))
            goto bad;
        if (line >= 4) {
            size_t tab = p;
            while (tab < e && bytes[tab] != '\t')
                tab++;
            if (tab == p || tab + 1 >= e)
                goto bad;
            out->bytes[tab] = '\0';
            uint32_t v = 0;
            for (size_t k = tab + 1; k < e; k++) {
                if (bytes[k] < '0' || bytes[k] > '9' || v > 400000000u)
                    goto bad;
                v = v * 10u + (uint32_t)(bytes[k] - '0');
            }
            const char *f = out->bytes + p;
            if (out->n && strcmp(out->form[out->n - 1], f) >= 0)
                goto bad; /* sorted and unique */
            out->form[out->n] = f;
            out->issues[out->n] = v;
            out->n++;
        }
        line++;
        p = e + 1;
    }
    return CIK_OK;
bad:
    cik_pl_lexicon_free(a, out);
    return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "lexicon: malformed line %zu", line + 1);
}

void cik_pl_lexicon_free(const cik_alloc *a, pl_lexicon *lx) {
    cik_free(a, lx->bytes);
    cik_free(a, (void *)lx->form);
    cik_free(a, lx->issues);
    memset(lx, 0, sizeof *lx);
}

uint32_t cik_pl_lexicon_issues(const pl_lexicon *lx, const unsigned char *form, size_t n) {
    if (!lx || !n)
        return 0;
    size_t lo = 0, hi = lx->n;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        int c = cmp_bytes(form, n, lx->form[mid]);
        if (!c)
            return lx->issues[mid];
        if (c < 0)
            hi = mid;
        else
            lo = mid + 1;
    }
    return 0;
}

/* ---- token rules (tools/payload_lexicon.py follows them byte for byte) -------------------- */

static bool ws(unsigned char c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\f';
}

static bool line_break(unsigned char c) {
    return c == '\n' || c == '\r' || c == '\f';
}

static const char *const LEAD[] = {"\xe2\x80\x9e", "\xe2\x80\x9d", "\"", "'", "("};
static const char *const TAIL[] = {",", ";", ".", ":", ")", "\xe2\x80\x9d", "\"", "'"};

/* strips the leading quotation marks and bracket from [*b, e) */
static void strip_lead(const unsigned char *t, size_t *b, size_t e) {
    bool again = true;
    while (again && *b < e) {
        again = false;
        for (size_t k = 0; k < sizeof LEAD / sizeof LEAD[0]; k++) {
            size_t m = strlen(LEAD[k]);
            if (e - *b >= m && !memcmp(t + *b, LEAD[k], m)) {
                *b += m;
                again = true;
            }
        }
    }
}

/* strips the trailing punctuation and quotation marks from [b, *e) */
static void strip_tail(const unsigned char *t, size_t b, size_t *e) {
    bool again = true;
    while (again && *e > b) {
        again = false;
        for (size_t k = 0; k < sizeof TAIL / sizeof TAIL[0]; k++) {
            size_t m = strlen(TAIL[k]);
            if (*e - b >= m && !memcmp(t + *e - m, TAIL[k], m)) {
                *e -= m;
                again = true;
            }
        }
    }
}

static bool digit(unsigned char c) {
    return c >= '0' && c <= '9';
}

/* an ASCII letter or digit, or the lead byte of a Latin-1 Supplement or Latin Extended-A
 * letter (the accented letters of Hungarian); not punctuation such as „ (E2 80 9E) */
static bool alnum_or_letter(unsigned char c) {
    return digit(c) || (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= 0xC3 && c <= 0xC5);
}

/* a lower-case letter opens t[b..e): ASCII, or a Hungarian accented lower-case letter */
static bool lower_start(const unsigned char *t, size_t b, size_t e) {
    if (b >= e)
        return false;
    if (t[b] >= 'a' && t[b] <= 'z')
        return true;
    if (e - b < 2)
        return false;
    unsigned char c = t[b + 1];
    if (t[b] == 0xC3)
        return c == 0xA1 || c == 0xA9 || c == 0xAD || c == 0xB3 || c == 0xB6 || c == 0xBA ||
               c == 0xBC;
    if (t[b] == 0xC5)
        return c == 0x91 || c == 0xB1;
    return false;
}

static const char *const COORD[] = {"és",  "vagy",  "illetve", "valamint", "továbbá",
                                    "ill", "avagy", "sem",     "s"};

static bool coordinating(const unsigned char *t, size_t b, size_t e) {
    strip_lead(t, &b, e);
    strip_tail(t, b, &e);
    for (size_t k = 0; k < sizeof COORD / sizeof COORD[0]; k++)
        if (strlen(COORD[k]) == e - b && !memcmp(t + b, COORD[k], e - b))
            return true;
    return false;
}

#define FORM_MAX 256u

/* decides the break between the left token t[lb, le) and the right token t[rb, re) */
static pl_join classify(const unsigned char *t, size_t lb, size_t le, size_t rb, size_t re,
                        const pl_lexicon *lx) {
    pl_join j = {le, rb, 0, PL_SPACE, PL_BY_CHARACTERS, 0, 0};
    if (le - lb >= 2 && t[le - 1] == '-') {
        size_t cb = lb, ce = le - 1, tb = rb, te = re;
        strip_lead(t, &cb, ce);
        strip_tail(t, tb, &te);
        size_t rlb = rb;
        strip_lead(t, &rlb, re);
        if (t[rb] == ',' || coordinating(t, rb, re)) {
            j.reason = PL_SUSPENDED; /* "hit- és", "víz- , csatorna-" */
            return j;
        }
        if (cb >= ce || tb >= te) {
            j.reason = PL_UNDECIDED;
            return j;
        }
        if (digit(t[ce - 1]) && rlb < re && digit(t[rlb])) {
            j.reason = PL_KEEP_HYPHEN; /* an account, file or registration number */
            return j;
        }
        size_t cn = ce - cb, tn = te - tb;
        if (cn + tn + 1 > FORM_MAX) {
            j.reason = PL_UNDECIDED;
            return j;
        }
        unsigned char kept[FORM_MAX], dropped[FORM_MAX];
        memcpy(kept, t + cb, cn);
        kept[cn] = '-';
        memcpy(kept + cn + 1, t + tb, tn);
        memcpy(dropped, t + cb, cn);
        memcpy(dropped + cn, t + tb, tn);
        j.kept = cik_pl_lexicon_issues(lx, kept, cn + 1 + tn);
        j.dropped = cik_pl_lexicon_issues(lx, dropped, cn + tn);
        j.by = PL_BY_LEXICON;
        if (j.kept >= PL_LEXICON_MIN_ISSUES && !j.dropped)
            j.reason = PL_KEEP_HYPHEN;
        else if (j.dropped >= PL_LEXICON_MIN_ISSUES && !j.kept && lower_start(t, tb, te))
            j.reason = PL_DROP_HYPHEN;
        else
            j.reason = PL_UNDECIDED;
        return j;
    }
    if (le - lb >= 2 && t[le - 1] == '/' && alnum_or_letter(t[le - 2]) && alnum_or_letter(t[rb]))
        j.reason = PL_NONE; /* "2007/575/" "EK" */
    return j;
}

/* ---- the traversal both reading and rendering use ----------------------------------------- */

/* Calls back on every token and every break of the field. A break is a whitespace run between
 * two tokens; it is a line break when the run holds LF, CR or FF, or crosses a span boundary.
 * The leading whitespace of the field and its trailing whitespace are no breaks. */
typedef struct {
    void (*token)(void *ctx, size_t b, size_t e);
    void (*brk)(void *ctx, size_t lb, size_t le, size_t rb, size_t re, bool line);
    void *ctx;
} walker;

static void walk(const unsigned char *t, size_t n, const am_text_ref *r, const walker *w) {
    bool have = false, line = false; /* a token was seen; the pending run is a line break */
    size_t lb = 0, le = 0;           /* the last token */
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
            if (have)
                w->brk(w->ctx, lb, le, p, q, line);
            w->token(w->ctx, p, q);
            have = true;
            line = false;
            lb = p;
            le = q;
            p = q;
        }
        if (have)
            line = true; /* the next span's first token follows a boundary */
    }
}

typedef struct {
    const unsigned char *t;
    const pl_lexicon *lx;
    pl_payload *out;
    uint64_t len; /* the rendering's length so far */
} read_ctx;

static void read_token(void *ctx, size_t b, size_t e) {
    read_ctx *c = ctx;
    c->len += e - b;
}

/* the bytes a join's reason leaves in the rendering: a space, nothing, or one less (the
 * dropped hyphen) */
static int width(uint8_t reason) {
    return reason == PL_KEEP_HYPHEN || reason == PL_NONE ? 0 : reason == PL_DROP_HYPHEN ? -1 : 1;
}

static void read_break(void *ctx, size_t lb, size_t le, size_t rb, size_t re, bool line) {
    read_ctx *c = ctx;
    pl_join j = {le, rb, 0, PL_SPACE, PL_BY_CHARACTERS, 0, 0};
    if (line) {
        c->out->breaks++;
        j = classify(c->t, lb, le, rb, re, c->lx);
    }
    int w =
        c->out->overflow ? 1 : width(j.reason); /* past the bound everything renders as a space */
    j.at = w < 0 ? c->len - 1 : c->len;
    c->len = (uint64_t)((int64_t)c->len + w);
    if (j.reason == PL_SPACE)
        return; /* a word break, or a space inside a line: not stored */
    if (c->out->n == PL_JOINS_MAX) {
        c->out->overflow = true;
        c->len = (uint64_t)((int64_t)c->len - w + 1);
        return;
    }
    c->out->j[c->out->n++] = j;
}

void cik_pl_read(const unsigned char *t, size_t n, const am_text_ref *r, const pl_lexicon *lx,
                 pl_payload *out) {
    memset(out, 0, sizeof *out);
    read_ctx c = {t, lx, out, 0};
    walker w = {read_token, read_break, &c};
    walk(t, n, r, &w);
    bool normalised = false, undecided = out->overflow;
    for (uint32_t k = 0; k < out->n; k++) {
        uint8_t x = out->j[k].reason;
        undecided |= x == PL_UNDECIDED;
        normalised |= x == PL_KEEP_HYPHEN || x == PL_DROP_HYPHEN || x == PL_NONE;
        out->lexicon |= out->j[k].by == PL_BY_LEXICON;
    }
    out->cls = undecided    ? PL_AMBIGUOUS_PAYLOAD
               : normalised ? PL_VERIFIED_NORMALISATION
                            : PL_EXACT_SOURCE;
}

typedef struct {
    const unsigned char *t;
    const pl_payload *p;
    uint32_t next; /* the next join to meet, in text order */
    char *out;
    size_t cap, len;
} render_ctx;

static void emit(render_ctx *c, unsigned char b) {
    if (c->len < c->cap)
        c->out[c->len] = (char)b;
    c->len++;
}

static void render_token(void *ctx, size_t b, size_t e) {
    render_ctx *c = ctx;
    for (size_t i = b; i < e; i++)
        emit(c, c->t[i]);
}

static void render_break(void *ctx, size_t lb, size_t le, size_t rb, size_t re, bool line) {
    (void)lb;
    (void)re;
    render_ctx *c = ctx;
    uint8_t reason = PL_SPACE;
    if (line && c->next < c->p->n && c->p->j[c->next].left == le && c->p->j[c->next].right == rb)
        reason = c->p->j[c->next++].reason;
    switch (reason) {
    case PL_KEEP_HYPHEN:
    case PL_NONE:
        break;
    case PL_DROP_HYPHEN:
        c->len--; /* the hyphen, the left token's last byte (le - lb >= 2) */
        break;
    default:
        emit(c, ' ');
    }
}

size_t cik_pl_render(const unsigned char *t, size_t n, const am_text_ref *r, const pl_payload *p,
                     char *out, size_t cap) {
    static const pl_payload none = {0};
    render_ctx c = {t, p ? p : &none, 0, out, cap, 0};
    walker w = {render_token, render_break, &c};
    walk(t, n, r, &w);
    return c.len;
}

const char *cik_pl_reason_name(uint8_t reason) {
    static const char *const names[] = {
        "", "SPACE", "SUSPENDED", "KEEP_HYPHEN", "DROP_HYPHEN", "NONE", "UNDECIDED"};
    return reason <= PL_UNDECIDED ? names[reason] : "?";
}

const char *cik_pl_class_name(uint8_t cls) {
    switch (cls) {
    case PL_EXACT_SOURCE:
        return "EXACT_SOURCE";
    case PL_VERIFIED_NORMALISATION:
        return "VERIFIED_NORMALISATION";
    default:
        return "AMBIGUOUS_PAYLOAD";
    }
}
