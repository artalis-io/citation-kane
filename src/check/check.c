/*
 * Checking citations against the caller's dated legislation source (design
 * § 7): does the provision exist, was it in force on the date, does a quote
 * match its text.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <string.h>

#include "../core/internal.h"
#include "../scan/abbrev.h"

#define ADDRESS_MAX 1024u /* longest address cik_check_address accepts, in bytes */

const char *cik_verdict_string(cik_verdict_kind verdict) {
    switch (verdict) {
    case CIK_VALID:
        return "valid";
    case CIK_NO_SUCH_PROVISION:
        return "no_such_provision";
    case CIK_NOT_IN_FORCE:
        return "not_in_force";
    case CIK_QUOTE_MISMATCH:
        return "quote_mismatch";
    case CIK_UNCHECKED:
        return "unchecked";
    default:
        return "unknown";
    }
}

const char *cik_reason_string(cik_unchecked_reason reason) {
    switch (reason) {
    case CIK_CHECKED:
        return "checked";
    case CIK_REASON_NOT_RESOLVED:
        return "not_resolved";
    case CIK_REASON_AMBIGUOUS:
        return "ambiguous";
    case CIK_REASON_NO_DATA:
        return "no_data";
    case CIK_REASON_NO_TEXT:
        return "no_text";
    case CIK_REASON_RANGE:
        return "range";
    default:
        return "unknown";
    }
}

/* ---- normalisation ------------------------------------------------------------ */

/* A part of the normalised quote between two ellipses: [start, end). */
typedef struct {
    size_t start, end;
} part;

/* One normalising pass. With out == NULL it only counts; with want set it
 * also finds the original offset of output byte `want`. */
typedef struct {
    unsigned char *out;
    size_t n;        /* bytes produced */
    size_t want, at; /* at: the original offset of output byte want, or SIZE_MAX */
    int quote;       /* split at ellipses */
    part *parts;     /* where the parts go, or NULL to only count them */
    size_t nparts;
    size_t part_start; /* output offset where the current part began */
    int space;         /* whitespace seen since the last byte produced */
    size_t space_at;   /* its original offset */
} norm;

static void put(norm *z, const char *b, size_t k, size_t orig) {
    for (size_t i = 0; i < k; i++) {
        if (z->n == z->want && z->at == SIZE_MAX)
            z->at = orig;
        if (z->out)
            z->out[z->n] = (unsigned char)b[i];
        z->n++;
    }
}

static uint32_t decode(const unsigned char *p, size_t k) {
    switch (k) {
    case 1:
        return p[0];
    case 2:
        return (uint32_t)(p[0] & 0x1F) << 6 | (p[1] & 0x3F);
    case 3:
        return (uint32_t)(p[0] & 0x0F) << 12 | (uint32_t)(p[1] & 0x3F) << 6 | (p[2] & 0x3F);
    default:
        return (uint32_t)(p[0] & 0x07) << 18 | (uint32_t)(p[1] & 0x3F) << 12 |
               (uint32_t)(p[2] & 0x3F) << 6 | (p[3] & 0x3F);
    }
}

static int is_space(uint32_t c) {
    return c == ' ' || (c >= 0x09 && c <= 0x0D) || c == 0xA0 || c == 0x1680 ||
           (c >= 0x2000 && c <= 0x200A) || c == 0x2028 || c == 0x2029 || c == 0x202F ||
           c == 0x205F || c == 0x3000;
}

static int is_invisible(uint32_t c) {
    return c == 0xAD || c == 0x200B || c == 0x2060 || c == 0xFEFF;
}

/* The replacement of a character, or NULL to keep it. */
static const char *fold(uint32_t c) {
    switch (c) {
    case '"':
    case 0x201C: /* “ */
    case 0x201D: /* ” */
    case 0x201E: /* „ */
    case 0x201F: /* ‟ */
    case 0xAB:   /* « */
    case 0xBB:   /* » */
        return "\"";
    case '\'':
    case 0x2018: /* ‘ */
    case 0x2019: /* ’ */
    case 0x201A: /* ‚ */
    case 0x2039: /* ‹ */
    case 0x203A: /* › */
        return "'";
    case 0x2010:
    case 0x2011:
    case 0x2012:
    case 0x2013: /* – */
    case 0x2014: /* — */
    case 0x2015:
    case 0x2212: /* − */
        return "-";
    case 0xF5: /* õ, as older PDFs write ő */
        return "\xC5\x91";
    case 0xD5:
        return "\xC5\x90";
    case 0xFB: /* û for ű */
        return "\xC5\xB1";
    case 0xDB:
        return "\xC5\xB0";
    default:
        return NULL;
    }
}

