/*
 * The amendment parser (version 2, A2): see amend.h and
 * docs/design/v2-amendments.md § 9a. Stages, each a function of the text,
 * its units and its citations:
 *   quotations -> carriers -> recognition -> instruction parsing ->
 *   target resolution -> atomic expansion -> (temporal resolution: next)
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "amend.h"
#include "../quote/quote.h"
#include "../verify/verify.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>

/* An address written in full or as an explicit failure: a truncated address
 * would name another unit, so one too long for its buffer becomes
 * SEG_ADDRESS_FAILED, which every address built on it inherits and the
 * acceptance validator refuses (addresses stay far below the buffer in
 * practice). */
#if defined(__GNUC__)
__attribute__((format(printf, 3, 4)))
#endif
static void addr_printf(char *dst, size_t cap, const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(dst, cap, fmt, ap);
    va_end(ap);
    if (n < 0 || (size_t)n >= cap) /* an explicit failure, inherited by every address built on it */
        snprintf(dst, cap, "%s", SEG_ADDRESS_FAILED);
}

/* ---- small text helpers --------------------------------------------------- */

typedef struct {
    const unsigned char *t;
    size_t n;
} am_text;

static bool is_space(unsigned char c);

/* text[0..n) into dst (cap bytes), cut at a character boundary: never half a
 * UTF-8 character */
static void copy_text(char *dst, size_t cap, const unsigned char *text, size_t n) {
    if (cap == 0)
        return;
    if (n > cap - 1) {
        n = cap - 1;
        while (n > 0 && (text[n] & 0xC0) == 0x80)
            n--;
    }
    memcpy(dst, text, n);
    dst[n] = '\0';
}

/* Does needle match at t[i..]? A space in the needle matches any run of
 * whitespace (the gazette breaks lines anywhere); returns the end, or 0. */
static size_t match_at(const unsigned char *t, size_t n, size_t i, const char *needle) {
    for (const unsigned char *p = (const unsigned char *)needle; *p; p++) {
        if (*p == ' ') {
            if (i >= n || !is_space(t[i]))
                return 0;
            while (i < n && is_space(t[i]))
                i++;
            continue;
        }
        if (i >= n || t[i] != *p)
            return 0;
        i++;
    }
    return i;
}

/* The first occurrence of needle in t[from, to), or SIZE_MAX. */
static size_t find(am_text x, size_t from, size_t to, const char *needle) {
    if (to > x.n)
        to = x.n;
    for (size_t i = from; i < to; i++)
        if (x.t[i] == (unsigned char)needle[0]) {
            size_t e = match_at(x.t, to, i, needle);
            if (e)
                return i;
        }
    return SIZE_MAX;
}

static size_t rfind(am_text x, size_t from, size_t to, const char *needle) {
    size_t k = strlen(needle);
    if (to > x.n)
        to = x.n;
    for (size_t i = to; i >= from + k && i > 0; i--)
        if (memcmp(x.t + i - k, needle, k) == 0)
            return i - k;
    return SIZE_MAX;
}

static bool is_space(unsigned char c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\f';
}

#define OPEN_Q "\xE2\x80\x9E"   /* „ */
#define CLOSE_Q "\xE2\x80\x9D"  /* ” */
#define CLOSE_Q2 "\xE2\x80\x9C" /* “ */

/* ---- stage 1: quotations ----------------------------------------------------- */

typedef struct {
    size_t open, close; /* byte offset of „ and of its closing mark (or recovered boundary) */
    uint8_t why;        /* qt_reason: QT_EXPLICIT, or how the boundary was recovered */
} am_quote;

typedef struct {
    am_quote *q;
    size_t n, cap;
} am_quotes;

static cik_status push_quote(const cik_alloc *a, am_quotes *qs, size_t open, size_t close) {
    if (qs->n == qs->cap) {
        size_t cap = qs->cap ? qs->cap * 2 : 64, bytes;
        if (cik_mul_overflow(cap, sizeof *qs->q, &bytes))
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "amend: too many quotations");
        am_quote *q = cik_realloc(a, qs->q, bytes);
        if (!q)
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "amend: out of memory");
        qs->q = q;
        qs->cap = cap;
    }
    qs->q[qs->n].open = open;
    qs->q[qs->n].close = close;
    qs->q[qs->n].why = QT_EXPLICIT;
    qs->n++;
    return CIK_OK;
}

/* Stage 1 is the shared quotation analysis (src/quote/quote.h): the
 * quotations and their closing reasons, and the gaps, which go to the output. */
static cik_status quotations(const cik_alloc *a, am_text x, const char *key, am_quotes *out,
                             am_edits *edits) {
    qt_quotes q;
    cik_status st = cik_quote_build(a, x.t, x.n, key, &q);
    for (size_t i = 0; st == CIK_OK && i < q.n; i++) {
        st = push_quote(a, out, q.q[i].open, q.q[i].close);
        if (st == CIK_OK)
            out->q[out->n - 1].why = q.q[i].why;
    }
    for (size_t i = 0; st == CIK_OK && i < q.ng; i++) {
        if (edits->ng == edits->gcap) {
            size_t cap = edits->gcap ? edits->gcap * 2 : 4, bytes;
            if (cik_mul_overflow(cap, sizeof *edits->g, &bytes)) {
                st = cik_fail(CIK_ERROR_OUT_OF_MEMORY, "amend: too many gaps");
                break;
            }
            am_gap *g = cik_realloc(a, edits->g, bytes);
            if (!g) {
                st = cik_fail(CIK_ERROR_OUT_OF_MEMORY, "amend: out of memory");
                break;
            }
            edits->g = g;
            edits->gcap = cap;
        }
        am_gap *g = &edits->g[edits->ng++];
        memset(g, 0, sizeof *g);
        g->open = q.g[i].open;
        g->close = q.g[i].close;
        g->line = q.g[i].line;
        g->why = q.g[i].why;
    }
    cik_quote_free(a, &q);
    return st;
}

/* The quotation holding byte i, or NULL. */
static const am_quote *quote_at(const am_quotes *qs, size_t i) {
    size_t lo = 0, hi = qs->n;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        if (qs->q[mid].close <= i)
            lo = mid + 1;
        else
            hi = mid;
    }
    if (lo < qs->n && qs->q[lo].open <= i && i < qs->q[lo].close)
        return &qs->q[lo];
    return NULL;
}

/* ---- stage 2: carriers --------------------------------------------------------- */

static bool is_provision(seg_kind k) {
    return k == SEG_SECTION || k == SEG_PARAGRAPH || k == SEG_POINT || k == SEG_SUBPOINT ||
           k == SEG_ITEM;
}

typedef struct {
    size_t unit;
    size_t body_start, body_end; /* the carrier's own text */
    size_t open_start, open_end; /* a list item's parent's opening words, or empty */
    size_t close_start, close_end;
} am_carrier;

/* ---- stage 3: recognition ------------------------------------------------------ */

/* Does the unquoted part of t[from, to) contain needle? */
static size_t find_unquoted(am_text x, const am_quotes *qs, size_t from, size_t to,
                            const char *needle) {
    size_t i = from;
    for (;;) {
        size_t k = find(x, i, to, needle);
        if (k == SIZE_MAX)
            return SIZE_MAX;
        if (!quote_at(qs, k))
            return k;
        i = k + 1;
    }
}

typedef struct {
    size_t from, to;
} am_range;

static size_t find_in(am_text x, const am_quotes *qs, const am_range *r, size_t nr,
                      const char *needle) {
    for (size_t i = 0; i < nr; i++) {
        size_t k = find_unquoted(x, qs, r[i].from, r[i].to, needle);
        if (k != SIZE_MAX)
            return k;
    }
    return SIZE_MAX;
}

static am_operation recognise(am_text x, const am_quotes *qs, const am_range *r, size_t nr) {
#define HAS(s) (find_in(x, qs, r, nr, (s)) != SIZE_MAX)
    /* "XIV. Fejezet címének helyébe a következő rendelkezés lép": the word
     * "cím" standing alone, never the end of "alcíme" */
    if (HAS("helyébe a következő cím lép") || HAS(" címe helyébe a következő") ||
        HAS(" címének helyébe a következő"))
        return AM_REPLACE_TITLE;
    if (HAS("szöveggel lép hatályba"))
        return AM_PRE_COMMENCEMENT_CHANGE;
    if (HAS("Nem lép hatályba") || HAS("nem lép hatályba"))
        return AM_CANCEL_COMMENCEMENT;
    /* "veszti", "veszíti" (both in use), "hatályukat vesztik" */
    if (HAS("atályát veszti") || HAS("atályát veszíti") || HAS("atályukat veszti") ||
        HAS("atályukat veszíti"))
        return HAS("szövegrész") ? AM_REPEAL_TEXT : AM_REPEAL;
    if (HAS("szövegrész helyébe") || HAS("szövegrészek helyébe") || HAS("szövegrész helyett"))
        return AM_REPLACE_TEXT;
    /* "helyébe következő": the article dropped (41/2012. VM rendelet, by 68/2013.) */
    if (HAS("helyébe a következő") || HAS("helyébe következő") || HAS("szerint módosul") ||
        HAS("helyébe az alábbi"))
        return AM_REENACT;
    if (HAS("egészül ki"))
        return AM_INSERT;
    if (HAS("megsemmisíti"))
        return AM_ANNUL;
    if (HAS("helyébe") || HAS("szövegrész") || HAS("módosul"))
        return AM_UNRESOLVED;
    return (am_operation)0;
#undef HAS
}

/* ---- stage 4: target resolution ------------------------------------------------ */

static void copy_addr(char *dst, const char *src) {
    addr_printf(dst, AM_ADDRESS_MAX, "%s", src); /* in full, or the explicit failure */
}

/* The instrument part of an address: "TV/2012/1 § 6 (1)" -> "TV/2012/1". */
static size_t instrument_len(const char *addr) {
    const char *sp = strchr(addr, ' ');
    return sp ? (size_t)(sp - addr) : strlen(addr);
}

typedef struct {
    am_target t[AM_TARGETS_MAX];
    uint32_t n;
    uint32_t incomplete;
} am_targets;

static void add_target(am_targets *ts, const char *from, const char *to, const char *inherit,
                       uint8_t kind, size_t eb, size_t ee) {
    if (ts->n == AM_TARGETS_MAX)
        return;
    am_target *t = &ts->t[ts->n];
    t->from[0] = t->to[0] = '\0';
    t->ev_kind = kind;
    t->ev.begin = eb;
    t->ev.end = ee;
    if (from[0] == '?' && inherit && inherit[0]) {
        /* "? § 9 (3)": the act from the parent's opening words */
        addr_printf(t->from, sizeof t->from, "%s%s", inherit, from + 1);
        if (to && to[0] == '?')
            addr_printf(t->to, sizeof t->to, "%s%s", inherit, to + 1);
    } else if (from[0] == '?') {
        ts->incomplete |= AM_INC_TARGET_PARTIAL;
        return;
    } else {
        copy_addr(t->from, from);
        if (to)
            copy_addr(t->to, to);
    }
    for (uint32_t i = 0; i < ts->n; i++)
        if (strcmp(ts->t[i].from, t->from) == 0 && strcmp(ts->t[i].to, t->to) == 0)
            return;
    ts->n++;
}

/* The act the instruction amends: the first instrument cited outside
 * quotations with units of it ("… szóló 247/2014. … rendelet módosításáról
 * szóló 102/2017. … rendelet 9. § (3) bekezdése": the second), else the
 * first instrument cited at all, else "". */
/* Is citation c part of the next citation's title: only "…ról/…ről [szóló]"
 * between them ("… 2009. évi XXXVII. törvény végrehajtásáról 153/2009. …
 * FVM rendelet", "szóló" dropped)? */
static bool in_next_title(am_text x, const cik_result *cits, size_t i) {
    if (i + 1 >= cik_result_count(cits))
        return false;
    const cik_citation *c = cik_result_get(cits, i), *d = cik_result_get(cits, i + 1);
    if (d->start <= c->end || d->start - c->end > 60)
        return false;
    size_t b = c->end, e = d->start;
    while (b < e && is_space(x.t[b]))
        b++;
    while (e > b && is_space(x.t[e - 1]))
        e--;
    if (e - b >= 6 && memcmp(x.t + e - 6, "sz\xC3\xB3l\xC3\xB3", 6) == 0) { /* "szóló" */
        e -= 6;
        while (e > b && is_space(x.t[e - 1]))
            e--;
    }
    for (size_t k = b; k < e; k++)
        if (is_space(x.t[k]) || x.t[k] == ',')
            return false; /* one word only */
    return e - b >= 5 &&
           (memcmp(x.t + e - 4, "r\xC3\xB3l", 4) == 0 || memcmp(x.t + e - 4, "r\xC5\x91l", 4) == 0);
}

static void subject(am_text x, const cik_result *cits, const am_quotes *qs, size_t from, size_t to,
                    const char *self, bool ambiguous, char *out) {
    out[0] = '\0';
    char first[AM_ADDRESS_MAX] = "";
    size_t n = cik_result_count(cits);
    for (size_t i = 0; i < n; i++) {
        const cik_citation *c = cik_result_get(cits, i);
        if (c->start < from || c->start >= to || quote_at(qs, c->start))
            continue;
        if (c->status != CIK_RESOLVED || !c->target_count || c->targets[0].from[0] == '?')
            continue;
        if (c->basis == CIK_BASIS_CONTEXT)
            continue; /* the amending instrument itself, from context: not the subject */
        const char *f = c->targets[0].from;
        size_t k = instrument_len(f);
        if (k >= AM_ADDRESS_MAX)
            k = AM_ADDRESS_MAX - 1;
        if (!first[0] && !in_next_title(x, cits, i)) {
            memcpy(first, f, k);
            first[k] = '\0';
        }
        if (f[k] == ' ') { /* units of it */
            memcpy(out, f, k);
            out[k] = '\0';
            return;
        }
    }
    memcpy(out, first, sizeof first);
    if (out[0] || !ambiguous)
        return;
    /* nothing cited outright ("A Rendelet a) 1. § (3) …", a short name the
     * scanner does not take for a citation): an ambiguous citation whose
     * readings name exactly one other instrument names the act */
    for (size_t i = 0; i < n; i++) {
        const cik_citation *c = cik_result_get(cits, i);
        if (c->start < from || c->start >= to || quote_at(qs, c->start) ||
            c->status != CIK_AMBIGUOUS)
            continue;
        char other[AM_ADDRESS_MAX] = "";
        bool unique = true;
        for (size_t k = 0; k < c->target_count; k++) {
            const char *f = c->targets[k].from;
            if (f[0] == '?' || c->basis == CIK_BASIS_CONTEXT)
                continue;
            size_t kl = instrument_len(f);
            if (kl >= AM_ADDRESS_MAX)
                continue;
            char inst[AM_ADDRESS_MAX];
            memcpy(inst, f, kl);
            inst[kl] = '\0';
            if (strcmp(inst, self) == 0)
                continue;
            if (other[0] && strcmp(other, inst) != 0)
                unique = false;
            memcpy(other, inst, kl + 1);
        }
        if (other[0] && unique) {
            memcpy(out, other, sizeof other);
            return;
        }
    }
}

/* Unit targets cited in [from, to) outside quotations and bracketed opening
 * words, of the act `act` (partial ones completed with it). */
static void targets_in(am_text x, const cik_result *cits, const am_quotes *qs, size_t from,
                       size_t to, const char *act, uint8_t kind, am_targets *ts) {
    size_t n = cik_result_count(cits);
    size_t alen = strlen(act);
    for (size_t i = 0; i < n; i++) {
        const cik_citation *c = cik_result_get(cits, i);
        if (c->start < from || c->start >= to || quote_at(qs, c->start))
            continue;
        /* inside "[...]" opening words: context, not a target */
        size_t lb = rfind(x, from, c->start, "["), rb = rfind(x, from, c->start, "]");
        if (lb != SIZE_MAX && (rb == SIZE_MAX || rb < lb) &&
            !match_at(x.t, to, lb, "[a továbbiakban"))
            continue; /* a "[a továbbiakban: …]" declaration is not opening words */
        if (c->basis == CIK_BASIS_CONTEXT && c->status == CIK_RESOLVED && alen &&
            !(strncmp(c->targets[0].from, act, alen) == 0 &&
              (c->targets[0].from[alen] == ' ' || !c->targets[0].from[alen]))) {
            /* "Az R. … 2. § 16. pontjában": a bare unit the scanner gave to the
             * amending instrument from context belongs to the instruction's act */
            for (size_t k = 0; k < c->target_count; k++) {
                const char *f = c->targets[k].from, *t = c->targets[k].to;
                size_t fl = instrument_len(f);
                if (f[fl] != ' ')
                    continue;
                char ff[AM_ADDRESS_MAX], tt[AM_ADDRESS_MAX];
                addr_printf(ff, sizeof ff, "?%s", f + fl);
                if (t && t[0])
                    addr_printf(tt, sizeof tt, "?%s", t + instrument_len(t));
                add_target(ts, ff, t && t[0] ? tt : NULL, act,
                           kind == AC_EV_PARENT ? AC_EV_PARENT : AC_EV_CONTEXT, c->start, c->end);
            }
            continue;
        }
        if (c->status == CIK_RESOLVED || c->status == CIK_PARTIAL || c->status == CIK_AMBIGUOUS) {
            /* an ambiguous citation: the readings in the instruction's act */
            for (size_t k = 0; k < c->target_count; k++) {
                const char *f = c->targets[k].from, *t = c->targets[k].to;
                if (f[0] != '?' && (alen == 0 || strncmp(f, act, alen) != 0 ||
                                    (f[alen] != ' ' && f[alen] != '\0')))
                    continue;
                if (f[0] != '?' && f[alen] == '\0')
                    continue; /* the act itself, not a unit of it */
                add_target(ts, f, t, act, kind, c->start, c->end);
            }
        }
    }
    /* "§ 139 (2)" with "§ 139": the parent is the context, the child the target */
    for (uint32_t i = 0; i < ts->n;) {
        size_t li = strlen(ts->t[i].from);
        bool parent = false;
        for (uint32_t k = 0; k < ts->n && !parent; k++)
            if (k != i && !ts->t[i].to[0] && strncmp(ts->t[k].from, ts->t[i].from, li) == 0 &&
                ts->t[k].from[li] == ' ')
                parent = true;
        if (parent) {
            memmove(&ts->t[i], &ts->t[i + 1], (ts->n - i - 1) * sizeof ts->t[0]);
            ts->n--;
        } else
            i++;
    }
}

/* ---- the instrument's own short names: a scoped symbol table ------------------- */

#define AM_SYMBOLS_MAX 64u

typedef struct {
    char name[48];
    char inst[AM_ADDRESS_MAX];
    size_t decl; /* the declaration's position: the name's scope starts here */
} am_symbol;

typedef struct {
    am_symbol s[AM_SYMBOLS_MAX];
    size_t n;
} am_symbols;

/* "(a továbbiakban: Hvt.vhr.)": the name binds the instrument cited just
 * before it, from the declaration on. Declarations inside quotations are
 * the amended act's, not this one's. */
