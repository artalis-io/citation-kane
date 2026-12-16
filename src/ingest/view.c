/*
 * Instrument views (A2c.5 stage 2): see ingest.h.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 * A view is the text the kernel reads for one region of the partition: the region's lines,
 * cleaned as tools/mk_instruments.py cleans an issue (CIK_ING_VIEW_VERSION), with a map from
 * every view byte back to the issue's bytes. Cleaning, per page (pages end at form feeds):
 *   - the fonts' substitutes are folded: õ Õ û Û always, Ę ŋ Ħ ť in 2011; a no-break space
 *     becomes a space;
 *   - a page more than 5% control characters (tab excluded) is one line "[[garbled page]]";
 *   - among a page's first and last three non-empty lines, the running header ("…K Ö Z L Ö
 *     N Y •…") and a bare page number are removed;
 *   - a footnote block at the page's foot (a line starting "*" among its last five
 *     remaining lines, and the lines after it) is removed.
 * Lines end at LF, CR, CRLF or a form feed (which also ends the page). The kept lines are
 * joined by LF; a view of a region drops its leading and trailing empty lines and ends with
 * LF. Nothing is deleted silently: the LF that joins two kept lines maps to everything
 * between them, removed lines included, and a marker maps to its whole page.
 */
#include <stdlib.h>
#include <string.h>

#include "ingest.h"

#include "../core/sha256.h"

#define GARBLED "[[garbled page]]"

typedef struct {
    size_t s, e; /* content bytes, terminator excluded */
    size_t next; /* the byte after its terminator */
    size_t page; /* 0-based page index */
    bool keep;   /* kept by the cleaning */
    bool empty;  /* empty after stripping whitespace */
} vline;

/* one code point at p (valid UTF-8, avail > 0): its value and length */
static uint32_t cp_at(const unsigned char *p, size_t avail, size_t *len) {
    size_t k = cik_utf8_valid(p, avail);
    if (k == 0)
        k = 1;
    *len = k;
    if (k == 1)
        return p[0];
    if (k == 2)
        return ((uint32_t)(p[0] & 0x1F) << 6) | (p[1] & 0x3F);
    if (k == 3)
        return ((uint32_t)(p[0] & 0x0F) << 12) | ((uint32_t)(p[1] & 0x3F) << 6) | (p[2] & 0x3F);
    return ((uint32_t)(p[0] & 0x07) << 18) | ((uint32_t)(p[1] & 0x3F) << 12) |
           ((uint32_t)(p[2] & 0x3F) << 6) | (p[3] & 0x3F);
}

/* Python's str.isspace, which str.strip() and the regular expressions' \s follow */
static bool py_space(uint32_t c) {
    return (c >= 0x09 && c <= 0x0D) || (c >= 0x1C && c <= 0x20) || c == 0x85 || c == 0xA0 ||
           c == 0x1680 || (c >= 0x2000 && c <= 0x200A) || c == 0x2028 || c == 0x2029 ||
           c == 0x202F || c == 0x205F || c == 0x3000;
}

/* the folded form of c (font substitutes, a no-break space), or c */
static uint32_t fold(uint32_t c, bool y2011) {
    switch (c) {
    case 0xF5:
        return 0x151; /* õ -> ő */
    case 0xD5:
        return 0x150; /* Õ -> Ő */
    case 0xFB:
        return 0x171; /* û -> ű */
    case 0xDB:
        return 0x170; /* Û -> Ű */
    case 0xA0:
        return 0x20;
    default:
        break;
    }
    if (y2011) {
        if (c == 0x118 || c == 0x14B)
            return 0x151; /* Ę ŋ -> ő */
        if (c == 0x126 || c == 0x165)
            return 0x171; /* Ħ ť -> ű */
    }
    return c;
}

/* the line, folded, as code points into buf (at most cap); returns the count */
static size_t line_cps(const char *t, const vline *l, bool y2011, uint32_t *buf, size_t cap) {
    size_t n = 0;
    for (size_t i = l->s; i < l->e && n < cap;) {
        size_t k;
        uint32_t c = cp_at((const unsigned char *)t + i, l->e - i, &k);
        buf[n++] = fold(c, y2011);
        i += k;
    }
    return n;
}

/* K\s*Ö\s*Z\s*L\s*Ö\s*N\s*Y\s*• anywhere in the line */
static bool header_line(const uint32_t *c, size_t n) {
    static const uint32_t pat[] = {'K', 0xD6, 'Z', 'L', 0xD6, 'N', 'Y', 0x2022};
    for (size_t i = 0; i < n; i++) {
        if (c[i] != 'K')
            continue;
        size_t j = i, k = 0;
        while (k < sizeof pat / sizeof pat[0] && j < n) {
            if (k > 0)
                while (j < n && py_space(c[j]))
                    j++;
            if (j >= n || c[j] != pat[k])
                break;
            j++;
            k++;
        }
        if (k == sizeof pat / sizeof pat[0])
            return true;
    }
    return false;
}

