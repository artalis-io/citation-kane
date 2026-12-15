/*
 * Development driver for the amendment parser (version 2, A2): one amending
 * instrument's edits as JSON lines in the gold format
 * (docs/gold-amendments.md), every text taken from its spans; then one
 * {"gap": {…}} line per quotation that may hide an instruction.
 *
 *   amend-dump KEY DATE FILE
 *
 * Uses the library's internal headers; not installed.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/amend/amend.h"
#include "../src/quote/quote.h"

static const char *const ops[] = {"",
                                  "REPLACE_TEXT",
                                  "REENACT",
                                  "INSERT",
                                  "REPLACE_TITLE",
                                  "REPEAL",
                                  "REPEAL_TEXT",
                                  "PRE_COMMENCEMENT_CHANGE",
                                  "CANCEL_COMMENCEMENT",
                                  "CHANGE_COMMENCEMENT",
                                  "ANNUL",
                                  "UNRESOLVED"};
static const char *const supports[] = {
    "",       "supported", "unsupported_target", "unresolved_temporal", "ambiguous", "unrecognized",
    "refused"};
static const char *const evidences[] = {"none",  "cited",      "context", "parent",
                                        "label", "instrument", ""};

static void json_str(const char *s, size_t n) {
    putchar('"');
    int space = 0;
    for (size_t i = 0; i < n; i++) {
        unsigned char c = (unsigned char)s[i];
        if (c == '\n' || c == '\r' || c == '\t' || c == '\f' || c == ' ') {
            space = 1; /* runs of whitespace become one space (gold format) */
            continue;
        }
        if (space) {
            putchar(' ');
            space = 0;
        }
        if (c == '"' || c == '\\')
            printf("\\%c", c);
        else if (c < 0x20)
            printf("\\u%04x", c);
        else
            putchar(c);
    }
    putchar('"');
}

static void text_field(const char *name, const unsigned char *t, const am_text_ref *r) {
    printf(",\"%s\":", name);
    if (!r->count) {
        printf("null");
        return;
    }
    /* the spans joined by one space; leading and trailing space dropped */
    size_t b = r->spans[0].begin;
    while (b < r->spans[0].end && (t[b] == ' ' || t[b] == '\n'))
        b++;
    size_t total = 0;
    char *buf = malloc(1 << 20);
    if (!buf) {
        printf("null");
        return;
    }
    for (uint32_t k = 0; k < r->count; k++) {
        size_t s = k == 0 ? b : r->spans[k].begin, e = r->spans[k].end;
        if (k && total < (1u << 20))
            buf[total++] = ' ';
        if (e > s && total + (e - s) < (1u << 20)) {
            memcpy(buf + total, t + s, e - s);
            total += e - s;
        }
    }
    while (total && (buf[total - 1] == ' ' || buf[total - 1] == '\n'))
        total--;
    json_str(buf, total);
    free(buf);
}

static const char *const time_kinds[] = {"unresolved",          "absolute",    "relative",
                                         "target_commencement", "conditional", "statutory_default"};

static void when(const char *name, const am_time *w) {
    if (w->date[0] && w->hour <= 23)
        printf(",\"%s\":{\"date\":\"%s\",\"hour\":\"%02u:00\",\"kind\":\"%s\"}", name, w->date,
               (unsigned)w->hour, time_kinds[w->kind]);
    else if (w->date[0])
        printf(",\"%s\":{\"date\":\"%s\",\"kind\":\"%s\"}", name, w->date, time_kinds[w->kind]);
    else
        printf(",\"%s\":{\"unresolved\":\"%s\",\"kind\":\"%s\"}", name, time_kinds[w->kind],
               time_kinds[w->kind]);
}