static void declarations(am_text x, const cik_result *cits, const am_quotes *qs, am_symbols *out) {
    out->n = 0;
    size_t n = cik_result_count(cits);
    for (size_t pos = 0;;) {
        /* "(a továbbiakban: Hvt.vhr.)", or in brackets, whose name may hold
         * parentheses: "[a továbbiakban: 37/2011. (III. 22.) Korm. r.]" */
        size_t k1 = find(x, pos, x.n, "(a továbbiakban: "),
               k2 = find(x, pos, x.n, "[a továbbiakban: ");
        size_t k3 = find(x, pos, x.n, "(továbbiakban: "); /* the article dropped */
        size_t k = k1 < k2 ? k1 : k2;
        if (k3 < k)
            k = k3;
        if (k == SIZE_MAX || out->n == AM_SYMBOLS_MAX)
            return;
        unsigned char close = k == k2 ? ']' : ')';
        pos = k + 1;
        if (quote_at(qs, k))
            continue;
        size_t b = k + (k == k3 ? strlen("(továbbiakban: ") : strlen("(a továbbiakban: ")), e = b;
        while (e < x.n && x.t[e] != close && x.t[e] != '\n' && e - b < 47)
            e++;
        if (e >= x.n || x.t[e] != close || e == b)
            continue;
        /* the citation ending right before the declaration */
        const cik_citation *best = NULL;
        for (size_t i = 0; i < n; i++) {
            const cik_citation *c = cik_result_get(cits, i);
            /* ending just before the declaration, or spanning it ("… Korm.
             * rendelet (a továbbiakban: Hvt.vhr.) II. Fejezete") */
            if (c->start < k && (c->end >= k || k - c->end <= 3) && c->status == CIK_RESOLVED &&
                c->target_count && c->targets[0].from[0] != '?')
                best = c;
        }
        if (!best)
            continue;
        am_symbol *sy = &out->s[out->n++];
        memcpy(sy->name, x.t + b, e - b);
        sy->name[e - b] = '\0';
        size_t il = instrument_len(best->targets[0].from);
        if (il >= AM_ADDRESS_MAX)
            il = AM_ADDRESS_MAX - 1;
        memcpy(sy->inst, best->targets[0].from, il);
        sy->inst[il] = '\0';
        sy->decl = k;
    }
}

static unsigned char fold(unsigned char c) {
    return c >= 'A' && c <= 'Z' ? (unsigned char)(c + 32) : c;
}

/* Is name written at t[i..] as a word (exactly, or without letter case)? */
static bool name_at(am_text x, size_t i, const char *name, bool caseless) {
    size_t k = strlen(name);
    if (i + k > x.n || (i > 0 && !is_space(x.t[i - 1]) && x.t[i - 1] != '('))
        return false;
    for (size_t j = 0; j < k; j++)
        if (caseless ? fold(x.t[i + j]) != fold((unsigned char)name[j])
                     : x.t[i + j] != (unsigned char)name[j])
            return false;
    unsigned char after = i + k < x.n ? x.t[i + k] : ' ';
    return is_space(after) || after == ',' || after == '-' || after == ')';
}

/* The act a declared short name in [from, to) binds, in scope: an exact
 * match, else a unique match without letter case (recorded). A name declared
 * for two instruments in scope is a collision, not a guess. */
static void bound_name(am_text x, const am_quotes *qs, const am_symbols *sy, size_t from, size_t to,
                       char *out, uint32_t *incomplete) {
    out[0] = '\0';
    for (int pass = 0; pass < 2 && !out[0]; pass++) {
        const am_symbol *hit = NULL;
        bool collision = false;
        for (size_t i = from; i < to; i++) {
            if (quote_at(qs, i))
                continue;
            for (size_t k = 0; k < sy->n; k++) {
                const am_symbol *s = &sy->s[k];
                if (s->decl >= i || !name_at(x, i, s->name, pass == 1))
                    continue;
                /* the innermost declaration in scope: the latest before i */
                if (!hit || s->decl > hit->decl) {
                    if (hit && strcmp(hit->name, s->name) == 0 && strcmp(hit->inst, s->inst) != 0 &&
                        pass == 1)
                        collision = true;
                    hit = s;
                } else if (pass == 1 && strcmp(hit->inst, s->inst) != 0)
                    collision = true;
            }
            if (hit)
                break;
        }
        if (hit && collision) {
            *incomplete |= AM_INC_NAME_COLLISION;
            return;
        }
        if (hit) {
            addr_printf(out, AM_ADDRESS_MAX, "%s", hit->inst);
            if (pass == 1)
                *incomplete |= AM_INC_NAME_CASE_FOLDED;
        }
    }
}

/* A range of enumerable labels as its units ("§ 8 (2)"–"§ 8 (3)", "a)"–"c)",
 * "2."–"3."): replacements and repeals act per unit. Not enumerable: kept. */
static void expand_target(const am_target *t, am_targets *out) {
    memset(out, 0, sizeof *out);
    out->t[0] = *t;
    out->n = 1;
    if (!t->to[0])
        return;
    const char *fs = strrchr(t->from, ' '), *ts2 = strrchr(t->to, ' ');
    if (!fs || !ts2 || fs - t->from != ts2 - t->to ||
        strncmp(t->from, t->to, (size_t)(fs - t->from)) != 0)
        return;
    const char *fl = fs + 1, *tl = ts2 + 1;
    char pre[AM_ADDRESS_MAX];
    addr_printf(pre, sizeof pre, "%.*s", (int)(fs - t->from), t->from);
    unsigned a, b;
    char ca, cb;
    am_targets r;
    memset(&r, 0, sizeof r);
    if (fl[0] == '(' && tl[0] == '(' && sscanf(fl, "(%u)", &a) == 1 &&
        sscanf(tl, "(%u)", &b) == 1 && strchr(fl, ')')[1] == '\0' && strchr(tl, ')')[1] == '\0' &&
        fl[strspn(fl + 1, "0123456789") + 1] == ')' &&
        tl[strspn(tl + 1, "0123456789") + 1] == ')' && b >= a && b - a < AM_TARGETS_MAX) {
        for (unsigned k = a; k <= b; k++)
            addr_printf(r.t[r.n++].from, AM_ADDRESS_MAX, "%s (%u)", pre, k);
    } else if (fl[0] >= 'a' && fl[0] <= 'z' && fl[1] == ')' && !fl[2] && tl[0] >= 'a' &&
               tl[0] <= 'z' && tl[1] == ')' && !tl[2] && tl[0] >= fl[0] &&
               (unsigned)(tl[0] - fl[0]) < AM_TARGETS_MAX) {
        for (char c = fl[0]; c <= tl[0]; c++)
            addr_printf(r.t[r.n++].from, AM_ADDRESS_MAX, "%s %c)", pre, c);
    } else if (sscanf(fl, "%u.%c", &a, &ca) == 1 && sscanf(tl, "%u.%c", &b, &cb) == 1 && b >= a &&
               b - a < AM_TARGETS_MAX && fl[strspn(fl, "0123456789")] == '.' &&
               !fl[strspn(fl, "0123456789") + 1] && tl[strspn(tl, "0123456789")] == '.' &&
               !tl[strspn(tl, "0123456789") + 1]) {
        for (unsigned k = a; k <= b; k++)
            addr_printf(r.t[r.n++].from, AM_ADDRESS_MAX, "%s %u.", pre, k);
    }
    for (uint32_t k = 0; k < r.n; k++) {
        r.t[k].ev_kind = t->ev_kind; /* a range's units keep its evidence and scope */
        r.t[k].ev = t->ev;
        r.t[k].scope = t->scope;
        r.t[k].scope_ev = t->scope_ev;
        r.t[k].bind = t->bind;
        r.t[k].sentence = t->sentence;
    }
    if (r.n)
        *out = r;
}

/* "A Módtv. 31. § (2) bekezdésének az Abtv. 11. § (5) bekezdését megállapító
 * rendelkezése …": the edit amends a pending amending instruction; the unit
 * that instruction acts on, cited between, is recorded apart. */
static void instruction_target(am_text x, const cik_result *cits, const am_quotes *qs, size_t from,
                               size_t to, const char *act, char *out) {
    out[0] = '\0';
    size_t m = find_unquoted(x, qs, from, to, "megállapító rendelkezés");
    if (m == SIZE_MAX)
        m = find_unquoted(x, qs, from, to, "módosító rendelkezés");
    if (m == SIZE_MAX)
        return;
    size_t n = cik_result_count(cits), alen = strlen(act);
    for (size_t i = 0; i < n; i++) {
        const cik_citation *c = cik_result_get(cits, i);
        if (c->start < from || c->start >= m || quote_at(qs, c->start) ||
            c->status != CIK_RESOLVED || !c->target_count)
            continue;
        const char *f = c->targets[0].from;
        if (strncmp(f, act, alen) == 0 && (f[alen] == ' ' || !f[alen]))
            continue; /* the amended instruction's own act */
        addr_printf(out, AM_ADDRESS_MAX, "%s", f);
    }
}

/* f's table or title division, read over the whole instruction, replaced in
 * g by the one named after target k's own citation, up to the next listed
 * unit's citation or stop: "6. § (1) és (3) bekezdésében, 1. melléklet
 * címében, 1. melléklet 3. pontjában" puts the title on the annex alone. */
static uint32_t division_in(am_text x, const am_quotes *qs, size_t from, size_t to, am_operation op,
                            char *within, size_t cap);

static void own_division(am_text x, const am_quotes *qs, const am_targets *use, uint32_t k,
                         size_t stop, const am_edit *f, am_edit *g) {
    const am_target *t = &use->t[k];
    if (!(f->incomplete & (AM_INC_TABLE | AM_INC_TITLE)) || !t->ev.end || t->ev.end > stop ||
        (strcmp(f->within, "táblázat") != 0 && strcmp(f->within, "cím") != 0))
        return;
    size_t bound = stop;
    for (uint32_t j = 0; j < use->n; j++)
        if (use->t[j].ev.begin > t->ev.begin && use->t[j].ev.begin < bound)
            bound = use->t[j].ev.begin;
    g->incomplete &= ~(uint32_t)(AM_INC_TABLE | AM_INC_TITLE);
    g->within[0] = '\0';
    g->incomplete |=
        division_in(x, qs, t->ev.end, bound, g->operation, g->within, sizeof g->within);
}

/* ---- A2b: structural scope ---------------------------------------------------- */

/* The region named in [from, to): the opening or closing words, or the title
 * (Jszr. § 47); AC_SCOPE_UNIT when none. */
static uint8_t scope_in(am_text x, const am_quotes *qs, size_t from, size_t to, am_span *ev) {
    static const struct {
        const char *w;
        uint8_t scope;
    } words[] = {{"nyitó szövegrész", AC_SCOPE_OPENING},
                 {"bevezető szövegrész", AC_SCOPE_OPENING},
                 {"felvezető szövegrész", AC_SCOPE_OPENING},
                 {"bevezető rendelkezés", AC_SCOPE_OPENING},
                 {"záró szövegrész", AC_SCOPE_CLOSING},
                 {"címében", AC_SCOPE_TITLE},
                 {"címéből", AC_SCOPE_TITLE}};

    size_t best = SIZE_MAX;
    uint8_t scope = AC_SCOPE_UNIT;
    for (size_t k = 0; k < sizeof words / sizeof words[0]; k++) {
        size_t i = find_unquoted(x, qs, from, to, words[k].w);
        if (i < best) {
            best = i;
            scope = words[k].scope;
            ev->begin = i;
            ev->end = i + strlen(words[k].w);
        }
    }
    return scope;
}

/* ---- A3 phase 0: the binding of scope words to listed designations (amend.h) --------- */

/* What the words after a designation, up to the next listed one, do with it. */
typedef enum {
    TL_NEUTRAL = 0, /* labels, coordinators, articles, unmarked heads: nothing of their own */
    TL_UNIT,        /* a case-marked head ends the conjunct: the whole unit */
    TL_SCOPE,       /* a qualifier of the table: its region */
    TL_SENTENCE,    /* sentence words ("második mondatában") */
    TL_UNKNOWN,     /* a qualifier the table does not hold ("nyitó mondata", "x szövegrészében") */
    TL_OTHER,       /* a word the binding does not read, scope words after it */
    TL_OTHER_PLAIN  /* a word the binding does not read, no scope words after it */
} am_tail_kind;

typedef struct {
    uint8_t kind;  /* am_tail_kind */
    uint8_t scope; /* TL_SCOPE: the ac_scope */
    bool bare;     /* TL_NEUTRAL: an unmarked head among the words ("(2) bekezdés és") */
    am_span ev;    /* the qualifier's words */
} am_tail;

static bool tok_is(const unsigned char *t, size_t b, size_t e, const char *w) {
    size_t n = strlen(w);
    return e - b == n && memcmp(t + b, w, n) == 0;
}

static bool tok_starts(const unsigned char *t, size_t b, size_t e, const char *w) {
    size_t n = strlen(w);
    return e - b >= n && memcmp(t + b, w, n) == 0;
}

static bool tok_ends(const unsigned char *t, size_t b, size_t e, const char *w) {
    size_t n = strlen(w);
    return e - b >= n && memcmp(t + e - n, w, n) == 0;
}

/* the qualifiers of Jszr. § 47 and their synonyms in the corpus (bevezető rendelkezés:
 * audit packet a6i-170, a list item's opening words) */
static const struct {
    const char *w;
    uint8_t scope;
} QUALIFIERS[] = {{"nyitó szövegrész", AC_SCOPE_OPENING},
                  {"bevezető szövegrész", AC_SCOPE_OPENING},
                  {"felvezető szövegrész", AC_SCOPE_OPENING},
                  {"bevezető rendelkezés", AC_SCOPE_OPENING},
                  {"záró szövegrész", AC_SCOPE_CLOSING}};

/* the heads of a designation ("§", "bekezdés", "pont", …); "alpont" before "pont" */
static const char *const HEADS[] = {"alpont", "bekezdés", "pont",  "melléklet",  "cikk",
                                    "§",      "fejezet",  "alcím", "szakasz",    "táblázat",
                                    "oszlop", "rész",     "sor",   "rendelkezés"};

static const char *const NEUTRAL_WORDS[] = {
    "és",       "valamint", "illetve", "ill.",    "továbbá", "vagy", "s",
    "a",        "az",       "–",       "-",       "számú",   "első", "második",
    "harmadik", "negyedik", "ötödik",  "hatodik", "utolsó"};

/* a label or label range as written: "16.", "(1)", "b)", "(1)–(3)", "12/A.", "IV." */
static bool label_token(const unsigned char *t, size_t b, size_t e) {
    if (e - b > 24)
        return false;
    bool mark = false, roman = true;
    for (size_t i = b; i < e; i++) {
        unsigned char c = t[i];
        if (c >= '0' && c <= '9')
            mark = true;
        else if (c == ')')
            mark = true;
        else if (c == 0xE2 && i + 2 < e && t[i + 1] == 0x80 && t[i + 2] == 0x93)
            i += 2; /* an en dash inside a range */
        else if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '(' || c == '.' ||
                   c == '/' || c == '-'))
            return false;
        if (!(c == 'I' || c == 'V' || c == 'X' || c == 'L' || c == 'C' || c == '.'))
            roman = false;
    }
    return mark || (roman && e > b + 1 && t[e - 1] == '.');
}

/* 1: an unmarked head ("bekezdés", or the genitive "bekezdésének", "§-ának": a possessor of
 * the words after it); 2: a case-marked head ("bekezdésében", "§-ában", "pontja"): the end of
 * its conjunct; 0: no head */
static int head_token(const unsigned char *t, size_t b, size_t e) {
    for (size_t k = 0; k < sizeof HEADS / sizeof HEADS[0]; k++) {
        if (!tok_starts(t, b, e, HEADS[k]))
            continue;
        size_t r = b + strlen(HEADS[k]);
        if (r == e)
            return 1;
        bool sign = HEADS[k][0] == '\xc2';
        if (sign ? t[r] != '-' : !((t[r] >= 'a' && t[r] <= 'z') || t[r] >= 0x80))
            continue;
        return tok_ends(t, r, e, "nak") || tok_ends(t, r, e, "nek") ? 1 : 2;
    }
    return 0;
}

/* scope words anywhere in the unquoted part of [b, e): a qualifier, sentence words, or a
 * "szövegrész" / "rendelkezés" word */
static size_t scope_words_at(am_text x, const am_quotes *qs, size_t b, size_t e) {
    static const char *const w[] = {"szövegrész", "mondat", "címében", "címéből",
                                    "bevezető rendelkezés"};
    size_t best = SIZE_MAX;
    for (size_t k = 0; k < sizeof w / sizeof w[0]; k++) {
        size_t i = find_unquoted(x, qs, b, e, w[k]);
        if (i < best)
            best = i;
    }
    return best;
}

/* the words [b, e) after a designation, read token by token */
static am_tail read_tail(am_text x, const am_quotes *qs, size_t b, size_t e, size_t limit) {
    am_tail r = {TL_NEUTRAL, AC_SCOPE_UNIT, false, {0, 0}};
    const unsigned char *t = x.t;
    size_t i = b;
    for (;;) {
        while (i < e && is_space(t[i]))
            i++;
        if (i >= e)
            return r;
        size_t j = i;
        while (j < e && !is_space(t[j]))
            j++;
        size_t k = j; /* the token without its trailing punctuation */
        while (k > i && (t[k - 1] == ',' || t[k - 1] == ';' || t[k - 1] == ':'))
            k--;
        size_t ni = j; /* the next token */
        while (ni < e && is_space(t[ni]))
            ni++;
        size_t nj = ni;
        while (nj < e && !is_space(t[nj]))
            nj++;
        if (quote_at(qs, i)) {
            r.kind = TL_OTHER;
            return r;
        }
        if (k == i) { /* punctuation alone: ", " between labels */
            i = j;
            continue;
        }
        for (size_t q = 0; q < sizeof QUALIFIERS / sizeof QUALIFIERS[0]; q++) {
            size_t m = match_at(t, e, i, QUALIFIERS[q].w);
            if (m) {
                r.kind = TL_SCOPE;
                r.scope = QUALIFIERS[q].scope;
                r.ev.begin = i;
                r.ev.end = m;
                return r;
            }
        }
        if (tok_starts(t, i, k, "címében") || tok_starts(t, i, k, "címéből")) {
            r.kind = TL_SCOPE;
            r.scope = AC_SCOPE_TITLE;
            r.ev.begin = i;
            r.ev.end = k;
            return r;
        }
        /* a qualifier word the table does not hold: "nyitó mondata", "x szövegrészében" */
        if (tok_starts(t, i, k, "szövegrész") ||
            (ni < e &&
             (tok_starts(t, ni, nj, "szövegrész") ||
              ((tok_is(t, i, k, "nyitó") || tok_is(t, i, k, "bevezető") ||
                tok_is(t, i, k, "felvezető") || tok_is(t, i, k, "záró")) &&
               (tok_starts(t, ni, nj, "mondat") || tok_starts(t, ni, nj, "rendelkezés")))))) {
            r.kind = TL_UNKNOWN;
            r.ev.begin = i;
            r.ev.end = nj > j ? nj : k;
            return r;
        }
        if (tok_starts(t, i, k, "mondat")) {
            r.kind = TL_SENTENCE;
            r.ev.begin = i;
            r.ev.end = k;
            return r;
        }
        int h = head_token(t, i, k);
        if (h == 2) {
            r.kind = TL_UNIT;
            return r;
        }
        if (h == 1) {
            r.bare = true;
        } else {
            bool neutral = label_token(t, i, k);
            for (size_t w = 0; w < sizeof NEUTRAL_WORDS / sizeof NEUTRAL_WORDS[0] && !neutral; w++)
                neutral = tok_is(t, i, k, NEUTRAL_WORDS[w]);
            if (!neutral) {
                r.kind = scope_words_at(x, qs, i, limit) != SIZE_MAX ? TL_OTHER : TL_OTHER_PLAIN;
                return r;
            }
        }
        i = j;
    }
}

