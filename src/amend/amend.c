/*
 * The amendment parser (version 2, A2): see amend.h and
 * docs/design/v2-amendments.md § 9a. Stages, each a function of the text,
 * its units and its citations:
 *   quotations -> carriers -> recognition -> instruction parsing ->
 *   target resolution -> atomic expansion -> (temporal resolution: next)
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "amend.h"

#include <stdio.h>
#include <string.h>

/* ---- small text helpers --------------------------------------------------- */

typedef struct {
    const unsigned char *t;
    size_t n;
} am_text;

static bool is_space(unsigned char c);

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
    size_t open, close; /* byte offset of „ and of its closing mark */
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
    qs->n++;
    return CIK_OK;
}

/* " szöveg lép", " szövegrész …": the frame words that end an inline quotation
 * the gazette left open. */
static bool frame_at(am_text x, size_t i) {
    if (i >= x.n || !is_space(x.t[i]))
        return false;
    while (i < x.n && is_space(x.t[i]))
        i++;
    static const char sz[] = "sz\xC3\xB6veg";
    if (i + sizeof sz - 1 > x.n || memcmp(x.t + i, sz, sizeof sz - 1) != 0)
        return false;
    i += sizeof sz - 1;
    if (i + 4 <= x.n && memcmp(x.t + i, "r\xC3\xA9sz", 4) == 0)
        i += 5;
    while (i < x.n && is_space(x.t[i]))
        i++;
    return (i + 4 <= x.n && memcmp(x.t + i, "l\xC3\xA9p", 4) == 0) ||
           (i + 6 <= x.n && memcmp(x.t + i, "helyett", 6) == 0) ||
           (i + 6 <= x.n && memcmp(x.t + i, "hely\xC3\xA9", 6) == 0);
}

/* Outermost quotations, with the finder's qualified rules: a block quote
 * of several paragraphs opens each and closes once; a mark followed by a
 * space is a stray; an inline quote may close with " or “; an open inline
 * quote closes before its own frame words. */