int main(int argc, char **argv) {
    if (argc != 4) {
        fprintf(stderr, "usage: amend-dump KEY DATE FILE\n");
        return 2;
    }
    FILE *f = fopen(argv[3], "rb");
    if (!f) {
        fprintf(stderr, "amend-dump: cannot open %s\n", argv[3]);
        return 1;
    }
    size_t cap = 1 << 20, n = 0, got;
    unsigned char *t = malloc(cap);
    while (t && (got = fread(t + n, 1, cap - n, f)) > 0) {
        n += got;
        if (n == cap) {
            unsigned char *u = realloc(t, cap * 2);
            if (!u) {
                free(t);
                t = NULL;
                break;
            }
            t = u;
            cap *= 2;
        }
    }
    fclose(f);
    if (!t)
        return 1;
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    seg_units s;
    cik_context *ctx = NULL;
    cik_result *res = NULL;
    am_edits ed;
    cik_options o = CIK_OPTIONS_INIT;
    cik_scan_options so = CIK_SCAN_OPTIONS_INIT;
    so.instrument = argv[1];
    so.date = argv[2];
    if (cik_seg_build(&a, t, n, argv[1], &s) || cik_context_create(&o, &ctx) ||
        cik_scan(ctx, (const char *)t, n, &so, &res) ||
        cik_amend_build(&a, t, n, argv[1], argv[2], &s, res, &ed)) {
        fprintf(stderr, "amend-dump: %s\n", cik_last_error());
        return 1;
    }
    for (size_t i = 0; i < ed.n; i++) {
        const am_edit *e = &ed.e[i];
        printf("{\"carrier\":");
        json_str(e->carrier, strlen(e->carrier));
        printf(",\"operation\":\"%s\",\"source_operation\":%u,\"incomplete\":%u", ops[e->operation],
               e->source_operation, e->incomplete);
        printf(",\"support\":\"%s\"", supports[e->support ? e->support : AM_SUPPORTED]);
        printf(",\"targets\":[");
        for (uint32_t k = 0; k < e->target_count; k++) {
            if (k)
                putchar(',');
            if (e->targets[k].to[0]) {
                printf("{\"from\":");
                json_str(e->targets[k].from, strlen(e->targets[k].from));
                printf(",\"to\":");
                json_str(e->targets[k].to, strlen(e->targets[k].to));
                putchar('}');
            } else
                json_str(e->targets[k].from, strlen(e->targets[k].from));
        }
        putchar(']');
        /* A2b: the evidence of each target, and the acceptance verdict */
        printf(",\"target_evidence\":[");
        for (uint32_t k = 0; k < e->target_count; k++)
            printf("%s{\"kind\":\"%s\",\"span\":[%llu,%llu]}", k ? "," : "",
                   evidences[e->targets[k].ev_kind < AC_EV_KINDS ? e->targets[k].ev_kind
                                                                 : AC_EV_KINDS],
                   (unsigned long long)e->targets[k].ev.begin,
                   (unsigned long long)e->targets[k].ev.end);
        printf("]");
        /* the structural scope (schema 3): the record's, from its first target */
        static const char *const scopes[] = {"unit", "opening", "closing", "title"};
        if (e->target_count && e->targets[0].scope && e->targets[0].scope < AC_SCOPE_KINDS)
            printf(",\"scope\":\"%s\"", scopes[e->targets[0].scope]);
        printf(",\"carrier_span\":[%llu,%llu]", (unsigned long long)e->carrier_span.begin,
               (unsigned long long)e->carrier_span.end);
        if (e->new_text.count)
            printf(",\"new_text_span\":[%llu,%llu]", (unsigned long long)e->new_text.spans[0].begin,
                   (unsigned long long)e->new_text.spans[e->new_text.count - 1].end);
        static const char *const selfs[] = {"", "internal", "unbound"};
        if (e->self_ref && e->self_ref <= AM_SELF_UNBOUND)
            printf(",\"self_reference\":\"%s\"", selfs[e->self_ref]);
        printf(",\"refusal\":[");
        for (unsigned k = 0, first = 1; k < 32; k++)
            if (e->refusal & (1u << k)) {
                printf("%s\"%s\"", first ? "" : ",", cik_accept_reason_name(1u << k));
                first = 0;
            }
        putchar(']');
        /* A2c: the verifier's reading, per check */
        static const char *const vchecks[] = {"address", "carrier", "time", "instrument"};
        static const char *const vstat[] = {"unread", "confirmed", "contradicted"};
        printf(",\"verify\":{");
        for (unsigned k = 0; k < sizeof vchecks / sizeof vchecks[0]; k++)
            printf("%s\"%s\":\"%s\"", k ? "," : "", vchecks[k],
                   e->verify[k] < 3 ? vstat[e->verify[k]] : "?");
        putchar('}');
        printf(",\"acceptance\":\"%s\"", e->support != AM_SUPPORTED ? "refused"
                                         : e->corrected             ? "accepted_after_correction"
                                                                    : "accepted_as_proposed");
        if (e->verify_instrument[0])
            printf(",\"verify_instrument\":\"%s\"", e->verify_instrument);
        if (e->corrected & AM_CORR_INSTRUMENT)
            printf(",\"proposed_instrument\":\"%s\"", e->proposed_instrument);
        if (e->corrected & AM_CORR_TIME)
            printf(",\"proposed_commences\":{\"date\":\"%s\",\"kind\":%u}",
                   e->proposed_commences.date, (unsigned)e->proposed_commences.kind);
        text_field("old_text", t, &e->old_text);
        text_field("new_text", t, &e->new_text);
        text_field("opening", t, &e->opening);
        text_field("closing", t, &e->closing);
        text_field("stated_result", t, &e->stated_result);
        printf(",\"sentences\":");
        if (e->sentences) {
            putchar('[');
            int first = 1;
            for (unsigned k = 0; k < 32; k++)
                if (e->sentences & (1u << k)) {
                    printf(first ? "%u" : ",%u", k + 1);
                    first = 0;
                }
            putchar(']');
        } else
            printf("null");
        printf(",\"after\":");
        if (e->after[0])
            json_str(e->after, strlen(e->after));
        else
            printf("null");
        printf(",\"instruction_acts_on\":");
        if (e->instruction_acts_on[0])
            json_str(e->instruction_acts_on, strlen(e->instruction_acts_on));
        else
            printf("null");
        printf(",\"source_annex\":");
        if (e->source_annex[0])
            json_str(e->source_annex, strlen(e->source_annex));
        else
            printf("null");
        printf(",\"within\":");
        if (e->within[0])
            json_str(e->within, strlen(e->within));
        else
            printf("null");
        when("commences", &e->commences);
        when("executes", &e->executes);
        printf("}\n");
    }
    /* the instrument's own lifecycle events (not amendments) */
    for (size_t i = 0; i < ed.nv; i++) {
        printf("{\"event\":{\"kind\":\"sunset\",\"carrier\":");
        json_str(ed.v[i].carrier, strlen(ed.v[i].carrier));
        when("when", &ed.v[i].when);
        printf("}}\n");
    }
    /* gaps: quotations that may hide an instruction (the edits are incomplete) */
    for (size_t i = 0; i < ed.ng; i++)
        printf("{\"gap\":{\"open\":%zu,\"close\":%zu,\"line\":%zu,\"why\":\"%s\",\"carrier\":\"%"
               "s\"}}\n",
               ed.g[i].open, ed.g[i].close, ed.g[i].line, cik_quote_reason((qt_reason)ed.g[i].why),
               ed.g[i].carrier);
    cik_amend_free(&a, &ed);
    cik_result_free(res);
    cik_context_free(ctx);
    cik_seg_free(&a, &s);
    free(t);
    return 0;
}