static bool alnum_byte(unsigned char c) {
    return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
}

/* Is the label of kind `kind` written at i ("7. §", "(2)", "b)", "3.", "2. melléklet")?
 * Returns the end of the label proper (before "§" or "melléklet", which the tail reads as
 * the head), or 0. */
/* a range dash at i followed by a digit ("4–6. §", "3–12. pontjában") */
static bool range_dash(am_text x, size_t i) {
    const unsigned char *t = x.t;
    size_t d = 0;
    if (i < x.n && t[i] == '-')
        d = i + 1;
    else if (i + 3 <= x.n && t[i] == 0xE2 && t[i + 1] == 0x80 && t[i + 2] == 0x93)
        d = i + 3;
    return d && d < x.n && t[d] >= '0' && t[d] <= '9';
}

static size_t label_written_at(am_text x, size_t i, uint8_t kind, const char *lab) {
    const unsigned char *t = x.t;
    size_t n = strlen(lab);
    /* nothing of a longer label before it ("12/A" in "112/A") */
    if (i && (alnum_byte(t[i - 1]) || t[i - 1] == '.' || t[i - 1] == '/'))
        return 0;
    /* the first label of a written range: "4–6. §" for § 4, "3–12. pontjában" for 3. (the
     * range's last label is located after it) */
    bool dotted = n > 1 && lab[n - 1] == '.';
    size_t bare = dotted ? n - 1 : n;
    if ((kind == CA_SECTION || kind == CA_ARTICLE || kind == CA_ANNEX ||
         (kind == CA_POINT && dotted)) &&
        i + bare <= x.n && memcmp(t + i, lab, bare) == 0 && range_dash(x, i + bare))
        return i + bare;
    if (i + n > x.n || memcmp(t + i, lab, n) != 0)
        return 0;
    size_t e = i + n;
    switch (kind) {
    case CA_SECTION:
    case CA_ARTICLE:
    case CA_ANNEX: {
        if (e >= x.n || t[e] != '.')
            return 0;
        e++;
        const char *h = kind == CA_SECTION ? "\xc2\xa7" : kind == CA_ARTICLE ? "cikk" : NULL;
        size_t s = e;
        while (s < x.n && (t[s] == ' ' || t[s] == '\n' || t[s] == '\t' || t[s] == '\r'))
            s++;
        if (h)
            return match_at(t, x.n, s, h) ? e : 0;
        return match_at(t, x.n, s, "melléklet") || match_at(t, x.n, s, "számú melléklet") ? e : 0;
    }
    case CA_PARAGRAPH:
        return e;
    case CA_POINT: {
        if (e < x.n && alnum_byte(t[e]))
            return 0; /* "3." in "3.7." */
        if (lab[n - 1] == '.') {
            /* "16." of a section, an article or an annex is no point */
            size_t s = e;
            while (s < x.n && is_space(t[s]))
                s++;
            if (match_at(t, x.n, s, "\xc2\xa7") || match_at(t, x.n, s, "cikk") ||
                match_at(t, x.n, s, "melléklet") || match_at(t, x.n, s, "számú"))
                return 0;
        }
        return e;
    }
    default:
        return 0;
    }
}

/* The designation of address addr written in [from, to): its last unit's label, first
 * occurrence outside quotations. */
static bool anchor_of(am_text x, const am_quotes *qs, const char *addr, size_t from, size_t to,
                      size_t *b, size_t *e) {
    cik_addr a;
    if (!cik_addr_parse(addr, strlen(addr), &a) || !a.n || ca_is_container(a.e[a.n - 1].kind))
        return false;
    const ca_elem *l = &a.e[a.n - 1];
    for (size_t i = from; i < to && i < x.n; i++) {
        if (quote_at(qs, i))
            continue;
        size_t k = label_written_at(x, i, l->kind, l->label);
        if (k) {
            *b = i;
            *e = k;
            return true;
        }
    }
    return false;
}

static void scope_unbound(am_target *t, uint8_t why) {
    t->scope = AM_SCOPE_UNBOUND;
    t->bind = why;
    t->sentence = AM_SENT_EDIT;
}

/* the scope as read before phase 0: the first qualifier after the target's citation */
static void legacy_scope(am_text x, const am_quotes *qs, am_target *t, size_t bound) {
    t->scope = scope_in(x, qs, t->ev.end, bound, &t->scope_ev);
}

/* The scopes of the listed targets part[0..np) (in text order), each designated by a
 * citation before limit: the binding rule of amend.h. */
static void bind_list(am_text x, const am_quotes *qs, am_targets *ts, const uint32_t *part,
                      uint32_t np, size_t limit, const size_t *bound) {
    size_t ab[AM_TARGETS_MAX], ae[AM_TARGETS_MAX], cur = 0;
    bool found = true;
    for (uint32_t p = 0; p < np && found; p++) {
        const am_target *t = &ts->t[part[p]];
        size_t from = t->ev.begin > cur ? (size_t)t->ev.begin : cur;
        found = anchor_of(x, qs, t->from, from, (size_t)t->ev.end, &ab[p], &ae[p]);
        size_t b2, e2;
        if (found && t->to[0]) { /* a range: the designation ends at its last label */
            found = anchor_of(x, qs, t->to, ae[p], limit, &b2, &e2);
            ae[p] = e2;
        }
        cur = found ? ae[p] : cur;
    }
    size_t first = (size_t)ts->t[part[0]].ev.begin;
    if (!found) {
        /* no scope words: nothing to bind; one target: the words follow it */
        if (scope_words_at(x, qs, first, limit) == SIZE_MAX || np == 1) {
            for (uint32_t p = 0; p < np; p++)
                legacy_scope(x, qs, &ts->t[part[p]], bound[p]);
            return;
        }
        for (uint32_t p = 0; p < np; p++)
            scope_unbound(&ts->t[part[p]], AM_BIND_NO_ANCHOR);
        return;
    }
    am_tail tl[AM_TARGETS_MAX];
    bool words = false;
    for (uint32_t p = 0; p < np; p++) {
        size_t te = p + 1 < np ? ab[p + 1] : limit;
        /* another target's citation (one not bound here) ends the words too */
        for (uint32_t j = 0; j < ts->n; j++)
            if (ts->t[j].ev.begin > ae[p] && ts->t[j].ev.begin < te && ts->t[j].ev.end)
                te = (size_t)ts->t[j].ev.begin;
        tl[p] = read_tail(x, qs, ae[p], te > ae[p] ? te : ae[p], limit);
        words |= tl[p].kind == TL_SCOPE || tl[p].kind == TL_SENTENCE || tl[p].kind == TL_UNKNOWN ||
                 tl[p].kind == TL_OTHER;
    }
    /* no scope words after any listed designation: every target is its whole unit (scope words
     * after a case-marked head belong to a designation that is not listed here, never to these) */
    if (!words)
        return;
    uint32_t sentences = 0;
    for (uint32_t q = np; q-- > 0;) {
        am_target *t = &ts->t[part[q]];
        t->scope = AC_SCOPE_UNIT;
        t->scope_ev.begin = t->scope_ev.end = 0;
        t->bind = AM_BIND_OWN;
        t->sentence = AM_SENT_EDIT;
        switch (tl[q].kind) {
        case TL_SCOPE:
            t->scope = tl[q].scope;
            t->scope_ev = tl[q].ev;
            break;
        case TL_SENTENCE:
            t->sentence = AM_SENT_BOUND;
            sentences++;
            break;
        case TL_UNKNOWN:
            scope_unbound(t, AM_BIND_UNKNOWN);
            t->scope_ev = tl[q].ev;
            break;
        case TL_OTHER:
            scope_unbound(t, AM_BIND_UNREAD);
            break;
        case TL_NEUTRAL:
            if (q + 1 == np)
                break; /* nothing after the last designation: the whole unit */
            {
                const am_target *nx = &ts->t[part[q + 1]];
                t->scope = nx->scope;
                t->scope_ev = nx->scope_ev;
                t->sentence = nx->sentence;
                t->bind = nx->scope == AM_SCOPE_UNBOUND ? nx->bind : AM_BIND_SHARED;
                /* "(2) bekezdés és (3) bekezdés nyitó …": each designation has its own head,
                 * the second carries the words; Jszr. § 47 shares a head, never words */
                if (tl[q].bare && nx->scope != AM_SCOPE_UNBOUND &&
                    (nx->scope != AC_SCOPE_UNIT || nx->sentence == AM_SENT_BOUND))
                    scope_unbound(t, AM_BIND_REPEATED_HEAD);
            }
            break;
        default: /* TL_UNIT, TL_OTHER_PLAIN: the whole unit */
            break;
        }
    }
    /* sentence words name some listed designations: the others have none; more than one set
     * of them is not read apart (sentence_refs reads the instruction's) */
    bool bound_any = false;
    for (uint32_t p = 0; p < np; p++)
        bound_any |= ts->t[part[p]].sentence == AM_SENT_BOUND;
    for (uint32_t p = 0; p < np && bound_any; p++) {
        am_target *t = &ts->t[part[p]];
        if (t->scope == AM_SCOPE_UNBOUND)
            continue;
        if (t->sentence != AM_SENT_BOUND)
            t->sentence = AM_SENT_OTHER;
        else if (sentences > 1)
            scope_unbound(t, AM_BIND_SENTENCES);
    }
}

/* Each target's scope: the words after its own designation (bind_list), up to the next
 * listed designation or limit ("6. § (1) bekezdés nyitó szövegrészében, 7. § (2)
 * bekezdésében …": the opening words of § 6 (1) only). */
static void assign_scopes(am_text x, const am_quotes *qs, am_targets *ts, size_t limit,
                          size_t open_end, size_t body_start) {
    uint32_t part[AM_TARGETS_MAX], np = 0;
    size_t bound[AM_TARGETS_MAX];
    for (uint32_t k = 0; k < ts->n; k++) {
        am_target *t = &ts->t[k];
        t->scope = AC_SCOPE_UNIT;
        t->scope_ev.begin = t->scope_ev.end = 0;
        t->bind = AM_BIND_LEGACY;
        t->sentence = AM_SENT_EDIT;
        if (!t->ev.end || t->ev.end > limit || t->ev_kind == AC_EV_LABEL ||
            t->ev_kind == AC_EV_INSTRUMENT)
            continue;
        size_t b = limit;
        for (uint32_t j = 0; j < ts->n; j++)
            if (ts->t[j].ev.begin > t->ev.begin && ts->t[j].ev.begin < b)
                b = ts->t[j].ev.begin;
        /* a target in the parent's opening words: its scope there too, never
         * a sibling item's words */
        if (t->ev_kind == AC_EV_PARENT && open_end && open_end < b) {
            /* the parent's words after the citation, then the item's own words
             * up to its quotation ("Az R2. 1. melléklet … a) címében a „…”") */
            t->scope = scope_in(x, qs, t->ev.end, open_end, &t->scope_ev);
            if (t->scope == AC_SCOPE_UNIT && body_start < limit)
                t->scope = scope_in(x, qs, body_start, limit, &t->scope_ev);
            continue;
        }
        bound[np] = b;
        part[np++] = k;
    }
    if (np)
        bind_list(x, qs, ts, part, np, limit, bound);
}

const char *cik_am_bind_name(uint8_t bind) {
    static const char *const names[] = {"legacy",        "own",     "shared", "no_anchor",
                                        "repeated_head", "unknown", "unread", "sentences"};
    return bind < AM_BIND_KINDS ? names[bind] : "?";
}

/* ---- A2b: whole instruments, titles named by their words ---------------------- */

/* Is position i inside one of the edit's bracketed opening or closing words? */
static bool in_words(const am_edit *e, size_t i) {
    const am_text_ref *r[2] = {&e->opening, &e->closing};
    for (int k = 0; k < 2; k++)
        if (r[k]->count && r[k]->spans[0].begin <= i && i < r[k]->spans[r[k]->count - 1].end)
            return true;
    return false;
}

/* "a „Jármű” alcíme", "„…” címének", "„…” című": a quotation naming a unit by
 * its title, never new wording. Returns the end of the naming word, or 0. */
static size_t title_name(am_text x, const am_quote *q) {
    size_t k = q->close + 3;
    if (k >= x.n || x.t[k] != ' ')
        return 0;
    k++;
    static const char *const words[] = {"alcíme",   "alcímé",   "címe",  "címé", "című",
                                        "fejezete", "fejezeté", "része", "részé"};
    for (size_t w = 0; w < sizeof words / sizeof words[0]; w++) {
        size_t e = match_at(x.t, x.n, k, words[w]);
        if (e) {
            while (e < x.n && !is_space(x.t[e]) && x.t[e] != ',' && x.t[e] != '.' && x.t[e] != ';')
                e++;
            return e;
        }
    }
    return 0;
}

/* A title-named unit as a place, not an object: "„…” alcímet követő 8/A. §-a",
 * "„…” alcímét megelőző 464/E. §-a". */
static bool title_place(am_text x, size_t te) {
    size_t k = te;
    while (k < x.n && is_space(x.t[k]))
        k++;
    return match_at(x.t, x.n, k, "követő") || match_at(x.t, x.n, k, "megelőző") ||
           match_at(x.t, x.n, k, "előtt") || match_at(x.t, x.n, k, "után");
}

/* "Ez a rendelet … hatályát veszti", "E törvény …": the instrument's own
 * provision, not an amendment of another */
static bool own_instrument(am_text x, const am_quotes *qs, size_t from, size_t to) {
    static const char *const own[] = {"Ez a rendelet", "Ez a törvény", "E rendelet", "E törvény"};
    for (size_t k = 0; k < 4; k++) {
        size_t i = find_unquoted(x, qs, from, to, own[k]);
        if (i == SIZE_MAX)
            continue;
        size_t w = i + strlen(own[k]);
        while (w < to && is_space(x.t[w]))
            w++;
        /* "E törvény hatálybalépésével egyidejűleg hatályát veszti a … tvr.
         * 91/A. §-a": a time, the subject is another act's provision */
        if (match_at(x.t, to, w, "hatálybalépés") || match_at(x.t, to, w, "kihirdetés"))
            continue;
        /* "E rendelet 5. §-a …": one of its provisions, not the instrument
         * as a whole (an internal repeal, A2b decision of 2026-12-15) */
        if (w < to && x.t[w] >= '0' && x.t[w] <= '9') {
            size_t d = w; /* "5. §", "12/A. §", "3. melléklet": a unit; "2030. december": a date */
            while (d < to && x.t[d] >= '0' && x.t[d] <= '9')
                d++;
            if (d + 1 < to && x.t[d] == '/' && x.t[d + 1] >= 'A' && x.t[d + 1] <= 'Z')
                d += 2;
            if (d < to && x.t[d] == '.')
                d++;
            while (d < to && x.t[d] == ' ')
                d++;
            if (match_at(x.t, to, d, "\xC2\xA7") || match_at(x.t, to, d, "melléklet"))
                continue;
        }
        return true;
    }
    return false;
}

/* A self-reference that names the instrument itself ("e rendelet", "E
 * törvény", "jelen rendelet") in [from, to). */
static bool names_self(am_text x, const am_quotes *qs, size_t from, size_t to) {
    static const char *const own[] = {
        "e rendelet",   "E rendelet",     "e törvény",     "E törvény",   "Ez a rendelet",
        "Ez a törvény", "jelen rendelet", "jelen törvény", "e határozat", "E határozat"};
    for (size_t k = 0; k < sizeof own / sizeof own[0]; k++) {
        size_t i = find_unquoted(x, qs, from, to, own[k]);
        /* a whole word: "e rendelet", never "módosítóe rendelet" */
        /* a whole word, and not the amended act's own context words
         * ("(E törvényben, valamint …)" before its quoted wording) */
        if (i != SIZE_MAX && (i == from || !((x.t[i - 1] >= 'a' && x.t[i - 1] <= 'z') ||
                                             (x.t[i - 1] >= 'A' && x.t[i - 1] <= 'Z') ||
                                             x.t[i - 1] == '(' || x.t[i - 1] == '[')))
            return true;
    }
    return false;
}

/* Another act designated in [from, to) but not bound: a short name ("Az R.
 * 5. §-a", "Mt.", "Kr2.") before a number, or an act's designation word
 * ("törvény", "rendelet", "tv.", "tvr."). */
static bool designates_act(am_text x, const am_quotes *qs, size_t from, size_t to) {
    if (find_unquoted(x, qs, from, to, "törvény") != SIZE_MAX ||
        find_unquoted(x, qs, from, to, "rendelet") != SIZE_MAX ||
        find_unquoted(x, qs, from, to, " tv.") != SIZE_MAX ||
        find_unquoted(x, qs, from, to, " tvr.") != SIZE_MAX)
        return true;
    for (size_t i = from; i < to; i++) {
        if (!(x.t[i] >= 'A' && x.t[i] <= 'Z') || (i > from && !is_space(x.t[i - 1])) ||
            quote_at(qs, i))
            continue;
        size_t k = i + 1;
        while (k < to && k - i < 12 && !is_space(x.t[k]) && x.t[k] != '.')
            k++;
        /* followed (the text may run past the range: "19. § Az R1. | 1. 4. §")
         * by a number, a Roman numeral or a list label: "R. 5.", "Tbj. VI.
         * Fejezete", "Az R. a) 8. §" */
        if (k < to && x.t[k] == '.' && k + 2 < x.n && x.t[k + 1] == ' ' &&
            ((x.t[k + 2] >= '0' && x.t[k + 2] <= '9') || x.t[k + 2] == 'I' || x.t[k + 2] == 'V' ||
             x.t[k + 2] == 'X' ||
             (k + 3 < x.n && x.t[k + 2] >= 'a' && x.t[k + 2] <= 'z' && x.t[k + 3] == ')')))
            return true;
    }
    return false;
}

/* Is the citation at [b, …) inside "[…]" opening words of [from, …)? */
static bool in_brackets(am_text x, size_t from, size_t to, size_t b) {
    size_t lb = rfind(x, from, b, "["), rb = rfind(x, from, b, "]");
    return lb != SIZE_MAX && (rb == SIZE_MAX || rb < lb) &&
           !match_at(x.t, to, lb, "[a továbbiakban");
}

/* "Hatályát veszti a … 19/2022. (XII. 23.) GFM rendelet.": the act cited
 * alone in [from, to) as the instruction's object (nothing but the end of
 * the sentence or the formula after it). Fills a whole-instrument target. */