/* The length of an ellipsis at s[i]: "…", three or more dots, or either in
 * square or round brackets. 0 when there is none. */
static size_t ellipsis_at(const unsigned char *s, size_t n, size_t i) {
    size_t k = 0;
    if (i + 3 <= n && s[i] == 0xE2 && s[i + 1] == 0x80 && s[i + 2] == 0xA6)
        return 3;
    while (i + k < n && s[i + k] == '.')
        k++;
    if (k >= 3)
        return k;
    if (i + 1 < n && (s[i] == '[' || s[i] == '(') && s[i + 1] != '[' && s[i + 1] != '(') {
        size_t e = ellipsis_at(s, n, i + 1); /* recurses once at most */
        unsigned char close = s[i] == '[' ? ']' : ')';
        if (e && i + 1 + e < n && s[i + 1 + e] == close)
            return e + 2;
    }
    return 0;
}

static void close_part(norm *z) {
    if (z->n > z->part_start) {
        if (z->parts)
            z->parts[z->nparts] = (part){z->part_start, z->n};
        z->nparts++;
    }
    z->part_start = z->n;
    z->space = 0;
}

/* Normalises valid UTF-8 s[0..n) (design § 7). A quote (z->quote set) is
 * split at ellipses into parts. */
static void normalise(norm *z, const unsigned char *s, size_t n) {
    for (size_t i = 0; i < n;) {
        size_t e = z->quote ? ellipsis_at(s, n, i) : 0;
        if (e) {
            close_part(z);
            i += e;
            continue;
        }
        size_t k = cik_utf8_valid(s + i, n - i); /* the input was validated */
        if (k == 0)
            k = 1;
        uint32_t c = decode(s + i, k);
        if (is_space(c)) {
            if (!z->space)
                z->space_at = i;
            z->space = 1;
        } else if (!is_invisible(c)) {
            if (z->space && z->n > z->part_start)
                put(z, " ", 1, z->space_at);
            z->space = 0;
            const char *f = fold(c);
            if (f)
                put(z, f, strlen(f), i);
            else
                put(z, (const char *)s + i, k, i);
        }
        i += k;
    }
    close_part(z);
}

/* The original offset of normalised byte `pos` (n for the end). */
static size_t locate(const unsigned char *s, size_t n, int quote, size_t pos) {
    norm z = {0};
    z.quote = quote;
    z.want = pos;
    z.at = SIZE_MAX;
    normalise(&z, s, n);
    return z.at == SIZE_MAX ? n : z.at;
}

/* ---- matching ----------------------------------------------------------------- */

/* Finds the quote's parts in order in t[0..tn). On failure, *qpos and *tpos
 * are where the longest found prefix of the failing part ends. */
static int find_parts(const unsigned char *q, const part *parts, size_t nparts,
                      const unsigned char *t, size_t tn, size_t *fail, size_t *qpos, size_t *tpos) {
    size_t from = 0;
    for (size_t p = 0; p < nparts; p++) {
        const unsigned char *pat = q + parts[p].start;
        size_t m = parts[p].end - parts[p].start;
        fail[0] = 0;
        for (size_t i = 1, k = 0; i < m; i++) {
            while (k && pat[i] != pat[k])
                k = fail[k - 1];
            if (pat[i] == pat[k])
                k++;
            fail[i] = k;
        }
        size_t k = 0, best = 0, best_end = from;
        int found = 0;
        for (size_t i = from; i < tn; i++) {
            while (k && pat[k] != t[i])
                k = fail[k - 1];
            if (pat[k] == t[i])
                k++;
            if (k > best) {
                best = k;
                best_end = i + 1;
            }
            if (k == m) {
                found = 1;
                from = i + 1;
                break;
            }
        }
        if (!found) {
            /* Back up to a character boundary in the quote; the matched bytes
             * are the same in the text. */
            while (best && (pat[best] & 0xC0) == 0x80) {
                best--;
                best_end--;
            }
            *qpos = parts[p].start + best;
            *tpos = best_end;
            return 0;
        }
    }
    return 1;
}