/* ^\d{1,6}$ on the stripped line (ASCII digits) */
static bool page_number_line(const uint32_t *c, size_t n) {
    size_t a = 0, b = n;
    while (a < b && py_space(c[a]))
        a++;
    while (b > a && py_space(c[b - 1]))
        b--;
    if (b == a || b - a > 6)
        return false;
    for (size_t i = a; i < b; i++)
        if (c[i] < '0' || c[i] > '9')
            return false;
    return true;
}

/* the stripped line starts with "*" */
static bool footnote_line(const uint32_t *c, size_t n) {
    size_t a = 0;
    while (a < n && py_space(c[a]))
        a++;
    return a < n && c[a] == '*';
}

static bool all_space(const uint32_t *c, size_t n) {
    for (size_t i = 0; i < n; i++)
        if (!py_space(c[i]))
            return false;
    return true;
}

#define VGROW(a, arr, n, cap, type, fail)                                                          \
    do {                                                                                           \
        if ((n) == (cap)) {                                                                        \
            size_t nc_ = (cap) ? (cap) * 2 : 64, bytes_;                                           \
            if (cik_mul_overflow(nc_, sizeof(type), &bytes_))                                      \
                goto fail;                                                                         \
            type *np_ = cik_realloc((a), (arr), bytes_);                                           \
            if (!np_)                                                                              \
                goto fail;                                                                         \
            (arr) = np_;                                                                           \
            (cap) = nc_;                                                                           \
        }                                                                                          \
    } while (0)

typedef struct {
    const cik_alloc *a;
    char *out;
    size_t n, cap;
    cik_ing_seg *seg;
    size_t nseg, capseg;
} vbuf;

/* appends k view bytes derived from issue bytes [is, is + il); a copy (k == il, same bytes)
 * extends the previous copy segment when both are contiguous */
static bool emit(vbuf *v, const char *bytes, size_t k, size_t is, size_t il, bool copy) {
    if (v->n + k + 1 > v->cap) {
        size_t nc = (v->n + k + 1) * 2;
        char *p = cik_realloc(v->a, v->out, nc);
        if (!p)
            return false;
        v->out = p;
        v->cap = nc;
    }
    memcpy(v->out + v->n, bytes, k);
    if (copy && v->nseg) {
        cik_ing_seg *last = &v->seg[v->nseg - 1];
        if (last->copy && last->vstart + last->vlen == v->n && last->istart + last->ilen == is) {
            last->vlen += k;
            last->ilen += il;
            v->n += k;
            return true;
        }
    }
    VGROW(v->a, v->seg, v->nseg, v->capseg, cik_ing_seg, fail);
    v->seg[v->nseg++] = (cik_ing_seg){v->n, k, is, il, copy};
    v->n += k;
    return true;
fail:
    return false;
}

/* a kept line's text, folded, into the view */
static bool emit_line(vbuf *v, const char *t, const vline *l, bool y2011) {
    for (size_t i = l->s; i < l->e;) {
        size_t k;
        uint32_t c = cp_at((const unsigned char *)t + i, l->e - i, &k);
        uint32_t f = fold(c, y2011);
        if (f == c) {
            if (!emit(v, t + i, k, i, k, true))
                return false;
        } else {
            char enc[4];
            size_t m;
            if (f < 0x80) {
                enc[0] = (char)f;
                m = 1;
            } else { /* every fold target is below U+0800 */
                enc[0] = (char)(0xC0 | (f >> 6));
                enc[1] = (char)(0x80 | (f & 0x3F));
                m = 2;
            }
            if (!emit(v, enc, m, i, k, false)) /* folded: not a copy */
                return false;
        }
        i += k;
    }
    return true;
}