static bool whole_instrument(am_text x, const cik_result *cits, const am_quotes *qs, size_t from,
                             size_t to, const char *act, am_target *out) {
    size_t n = cik_result_count(cits);
    for (size_t i = 0; i < n; i++) {
        const cik_citation *c = cik_result_get(cits, i);
        if (c->start < from || c->start >= to || quote_at(qs, c->start) ||
            c->status != CIK_RESOLVED || c->target_count != 1 || c->basis == CIK_BASIS_CONTEXT ||
            strcmp(c->targets[0].from, act) != 0 || in_brackets(x, from, to, c->start))
            continue;
        size_t k = c->end;
        while (k < to && is_space(x.t[k]))
            k++;
        if (!(k >= to || x.t[k] == '.' || x.t[k] == ',' || x.t[k] == ';' ||
              match_at(x.t, to, k, "hatályát") || match_at(x.t, to, k, "hatályukat") ||
              match_at(x.t, to, k, "nem lép")))
            continue;
        /* the object is the last instrument cited: an instrument cited
         * later makes this one part of its title, or one of a list */
        for (size_t j = i + 1; j < n; j++) {
            const cik_citation *d = cik_result_get(cits, j);
            if (d->start >= to)
                break;
            if (!quote_at(qs, d->start) && d->target_count && d->targets[0].from[0] != '?' &&
                d->basis != CIK_BASIS_CONTEXT)
                return false;
        }
        memset(out, 0, sizeof *out);
        copy_addr(out->from, act);
        out->ev_kind = AC_EV_INSTRUMENT;
        out->ev.begin = c->start;
        out->ev.end = c->end;
        return true;
    }
    return false;
}

/* The act's citation in [from, to): the evidence for a target that is the
 * act as a whole (a unit named only by its title). */
static bool act_cited(const cik_result *cits, const am_quotes *qs, size_t from, size_t to,
                      const char *act, am_span *ev) {
    size_t n = cik_result_count(cits), al = strlen(act);
    for (size_t i = 0; i < n; i++) {
        const cik_citation *c = cik_result_get(cits, i);
        if (c->start < from || c->start >= to || quote_at(qs, c->start) || !c->target_count)
            continue;
        const char *f = c->targets[0].from;
        if (strncmp(f, act, al) == 0 && (f[al] == '\0' || f[al] == ' ')) {
            ev->begin = c->start;
            ev->end = c->end;
            return true;
        }
    }
    return false;
}

/* ---- the instruction and its expansion ----------------------------------------- */

static am_text_ref ref_of(size_t b, size_t e) {
    am_text_ref r;
    memset(&r, 0, sizeof r);
    if (e > b) {
        r.count = 1;
        r.spans[0].begin = b;
        r.spans[0].end = e;
    }
    return r;
}

/* The inner text of a quotation: after „ to before the closing mark. */
static am_text_ref quote_ref(const am_quote *q) {
    return ref_of(q->open + 3, q->close);
}

static cik_status push_edit(const cik_alloc *a, am_edits *out, const am_edit *e) {
    if (out->n == out->cap) {
        size_t cap = out->cap ? out->cap * 2 : 32, bytes;
        if (cik_mul_overflow(cap, sizeof *out->e, &bytes))
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "amend: too many edits");
        am_edit *p = cik_realloc(a, out->e, bytes);
        if (!p)
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "amend: out of memory");
        out->e = p;
        out->cap = cap;
    }
    out->e[out->n] = *e;
    out->n++;
    return CIK_OK;
}

static cik_status push_event(const cik_alloc *a, am_edits *out, const am_event *v) {
    if (out->nv == out->vcap) {
        size_t cap = out->vcap ? out->vcap * 2 : 4, bytes;
        if (cik_mul_overflow(cap, sizeof *out->v, &bytes))
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "amend: too many events");
        am_event *p = cik_realloc(a, out->v, bytes);
        if (!p)
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "amend: out of memory");
        out->v = p;
        out->vcap = cap;
    }
    out->v[out->nv++] = *v;
    return CIK_OK;
}

/* Opening or closing words given in "[...]" or "(...)" on a line of their
 * own inside the carrier (Jszr. § 107 (1) c), e)): before the first
 * quotation they open, after the last they close. */
static void brackets(am_text x, const am_quotes *qs, size_t from, size_t to, am_text_ref *opening,
                     am_text_ref *closing) {
    /* a "[" or "(" opening a line, closed by its partner (possibly lines on)
     * just before a line end: opening words before the first quotation,
     * closing words after the last (Jszr. § 107 (1) c), e)). A quotation
     * inside the bracketed words ("[Ha a „Felzárkózó települések”
     * programterület …]") is part of them, not the instruction's. */
    size_t rb[8], re[8], nr = 0;
    for (size_t i = from; i < to && nr < 8; i++) {
        if (i != from && x.t[i - 1] != '\n')
            continue;
        size_t b = i;
        while (b < to && (x.t[b] == ' ' || x.t[b] == '\t'))
            b++;
        if (b >= to || (x.t[b] != '[' && x.t[b] != '(') || quote_at(qs, b))
            continue;
        unsigned char open = x.t[b], close = open == '[' ? ']' : ')';
        /* "(2)", "(3a)": a label, not opening words */
        if (open == '(' && b + 1 < to && x.t[b + 1] >= '0' && x.t[b + 1] <= '9')
            continue;
        int depth = 0;
        size_t e = SIZE_MAX;
        for (size_t k = b; k < to && k < b + 1500; k++) {
            if (x.t[k] == open)
                depth++;
            else if (x.t[k] == close && --depth == 0) {
                e = k;
                break;
            }
        }
        if (e == SIZE_MAX)
            continue;
        size_t after = e + 1;
        while (after < to && (x.t[after] == ' ' || x.t[after] == '\t'))
            after++;
        if (after < to && x.t[after] != '\n' && x.t[after] != '\r' &&
            !(after + 3 <= to && memcmp(x.t + after, OPEN_Q, 3) == 0))
            continue; /* text follows on the line: not set-off words */
        rb[nr] = b;
        re[nr] = e;
        nr++;
    }
    size_t first_q = SIZE_MAX, last_q = 0;
    for (size_t i = 0; i < qs->n; i++) {
        if (qs->q[i].open < from || qs->q[i].close >= to)
            continue;
        bool inside = false;
        for (size_t k = 0; k < nr; k++)
            if (rb[k] < qs->q[i].open && qs->q[i].close < re[k])
                inside = true;
        if (inside)
            continue;
        if (first_q == SIZE_MAX)
            first_q = qs->q[i].open;
        last_q = qs->q[i].close;
    }
    if (first_q == SIZE_MAX)
        return;
    for (size_t k = 0; k < nr; k++) {
        if (re[k] <= first_q && opening->count == 0)
            *opening = ref_of(rb[k] + 1, re[k]);
        else if (rb[k] > last_q)
            *closing = ref_of(rb[k] + 1, re[k]);
    }
}

/* ---- INSERT: the new units, from the labels the quotation opens with ---------- */

typedef enum { L_NONE, L_SECTION, L_PARA, L_LETTER, L_NUM } am_label_kind;

/* The label at t[i..]: "12/A. §", "(3a)", "m)", "5."; its text in lab. */
static am_label_kind label_at(am_text x, size_t i, size_t to, char lab[16], size_t *end) {
    size_t k = i;
    if (k < to && x.t[k] == '(') {
        size_t d = k + 1;
        while (d < to && x.t[d] >= '0' && x.t[d] <= '9')
            d++;
        size_t l = d;
        while (l < to && x.t[l] >= 'a' && x.t[l] <= 'z' && l - d < 2)
            l++;
        if (d > k + 1 && l < to && x.t[l] == ')' && l - k - 1 < 15) {
            memcpy(lab, x.t + k + 1, l - k - 1);
            lab[l - k - 1] = '\0';
            *end = l + 1;
            return L_PARA;
        }
        return L_NONE;
    }
    if (k < to && x.t[k] >= 'a' && x.t[k] <= 'z') {
        size_t l = k;
        while (l < to && x.t[l] >= 'a' && x.t[l] <= 'z' && l - k < 2)
            l++;
        if (l < to && x.t[l] == ')' && l + 1 < to && x.t[l + 1] == ' ') {
            memcpy(lab, x.t + k, l - k);
            lab[l - k] = '\0';
            *end = l + 1;
            return L_LETTER;
        }
        return L_NONE;
    }
    size_t d = k;
    while (d < to && x.t[d] >= '0' && x.t[d] <= '9' && d - k < 5)
        d++;
    if (d == k)
        return L_NONE;
    size_t l = d;
    if (l + 1 < to && x.t[l] == '/' && x.t[l + 1] >= 'A' && x.t[l + 1] <= 'Z')
        l += 2;
    if (l >= to || x.t[l] != '.' || l - k > 14)
        return L_NONE;
    memcpy(lab, x.t + k, l - k);
    lab[l - k] = '\0';
    size_t a = l + 1;
    while (a < to && x.t[a] == ' ')
        a++;
    if (a + 1 < to && x.t[a] == 0xC2 && x.t[a + 1] == 0xA7) {
        *end = a + 2;
        return L_SECTION;
    }
    *end = l + 1;
    return L_NUM;
}

/* Label order (Jszr. § 109): number, then suffix; "12" < "12/A" < "13". */
static int label_cmp(const char *a, const char *b) {
    if (a[0] >= 'a' && a[0] <= 'z' && b[0] >= 'a' && b[0] <= 'z')
        return strcmp(a, b);
    unsigned long na = strtoul(a, NULL, 10), nb = strtoul(b, NULL, 10);
    if (na != nb)
        return na < nb ? -1 : 1;
    return strcmp(a, b);
}

/* Does a label ending at e open a provision, rather than continue a
 * reference broken over a line ("… a 13/B. és a\n14. §-ban …", "… a 37/A. §\n(3)
 * bekezdésének …")? After "§" a space; then, for a section or paragraph, no
 * lowercase word, save a point label ("(1) a) …"); a point's text opens in
 * lowercase. */
static bool opens_provision(am_text x, size_t e, size_t to, am_label_kind kind) {
    if (kind == L_SECTION && e < to && !is_space(x.t[e]))
        return false; /* "14. §-ban" */
    if (kind == L_NUM) {
        /* "69. cikk (1)", "3. pontja": a reference broken over a line */
        static const char *const unit_words[] = {
            "cikk",         "pont",    "alpont",          "mell\xC3\xA9klet",
            "alc\xC3\xADm", "fejezet", "bekezd\xC3\xA9s", "sz\xC3\xA1m\xC3\xBA",
            "r\xC3\xA9sz"};
        size_t k = e;
        while (k < to && is_space(x.t[k]))
            k++;
        for (size_t w = 0; w < sizeof unit_words / sizeof *unit_words; w++)
            if (match_at(x.t, to, k, unit_words[w]))
                return false;
        return true;
    }
    if (kind != L_SECTION && kind != L_PARA)
        return true; /* a point's text opens in lowercase */
    size_t k = e;
    while (k < to && is_space(x.t[k]))
        k++;
    if (k >= to)
        return true;
    unsigned char c = x.t[k];
    bool lower = (c >= 'a' && c <= 'z') || (c == 0xC3 && k + 1 < to && x.t[k + 1] >= 0xA0) ||
                 (c == 0xC5 && k + 1 < to && (x.t[k + 1] == 0x91 || x.t[k + 1] == 0xB1));
    if (!lower)
        return true;
    size_t l = k;
    while (l < to && x.t[l] >= 'a' && x.t[l] <= 'z' && l - k < 3)
        l++;
    return l < to && x.t[l] == ')'; /* "a) …" */
}

/* The section part of an address: "TV/2012/1 § 55 (1) m)" -> "TV/2012/1 § 55". */
static void section_of(const char *addr, char *out) {
    addr_printf(out, AM_ADDRESS_MAX, "%s", addr);
    char *sec = strstr(out, " \xC2\xA7 ");
    if (!sec)
        return;
    char *sp = strchr(sec + 4, ' ');
    if (sp)
        *sp = '\0';
}

/* The new units an insertion adds, from its quotation: the first label and
 * the last label of the same kind opening a line, in label order; with
 * "alcímmel", the new subtitle and the sections it holds. */
/* "III/A. Fejezet", "XIV. FEJEZET" at i: a chapter heading. Returns its end
 * and the chapter's label ("III/A"), or 0. */
static size_t chapter_heading(am_text x, size_t i, size_t to, char lab[16]) {
    size_t k = i;
    while (k < to && k - i < 8 &&
           (x.t[k] == 'I' || x.t[k] == 'V' || x.t[k] == 'X' || x.t[k] == 'L' || x.t[k] == 'C'))
        k++;
    if (k == i)
        return 0;
    if (k + 1 < to && x.t[k] == '/' && x.t[k + 1] >= 'A' && x.t[k + 1] <= 'Z')
        k += 2;
    if (k >= to || x.t[k] != '.' || k - i >= 16)
        return 0;
    size_t w = k + 1;
    while (w < to && x.t[w] == ' ')
        w++;
    size_t e = match_at(x.t, to, w, "Fejezet");
    if (!e)
        e = match_at(x.t, to, w, "FEJEZET");
    if (!e || (e < to && !is_space(x.t[e])))
        return 0;
    memcpy(lab, x.t + i, k - i);
    lab[k - i] = '\0';
    return e;
}

static void insert_targets(am_text x, const am_quote *q, const am_targets *cited, const char *act,
                           bool subtitle, bool per_chapter, am_targets *out) {
    memset(out, 0, sizeof *out);
    size_t b = q->open + 3, to = q->close;
    while (b < to && is_space(x.t[b]))
        b++;
    char lab[16], first[16] = "", last[16] = "", sub[16] = "";
    size_t end = b;
    /* "III/A. Fejezet A Nemzet Művésze díj 28/A. § …": a new chapter, then
     * its sections (A2b) */
    char chap[16];
    size_t ce = chapter_heading(x, b, to, chap);
    if (ce) {
        am_target *t = &out->t[out->n++];
        snprintf(t->from, sizeof t->from, "%s fejezet:%s", act, chap);
        t->to[0] = '\0';
        t->ev_kind = AC_EV_LABEL;
        t->ev.begin = b;
        t->ev.end = ce;
    }
    am_label_kind kind = label_at(x, b, to, lab, &end);
    size_t sub_b = b, sub_e = end; /* the subtitle label's span: its evidence */
    if (subtitle && kind == L_NUM) {
        snprintf(sub, sizeof sub, "%s", lab);
        kind = L_NONE;
        for (size_t i = end; i < to; i++) {
            if (x.t[i] != '\n')
                continue;
            size_t j = i + 1;
            while (j < to && is_space(x.t[j]))
                j++;
            size_t e2;
            if (label_at(x, j, to, lab, &e2) == L_SECTION) {
                kind = L_SECTION;
                b = j;
                break;
            }
        }
    }
    if (sub[0]) {
        /* numbering restarted per chapter: under the cited chapter */
        const char *ch = cited->n ? strstr(cited->t[0].from, " fejezet:") : NULL;
        am_target *t = &out->t[out->n++];
        if (per_chapter && ch && !strchr(ch + 1, ' '))
            addr_printf(t->from, sizeof t->from, "%s alcim:%s", cited->t[0].from, sub);
        else
            addr_printf(t->from, sizeof t->from, "%s alcim:%s", act, sub);
        t->to[0] = '\0';
        t->ev_kind = AC_EV_LABEL;
        t->ev.begin = sub_b;
        t->ev.end = sub_e;
    }
    if (kind == L_NONE && !sub[0]) {
        /* an unnumbered heading first ("Célzott ellenőrzés"): the first
         * section label opening a line starts the new units */
        for (size_t i = b; i < to; i++) {
            if (x.t[i] != '\n')
                continue;
            size_t j = i + 1;
            while (j < to && is_space(x.t[j]))
                j++;
            size_t e2;
            if (label_at(x, j, to, lab, &e2) == L_SECTION) {
                kind = L_SECTION;
                b = j;
                break;
            }
        }
    }
    if (kind == L_NONE)
        return;
    label_at(x, b, to, first, &end);
    snprintf(last, sizeof last, "%s", first);
    for (size_t i = end; i < to; i++) {
        if (x.t[i] != '\n')
            continue;
        size_t j = i + 1;
        while (j < to && (x.t[j] == ' ' || x.t[j] == '\t'))
            j++;
        if (j + 3 <= to && memcmp(x.t + j, OPEN_Q, 3) == 0)
            j += 3;
        char l2[16];
        size_t e2;
        /* "15/C." … "15/W.": with a suffix, only the same base number
         * continues the run; a "20. §" opening a line is a reference */
        if (label_at(x, j, to, l2, &e2) == kind && label_cmp(l2, last) > 0 &&
            opens_provision(x, e2, to, kind) && (kind != L_LETTER || strlen(l2) == strlen(first)) &&
            (!strchr(first, '/') || strtoul(l2, NULL, 10) == strtoul(first, NULL, 10)))
            snprintf(last, sizeof last, "%s", l2);
    }
    char base[AM_ADDRESS_MAX], a1[AM_ADDRESS_MAX], a2[AM_ADDRESS_MAX];
    const char *cited0 = cited->n ? cited->t[0].from : act;
    switch (kind) {
    case L_SECTION:
        snprintf(a1, sizeof a1, "%s \xC2\xA7 %s", act, first);
        snprintf(a2, sizeof a2, "%s \xC2\xA7 %s", act, last);
        break;
    case L_PARA:
        section_of(cited0, base);
        addr_printf(a1, sizeof a1, "%s (%s)", base, first);
        addr_printf(a2, sizeof a2, "%s (%s)", base, last);
        break;
    case L_LETTER: {
        /* beside a cited point of the same shape ("j)" cited, "l)" new):
         * under its parent */
        char par[AM_ADDRESS_MAX];
        addr_printf(par, sizeof par, "%s", cited0);
        char *sp = strrchr(par, ' ');
        size_t ll = sp ? strlen(sp + 1) : 0;
        if (sp && ll >= 2 && par[strlen(par) - 1] == ')' && sp[1] >= 'a' && sp[1] <= 'z' &&
            ll - 1 == strlen(first))
            *sp = '\0';
        snprintf(a1, sizeof a1, "%s %s)", par, first);
        snprintf(a2, sizeof a2, "%s %s)", par, last);
        break;
    }
    default:
        addr_printf(a1, sizeof a1, "%s %s.", cited0, first);
        addr_printf(a2, sizeof a2, "%s %s.", cited0, last);
        break;
    }
    if (out->n == AM_TARGETS_MAX)
        return;
    am_target *t = &out->t[out->n++];
    t->ev_kind = AC_EV_LABEL; /* the new wording's own label names the unit */
    t->ev.begin = b;
    t->ev.end = end;
    addr_printf(t->from, sizeof t->from, "%s", a1);
    if (strcmp(first, last) != 0)
        addr_printf(t->to, sizeof t->to, "%s", a2);
    else
        t->to[0] = '\0';
}

/* "a 12. §-t követően", "a 3. alcímet követően": the unit the new one follows. */
static void after_of(am_text x, const am_quotes *qs, size_t from, size_t to, const char *act,
                     char *out) {
    out[0] = '\0';
    size_t k = find_unquoted(x, qs, from, to, "követően");
    if (k == SIZE_MAX)
        return;
    size_t b = k > from + 40 ? k - 40 : from;
    for (size_t i = k; i > b; i--) {
        if (x.t[i - 1] < '0' || x.t[i - 1] > '9' ||
            (i >= b + 2 && x.t[i - 2] >= '0' && x.t[i - 2] <= '9'))
            continue;
        char lab[16];
        size_t end;
        am_label_kind kind = label_at(x, i - 1, k, lab, &end);
        if (kind == L_SECTION)
            snprintf(out, AM_ADDRESS_MAX, "%s \xC2\xA7 %s", act, lab);
        else if (kind == L_NUM && find(x, end, k, "alcím") != SIZE_MAX)
            snprintf(out, AM_ADDRESS_MAX, "%s alcim:%s", act, lab);
        if (out[0])
            return;
    }
}