/* ---- checking ----------------------------------------------------------------- */

typedef struct {
    const cik_alloc *a;
    const cik_source *src;
    const char *date;
    uint32_t day;
    /* the quote, normalised; nparts 0 without one */
    const unsigned char *quote;
    size_t quote_len;
    unsigned char *q;
    part *parts;
    size_t nparts;
    size_t *fail;
    /* findings, in the order of cik_check's verdicts */
    int no_such, not_in_force, no_data;
    size_t no_such_at, not_in_force_at, no_data_at;
    uint32_t no_such_end, not_in_force_end, no_data_end;
    char from[11], to[11];
    int matched, compared, lacks_text, singles;
    size_t best_q, best_t, best_at; /* the best mismatch: quote and text offsets */
    int has_best;
} checker;

static int date_ok(const char *s) {
    return s == NULL || cik_date_parse(s) != 0;
}

static void copy_date(char dst[11], const char *s) {
    if (s)
        memcpy(dst, s, 11); /* validated: ten characters and the NUL */
    else
        dst[0] = '\0';
}

static int utf8_ok(const unsigned char *s, size_t n) {
    for (size_t i = 0; i < n;) {
        size_t k = cik_utf8_valid(s + i, n - i);
        if (!k)
            return 0;
        i += k;
    }
    return 1;
}

/* Compares the quote with one provision text, recording a match or the best
 * mismatch so far. */
static cik_status compare(checker *c, const cik_provision *pv, size_t target) {
    if (pv->text_length > CIK_MAX_TEXT_BYTES)
        return cik_fail(CIK_ERROR_LIMIT, "the source's text is longer than CIK_MAX_TEXT_BYTES");
    const unsigned char *s = (const unsigned char *)pv->text;
    if (!utf8_ok(s, pv->text_length))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "the source's text is not valid UTF-8");
    unsigned char *t = cik_malloc(c->a, pv->text_length ? pv->text_length : 1);
    if (!t)
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "out of memory normalising a provision text");
    norm z = {0};
    z.out = t;
    z.want = SIZE_MAX;
    z.at = SIZE_MAX;
    normalise(&z, s, pv->text_length);
    size_t qpos, tpos;
    c->compared = 1;
    if (find_parts(c->q, c->parts, c->nparts, t, z.n, c->fail, &qpos, &tpos)) {
        c->matched = 1;
    } else if (!c->has_best || qpos > c->best_q) {
        c->has_best = 1;
        c->best_q = qpos;
        c->best_t = locate(s, pv->text_length, 0, tpos);
        c->best_at = target;
    }
    cik_free(c->a, t);
    return CIK_OK;
}

/* Looks up one address and records what it shows. */
static cik_status ask_source(checker *c, const char *address, size_t target, uint32_t end,
                             int single) {
    cik_provision pv;
    memset(&pv, 0, sizeof pv);
    pv.struct_size = sizeof pv;
    cik_clear_error();
    cik_status st = c->src->lookup(c->src->user, address, c->date, &pv);
    if (st != CIK_OK) {
        if (!*cik_last_error())
            cik_fail(st, "the source failed looking up %s", address);
        return st;
    }
    if (pv.existence > CIK_SOURCE_NO_DATA || !date_ok(pv.in_force_from) ||
        !date_ok(pv.in_force_to) || (!pv.text && pv.text_length))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "the source returned an invalid result for %s",
                        address);
    uint32_t from = pv.in_force_from ? cik_date_parse(pv.in_force_from) : 0;
    uint32_t to = pv.in_force_to ? cik_date_parse(pv.in_force_to) : CIK_DATE_OPEN_END;
    if (from > to)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT,
                        "the source returned an interval ending before it starts for %s", address);
    switch (pv.existence) {
    case CIK_SOURCE_NOT_FOUND:
        if (!c->no_such) {
            c->no_such = 1;
            c->no_such_at = target;
            c->no_such_end = end;
        }
        return CIK_OK;
    case CIK_SOURCE_NO_DATA:
        if (!c->no_data) {
            c->no_data = 1;
            c->no_data_at = target;
            c->no_data_end = end;
        }
        return CIK_OK;
    default:
        break;
    }
    if (c->day < from || c->day > to) {
        if (!c->not_in_force) {
            c->not_in_force = 1;
            c->not_in_force_at = target;
            c->not_in_force_end = end;
            copy_date(c->from, pv.in_force_from);
            copy_date(c->to, pv.in_force_to);
        }
        return CIK_OK;
    }
    if (!c->nparts || !single)
        return CIK_OK;
    c->singles = 1;
    if (!pv.text) {
        c->lacks_text = 1;
        return CIK_OK;
    }
    return compare(c, &pv, target);
}