static cik_status quotations(const cik_alloc *a, am_text x, am_quotes *out) {
    size_t depth = 0, start = 0;
    bool block = false;
    for (size_t i = 0; i < x.n;) {
        if (depth && !block && frame_at(x, i)) {
            cik_status st = push_quote(a, out, start, i);
            if (st)
                return st;
            depth = 0;
            i++;
            continue;
        }
        if (i + 3 <= x.n && memcmp(x.t + i, OPEN_Q, 3) == 0) {
            size_t ls = i;
            while (ls > 0 && x.t[ls - 1] != '\n')
                ls--;
            bool at_line_start = true;
            for (size_t k = ls; k < i; k++)
                if (!is_space(x.t[k]))
                    at_line_start = false;
            bool stray = i + 3 < x.n && x.t[i + 3] == ' ';
            if (!stray && !(depth > 0 && block && at_line_start)) {
                if (depth == 0) {
                    start = i;
                    block = at_line_start;
                }
                depth++;
            }
            i += 3;
            continue;
        }
        size_t closer = 0;
        if (i + 3 <= x.n && memcmp(x.t + i, CLOSE_Q, 3) == 0)
            closer = 3;
        else if (depth && !block && x.t[i] == '"')
            closer = 1;
        else if (depth && !block && i + 3 <= x.n && memcmp(x.t + i, CLOSE_Q2, 3) == 0)
            closer = 3;
        if (closer && depth) {
            depth--;
            if (depth == 0) {
                cik_status st = push_quote(a, out, start, i);
                if (st)
                    return st;
            }
            i += closer;
            continue;
        }
        i++;
    }
    return CIK_OK;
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
    if (HAS("helyébe a következő cím lép") || HAS("címe helyébe a következő cím"))
        return AM_REPLACE_TITLE;
    if (HAS("szöveggel lép hatályba"))
        return AM_PRE_COMMENCEMENT_CHANGE;
    if (HAS("Nem lép hatályba") || HAS("nem lép hatályba"))
        return AM_CANCEL_COMMENCEMENT;
    if (HAS("Hatályát veszti") || HAS("hatályát veszti"))
        return HAS("szövegrész") ? AM_REPEAL_TEXT : AM_REPEAL;
    if (HAS("szövegrész helyébe") || HAS("szövegrészek helyébe") || HAS("szövegrész helyett"))
        return AM_REPLACE_TEXT;
    if (HAS("helyébe a következő") || HAS("szerint módosul") || HAS("helyébe az alábbi"))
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
    size_t k = strlen(src);
    if (k >= AM_ADDRESS_MAX)
        k = AM_ADDRESS_MAX - 1;
    memcpy(dst, src, k);
    dst[k] = '\0';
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

static void add_target(am_targets *ts, const char *from, const char *to, const char *inherit) {
    if (ts->n == AM_TARGETS_MAX)
        return;
    am_target *t = &ts->t[ts->n];
    t->from[0] = t->to[0] = '\0';
    if (from[0] == '?' && inherit && inherit[0]) {
        /* "? § 9 (3)": the act from the parent's opening words */
        snprintf(t->from, sizeof t->from, "%s%s", inherit, from + 1);
        if (to && to[0] == '?')
            snprintf(t->to, sizeof t->to, "%s%s", inherit, to + 1);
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
 * quotations in [from, to), or "". */
static void subject(const cik_result *cits, const am_quotes *qs, size_t from, size_t to,
                    char *out) {
    out[0] = '\0';
    size_t n = cik_result_count(cits);
    for (size_t i = 0; i < n; i++) {
        const cik_citation *c = cik_result_get(cits, i);
        if (c->start < from || c->start >= to || quote_at(qs, c->start))
            continue;
        if (c->status == CIK_RESOLVED && c->target_count) {
            size_t k = instrument_len(c->targets[0].from);
            if (k >= AM_ADDRESS_MAX)
                k = AM_ADDRESS_MAX - 1;
            memcpy(out, c->targets[0].from, k);
            out[k] = '\0';
            return;
        }
    }
}

/* Unit targets cited in [from, to) outside quotations and square brackets,
 * of the act `act` (partial ones completed with it). */
static void targets_in(am_text x, const cik_result *cits, const am_quotes *qs, size_t from,
                       size_t to, const char *act, am_targets *ts) {
    size_t n = cik_result_count(cits);
    size_t alen = strlen(act);
    for (size_t i = 0; i < n; i++) {
        const cik_citation *c = cik_result_get(cits, i);
        if (c->start < from || c->start >= to || quote_at(qs, c->start))
            continue;
        /* inside "[...]" opening words: context, not a target */
        size_t lb = rfind(x, from, c->start, "["), rb = rfind(x, from, c->start, "]");
        if (lb != SIZE_MAX && (rb == SIZE_MAX || rb < lb))
            continue;
        if (c->status == CIK_RESOLVED || c->status == CIK_PARTIAL) {
            for (size_t k = 0; k < c->target_count; k++) {
                const char *f = c->targets[k].from, *t = c->targets[k].to;
                if (f[0] != '?' && (alen == 0 || strncmp(f, act, alen) != 0 ||
                                    (f[alen] != ' ' && f[alen] != '\0')))
                    continue;
                if (f[0] != '?' && f[alen] == '\0')
                    continue; /* the act itself, not a unit of it */
                add_target(ts, f, t, act);
            }
        }
    }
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
    out->e[out->n++] = *e;
    return CIK_OK;
}

/* Opening or closing words given in "[...]" or "(...)" on a line of their
 * own inside the carrier (Jszr. § 107 (1) c), e)): before the first
 * quotation they open, after the last they close. */
static void brackets(am_text x, const am_quotes *qs, size_t from, size_t to, am_text_ref *opening,
                     am_text_ref *closing) {
    size_t first_q = SIZE_MAX, last_q = 0;
    for (size_t i = 0; i < qs->n; i++)
        if (qs->q[i].open >= from && qs->q[i].close < to) {
            if (first_q == SIZE_MAX)
                first_q = qs->q[i].open;
            last_q = qs->q[i].close;
        }
    if (first_q == SIZE_MAX)
        return;
    for (size_t i = from; i < to;) {
        size_t eol = i;
        while (eol < to && x.t[eol] != '\n')
            eol++;
        size_t b = i, e = eol;
        while (b < e && is_space(x.t[b]))
            b++;
        while (e > b && is_space(x.t[e - 1]))
            e--;
        if (e - b > 2 &&
            ((x.t[b] == '[' && x.t[e - 1] == ']') || (x.t[b] == '(' && x.t[e - 1] == ')')) &&
            !quote_at(qs, b)) {
            bool label = x.t[b] == '(' && b + 2 < e && x.t[b + 1] >= '0' && x.t[b + 1] <= '9' &&
                         (x.t[b + 2] == ')' || (b + 3 < e && x.t[b + 3] == ')'));
            if (!label) {
                if (e <= first_q && opening->count == 0)
                    *opening = ref_of(b + 1, e - 1);
                else if (b > last_q)
                    *closing = ref_of(b + 1, e - 1);
            }
        }
        i = eol + 1;
    }
}

/* ---- the whole parse ------------------------------------------------------------- */

static bool has_children(const seg_units *u, size_t i) {
    for (size_t k = i + 1; k < u->n && u->u[k].start < u->u[i].end; k++)
        if (u->u[k].parent == i && is_provision(u->u[k].kind))
            return true;
    return false;
}

cik_status cik_amend_build(const cik_alloc *a, const unsigned char *text, size_t len,
                           const char *key, const char *promulgated, const seg_units *units,
                           const cik_result *citations, am_edits *out) {
    (void)promulgated;
    memset(out, 0, sizeof *out);
    if (!a || !text || !key || !units || !citations)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "amend: a required argument is NULL");
    am_text x = {text, len};
    am_quotes qs = {0};
    cik_status st = quotations(a, x, &qs);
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
        subject(citations, &qs, c.open_start, c.open_end, act);
        if (!act[0])
            subject(citations, &qs, c.body_start, c.body_end, act);
        if (!act[0] && op != AM_ANNUL) {
            /* no other act cited: an own commencement clause or a self reference */
            if (op == AM_UNRESOLVED || op == AM_CANCEL_COMMENCEMENT ||
                op == AM_PRE_COMMENCEMENT_CHANGE)
                continue;
            snprintf(act, sizeof act, "%s", key);
        }
        if (strcmp(act, key) == 0 && op == AM_UNRESOLVED)
            continue;
        am_targets ts;
        memset(&ts, 0, sizeof ts);
        targets_in(x, citations, &qs, c.body_start, c.body_end, act, &ts);
        if (ts.n == 0 && c.open_end > c.open_start)
            targets_in(x, citations, &qs, c.open_start, c.open_end, act, &ts);

        am_edit e;
        memset(&e, 0, sizeof e);
        e.operation = op;
        e.carrier_unit = i;
        copy_addr(e.carrier, u->address);
        e.source_operation = ++source_op;
        e.commences.hour = e.executes.hour = 255;
        e.incomplete = ts.incomplete | AM_INC_TIME_UNREAD;
        brackets(x, &qs, c.body_start, c.body_end, &e.opening, &e.closing);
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

        if (op == AM_REPLACE_TEXT || op == AM_REPEAL_TEXT) {
            /* "a „X” szövegrész helyébe a „Y”": old before "szövegrész", new
             * after "helyébe"; one edit per pair and per target unit */
            size_t pos = c.body_start;
            bool any = false;
            for (;;) {
                size_t sz = find_unquoted(x, &qs, pos, c.body_end, "szövegrész");
                if (sz == SIZE_MAX)
                    break;
                const am_quote *old = NULL, *neu = NULL;
                for (size_t k = 0; k < nq; k++)
                    if (q[k]->close < sz)
                        old = q[k];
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
                    am_edit f = e;
                    f.old_text = quote_ref(old);
                    if (neu)
                        f.new_text = quote_ref(neu);
                    else if (op == AM_REPLACE_TEXT)
                        f.incomplete |= AM_INC_NO_QUOTE;
                    f.source_operation = any ? ++source_op : e.source_operation;
                    if (ts.n == 0)
                        st = push_edit(a, out, &f);
                    for (uint32_t k = 0; st == CIK_OK && k < ts.n; k++) {
                        f.target_count = 1;
                        f.targets[0] = ts.t[k];
                        st = push_edit(a, out, &f);
                    }
                    any = true;
                }
                pos = (neu ? neu->close : sz) + 1;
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
                am_edit f = e;
                f.target_count = 1;
                f.targets[0] = ts.t[k];
                st = push_edit(a, out, &f);
            }
            continue;
        }
        if (op == AM_REENACT || op == AM_INSERT || op == AM_PRE_COMMENCEMENT_CHANGE ||
            op == AM_REPLACE_TITLE) {
            if (nq)
                e.new_text = quote_ref(q[0]);
            else
                e.incomplete |= AM_INC_NO_QUOTE;
        }
        e.target_count = ts.n;
        memcpy(e.targets, ts.t, ts.n * sizeof ts.t[0]);
        st = push_edit(a, out, &e);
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
    memset(e, 0, sizeof *e);
}