/* ---- unsupported targets and annex-carried content ----------------------------- */

/* "N. melléklet" around position k: the annex number, or 0. Searches
 * forward from k when forward, else backward. */
static unsigned annex_near(am_text x, const am_quotes *qs, size_t from, size_t to, size_t k,
                           bool forward) {
    size_t lo = forward ? k : (k > from + 120 ? k - 120 : from),
           hi = forward ? (k + 120 < to ? k + 120 : to) : k;
    unsigned found = 0;
    for (size_t i = lo; i < hi; i++) {
        size_t e = match_at(x.t, hi, i, ". melléklet");
        if (!e || quote_at(qs, i))
            continue;
        size_t d = i;
        while (d > lo && x.t[d - 1] >= '0' && x.t[d - 1] <= '9')
            d--;
        if (d == i)
            continue;
        found = (unsigned)strtoul((const char *)x.t + d, NULL, 10);
        if (forward)
            return found;
    }
    return found;
}

/* Tables, titles and annex-carried content: what the library cannot
 * address yet, as an explicit unsupported obligation. */
/* A table or title division named in [from, to): the incomplete bits and
 * the within it gives. */
static uint32_t division_in(am_text x, const am_quotes *qs, size_t from, size_t to, am_operation op,
                            char *within, size_t cap) {
    if (find_unquoted(x, qs, from, to, "táblázat") != SIZE_MAX ||
        find_unquoted(x, qs, from, to, "oszlop") != SIZE_MAX ||
        find_unquoted(x, qs, from, to, "címsor") != SIZE_MAX) {
        snprintf(within, cap, "táblázat");
        return AM_INC_TABLE;
    }
    if ((op == AM_REPLACE_TEXT || op == AM_REPEAL_TEXT) &&
        (find_unquoted(x, qs, from, to, "címében") != SIZE_MAX ||
         find_unquoted(x, qs, from, to, "címéből") != SIZE_MAX)) {
        snprintf(within, cap, "cím");
        return AM_INC_TITLE;
    }
    return 0;
}

static void unsupported(am_text x, const am_quotes *qs, const am_range *r, size_t nr,
                        const char *key, am_edit *e) {
    size_t sz = find_in(x, qs, r, nr, "szerint módosul");
    size_t hb = find_in(x, qs, r, nr, "helyébe");
    unsigned n = 0;
    if (sz != SIZE_MAX && (n = annex_near(x, qs, r[1].from, r[1].to, sz, false)) != 0) {
        e->operation = AM_UNRESOLVED;
        e->incomplete |= AM_INC_ANNEX_CARRIED;
        memset(&e->new_text, 0, sizeof e->new_text);
    } else if (hb != SIZE_MAX && e->new_text.count == 0 &&
               (n = annex_near(x, qs, r[1].from, r[1].to, hb, true)) != 0) {
        e->incomplete |= AM_INC_ANNEX_CARRIED;
        e->incomplete &= ~(uint32_t)AM_INC_NO_QUOTE;
    }
    if (n) {
        addr_printf(e->source_annex, sizeof e->source_annex, "%s melleklet:%u", key, n);
        /* "Az R. 3. melléklete helyébe a 8. melléklet lép": the amending act's
         * own annex is the source, not a target */
        char tail[24];
        snprintf(tail, sizeof tail, " melleklet:%u", n);
        size_t tl = strlen(tail);
        for (uint32_t i = 0; e->target_count > 1 && i < e->target_count;) {
            size_t fl2 = strlen(e->targets[i].from);
            if (fl2 > tl && strcmp(e->targets[i].from + fl2 - tl, tail) == 0 &&
                i == e->target_count - 1) {
                e->target_count--;
            } else
                i++;
        }
    }
    /* a table, or a column or header row of one ("8. oszlopának címsorában") */
    if (find_in(x, qs, r, nr, "táblázat") != SIZE_MAX ||
        find_in(x, qs, r, nr, "oszlop") != SIZE_MAX ||
        find_in(x, qs, r, nr, "címsor") != SIZE_MAX) {
        e->incomplete |= AM_INC_TABLE;
        snprintf(e->within, sizeof e->within, "táblázat");
    } else if ((e->operation == AM_REPLACE_TEXT || e->operation == AM_REPEAL_TEXT) &&
               (find_in(x, qs, r, nr, "címében") != SIZE_MAX ||
                find_in(x, qs, r, nr, "címéből") != SIZE_MAX)) {
        e->incomplete |= AM_INC_TITLE;
        snprintf(e->within, sizeof e->within, "cím");
    }
}

/* The last label of an address: "TV/2012/1 § 55 (1) m)" -> "m" (L_LETTER). */
static am_label_kind last_label(const char *addr, char lab[16]) {
    size_t n = strlen(addr);
    if (n && addr[n - 1] == ')') {
        size_t b = n - 1;
        while (b > 0 && addr[b - 1] != ' ' && addr[b - 1] != '(')
            b--;
        if (b > 0 && addr[b - 1] == '(') {
            snprintf(lab, 16, "%.*s", (int)(n - 1 - b), addr + b);
            return L_PARA;
        }
        snprintf(lab, 16, "%.*s", (int)(n - 1 - b), addr + b);
        return L_LETTER;
    }
    const char *sp = strrchr(addr, ' ');
    if (!sp)
        return L_NONE;
    if (sp >= addr + 2 && memcmp(sp - 2, "\xC2\xA7", 2) == 0) {
        snprintf(lab, 16, "%s", sp + 1);
        return L_SECTION;
    }
    if (n && addr[n - 1] == '.') {
        snprintf(lab, 16, "%.*s", (int)(addr + n - 1 - (sp + 1)), sp + 1);
        return L_NUM;
    }
    return L_NONE;
}

/* A re-enactment whose quotation goes on to units the instruction did not
 * cite ("(3)–(5) … helyébe …: „(3) … (6) …”"): the position of the first new
 * label's line, or SIZE_MAX. */
static size_t reenact_split(am_text x, const am_quote *q, const am_targets *ts) {
    if (!ts->n)
        return SIZE_MAX;
    char maxlab[16] = "";
    am_label_kind kind = L_NONE;
    for (uint32_t i = 0; i < ts->n; i++) {
        char lab[16];
        am_label_kind k = last_label(ts->t[i].to[0] ? ts->t[i].to : ts->t[i].from, lab);
        if (k == L_NONE || (kind != L_NONE && k != kind))
            return SIZE_MAX;
        kind = k;
        if (!maxlab[0] || label_cmp(lab, maxlab) > 0)
            snprintf(maxlab, sizeof maxlab, "%s", lab);
    }
    for (size_t i = q->open + 3; i < q->close; i++) {
        if (i != q->open + 3 && x.t[i - 1] != '\n')
            continue;
        size_t j = i;
        while (j < q->close && (x.t[j] == ' ' || x.t[j] == '\t'))
            j++;
        if (j + 3 <= q->close && memcmp(x.t + j, OPEN_Q, 3) == 0)
            j += 3;
        char lab[16];
        size_t e;
        /* "8/A. §-a helyébe a következő 8/B. § lép": the new wording opens with
         * a later label, nothing of the cited unit precedes it: a renumbering,
         * one replacement (A2b: never an insertion with the removal lost) */
        size_t first = q->open + 3;
        while (first < q->close && is_space(x.t[first]))
            first++;
        if (j <= first)
            continue;
        /* a sibling of the cited units only: "ab)" under a cited "a)" is
         * its sub-point, part of its own wording */
        if (label_at(x, j, q->close, lab, &e) == kind && label_cmp(lab, maxlab) > 0 &&
            opens_provision(x, e, q->close, kind) &&
            (kind != L_LETTER || strlen(lab) == strlen(maxlab)))
            return j;
    }
    return SIZE_MAX;
}

/* ---- stage 6: temporal resolution ---------------------------------------------- */

/* Days since 1970-01-01 of a civil date, and back (Howard Hinnant's algorithm). */
static int64_t days_from_civil(int64_t y, unsigned m, unsigned d) {
    y -= m <= 2;
    const int64_t era = (y >= 0 ? y : y - 399) / 400;
    const unsigned yoe = (unsigned)(y - era * 400);
    const unsigned doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
    const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return era * 146097 + (int64_t)doe - 719468;
}

static void civil_from_days(int64_t z, char out[11]) {
    z += 719468;
    const int64_t era = (z >= 0 ? z : z - 146096) / 146097;
    const unsigned doe = (unsigned)(z - era * 146097);
    const unsigned yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    const int64_t y = (int64_t)yoe + era * 400;
    const unsigned doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    const unsigned mp = (5 * doy + 2) / 153;
    const unsigned d = doy - (153 * mp + 2) / 5 + 1;
    const unsigned m = mp + (mp < 10 ? 3 : (unsigned)-9);
    snprintf(out, 11, "%04d-%02u-%02u", (int)(y + (m <= 2)), m, d);
}

static bool parse_iso(const char *s, int *y, unsigned *m, unsigned *d) {
    return s && strlen(s) == 10 && sscanf(s, "%4d-%2u-%2u", y, m, d) == 3 && *m >= 1 && *m <= 12 &&
           *d >= 1 && *d <= 31;
}

static const char *const months[12] = {"január",     "február", "március",  "április",
                                       "május",      "június",  "július",   "augusztus",
                                       "szeptember", "október", "november", "december"};

static size_t read_uint(am_text x, size_t i, size_t to, unsigned *v) {
    size_t k = i;
    unsigned n = 0;
    while (k < to && x.t[k] >= '0' && x.t[k] <= '9' && k - i < 6)
        n = n * 10 + (unsigned)(x.t[k++] - '0');
    *v = n;
    return k > i ? k : 0;
}

/* "2014. március 15-én", "2017. december 31. napján": the first date in
 * [from, to), as ISO, or false. */
static bool explicit_date(am_text x, size_t from, size_t to, char out[11]) {
    for (size_t i = from; i + 6 < to; i++) {
        if (!(x.t[i] >= '1' && x.t[i] <= '2') ||
            (i > from && x.t[i - 1] >= '0' && x.t[i - 1] <= '9'))
            continue;
        unsigned y, d;
        size_t k = read_uint(x, i, to, &y);
        if (!k || k - i != 4 || k + 2 >= to || x.t[k] != '.' || x.t[k + 1] != ' ')
            continue;
        k += 2;
        for (unsigned m = 0; m < 12; m++) {
            size_t e = match_at(x.t, to, k, months[m]);
            if (!e || e >= to || x.t[e] != ' ')
                continue;
            size_t e2 = read_uint(x, e + 1, to, &d);
            if (!e2 || d < 1 || d > 31)
                continue;
            if (e2 < to &&
                (x.t[e2] == '-' || (x.t[e2] == '.' && match_at(x.t, to, e2, ". napján")))) {
                snprintf(out, 11, "%04u-%02u-%02u", y, m + 1, d);
                return true;
            }
        }
    }
    return false;
}

static const struct {
    const char *word;
    unsigned n;
} ordinals[] = {{"második", 2},        {"harmadik", 3},    {"negyedik", 4},
                {"ötödik", 5},         {"hatodik", 6},     {"hetedik", 7},
                {"nyolcadik", 8},      {"kilencedik", 9},  {"tizedik", 10},
                {"tizenötödik", 15},   {"huszadik", 20},   {"harmincadik", 30},
                {"negyvenötödik", 45}, {"hatvanadik", 60}, {"kilencvenedik", 90}};

/* A date relative to promulgation, as a commencement clause gives it. */
static bool relative_date(am_text x, size_t from, size_t to, const char *promulgated,
                          char out[11]) {
    int y;
    unsigned m, d;
    if (!parse_iso(promulgated, &y, &m, &d))
        return false;
    int64_t day = days_from_civil(y, m, d);
    static const char *const prefixes[] = {"kihirdetését követő ", "kihirdetést követő "};
    for (size_t pf = 0; pf < 2; pf++) {
        size_t k = find(x, from, to, prefixes[pf]);
        if (k == SIZE_MAX)
            continue;
        size_t i = match_at(x.t, to, k, prefixes[pf]);
        unsigned n = 0;
        size_t e = read_uint(x, i, to, &n);
        if (e && e < to && x.t[e] == '.')
            e = e + 1;
        else {
            e = 0;
            n = 0;
            for (size_t o = 0; o < sizeof ordinals / sizeof ordinals[0]; o++) {
                size_t wd = match_at(x.t, to, i, ordinals[o].word);
                if (wd) {
                    n = ordinals[o].n;
                    e = wd;
                    break;
                }
            }
        }
        size_t at = e ? e : i;
        while (at < to && is_space(x.t[at]))
            at++;
        if (match_at(x.t, to, at, "napon")) {
            civil_from_days(day + (n ? n : 1), out);
            return true;
        }
        if (match_at(x.t, to, at, "hónap első napján") ||
            match_at(x.t, to, at, "hónap 1. napján")) {
            unsigned k2 = n ? n : 1;
            int yy = y + (int)((m - 1 + k2) / 12);
            unsigned mm = (m - 1 + k2) % 12 + 1;
            snprintf(out, 11, "%04d-%02u-01", yy, mm);
            return true;
        }
        return false;
    }
    if (find(x, from, to, "kihirdetése napján") != SIZE_MAX) {
        snprintf(out, 11, "%s", promulgated);
        return true;
    }
    return false;
}

/* A conditional time: "… megszűnésekor lép hatályba", "… hatályvesztésekor". */
/* "… 17-én 18.00 órakor lép hatályba", "… 0 órakor": an hour of a stated
 * day, before position k ("lép hatályba"); 255 when none. */
static uint8_t hour_before(am_text x, size_t from, size_t k) {
    size_t w = k;
    while (w > from && is_space(x.t[w - 1]))
        w--;
    const size_t ol = strlen("órakor"); /* 7 bytes: "ó" is two */
    if (w < from + ol || memcmp(x.t + w - ol, "órakor", ol) != 0)
        return 255;
    size_t e = w - ol;
    while (e > from && is_space(x.t[e - 1]))
        e--;
    size_t b = e;
    while (b > from && ((x.t[b - 1] >= '0' && x.t[b - 1] <= '9') || x.t[b - 1] == '.'))
        b--;
    unsigned h;
    size_t he = read_uint(x, b, e, &h);
    if (!he || he - b > 2 || h > 23)
        return 255;
    /* "18.00", "18" or "18." only */
    if (he < e && !(x.t[he] == '.' &&
                    (e - he == 1 || (e - he == 3 && x.t[he + 1] == '0' && x.t[he + 2] == '0'))))
        return 255;
    return (uint8_t)h;
}

static bool conditional(am_text x, size_t from, size_t to) {
    size_t k = find(x, from, to, "lép hatályba");
    if (k == SIZE_MAX)
        return false;
    size_t w = k;
    while (w > from && is_space(x.t[w - 1]))
        w--;
    return (w >= from + 3 && memcmp(x.t + w - 3, "kor", 3) == 0 &&
            hour_before(x, from, k) == 255) ||
           find(x, from, to, "megszűnésekor") != SIZE_MAX ||
           find(x, from, to, "hatályvesztésekor") != SIZE_MAX;
}

/* The carrier's position, for matching commencement references. */
typedef struct {
    unsigned section; /* 0 when unknown */
    char suffix;      /* "12/A": 'A' */
    unsigned paragraph;
    unsigned subtitle; /* 0 when not in a numbered subtitle */
} am_where;

/* Does the clause text [from, to) name the carrier? The references are
 * read as a list: numbers ("86.", "196–210.") collect until a noun ("§",
 * "alcím") says what they are; "(4) és (8) bekezdése" after a section
 * restricts it to those paragraphs. A section qualified by another act
 * ("Az Mt. 85. §") is not the clause's own. Returns 1 named, 0 not, and
 * sets *has_refs when the clause names any unit of its own. */
static int names_carrier(am_text x, size_t from, size_t to, const am_where *w, bool *has_refs) {
    unsigned lo[32], hi[32];
    size_t np = 0;
    bool qualified = false, named = false, last_named_section = false;
    *has_refs = false;
    for (size_t i = from; i < to;) {
        unsigned char ch = x.t[i];
        if (ch >= '0' && ch <= '9' && (i == from || !(x.t[i - 1] >= '0' && x.t[i - 1] <= '9'))) {
            /* qualified: the word before is an abbreviation or "törvény"/"rendelet" of another act
             */
            if (np == 0) {
                size_t b = i;
                while (b > from && is_space(x.t[b - 1]))
                    b--;
                size_t a0 = b;
                while (a0 > from && !is_space(x.t[a0 - 1]))
                    a0--;
                qualified = false;
                if (b > a0 && x.t[b - 1] == '.' && x.t[a0] >= 'A' && x.t[a0] <= 'Z')
                    qualified = true;
                if ((b - a0 == 8 && memcmp(x.t + a0, "törvény", 8) == 0) ||
                    (b - a0 == 8 && memcmp(x.t + a0, "rendelet", 8) == 0)) {
                    size_t c0 = a0;
                    while (c0 > from && is_space(x.t[c0 - 1]))
                        c0--;
                    qualified = !(c0 >= from + 1 && (x.t[c0 - 1] == 'E' || x.t[c0 - 1] == 'a'));
                }
            }
            unsigned a, b2;
            size_t e = read_uint(x, i, to, &a);
            b2 = a;
            if (e && e + 3 < to && memcmp(x.t + e, "\xE2\x80\x93", 3) == 0) { /* "–" range */
                size_t e2 = read_uint(x, e + 3, to, &b2);
                if (e2)
                    e = e2;
                else
                    b2 = a;
            }
            if (e && e < to && x.t[e] == '/' && e + 1 < to)
                e += 2; /* "12/A." */
            if (e && e < to && x.t[e] == '.' && np < 32) {
                lo[np] = a;
                hi[np] = b2;
                np++;
                i = e + 1;
                continue;
            }
            i = e ? e : i + 1;
            continue;
        }
        if (np && ch == 0xC2 && i + 1 < to && x.t[i + 1] == 0xA7) { /* § */
            last_named_section = false;
            if (!qualified) {
                *has_refs = true;
                for (size_t k = 0; k < np; k++)
                    if (w->section && lo[k] <= w->section && w->section <= hi[k]) {
                        named = true;
                        last_named_section = k == np - 1;
                    }
            }
            np = 0;
            /* "(1)–(3) bekezdése, (5)–(7) bekezdése, valamint (9)–(29) bekezdése":
             * the paragraphs of the last section, until the next section
             * reference ("a 9. §") begins */
            size_t j = i + 2;
            while (j < to && is_space(x.t[j]))
                j++;
            if (j < to && x.t[j] == '(' && last_named_section && w->paragraph) {
                bool para = false;
                size_t pend = to < j + 600 ? to : j + 600; /* a paragraph list is short */
                for (size_t k = j; k < pend; k++) {
                    unsigned char ck = x.t[k];
                    if (ck >= '0' && ck <= '9' && (k == j || x.t[k - 1] != '('))
                        break; /* a number outside parentheses: the next reference */
                    if (ck == 0xC2 && k + 1 < to && x.t[k + 1] == 0xA7)
                        break;
                    if (ck != '(')
                        continue;
                    unsigned lo2, hi2;
                    size_t e = read_uint(x, k + 1, to, &lo2);
                    if (!e)
                        continue;
                    while (e < to && x.t[e] >= 'a' && x.t[e] <= 'z')
                        e++;
                    hi2 = lo2;
                    if (e + 5 < to && x.t[e] == ')' &&
                        memcmp(x.t + e + 1, "\xE2\x80\x93(", 4) == 0) {
                        size_t e2 = read_uint(x, e + 5, to, &hi2);
                        if (!e2)
                            hi2 = lo2;
                        else
                            e = e2;
                    }
                    if (lo2 <= w->paragraph && w->paragraph <= hi2)
                        para = true;
                    k = e;
                }
                if (!para)
                    named = false;
            }
            i += 2;
            continue;
        }
        if (np && match_at(x.t, to, i, "alcím")) {
            if (!qualified) {
                *has_refs = true;
                for (size_t k = 0; k < np; k++)
                    if (w->subtitle && lo[k] <= w->subtitle && w->subtitle <= hi[k])
                        named = true;
            }
            np = 0;
            i += 5;
            continue;
        }
        if (np && (match_at(x.t, to, i, "melléklet") || match_at(x.t, to, i, "pont") ||
                   match_at(x.t, to, i, "bekezdés"))) {
            if (!qualified)
                *has_refs = true;
            np = 0;
        }
        i++;
    }
    return named;
}