static void verdict(cik_verdict *out, cik_verdict_kind v, cik_unchecked_reason r, size_t target,
                    uint32_t end) {
    size_t size = out->struct_size;
    memset(out, 0, sizeof *out);
    out->struct_size = size;
    out->verdict = v;
    out->reason = r;
    out->target = target;
    out->range_end = end;
}

static void conclude(const checker *c, cik_verdict *out) {
    if (c->no_such) {
        verdict(out, CIK_NO_SUCH_PROVISION, CIK_CHECKED, c->no_such_at, c->no_such_end);
    } else if (c->not_in_force) {
        verdict(out, CIK_NOT_IN_FORCE, CIK_CHECKED, c->not_in_force_at, c->not_in_force_end);
        memcpy(out->in_force_from, c->from, sizeof c->from);
        memcpy(out->in_force_to, c->to, sizeof c->to);
    } else if (c->no_data) {
        verdict(out, CIK_UNCHECKED, CIK_REASON_NO_DATA, c->no_data_at, c->no_data_end);
    } else if (!c->nparts || c->matched) {
        verdict(out, CIK_VALID, CIK_CHECKED, 0, 0);
    } else if (c->lacks_text) {
        verdict(out, CIK_UNCHECKED, CIK_REASON_NO_TEXT, 0, 0);
    } else if (c->compared) {
        verdict(out, CIK_QUOTE_MISMATCH, CIK_CHECKED, c->best_at, 0);
        out->quote_offset = locate(c->quote, c->quote_len, 1, c->best_q);
        out->text_offset = c->best_t;
    } else {
        verdict(out, CIK_UNCHECKED, c->singles ? CIK_REASON_NO_TEXT : CIK_REASON_RANGE, 0, 0);
    }
}

static void release(checker *c) {
    cik_free(c->a, c->q);
    cik_free(c->a, c->parts);
    cik_free(c->a, c->fail);
}

/* Drops one pair of quotation marks around the whole quote ("„…”" as a
 * caller cut it from a document), with the spaces next to them, and any part
 * left empty. */
static void unwrap(checker *c) {
    if (!c->nparts)
        return;
    part *first = &c->parts[0], *last = &c->parts[c->nparts - 1];
    if (c->q[first->start] != '"' || c->q[last->end - 1] != '"' ||
        (first == last && first->end - first->start < 2))
        return;
    first->start++;
    last->end--;
    while (first->start < first->end && c->q[first->start] == ' ')
        first->start++;
    while (last->end > last->start && c->q[last->end - 1] == ' ')
        last->end--;
    size_t k = 0;
    for (size_t i = 0; i < c->nparts; i++)
        if (c->parts[i].end > c->parts[i].start)
            c->parts[k++] = c->parts[i];
    c->nparts = k;
}

