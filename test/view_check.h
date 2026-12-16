/*
 * The view map's invariants (src/ingest/ingest.h; formal/ingest IngestDefs.lean `wf` states
 * the same): segments tile the view [0, length) in order; their issue ranges and the removed
 * intervals, merged in issue order, tile [start, end); a copy is the issue's bytes; a fold is
 * one character, changed; a line end is one LF for a terminator (LF, CR, CRLF, form feed); the
 * final LF is inserted, last; a marker is "[[garbled page]]"; a removed interval is non-empty
 * with a reason, a removed line end a terminator. For the tests and tools; not installed.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CIK_TEST_VIEW_CHECK_H
#define CIK_TEST_VIEW_CHECK_H

#include <stdio.h>
#include <string.h>

#include "../src/ingest/ingest.h"

static bool cik_test_terminator(const char *t, size_t n) {
    return (n == 1 && (t[0] == '\n' || t[0] == '\r' || t[0] == '\f')) ||
           (n == 2 && t[0] == '\r' && t[1] == '\n');
}

/* true when the map holds; else false, with the first problem in why */
static bool cik_test_view_check(const cik_ing_view *v, const char *t, char *why, size_t cap) {
    size_t pos = 0, ipos = v->start, r = 0;
    for (size_t k = 0; k <= v->nseg; k++) {
        for (; r < v->nrm && (k == v->nseg || v->rm[r].istart < v->seg[k].istart); r++) {
            const cik_ing_removed *m = &v->rm[r];
            if (m->istart != ipos || m->ilen == 0) {
                snprintf(why, cap, "removed %zu at [%zu,+%zu), expected at %zu", r, m->istart,
                         m->ilen, ipos);
                return false;
            }
            if (m->reason < ING_RM_HEADER || m->reason > ING_RM_LINE_END ||
                (m->reason == ING_RM_LINE_END && !cik_test_terminator(t + m->istart, m->ilen))) {
                snprintf(why, cap, "removed %zu: reason %u", r, m->reason);
                return false;
            }
            ipos = m->istart + m->ilen;
        }
        if (k == v->nseg)
            break;
        const cik_ing_seg *s = &v->seg[k];
        if (s->vstart != pos || s->vlen == 0 || s->istart != ipos) {
            snprintf(why, cap, "segment %zu at view %zu issue %zu, expected %zu, %zu", k, s->vstart,
                     s->istart, pos, ipos);
            return false;
        }
        bool ok;
        switch (s->kind) {
        case ING_SEG_COPY:
            ok = s->vlen == s->ilen && !memcmp(v->text + s->vstart, t + s->istart, s->vlen);
            break;
        case ING_SEG_FOLD:
            ok = s->ilen >= 1 && s->ilen <= 4 &&
                 s->ilen == (size_t)cik_utf8_valid((const unsigned char *)t + s->istart, s->ilen) &&
                 s->vlen <= 2 &&
                 (s->vlen != s->ilen || memcmp(v->text + s->vstart, t + s->istart, s->ilen) != 0);
            break;
        case ING_SEG_LINE_END:
            ok = s->vlen == 1 && v->text[s->vstart] == '\n' &&
                 cik_test_terminator(t + s->istart, s->ilen);
            break;
        case ING_SEG_FINAL:
            ok = s->vlen == 1 && v->text[s->vstart] == '\n' && s->ilen == 0 && k + 1 == v->nseg;
            break;
        case ING_SEG_MARKER:
            ok = s->vlen == 16 && !memcmp(v->text + s->vstart, "[[garbled page]]", 16) &&
                 s->ilen > 0;
            break;
        default:
            ok = false;
        }
        if (!ok) {
            snprintf(why, cap, "segment %zu (kind %u, view %zu+%zu, issue %zu+%zu) breaks its rule",
                     k, s->kind, s->vstart, s->vlen, s->istart, s->ilen);
            return false;
        }
        pos += s->vlen;
        ipos = s->istart + s->ilen;
    }
    if (pos != v->length || ipos != v->end) {
        snprintf(why, cap, "the map covers view %zu of %zu, issue to %zu of %zu", pos, v->length,
                 ipos, v->end);
        return false;
    }
    return true;
}

#endif