/* The smallest provision unit holding byte i. */
static size_t unit_at(const seg_units *u, size_t i) {
    size_t best = SIZE_MAX;
    for (size_t k = 0; k < u->n; k++)
        if (is_provision(u->u[k].kind) && u->u[k].start <= i && i < u->u[k].end)
            best = k;
    return best;
}

/* The commencement of the carrier, from the act's own clauses. */
static void commencement(am_text x, const seg_units *units, const am_quotes *qs, const am_where *w,
                         const char *promulgated, am_time *out, uint32_t *incomplete) {
    out->date[0] = '\0';
    out->hour = 255;
    out->clause.begin = out->clause.end = 0;
    size_t general_b = SIZE_MAX, general_e = 0;
    for (size_t pos = 0;;) {
        size_t k = find_unquoted(x, qs, pos, units->body_end, "lép hatályba");
        if (k == SIZE_MAX)
            break;
        pos = k + 1;
        size_t u = unit_at(units, k);
        if (u == SIZE_MAX)
            continue;
        size_t b = units->u[u].start, e = k + strlen("lép hatályba");
        /* the clause's own label names nothing: skip "14. §", "(2)" */
        size_t r = b;
        while (r < e && !(x.t[r] >= 'A' && x.t[r] <= 'Z') &&
               !(x.t[r] == 0xC3 && r + 1 < e && x.t[r + 1] >= 0x80 && x.t[r + 1] <= 0x9F))
            r++;
        /* "– a (2) bekezdésben foglalt kivétellel –": exceptions name nothing */
        size_t d1 = find(x, r, e, "\xE2\x80\x93 a ");
        size_t kiv = d1 == SIZE_MAX ? SIZE_MAX : find(x, d1, e, "kivétel");
        size_t d2 = kiv == SIZE_MAX ? SIZE_MAX : find(x, kiv, e, "\xE2\x80\x93");
        bool refs1 = false, refs2 = false;
        int named;
        if (d2 != SIZE_MAX)
            named = names_carrier(x, r, d1, w, &refs1) | names_carrier(x, d2 + 3, e, w, &refs2);
        else
            named = names_carrier(x, r, e, w, &refs1);
        bool has_refs = refs1 || refs2;
        if (named) {
            out->clause.begin = b;
            out->clause.end = e;
            /* "A 19. §-nak az MMA tv. 28/B. § (2) bekezdését megállapító
             * rendelkezése … lép hatályba": a part of the carrier's content
             * only; the rest takes another time (A2b: never one time for all) */
            if (find(x, r, e, "megállapító rendelkezés") != SIZE_MAX) {
                *incomplete |= AM_INC_TIME_PARTIAL;
                out->kind = AM_TIME_UNRESOLVED;
                return;
            }
            if (conditional(x, b, e)) {
                *incomplete |= AM_INC_TIME_CONDITIONAL;
                out->kind = AM_TIME_CONDITIONAL;
            } else if (explicit_date(x, b, e, out->date)) {
                out->kind = AM_TIME_ABSOLUTE;
                out->hour = hour_before(x, b, k);
            } else if (relative_date(x, b, e, promulgated, out->date)) {
                out->kind = AM_TIME_RELATIVE; /* "… a kihirdetése napján 14 órakor" */
                out->hour = hour_before(x, b, k);
            } else
                *incomplete |= AM_INC_TIME_UNREAD;
            return;
        }
        if (!has_refs &&
            (find(x, r, e, "Ez a törvény") != SIZE_MAX ||
             find(x, r, e, "Ez a rendelet") != SIZE_MAX || find(x, r, e, "E törvény") != SIZE_MAX ||
             find(x, r, e, "E rendelet") != SIZE_MAX)) {
            general_b = b;
            general_e = e;
        }
    }
    if (general_b == SIZE_MAX) {
        *incomplete |= AM_INC_TIME_UNREAD;
        return;
    }
    out->clause.begin = general_b;
    out->clause.end = general_e;
    if (conditional(x, general_b, general_e)) {
        *incomplete |= AM_INC_TIME_CONDITIONAL;
        out->kind = AM_TIME_CONDITIONAL;
    } else if (relative_date(x, general_b, general_e, promulgated, out->date)) {
        out->kind = AM_TIME_RELATIVE;
        out->hour = hour_before(x, general_b, general_e - strlen("lép hatályba"));
    } else if (explicit_date(x, general_b, general_e, out->date)) {
        out->kind = AM_TIME_ABSOLUTE;
        out->hour = hour_before(x, general_b, general_e - strlen("lép hatályba"));
    } else
        *incomplete |= AM_INC_TIME_UNREAD;
}

/* ---- sentence limits ---------------------------------------------------------------- */

/* "első és második mondatában", "második mondatának": the sentences a target
 * is limited to, as a bit set (bit k-1 for the k-th). */
static uint32_t sentence_refs(am_text x, const am_quotes *qs, size_t from, size_t to) {
    static const char *const ord[] = {"első", "második", "harmadik", "negyedik", "ötödik"};
    uint32_t bits = 0;
    size_t m = find_unquoted(x, qs, from, to, "mondat");
    if (m == SIZE_MAX)
        return 0;
    size_t b = m > from + 60 ? m - 60 : from;
    for (size_t i = b; i < m; i++)
        for (unsigned k = 0; k < 5; k++)
            if (match_at(x.t, m, i, ord[k]) && (i == from || is_space(x.t[i - 1])))
                bits |= 1u << k;
    return bits;
}

/* ---- Constitutional Court decisions ------------------------------------------------ */

/* An annulment changes the text only through the decision's operative part
 * (before "Indokolás"), in a sentence that annuls ("megsemmisíti") and
 * does not reject ("elutasít"). Its time: the date the decision states,
 * else the statutory default, the day after publication (Abtv. § 45 (1);
 * docs/design/v2-amendments.md § 3). */
static cik_status court_annulments(const cik_alloc *a, am_text x, const am_quotes *qs,
                                   const char *key, const char *promulgated, const cik_result *cits,
                                   am_edits *out) {
    size_t end = find(x, 0, x.n, "Indokolás");
    size_t e2 = find(x, 0, x.n, "I n d o k o l á s");
    if (e2 < end)
        end = e2;
    if (end == SIZE_MAX)
        end = x.n;
    /* the decision's own time: "… a hivatalos lapban való közzétételét követő
     * napon hatályát veszti" stated in the operative part, or a date */
    am_time when;
    memset(&when, 0, sizeof when);
    when.hour = 255;
    size_t stated = find_unquoted(x, qs, 0, end, "közzétételét követő napon");
    int y;
    unsigned mo, d;
    if (parse_iso(promulgated, &y, &mo, &d)) {
        civil_from_days(days_from_civil(y, mo, d) + 1, when.date);
        when.kind = stated != SIZE_MAX ? AM_TIME_RELATIVE : AM_TIME_STATUTORY_DEFAULT;
        if (stated != SIZE_MAX) { /* the evidence: the stated clause */
            when.clause.begin = stated;
            when.clause.end = stated + strlen("közzétételét követő napon");
        }
    }
    uint32_t op_id = 0;
    for (size_t pos = 0;;) {
        size_t k = find_unquoted(x, qs, pos, end, "megsemmisíti");
        if (k == SIZE_MAX)
            break;
        pos = k + 1;
        /* the operative point: "N. Az Alkotmánybíróság …", else the whole part */
        size_t start = 0;
        unsigned point = 0;
        for (size_t i = k; i > 0; i--) {
            size_t e = match_at(x.t, k, i, ". Az Alkotmánybíróság");
            if (!e)
                continue;
            size_t dgt = i;
            while (dgt > 0 && x.t[dgt - 1] >= '0' && x.t[dgt - 1] <= '9')
                dgt--;
            if (dgt < i && (dgt == 0 || is_space(x.t[dgt - 1]))) {
                point = (unsigned)strtoul((const char *)x.t + dgt, NULL, 10);
                start = dgt;
                break;
            }
        }
        if (!point) {
            size_t h = rfind(x, 0, k, "t o t");
            start = h == SIZE_MAX ? 0 : h;
        }
        if (find(x, start, k, "elutasít") != SIZE_MAX)
            continue; /* a rejection, not an annulment */
        am_edit e;
        memset(&e, 0, sizeof e);
        e.operation = AM_ANNUL;
        e.carrier_unit = SIZE_MAX;
        if (point)
            addr_printf(e.carrier, sizeof e.carrier, "%s %u.", key, point);
        else
            addr_printf(e.carrier, sizeof e.carrier, "%s", key);
        e.source_operation = ++op_id;
        e.carrier_span.begin = start; /* the operative point, to the reasons */
        e.carrier_span.end = end;
        e.commences = when;
        e.executes = when;
        if (!when.date[0])
            e.incomplete |= AM_INC_TIME_UNREAD;
        /* the annulled words: the quotation in the annulling sentence */
        for (size_t i = 0; i < qs->n; i++)
            if (qs->q[i].open >= start && qs->q[i].close < k) {
                e.old_text = quote_ref(&qs->q[i]);
                break;
            }
        /* "… a következő szöveggel marad hatályban: „…”" */
        size_t mh = find_unquoted(x, qs, k, end, "szöveggel marad hatályban");
        if (mh != SIZE_MAX)
            for (size_t i = 0; i < qs->n; i++)
                if (qs->q[i].open > mh) {
                    e.stated_result = quote_ref(&qs->q[i]);
                    break;
                }
        e.sentences = sentence_refs(x, qs, start, k);
        /* the target: units cited in the annulling sentence */
        char act[AM_ADDRESS_MAX];
        subject(x, cits, qs, start, k, key, false, act);
        am_targets ts;
        memset(&ts, 0, sizeof ts);
        if (act[0])
            targets_in(x, cits, qs, start, k, act, AC_EV_CITED, &ts);
        e.target_count = ts.n;
        memcpy(e.targets, ts.t, ts.n * sizeof ts.t[0]);
        if (!ts.n)
            e.incomplete |= AM_INC_NO_TARGET;
        cik_status st = push_edit(a, out, &e);
        if (st)
            return st;
    }
    return CIK_OK;
}

/* "2. számú melléklet B részének …", "1. melléklet I. rész …", "… melléklet
 * táblázatában": a division of a cited annex the address grammar cannot
 * address, read after the annex citation in [from, to) outside quotations,
 * into within. Returns whether one was read. */
static bool annex_division(am_text x, const cik_result *cits, const am_quotes *qs, size_t from,
                           size_t to, char *within, size_t within_cap) {
    size_t n = cik_result_count(cits);
    for (size_t i = 0; i < n; i++) {
        const cik_citation *c = cik_result_get(cits, i);
        if (c->start < from || c->start >= to || quote_at(qs, c->start) || !c->target_count)
            continue;
        const char *f = c->targets[0].from, *m = strstr(f, " melleklet:");
        if (!m || strchr(m + 1, ' '))
            continue; /* not an annex, or a unit under it already addressed */
        size_t w = c->end;
        while (w < to && is_space(x.t[w]))
            w++;
        if (w >= to || !((x.t[w] >= 'A' && x.t[w] <= 'Z') || match_at(x.t, to, w, "táblázat")))
            continue;
        size_t de = w;
        while (de < to && de - w < 40 && x.t[de] != ',' && !match_at(x.t, to, de, " az ") &&
               !match_at(x.t, to, de, " a "))
            de++;
        while (de > w && de < x.n && (x.t[de] & 0xC0) == 0x80)
            de--; /* never cut a character */
        snprintf(within, within_cap, "%.*s", (int)(de - w), (const char *)x.t + w);
        return true;
    }
    return false;
}

/* ---- the whole parse ------------------------------------------------------------- */

static bool has_children(const seg_units *u, size_t i) {
    for (size_t k = i + 1; k < u->n && u->u[k].start < u->u[i].end; k++)
        if (u->u[k].parent == i && is_provision(u->u[k].kind))
            return true;
    return false;
}

/* After the parse: an edit whose texts come from a quotation with a recovered
 * boundary is marked so (provenance); each gap is placed in the deepest unit
 * holding its quotation. */
static void finish(const am_quotes *qs, const seg_units *units, am_edits *out) {
    for (size_t i = 0; i < out->n; i++) {
        am_edit *e = &out->e[i];
        const am_text_ref *refs[] = {&e->old_text, &e->new_text, &e->stated_result};
        for (size_t r = 0; r < 3; r++) {
            if (!refs[r]->count)
                continue;
            const am_quote *q = quote_at(qs, refs[r]->spans[0].begin);
            if (q && q->why != QT_EXPLICIT)
                e->incomplete |= AM_INC_QUOTE_RECOVERED;
        }
    }
    for (size_t g = 0; g < out->ng; g++) {
        am_gap *gp = &out->g[g];
        size_t best = SIZE_MAX;
        for (size_t u = 0; u < units->n; u++)
            if (units->u[u].start <= gp->open && gp->open < units->u[u].end &&
                (best == SIZE_MAX || units->u[u].start >= units->u[best].start))
                best = u;
        if (best != SIZE_MAX)
            copy_addr(gp->carrier, units->u[best].address);
    }
}

/* A list item whose target is an annex named in the parent's opening words
 * ("Az R2. 1. melléklet … b) II. pont 15. alpontjában az „…” …"): when the
 * item names a division inside it the address lacks, the words before its
 * first quotation, into within. */
static bool item_division(am_text x, const am_quotes *qs, size_t from, size_t to, char *within,
                          size_t cap) {
    static const char *const words[] = {"pont",   "alpont",   "rész",    "sor",
                                        "oszlop", "táblázat", "szakasz", "cím"};
    size_t end = to;
    for (size_t i = 0; i < qs->n; i++)
        if (qs->q[i].open >= from && qs->q[i].open < end)
            end = qs->q[i].open;
    bool hit = false;
    for (size_t k = 0; k < sizeof words / sizeof words[0] && !hit; k++)
        hit = find_unquoted(x, qs, from, end, words[k]) != SIZE_MAX;
    if (!hit)
        return false;
    size_t b = from;
    char lab[16];
    size_t le;
    if (label_at(x, b, end, lab, &le) != L_NONE) /* the item's own label */
        b = le;
    while (b < end && is_space(x.t[b]))
        b++;
    while (end > b && (is_space(x.t[end - 1]) || x.t[end - 1] == 'a' || x.t[end - 1] == 'z'))
        end--; /* "… alpontjában az „" */
    while (end > b && end < x.n && (x.t[end] & 0xC0) == 0x80)
        end--;
    copy_text(within, cap < 121 ? cap : 121, x.t + b,
              end - b); /* at most 120 bytes, whole characters */
    return true;
}

/* ---- acceptance (A2b): evidence handed to src/accept, which decides ------------- */

/* The kind and own label of an address's last unit ("… § 72/A": section
 * "72/A"; "… (5a)": paragraph "5a"; "… cd)", "… 12.": point; "fejezet:XIV";
 * an instrument key alone: the instrument). */
static uint8_t unit_of(const char *addr, char label[AC_LABEL_MAX]) {
    label[0] = '\0';
    const char *sp = strrchr(addr, ' ');
    if (!sp)
        return addr[0] ? AC_UNIT_INSTRUMENT : AC_UNIT_NONE;
    const char *l = sp + 1;
    size_t n = strlen(l);

    static const struct {
        const char *p;
        uint8_t unit;
    } named[] = {{"resz:", AC_UNIT_PART},
                 {"fejezet:", AC_UNIT_CHAPTER},
                 {"alcim:", AC_UNIT_SUBTITLE},
                 {"melleklet:", AC_UNIT_ANNEX}};

    for (size_t k = 0; k < sizeof named / sizeof named[0]; k++) {
        size_t pl = strlen(named[k].p);
        if (strncmp(l, named[k].p, pl) == 0) {
            snprintf(label, AC_LABEL_MAX, "%s", l + pl);
            return named[k].unit;
        }
    }
    if (sp - addr >= 3 && memcmp(sp - 2, "\xC2\xA7", 2) == 0 && sp[-3] == ' ') {
        snprintf(label, AC_LABEL_MAX, "%s", l); /* "§ 72/A" */
        return AC_UNIT_SECTION;
    }
    if (n >= 3 && l[0] == '(' && l[n - 1] == ')') {
        snprintf(label, AC_LABEL_MAX, "%.*s", (int)(n - 2), l + 1);
        return AC_UNIT_PARAGRAPH;
    }
    if (n >= 2 && (l[n - 1] == ')' || l[n - 1] == '.')) {
        /* a point lies in a section, paragraph or annex, never directly in
         * an instrument ("TV/2011/191 20/B.": a section without its "§") */
        if (memchr(addr, ' ', (size_t)(sp - addr)) == NULL)
            return AC_UNIT_NONE;
        snprintf(label, AC_LABEL_MAX, "%.*s", (int)(n - 1), l); /* "cd)", "12." */
        return AC_UNIT_POINT;
    }
    return AC_UNIT_NONE;
}

static ac_text ac_text_of(const am_text_ref *r) {
    ac_text t;
    memset(&t, 0, sizeof t);
    if (r->count && r->count <= AM_SPANS_MAX) {
        t.present = true;
        t.hull.begin = r->spans[0].begin;
        t.hull.end = r->spans[r->count - 1].end;
    }
    return t;
}

/* The validator's input for edit e: evidence only, read from the edit and,
 * for the new text's own label, from the text. */