/* Validates the arguments shared by both entry points and prepares the quote. */
static cik_status begin(checker *c, const cik_context *context, const cik_source *source,
                        const char *date, const char *quote, size_t quote_length,
                        cik_verdict *out) {
    memset(c, 0, sizeof *c);
    if (!context || !source || !date || !out)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_check: NULL argument");
    if (out->struct_size < sizeof *out)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_verdict.struct_size is too small");
    if (source->struct_size < sizeof *source || !source->lookup)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_source is incomplete");
    c->day = cik_date_parse(date);
    if (!c->day)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "the date must be YYYY-MM-DD");
    c->a = cik_context_alloc(context);
    c->src = source;
    c->date = date;
    if (!quote) {
        if (quote_length)
            return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "the quote is NULL but has a length");
        return CIK_OK;
    }
    if (quote_length > CIK_MAX_QUOTE_BYTES)
        return cik_fail(CIK_ERROR_LIMIT, "the quote is longer than CIK_MAX_QUOTE_BYTES");
    const unsigned char *s = (const unsigned char *)quote;
    if (!utf8_ok(s, quote_length))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "the quote is not valid UTF-8");
    c->quote = s;
    c->quote_len = quote_length;
    size_t n = quote_length ? quote_length : 1;
    c->q = cik_malloc(c->a, n);
    c->parts = cik_calloc(c->a, n / 3 + 2, sizeof *c->parts); /* an ellipsis is >= 3 bytes */
    c->fail = cik_calloc(c->a, n, sizeof *c->fail);
    if (!c->q || !c->parts || !c->fail) {
        release(c);
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "out of memory preparing the quote");
    }
    norm z = {0};
    z.out = c->q;
    z.want = SIZE_MAX;
    z.at = SIZE_MAX;
    z.quote = 1;
    z.parts = c->parts;
    normalise(&z, s, quote_length);
    c->nparts = z.nparts;
    unwrap(c);
    if (!c->nparts) {
        release(c);
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "the quote has no text to compare");
    }
    return CIK_OK;
}

static int address_ok(const char *s) {
    size_t n = 0; /* strnlen is POSIX, not C11 */
    while (n < ADDRESS_MAX && s[n])
        n++;
    if (n == 0 || n == ADDRESS_MAX)
        return 0;
    for (size_t i = 0; i < n;) {
        size_t k = cik_utf8_valid((const unsigned char *)s + i, n - i);
        if (!k || (unsigned char)s[i] < 0x20 || s[i] == 0x7F)
            return 0;
        i += k;
    }
    return 1;
}

cik_status cik_check_address(const cik_context *context, const cik_source *source,
                             const char *address, const char *date, const char *quote,
                             size_t quote_length, cik_verdict *out) {
    cik_clear_error(); /* a success leaves no stale message */
    if (!address || !address_ok(address))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_check_address: invalid address");
    checker c;
    cik_status st = begin(&c, context, source, date, quote, quote_length, out);
    if (st)
        return st;
    st = ask_source(&c, address, 0, 0, 1);
    if (st == CIK_OK)
        conclude(&c, out);
    release(&c);
    return st;
}

cik_status cik_check(const cik_context *context, const cik_source *source,
                     const cik_citation *citation, const char *date, const char *quote,
                     size_t quote_length, cik_verdict *out) {
    cik_clear_error(); /* a success leaves no stale message */
    if (!citation)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_check: citation is NULL");
    if (citation->struct_size < offsetof(cik_citation, reading_count) ||
        (citation->target_count && !citation->targets))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_check: invalid citation");
    checker c;
    cik_status st = begin(&c, context, source, date, quote, quote_length, out);
    if (st)
        return st;
    if (citation->status != CIK_RESOLVED || citation->target_count == 0) {
        verdict(out, CIK_UNCHECKED,
                citation->status == CIK_AMBIGUOUS ? CIK_REASON_AMBIGUOUS : CIK_REASON_NOT_RESOLVED,
                0, 0);
        release(&c);
        return CIK_OK;
    }
    for (size_t i = 0; i < citation->target_count && st == CIK_OK && !c.no_such; i++) {
        const cik_target *t = &citation->targets[i];
        if (!t->from || !address_ok(t->from) || (t->to && !address_ok(t->to))) {
            st = cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_check: invalid target %zu", i);
            break;
        }
        st = ask_source(&c, t->from, i, 0, t->to == NULL);
        if (st == CIK_OK && t->to && !c.no_such)
            st = ask_source(&c, t->to, i, 1, 0);
    }
    if (st == CIK_OK)
        conclude(&c, out);
    release(&c);
    return st;
}