cik_status cik_ing_view_make(const cik_context *context, const char *text, size_t length,
                             size_t start, size_t end, int year, uint32_t flags,
                             cik_ing_view **out) {
    if (!out)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_ing_view_make: out is NULL");
    *out = NULL;
    if (!context || (!text && length) || start > end || end > length)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_ing_view_make: bad arguments");
    if (!text)
        text = "";
    for (size_t i = 0; i < length;) {
        size_t k = cik_utf8_valid((const unsigned char *)text + i, length - i);
        if (!k)
            return cik_fail(CIK_ERROR_INVALID_ARGUMENT,
                            "cik_ing_view_make: invalid UTF-8 at byte %zu", i);
        i += k;
    }
    const cik_alloc *a = cik_context_alloc(context);
    bool y2011 = year == 2011;
    vline *L = NULL;
    size_t nl = 0, capl = 0, npages = 1;
    uint32_t *cps = NULL;
    size_t capcp = 0;
    bool *garbled = NULL;
    vbuf v = {a, NULL, 0, 0, NULL, 0, 0};
    cik_ing_view *V = NULL;

    /* 1. lines: content up to LF, CR, CRLF or a form feed; a form feed ends the page */
    for (size_t s = 0;;) {
        size_t e = s;
        while (e < length && text[e] != '\n' && text[e] != '\r' && text[e] != '\f')
            e++;
        VGROW(a, L, nl, capl, vline, fail);
        size_t next = e;
        bool ff = false;
        if (e < length) {
            if (text[e] == '\r' && e + 1 < length && text[e + 1] == '\n')
                next = e + 2;
            else
                next = e + 1;
            ff = text[e] == '\f';
        }
        L[nl++] = (vline){s, e, next, npages - 1, true, false};
        if (e >= length)
            break;
        if (ff)
            npages++;
        s = next;
    }

    /* the longest line, for the code-point buffer */
    size_t longest = 1;
    for (size_t i = 0; i < nl; i++)
        if (L[i].e - L[i].s + 1 > longest)
            longest = L[i].e - L[i].s + 1;
    size_t bytes;
    if (cik_mul_overflow(longest, sizeof *cps, &bytes))
        goto fail;
    cps = cik_malloc(a, bytes);
    capcp = longest;
    garbled = cik_calloc(a, npages, sizeof *garbled);
    if (!cps || !garbled)
        goto fail;

    /* 2. per page: garbled, page furniture at its edges, footnotes at its foot */
    for (size_t i = 0, p0 = 0; i < nl; i = p0) {
        size_t pg = L[i].page;
        p0 = i;
        while (p0 < nl && L[p0].page == pg)
            p0++;
        /* [i, p0) are the page's lines; its characters, and its control characters */
        size_t chars = 0, ctrl = 0;
        for (size_t j = i; j < p0; j++) {
            size_t n = line_cps(text, &L[j], y2011, cps, capcp);
            chars += n + (j + 1 < p0 ? 1 : 0); /* the LF joining the page's lines */
            for (size_t q = 0; q < n; q++)
                if (cps[q] < 32 && cps[q] != '\t')
                    ctrl++;
            L[j].empty = all_space(cps, n);
        }
        if (ctrl * 20 > (chars ? chars : 1)) {
            garbled[pg] = true;
            continue;
        }
        size_t idx[6], ni = 0;
        /* the first three and the last three non-empty lines (overlapping on short pages) */
        for (size_t j = i; j < p0 && ni < 3; j++)
            if (!L[j].empty)
                idx[ni++] = j;
        size_t tail = 0;
        for (size_t j = p0; j > i && tail < 3; j--)
            if (!L[j - 1].empty) {
                idx[ni++] = j - 1;
                tail++;
            }
        for (size_t q = 0; q < ni; q++) {
            size_t n = line_cps(text, &L[idx[q]], y2011, cps, capcp);
            if (header_line(cps, n) || page_number_line(cps, n))
                L[idx[q]].keep = false;
        }
        /* footnotes: among the page's remaining non-empty lines, from the foot, the first
         * starting "*" within the last five, and the non-empty lines after it */
        size_t k = 0;
        for (size_t j = p0; j > i; j--) {
            vline *l = &L[j - 1];
            if (l->empty || !l->keep)
                continue;
            k++;
            size_t n = line_cps(text, l, y2011, cps, capcp);
            if (footnote_line(cps, n)) {
                for (size_t r = j - 1; r < p0; r++)
                    if (!L[r].empty)
                        L[r].keep = false;
                break;
            }
            if (k >= 5)
                break;
        }
    }

    /* 3. the view: kept lines starting in [start, end), joined by LF; a garbled page is one
     * marker line at its first line. Each LF maps to every byte between the contents it
     * joins (terminators, removed lines); the final LF to the rest of the region. */
    bool whole = flags & ING_VIEW_WHOLE;
    bool any = false;
    size_t prev_end = start; /* the end of the previous emitted content */
    size_t deferred = 0;     /* empty lines after the previous content, not yet emitted */
    size_t ngarbled = 0;
    for (size_t i = 0; i < nl; i++) {
        vline *l = &L[i];
        size_t s = l->s, e = l->e;
        bool marker = false;
        if (garbled[l->page]) {
            if (i > 0 && L[i - 1].page == l->page)
                continue;
            size_t pe = i;
            while (pe < nl && L[pe].page == l->page)
                pe++;
            e = L[pe - 1].e; /* the page's bytes, up to its form feed */
            if (s < end && e > start)
                ngarbled++;
            if (e > end)
                e = end;
            marker = true;
        } else if (!l->keep)
            continue;
        /* a line starts in the region; in a whole view, the empty line after a final form
         * feed or line end starts at the text's end and belongs to it */
        if (s < start || (s >= end && !(whole && s == end && end == length)))
            continue;
        if (!marker && !whole && s == e) {
            if (any)
                deferred++; /* leading empty lines are dropped, trailing ones too */
            continue;
        }
        if (any) {
            if (!emit(&v, "\n", 1, prev_end, s - prev_end, false))
                goto fail;
            for (; deferred; deferred--)
                if (!emit(&v, "\n", 1, s, 0, false))
                    goto fail;
        }
        any = true;
        if (marker) {
            if (!emit(&v, GARBLED, strlen(GARBLED), s, e - s, false))
                goto fail;
        } else if (!emit_line(&v, text, l, y2011))
            goto fail;
        prev_end = e;
    }
    if (!whole) {
        if (!emit(&v, "\n", 1, any ? prev_end : start, end - (any ? prev_end : start), false))
            goto fail;
    } else if (!v.out && !emit(&v, "", 0, start, 0, true))
        goto fail;

    V = cik_calloc(a, 1, sizeof *V);
    if (!V)
        goto fail;
    V->alloc = *a;
    V->text = v.out;
    V->length = v.n;
    V->text[v.n] = '\0';
    V->seg = v.seg;
    V->nseg = v.nseg;
    V->start = start;
    V->end = end;
    V->garbled = ngarbled;
    cik_free(a, L);
    cik_free(a, cps);
    cik_free(a, garbled);
    *out = V;
    return CIK_OK;
fail:
    cik_free(a, L);
    cik_free(a, cps);
    cik_free(a, garbled);
    cik_free(a, v.out);
    cik_free(a, v.seg);
    return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "cik_ing_view_make: out of memory");
}