static void accept_input(am_text x, const char *key, const char *promulgated, const am_edit *e,
                         ac_input *in) {
    memset(in, 0, sizeof *in);
    in->operation = (uint8_t)e->operation;
    uint32_t inc = e->incomplete;
    if (inc & (AM_INC_TABLE | AM_INC_TITLE | AM_INC_ANNEX_DIVISION | AM_INC_ANNEX_CARRIED))
        in->markers |= AC_MARK_UNADDRESSABLE;
    if (inc & AM_INC_FORMULA_UNKNOWN)
        in->markers |= AC_MARK_UNRECOGNIZED;
    if (inc & AM_INC_TWO_READINGS)
        in->markers |= AC_MARK_AMBIGUOUS;
    if (inc & AM_INC_TIME_CONDITIONAL)
        in->markers |= AC_MARK_TIME_CONDITIONAL;
    if (inc & (AM_INC_TIME_UNREAD | AM_INC_TIME_PARTIAL))
        in->markers |= AC_MARK_TIME_UNREAD;
    /* an address that failed to build, anywhere in the edit, is explicit */
    bool failed = strchr(e->carrier, SEG_ADDRESS_FAILED[0]) != NULL ||
                  strchr(e->after, SEG_ADDRESS_FAILED[0]) != NULL ||
                  strchr(e->source_annex, SEG_ADDRESS_FAILED[0]) != NULL ||
                  strchr(e->instruction_acts_on, SEG_ADDRESS_FAILED[0]) != NULL;
    for (uint32_t k = 0; k < e->target_count && k < AM_TARGETS_MAX; k++)
        failed |= e->targets[k].from[0] == '\0' ||
                  strchr(e->targets[k].from, SEG_ADDRESS_FAILED[0]) != NULL ||
                  strchr(e->targets[k].to, SEG_ADDRESS_FAILED[0]) != NULL;
    if (failed)
        in->markers |= AC_MARK_ADDRESS;
    /* a provision of the instrument itself: recognised, not yet supported
     * (the target stays refused as AC_TARGET_SELF) */
    if (e->self_ref == AM_SELF_INTERNAL)
        in->markers |= AC_MARK_UNADDRESSABLE;
    /* a change in a unit's title: recognised, its region selected, not yet
     * supported (the format's convention: within "cím") */
    for (uint32_t k = 0; k < e->target_count && k < AM_TARGETS_MAX; k++)
        if (e->targets[k].scope == AC_SCOPE_TITLE)
            in->markers |= AC_MARK_UNADDRESSABLE;
    in->text_len = x.n;
    snprintf(in->self, sizeof in->self, "%s", key);
    if (promulgated && strlen(promulgated) == 10)
        memcpy(in->promulgated, promulgated, 11);
    in->carrier.begin = e->carrier_span.begin;
    in->carrier.end = e->carrier_span.end;
    in->opening_words.begin = e->opening_words.begin;
    in->opening_words.end = e->opening_words.end;
    in->target_count = e->target_count;
    for (uint32_t k = 0; k < e->target_count && k < AC_TARGETS_MAX; k++) {
        const am_target *t = &e->targets[k];
        ac_target *o = &in->targets[k];
        size_t il = instrument_len(t->from);
        if (il < AC_KEY_MAX) {
            memcpy(o->instrument, t->from, il);
            o->instrument[il] = '\0';
        }
        o->unit = unit_of(t->from, o->label);
        o->range = t->to[0] != '\0';
        o->evidence = t->ev_kind;
        o->ev.begin = t->ev.begin;
        o->ev.end = t->ev.end;
        o->scope = t->scope;
        o->scope_ev.begin = t->scope_ev.begin;
        o->scope_ev.end = t->scope_ev.end;
    }
    in->old_text = ac_text_of(&e->old_text);
    in->new_text = ac_text_of(&e->new_text);
    in->opening = ac_text_of(&e->opening);
    in->closing = ac_text_of(&e->closing);
    in->helyett = e->helyett;
    in->within_title = strstr(e->within, "c\xC3\xADm") != NULL;
    if (in->new_text.present) {
        size_t b = (size_t)in->new_text.hull.begin, to = (size_t)in->new_text.hull.end, end;
        while (b < to && is_space(x.t[b]))
            b++;
        char lab[16];
        switch (label_at(x, b, to, lab, &end)) {
        case L_SECTION:
            in->new_label_unit = AC_UNIT_SECTION;
            break;
        case L_PARA:
            in->new_label_unit = AC_UNIT_PARAGRAPH;
            break;
        case L_LETTER:
            /* "aa)" opening a point "a)"'s new wording: its sub-point, the
             * point's own content, not a label of the point itself */
            if (!(in->target_count && in->targets[0].unit == AC_UNIT_POINT &&
                  strlen(lab) > strlen(in->targets[0].label)))
                in->new_label_unit = AC_UNIT_POINT;
            break;
        case L_NUM:
            in->new_label_unit = AC_UNIT_POINT;
            break;
        default:
            break;
        }
        if (in->new_label_unit)
            snprintf(in->new_label, sizeof in->new_label, "%s", lab);
        else if (chapter_heading(x, b, to, lab)) {
            in->new_label_unit = AC_UNIT_CHAPTER;
            snprintf(in->new_label, sizeof in->new_label, "%s", lab);
        }
    }
    in->commences.kind = (uint8_t)e->commences.kind;
    memcpy(in->commences.date, e->commences.date, sizeof in->commences.date);
    in->commences.hour = e->commences.hour;
    in->commences.clause.begin = e->commences.clause.begin;
    in->commences.clause.end = e->commences.clause.end;
}

static void accept_all(am_text x, const char *key, const char *promulgated, const vf_context *vc,
                       const vf_clauses *cl, am_edits *out) {
    for (size_t i = 0; i < out->n; i++) {
        am_edit *e = &out->e[i];
        ac_input in;
        accept_input(x, key, promulgated, e, &in);
        /* A2c: the independent verifier re-reads the evidence; the kernel
         * requires its confirmations */
        vf_result vr;
        cik_vf_edit(vc, cl, key, e, &vr);
        for (unsigned k = 0; k < VF_CHECKS && k < sizeof e->verify; k++)
            e->verify[k] = vr.status[k];
        memcpy(e->verify_instrument, vr.inst[0], sizeof e->verify_instrument);
        in.confirmed = cik_vf_confirmed(&vr);
        ac_verdict v = cik_accept(&in);
        /* correction of the carrier's address (step 4): the verifier's own unit lines place the
         * carrier elsewhere ("(3) Az R1.⏎… e)" read as § 21 (6) e) after a quoted (6)); the
         * candidate with the verifier's carrier goes through every check and the whole kernel
         * again. The address only: the instruction's words are the same. */
        if (v.cls != AC_SUPPORTED && vr.status[1] == VF_CONTRADICTED) {
            char own[AM_ADDRESS_MAX];
            if (cik_vf_carrier_of(vc, key, (size_t)e->carrier_span.begin, own, sizeof own) &&
                strcmp(own, e->carrier) != 0) {
                am_edit c2 = *e;
                memcpy(c2.proposed_carrier, e->carrier, sizeof c2.proposed_carrier);
                memcpy(c2.carrier, own, sizeof c2.carrier);
                ac_input in2;
                accept_input(x, key, promulgated, &c2, &in2);
                vf_result vr2;
                cik_vf_edit(vc, cl, key, &c2, &vr2);
                in2.confirmed = cik_vf_confirmed(&vr2);
                ac_verdict v2 = cik_accept(&in2);
                if (vr2.status[1] == VF_CONFIRMED) {
                    c2.corrected |= AM_CORR_CARRIER;
                    for (unsigned k = 0; k < VF_CHECKS && k < sizeof c2.verify; k++)
                        c2.verify[k] = vr2.status[k];
                    memcpy(c2.verify_instrument, vr2.inst[0], sizeof c2.verify_instrument);
                    *e = c2;
                    vr = vr2;
                    v = v2; /* instrument and time corrections may follow */
                }
            }
        }
        /* correction of the governing instrument (C2): the verifier read another
         * instrument for every target; the rebound candidate goes through every check and
         * the whole kernel again (never into the instrument itself) */
        if (v.cls != AC_SUPPORTED && vr.status[3] == VF_CONTRADICTED && e->target_count <= 8) {
            am_edit c2 = *e;
            bool ok = true;
            for (uint32_t k = 0; k < c2.target_count && ok; k++) {
                const char *g = vr.inst[k];
                ok = g[0] && strcmp(g, key) != 0;
                for (int end = 0; end < 2 && ok; end++) {
                    char *ad = end ? c2.targets[k].to : c2.targets[k].from;
                    if (!ad[0])
                        continue;
                    const char *rest = strchr(ad, ' ');
                    char buf[AM_ADDRESS_MAX];
                    int w = snprintf(buf, sizeof buf, "%s%s", g, rest ? rest : "");
                    ok = w > 0 && (size_t)w < sizeof buf;
                    if (ok)
                        memcpy(ad, buf, sizeof buf);
                }
            }
            if (ok) {
                const char *sp = strchr(e->targets[0].from, ' ');
                size_t n = sp ? (size_t)(sp - e->targets[0].from) : strlen(e->targets[0].from);
                if (n >= sizeof c2.proposed_instrument)
                    n = sizeof c2.proposed_instrument - 1;
                memcpy(c2.proposed_instrument, e->targets[0].from, n);
                c2.proposed_instrument[n] = '\0';
                ac_input in2;
                accept_input(x, key, promulgated, &c2, &in2);
                vf_result vr2;
                cik_vf_edit(vc, cl, key, &c2, &vr2);
                in2.confirmed = cik_vf_confirmed(&vr2);
                ac_verdict v2 = cik_accept(&in2);
                if (vr2.status[3] == VF_CONFIRMED && vr2.status[0] == VF_CONFIRMED) {
                    c2.corrected |= AM_CORR_INSTRUMENT;
                    for (unsigned k = 0; k < VF_CHECKS && k < sizeof c2.verify; k++)
                        c2.verify[k] = vr2.status[k];
                    *e = c2;
                    vr = vr2;
                    v = v2; /* a time correction may still follow */
                }
            }
        }
        /* correction (review of 2026-12-15): the verifier established another time
         * uniquely; the corrected candidate goes through the whole kernel again */
        if (v.cls != AC_SUPPORTED && vr.status[2] == VF_CONTRADICTED && vr.time.status == VR_TIME &&
            vr.time.clause < cl->n) {
            am_edit c2 = *e;
            c2.proposed_commences = e->commences;
            c2.commences.kind =
                e->commences.kind == AM_TIME_RELATIVE ? AM_TIME_RELATIVE : AM_TIME_ABSOLUTE;
            memcpy(c2.commences.date, vr.time.time.date, sizeof c2.commences.date);
            c2.commences.hour = vr.time.time.hour;
            c2.commences.clause.begin = cl->c[vr.time.clause].begin;
            c2.commences.clause.end = cl->c[vr.time.clause].end;
            c2.executes = c2.commences;
            c2.incomplete &=
                ~(uint32_t)(AM_INC_TIME_UNREAD | AM_INC_TIME_CONDITIONAL | AM_INC_TIME_PARTIAL);
            ac_input in2;
            accept_input(x, key, promulgated, &c2, &in2);
            vf_result vr2;
            cik_vf_edit(vc, cl, key, &c2, &vr2);
            in2.confirmed = cik_vf_confirmed(&vr2);
            ac_verdict v2 = cik_accept(&in2);
            if (v2.cls == AC_SUPPORTED) {
                for (unsigned k = 0; k < VF_CHECKS && k < sizeof c2.verify; k++)
                    c2.verify[k] = vr2.status[k];
                c2.corrected |= AM_CORR_TIME;
                *e = c2;
                v = v2;
            }
        }
        e->support = (am_support)v.cls;
        e->refusal = v.refusal;
    }
}

/* Operation-specific completeness (step 4): a group (the edits of one instruction) is
 * complete when every one of its edits was accepted and every unit the instruction designates
 * (the verifier's chain at each cited evidence) is the target of one of them. A record of an
 * incomplete group is never applied alone ("replacing only the first point of a declared
 * three-point replacement"). */
void cik_amend_complete_groups(const unsigned char *t, size_t n, const vf_context *vc,
                               am_edits *out) {
    am_text x = {t, n};
    for (size_t i = 0; i < out->n; i++) {
        uint32_t g = out->e[i].source_operation;
        bool done = false;
        for (size_t k = 0; k < i; k++)
            done |= out->e[k].source_operation == g;
        if (done)
            continue;
        bool incomplete = false;
        for (size_t k = i; k < out->n && !incomplete; k++) {
            const am_edit *e = &out->e[k];
            if (e->source_operation != g)
                continue;
            if (e->support != AM_SUPPORTED)
                incomplete = true;
            for (uint32_t ti = 0; ti < e->target_count && !incomplete; ti++) {
                const am_target *tg = &e->targets[ti];
                if (tg->ev_kind != AC_EV_CITED || tg->ev.end <= tg->ev.begin || tg->ev.end > x.n)
                    continue;
                vf_chain *ch = &vc->scratch[0];
                if (!cik_vf_chain(x.t, x.n, (size_t)tg->ev.begin, (size_t)tg->ev.end, ch) ||
                    ch->overflow)
                    continue;
                /* every unit path of the chain is some sibling's target */
                for (size_t q = 0; q < ch->n && !incomplete; q++) {
                    if (ch->p[q].title)
                        continue;
                    bool named = false;
                    for (size_t m = i; m < out->n && !named; m++) {
                        const am_edit *f = &out->e[m];
                        if (f->source_operation != g)
                            continue;
                        for (uint32_t u = 0; u < f->target_count && !named; u++) {
                            cik_addr a;
                            vf_levels lv;
                            if (cik_addr_parse(f->targets[u].from, strlen(f->targets[u].from),
                                               &a) &&
                                cik_vf_levels(&a, &lv) && cik_vf_names(&ch->p[q], &lv))
                                named = true;
                            /* a range target names the paths inside it */
                            if (!named && f->targets[u].to[0] &&
                                cik_addr_parse(f->targets[u].to, strlen(f->targets[u].to), &a) &&
                                cik_vf_levels(&a, &lv) && cik_vf_names(&ch->p[q], &lv))
                                named = true;
                        }
                    }
                    if (!named)
                        incomplete = true;
                }
            }
        }
        for (size_t k = i; k < out->n; k++)
            if (out->e[k].source_operation == g)
                out->e[k].group_incomplete = incomplete;
    }
}

/* The verifier's context for the text, then acceptance of every edit. */
static cik_status verify_and_accept(const cik_alloc *a, am_text x, const char *key,
                                    const char *promulgated, am_edits *out) {
    vf_context vc;
    cik_status st = cik_vf_prepare(a, x.t, x.n, &vc);
    if (st != CIK_OK)
        return st;
    vf_clauses cl;
    st = cik_vf_clauses(a, &vc, promulgated, &cl);
    if (st != CIK_OK) {
        cik_vf_free(a, &vc);
        return st;
    }
    accept_all(x, key, promulgated, &vc, &cl, out);
    cik_amend_complete_groups(x.t, x.n, &vc, out);
    cik_vf_clauses_free(a, &cl);
    cik_vf_free(a, &vc);
    return CIK_OK;
}

cik_status cik_amend_build(const cik_alloc *a, const unsigned char *text, size_t len,
                           const char *key, const char *promulgated, const seg_units *units,
                           const cik_result *citations, am_edits *out) {
    memset(out, 0, sizeof *out);
    if (!a || !text || !key || !units || !citations)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "amend: a required argument is NULL");
    am_text x = {text, len};
    am_quotes qs = {0};
    cik_status st = quotations(a, x, key, &qs, out);
    am_symbols syms;
    if (st == CIK_OK)
        declarations(x, citations, &qs, &syms);
    if (st == CIK_OK && strstr(key, "/AB/")) {
        /* a Constitutional Court decision: annulments in its operative part */
        st = court_annulments(a, x, &qs, key, promulgated, citations, out);
        if (st == CIK_OK) {
            finish(&qs, units, out);
            st = verify_and_accept(a, x, key, promulgated, out);
        }
        cik_free(a, qs.q);
        if (st)
            cik_amend_free(a, out);
        return st;
    }
    uint32_t source_op = 0;
    for (size_t i = 0; st == CIK_OK && i < units->n; i++) {
        const seg_unit *u = &units->u[i];
        if (!is_provision(u->kind) || u->start >= units->body_end || quote_at(&qs, u->start) ||
            has_children(units, i))
            continue;
        am_carrier c = {i, u->start, u->end, 0, 0, 0, 0};
        /* a list item reads its parent's opening and closing words */
        if ((u->kind == SEG_POINT || u->kind == SEG_SUBPOINT || u->kind == SEG_ITEM) &&
            u->parent != SIZE_MAX) {
            const seg_unit *p = &units->u[u->parent];
            size_t first = p->end, last = p->start;
            for (size_t k = u->parent + 1; k < units->n && units->u[k].start < p->end; k++)
                if (units->u[k].parent == u->parent) {
                    if (units->u[k].start < first)
                        first = units->u[k].start;
                    if (units->u[k].end > last)
                        last = units->u[k].end;
                }
            c.open_start = p->start;
            c.open_end = first;
            c.close_start = last < p->end ? last : p->end;
            c.close_end = p->end;
        }
        am_range r[3] = {
            {c.open_start, c.open_end}, {c.body_start, c.body_end}, {c.close_start, c.close_end}};
        am_operation op = recognise(x, &qs, r, 3);
        if (!op)
            continue;
        /* the amended act: the opening's first instrument, else the carrier's */
        char act[AM_ADDRESS_MAX];
        uint32_t name_inc = 0;
        uint8_t self_ref = AM_SELF_NONE;
        /* the act: cited outright, else a declared short name, else an
         * ambiguous citation's one other reading */
        subject(x, citations, &qs, c.open_start, c.open_end, key, false, act);
        if (!act[0])
            subject(x, citations, &qs, c.body_start, c.body_end, key, false, act);
        if (!act[0])
            bound_name(x, &qs, &syms, c.open_end > c.open_start ? c.open_start : c.body_start,
                       c.body_end, act, &name_inc);
        if (!act[0])
            subject(x, citations, &qs, c.body_start, c.body_end, key, true, act);
        if (!act[0] && c.open_end > c.open_start)
            /* the whole instruction: a sibling item may name the act */
            subject(x, citations, &qs, c.open_start, c.close_end, key, true, act);
        /* a nested item ("13. § Az R4. … c) 38/A. § (1) bekezdés b) pontjában
         * ca) …"): the act in an outer ancestor's opening words (A2b). The
         * act only: the targets stay the carrier's own citations. */
        for (size_t k = u->parent; !act[0] && k != SIZE_MAX; k = units->u[k].parent) {
            if (k == u->parent && c.open_end > c.open_start)
                continue; /* the immediate parent's words are read above */
            const seg_unit *p = &units->u[k];
            if (!is_provision(p->kind))
                break; /* a heading names its subject, not this instruction's act */
            size_t first = p->end;
            for (size_t j = k + 1; j < units->n && units->u[j].start < p->end; j++)
                if (units->u[j].parent == k) {
                    first = units->u[j].start;
                    break;
                }
            subject(x, citations, &qs, p->start, first, key, false, act);
            if (!act[0])
                bound_name(x, &qs, &syms, p->start, first, act, &name_inc);
        }
        if (!act[0] && op != AM_ANNUL) {
            /* no other act cited: an own commencement clause or a self reference */
            if (op == AM_UNRESOLVED || op == AM_CANCEL_COMMENCEMENT ||
                op == AM_PRE_COMMENCEMENT_CHANGE)
                continue;
            /* "Ez a rendelet 2025. december 31-én hatályát veszti": the
             * instrument's own sunset, not an amendment (A2b) */
            if (op == AM_REPEAL && own_instrument(x, &qs, c.body_start, c.body_end)) {
                /* the instrument's own sunset: a lifecycle event, explicit */
                am_event v;
                memset(&v, 0, sizeof v);
                v.kind = AM_EVENT_SUNSET;
                copy_addr(v.carrier, u->address);
                v.when.hour = 255;
                if (explicit_date(x, c.body_start, c.body_end, v.when.date))
                    v.when.kind = AM_TIME_ABSOLUTE;
                else if (relative_date(x, c.body_start, c.body_end, promulgated, v.when.date))
                    v.when.kind = AM_TIME_RELATIVE;
                if (v.when.date[0]) {
                    v.when.clause.begin = c.body_start;
                    v.when.clause.end = c.body_end;
                }
                st = push_event(a, out, &v);
                continue;
            }
            addr_printf(act, sizeof act, "%s", key);
            /* a target in the instrument itself: internal, or a stand-in for
             * an act the parser could not bind */
            size_t sb = c.open_end > c.open_start ? c.open_start : c.body_start;
            bool own = names_self(x, &qs, sb, c.body_end);
            bool other = designates_act(x, &qs, sb, c.body_end);
            /* the provision ancestors' opening words too ("13. § Az R4. …
             * c) … ca) …") */
            for (size_t k = u->parent; k != SIZE_MAX && !own && !other; k = units->u[k].parent) {
                const seg_unit *p = &units->u[k];
                if (!is_provision(p->kind))
                    break;
                size_t first = p->end;
                for (size_t j = k + 1; j < units->n && units->u[j].start < p->end; j++)
                    if (units->u[j].parent == k) {
                        first = units->u[j].start;
                        break;
                    }
                own = names_self(x, &qs, p->start, first);
                other = designates_act(x, &qs, p->start, first);
            }
            self_ref = own ? AM_SELF_INTERNAL : other ? AM_SELF_UNBOUND : AM_SELF_INTERNAL;
        }
        if (strcmp(act, key) == 0 && op == AM_UNRESOLVED)
            continue;
        am_targets ts;
        memset(&ts, 0, sizeof ts);
        targets_in(x, citations, &qs, c.body_start, c.body_end, act, AC_EV_CITED, &ts);
        if (ts.n == 0 && c.open_end > c.open_start)
            targets_in(x, citations, &qs, c.open_start, c.open_end, act, AC_EV_PARENT, &ts);
        /* A2b: nothing narrower cited for a repeal or a cancelled commencement */
        am_target whole;
        bool whole_target = false;
        char title_within[192] = "";
        if (op != AM_INSERT && op != AM_ANNUL && strcmp(act, key) != 0) {
            /* a unit named only by its title ("4. „…” alcíme", "a 42/B. §-át
             * követő „…” alcíme helyébe"): the object is that unit, which the
             * grammar cannot address; the act as the target, the title in
             * within. (An insertion names a place by a title: not here.) */
            for (size_t k = 0; k < qs.n && !title_within[0]; k++) {
                const am_quote *tq = &qs.q[k];
                if (tq->open < c.body_start || tq->open >= c.body_end ||
                    in_brackets(x, c.body_start, c.body_end, tq->open))
                    continue;
                size_t te = title_name(x, tq);
                if (te && te <= c.body_end && !title_place(x, te)) {
                    copy_text(title_within, sizeof title_within, x.t + tq->open, te - tq->open);
                    am_span ev = {0, 0};
                    memset(&whole, 0, sizeof whole);
                    copy_addr(whole.from, act);
                    if (act_cited(citations, &qs, c.body_start, c.body_end, act, &ev))
                        whole.ev_kind = AC_EV_INSTRUMENT;
                    else if (c.open_end > c.open_start &&
                             act_cited(citations, &qs, c.open_start, c.open_end, act, &ev))
                        whole.ev_kind = AC_EV_PARENT;
                    whole.ev = ev;
                    whole_target = true;
                }
            }
        }
        /* the act itself, cited alone as the object of a repeal */
        if (!whole_target && ts.n == 0 && (op == AM_REPEAL || op == AM_CANCEL_COMMENCEMENT) &&
            strcmp(act, key) != 0)
            whole_target =
                whole_instrument(x, citations, &qs, c.body_start, c.body_end, act, &whole);
        if (whole_target) {
            ts.t[0] = whole;
            ts.n = 1;
            ts.incomplete &= ~(uint32_t)AM_INC_TARGET_PARTIAL;
        }
        char annex_within[64] = "";
        if (strcmp(act, key) != 0)
            annex_division(x, citations, &qs, c.body_start, c.body_end, annex_within,
                           sizeof annex_within);

        am_edit e;
        memset(&e, 0, sizeof e);
        e.operation = op;
        e.carrier_unit = i;
        copy_addr(e.carrier, u->address);
        e.source_operation = ++source_op;
        e.incomplete = ts.incomplete | name_inc;
        e.self_ref = self_ref;
        e.carrier_span.begin = c.body_start;
        e.carrier_span.end = c.body_end;
        if (c.open_end > c.open_start) {
            e.opening_words.begin = c.open_start;
            e.opening_words.end = c.open_end;
        }
        if (annex_within[0]) {
            snprintf(e.within, sizeof e.within, "%s", annex_within);
            e.incomplete |= AM_INC_ANNEX_DIVISION;
        }
        if (title_within[0]) {
            snprintf(e.within, sizeof e.within, "%s", title_within);
            e.incomplete |= AM_INC_TITLE;
        }
        /* an annex from the parent's words, a division of it in the item's */
        for (uint32_t k = 0; k < ts.n && !e.within[0]; k++) {
            char lab0[AC_LABEL_MAX];
            if (ts.t[k].ev_kind == AC_EV_PARENT && unit_of(ts.t[k].from, lab0) == AC_UNIT_ANNEX &&
                item_division(x, &qs, c.body_start, c.body_end, e.within, sizeof e.within))
                e.incomplete |= AM_INC_ANNEX_DIVISION;
        }
        /* where the carrier sits: section, paragraph, subtitle */
        am_where w = {0, 0, 0, 0};
        for (size_t k = i;; k = units->u[k].parent) {
            const seg_unit *v = &units->u[k];
            if (v->kind == SEG_SECTION && !w.section) {
                w.section = (unsigned)strtoul(v->label, NULL, 10);
                const char *sl = strchr(v->label, '/');
                w.suffix = sl ? sl[1] : 0;
            }
            if (v->kind == SEG_PARAGRAPH && !w.paragraph)
                w.paragraph = (unsigned)strtoul(v->label, NULL, 10);
            if (v->parent == SIZE_MAX)
                break;
        }
        for (size_t k = 0; k < units->n; k++)
            if (units->u[k].kind == SEG_SUBTITLE && units->u[k].start <= u->start &&
                u->start < units->u[k].end)
                w.subtitle = (unsigned)strtoul(units->u[k].label, NULL, 10);
        if (op == AM_PRE_COMMENCEMENT_CHANGE) {
            e.commences.hour = 255;
            e.commences.kind = AM_TIME_TARGET_COMMENCEMENT;
            e.incomplete |= AM_INC_TIME_TARGET;
        } else
            commencement(x, units, &qs, &w, promulgated, &e.commences, &e.incomplete);
        e.executes = e.commences;
        brackets(x, &qs, c.body_start, c.body_end, &e.opening, &e.closing);
        e.sentences = sentence_refs(x, &qs, c.body_start, c.body_end);
        if (op == AM_UNRESOLVED)
            e.incomplete |= AM_INC_FORMULA_UNKNOWN;
        if (ts.n == 0)
            e.incomplete |= AM_INC_NO_TARGET;

        /* the quotations of the carrier's own text */
        const am_quote *q[16];
        size_t nq = 0;
        for (size_t k = 0; k < qs.n && nq < 16; k++)
            if (qs.q[k].open >= c.body_start && qs.q[k].open < c.body_end)
                q[nq++] = &qs.q[k];
        /* the carrier's own text runs to the end of the quotations it opens
         * (the units segmented inside a quotation end the unit early) */
        for (size_t k = 0; k < nq; k++) {
            size_t qe = q[k]->close + 3 <= x.n ? q[k]->close + 3 : x.n;
            if (qe > e.carrier_span.end)
                e.carrier_span.end = qe;
        }
        /* each target's structural scope, read up to the first quotation */
        assign_scopes(x, &qs, &ts, nq ? q[0]->open : c.body_end, c.open_end, c.body_start);

        if (op == AM_REPLACE_TEXT || op == AM_REPEAL_TEXT || op == AM_REPEAL)
            unsupported(x, &qs, r, 3, key, &e); /* tables, titles */
        if (op == AM_REPLACE_TEXT || op == AM_REPEAL_TEXT) {
            /* "a „X” szövegrész helyébe a „Y”": old before "szövegrész", new
             * after "helyébe"; one edit per pair and per target unit */
            size_t pos = c.body_start, scan = pos;
            bool any = false;
            am_targets prev; /* the previous pair's targets */
            memset(&prev, 0, sizeof prev);
            for (;;) {
                size_t sz = find_unquoted(x, &qs, scan, c.body_end, "szövegrész");
                if (sz == SIZE_MAX)
                    break;
                const am_quote *old = NULL, *neu = NULL;
                for (size_t k = 0; k < nq; k++)
                    if (q[k]->open >= pos && q[k]->close < sz)
                        old = q[k];
                if (!old) {
                    /* "nyitó szövegrészében a „X” szövegrész …": a word, not
                     * the frame of a pair. A scope word (the possessive
                     * "szövegrészé…", "szövegrésze") leaves the designations
                     * before it the pair's (A3 phase 0: "5. § (1) bekezdés záró
                     * szövegrészében, valamint 6. § (2) bekezdésében" designates
                     * both); any other is a pair whose quotation was not read,
                     * and the designations before it are not this pair's */
                    size_t wd = sz + strlen("szövegrész");
                    bool scope_word =
                        wd < c.body_end &&
                        ((wd + 1 < c.body_end && x.t[wd] == 0xC3 && x.t[wd + 1] == 0xA9) ||
                         (x.t[wd] == 'e' && (wd + 1 >= c.body_end || x.t[wd + 1] != 'k')));
                    scan = sz + 1;
                    if (!scope_word)
                        pos = scan;
                    continue;
                }
                size_t hb = find_unquoted(x, &qs, sz, c.body_end, "helyébe");
                if (hb == SIZE_MAX)
                    hb = find_unquoted(x, &qs, sz, c.body_end, "helyett");
                if (op == AM_REPLACE_TEXT && hb != SIZE_MAX)
                    for (size_t k = 0; k < nq; k++)
                        if (q[k]->open > hb) {
                            neu = q[k];
                            break;
                        }
                if (old) {
                    /* the citations between the previous pair and this old text */
                    am_targets pt;
                    memset(&pt, 0, sizeof pt);
                    targets_in(x, citations, &qs, pos, old->open, act, AC_EV_CITED, &pt);
                    char within[64] = "";
                    annex_division(x, citations, &qs, pos, old->open, within, sizeof within);
                    /* no unit cited before this pair: the previous pair's
                     * units (A2b: never every unit of the carrier); a unit
                     * cited but not read gives none */
                    am_targets none;
                    memset(&none, 0, sizeof none);
                    assign_scopes(x, &qs, &pt, old->open, c.open_end, c.body_start);
                    const am_targets *use = pt.n                                      ? &pt
                                            : (pt.incomplete & AM_INC_TARGET_PARTIAL) ? &none
                                            : any                                     ? &prev
                                                                                      : &ts;
                    prev = *use;
                    am_edit f = e;
                    if (within[0]) {
                        snprintf(f.within, sizeof f.within, "%s", within);
                        f.incomplete |= AM_INC_ANNEX_DIVISION;
                    }
                    f.old_text = quote_ref(old);
                    if (neu)
                        f.new_text = quote_ref(neu);
                    else if (op == AM_REPLACE_TEXT)
                        f.incomplete |= AM_INC_NO_QUOTE;
                    f.source_operation = any ? ++source_op : e.source_operation;
                    if (use->n == 0)
                        st = push_edit(a, out, &f);
                    for (uint32_t k = 0; st == CIK_OK && k < use->n; k++) {
                        am_targets ex;
                        expand_target(&use->t[k], &ex);
                        /* several units listed: a table or title division
                         * belongs to the unit it follows only (A2b) */
                        am_edit g = f;
                        if (use->n > 1)
                            own_division(x, &qs, use, k, old->open, &f, &g);
                        for (uint32_t m = 0; st == CIK_OK && m < ex.n; m++) {
                            g.target_count = 1;
                            g.targets[0] = ex.t[m];
                            /* a list's sentence words name another designation (A3 phase 0) */
                            g.sentences = ex.t[m].sentence == AM_SENT_OTHER ? 0 : f.sentences;
                            st = push_edit(a, out, &g);
                        }
                    }
                    any = true;
                }
                pos = (neu ? neu->close : sz) + 1;
                scan = pos;
                if (st)
                    break;
            }
            if (!any && st == CIK_OK) {
                e.incomplete |= AM_INC_NO_QUOTE;
                e.target_count = ts.n;
                memcpy(e.targets, ts.t, ts.n * sizeof ts.t[0]);
                st = push_edit(a, out, &e);
            }
            continue;
        }
        if (op == AM_REPEAL) {
            /* one edit per repealed unit */
            if (ts.n == 0)
                st = push_edit(a, out, &e);
            for (uint32_t k = 0; st == CIK_OK && k < ts.n; k++) {
                am_targets ex;
                expand_target(&ts.t[k], &ex);
                for (uint32_t m = 0; st == CIK_OK && m < ex.n; m++) {
                    am_edit f = e;
                    f.target_count = 1;
                    f.targets[0] = ex.t[m];
                    if (ex.t[m].sentence == AM_SENT_OTHER)
                        f.sentences = 0; /* a list's sentence words name another (A3 phase 0) */
                    st = push_edit(a, out, &f);
                }
            }
            continue;
        }
        /* "27/B. § és az azt megelőző alcím címe helyébe …": a title
         * replacement whose new wording holds a section replaces the
         * section too: a re-enactment (A2b) */
        if (op == AM_REPLACE_TITLE)
            for (size_t k = 0; k < nq && op == AM_REPLACE_TITLE; k++)
                for (size_t i2 = q[k]->open + 3; i2 < q[k]->close; i2++) {
                    char l2[16];
                    size_t e2;
                    if ((i2 == q[k]->open + 3 || is_space(x.t[i2 - 1])) &&
                        label_at(x, i2, q[k]->close, l2, &e2) == L_SECTION) {
                        op = AM_REENACT;
                        e.operation = op;
                        break;
                    }
                }
        /* the new wording: the first quotation that is neither inside the
         * bracketed opening or closing words nor a unit's title named in the
         * instruction ("a „Jármű” alcíme a következő 72/A. §-sal") (A2b) */
        const am_quote *w0 = NULL;
        for (size_t k = 0; k < nq && !w0; k++)
            if (!in_words(&e, q[k]->open) && !title_name(x, q[k]))
                w0 = q[k];
        if (op == AM_REENACT || op == AM_INSERT || op == AM_PRE_COMMENCEMENT_CHANGE ||
            op == AM_REPLACE_TITLE) {
            size_t hy = op == AM_PRE_COMMENCEMENT_CHANGE
                            ? find_unquoted(x, &qs, c.body_start, c.body_end, "szövegrész helyett")
                            : SIZE_MAX;
            if (hy != SIZE_MAX && nq >= 2) {
                /* "a „X” szövegrész helyett a „Y” szöveggel lép hatályba" */
                const am_quote *o = NULL, *nw = NULL;
                for (size_t k = 0; k < nq; k++) {
                    if (q[k]->close < hy)
                        o = q[k];
                    else if (!nw)
                        nw = q[k];
                }
                e.helyett = true;
                if (o)
                    e.old_text = quote_ref(o);
                if (nw)
                    e.new_text = quote_ref(nw);
            } else if (w0)
                e.new_text = quote_ref(w0);
            else
                e.incomplete |= AM_INC_NO_QUOTE;
        }
        instruction_target(x, citations, &qs, c.body_start, c.body_end, act, e.instruction_acts_on);
        if (op == AM_INSERT && w0) {
            bool cim = find_in(x, &qs, r, 3, "Címmel") != SIZE_MAX ||
                       find_in(x, &qs, r, 3, " címmel") != SIZE_MAX;
            bool sub = find_in(x, &qs, r, 3, "alcímmel") != SIZE_MAX ||
                       find_in(x, &qs, r, 3, "alcímekkel") != SIZE_MAX ||
                       find_in(x, &qs, r, 3, "Címmel") != SIZE_MAX ||
                       find_in(x, &qs, r, 3, " címmel") != SIZE_MAX;
            am_targets nt;
            insert_targets(x, w0, &ts, act, sub, cim, &nt);
            if (nt.n)
                ts = nt;
            /* a new point placed in a division named only by its title ("a 2.
             * számú melléklet „B) …” része a következő 20. ponttal"): a point's
             * address depends on that division, which the grammar cannot
             * address (a section's does not: "„Jármű” alcíme … 72/A. §") */
            char lab0[AC_LABEL_MAX];
            if (ts.n && unit_of(ts.t[0].from, lab0) == AC_UNIT_POINT)
                for (size_t k = 0; k < nq && !e.within[0]; k++) {
                    size_t te = title_name(x, q[k]);
                    if (te && !in_words(&e, q[k]->open)) {
                        copy_text(e.within, sizeof e.within, x.t + q[k]->open, te - q[k]->open);
                        e.incomplete |= AM_INC_TITLE;
                    }
                }
            after_of(x, &qs, c.body_start, c.body_end, act, e.after);
        }
        e.target_count = ts.n;
        memcpy(e.targets, ts.t, ts.n * sizeof ts.t[0]);
        unsupported(x, &qs, r, 3, key, &e);
        size_t split = op == AM_REENACT && w0 ? reenact_split(x, w0, &ts) : SIZE_MAX;
        if (split != SIZE_MAX) {
            /* REENACT of the cited units, then INSERT of the rest, one instruction */
            am_edit f = e;
            e.new_text = ref_of(w0->open + 3, split);
            while (e.new_text.spans[0].end > e.new_text.spans[0].begin &&
                   is_space(x.t[e.new_text.spans[0].end - 1]))
                e.new_text.spans[0].end--;
            st = push_edit(a, out, &e);
            f.operation = AM_INSERT;
            f.new_text = ref_of(split, w0->close);
            am_quote rest = {split - 3, w0->close, w0->why};
            am_targets nt;
            insert_targets(x, &rest, &ts, act, false, false, &nt);
            f.target_count = nt.n;
            memcpy(f.targets, nt.t, nt.n * sizeof nt.t[0]);
            if (st == CIK_OK)
                st = push_edit(a, out, &f);
        } else
            st = push_edit(a, out, &e);
    }
    if (st == CIK_OK) {
        finish(&qs, units, out);
        st = verify_and_accept(a, x, key, promulgated, out);
    }
    cik_free(a, qs.q);
    if (st)
        cik_amend_free(a, out);
    return st;
}

void cik_amend_free(const cik_alloc *a, am_edits *e) {
    if (!e)
        return;
    cik_free(a, e->e);
    cik_free(a, e->g);
    cik_free(a, e->v);
    memset(e, 0, sizeof *e);
}