void cik_ing_view_free(cik_ing_view *view) {
    if (!view)
        return;
    cik_alloc a = view->alloc;
    cik_free(&a, view->text);
    cik_free(&a, view->seg);
    cik_free(&a, view);
}

cik_status cik_ing_view_create(const cik_context *context, const char *text, size_t length,
                               const cik_ing_partition *partition, size_t region,
                               cik_ing_view **out) {
    if (!out)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_ing_view_create: out is NULL");
    *out = NULL;
    if (!context || !partition || region >= partition->count || (!text && length))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_ing_view_create: bad arguments");
    /* the partition must be of this text */
    cik_sha256 s;
    uint8_t d[32];
    char hex[72];
    cik_sha256_init(&s);
    cik_sha256_update(&s, text ? text : "", length);
    cik_sha256_final(&s, d);
    memcpy(hex, "sha256:", 7);
    cik_sha256_hex(d, hex + 7);
    if (strcmp(hex, partition->text_digest) != 0)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT,
                        "cik_ing_view_create: the partition is of another text");
    const ing_region *g = &partition->regions[region];
    int year = 0;
    for (int k = 0; k < 4 && partition->date[k] >= '0' && partition->date[k] <= '9'; k++)
        year = year * 10 + (partition->date[k] - '0');
    return cik_ing_view_make(context, text, length, g->start, g->end, year, 0, out);
}

const char *cik_ing_view_text(const cik_ing_view *view, size_t *length) {
    if (length)
        *length = view ? view->length : 0;
    return view ? view->text : "";
}

/* the segment holding view byte b (b < length) */
static const cik_ing_seg *seg_of(const cik_ing_view *view, size_t b) {
    size_t lo = 0, hi = view->nseg;
    while (hi - lo > 1) {
        size_t mid = lo + (hi - lo) / 2;
        if (view->seg[mid].vstart <= b)
            lo = mid;
        else
            hi = mid;
    }
    return &view->seg[lo];
}

size_t cik_ing_view_source(const cik_ing_view *view, size_t offset, int end) {
    if (!view || !view->nseg || !view->length)
        return view ? view->start : 0;
    if (offset > view->length)
        offset = view->length;
    if (end) {
        if (offset == 0)
            return view->seg[0].istart;
        const cik_ing_seg *s = seg_of(view, offset - 1);
        return s->copy ? s->istart + (offset - 1 - s->vstart) + 1 : s->istart + s->ilen;
    }
    if (offset == view->length) {
        const cik_ing_seg *s = &view->seg[view->nseg - 1];
        return s->istart + s->ilen;
    }
    const cik_ing_seg *s = seg_of(view, offset);
    return s->copy ? s->istart + (offset - s->vstart) : s->istart;
}
