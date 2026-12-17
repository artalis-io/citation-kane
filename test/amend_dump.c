/*
 * Development driver for the amendment parser (version 2, A2): one amending
 * instrument's edits as JSON lines in the gold format
 * (docs/gold-amendments.md), every text taken from its spans; then one
 * {"gap": {…}} line per quotation that may hide an instruction.
 *
 *   amend-dump --baseline [--source N] KEY DATE FILE [WITNESSES INDEX_DIGEST]
 *
 *   amend-dump --region R [--source N] [--partitions FILE] KEY DATE ISSUE [WITNESSES INDEX_DIGEST]
 *
 * --source N: the text's source conditions (src/qualify, Q_SRC_*; 0 for a view of an
 * established region with nothing open). Any bit holds every record below application
 * (Q_PRE_SOURCE). With --baseline and without it, the record is qualified as the baseline
 * was, and its line says "source":"baseline".
 *
 * The mode is explicit (A2c.5 stage 3): --baseline reproduces the baseline (policy 1,
 * version-1 witnesses); --region qualifies under policy 2 (CIK_Q_POLICY): version-2 witnesses
 * only, every target and the own key identity-qualifying, the witness bound to the issue's
 * partition and the instrument's interval, each confirmed target to its own issue's
 * partition (--partitions FILE: the expected digests, "ISSUE sha256:HEX" per line; without
 * it no target is index-confirmed). Each line then adds "all", every failing reason.
 *
 * --region R (A2c.5 stage 2): FILE is the issue's text (mk/text-raw). The boundary verifier
 * partitions it; region R must be an established instrument region with key KEY; the
 * kernel reads that region's view (src/ingest/view.c), never a file. The source conditions
 * of the region are derived here, from the partition (Q_SRC_UNRESOLVED: an unresolved
 * neighbour; Q_SRC_GARBLED: a garbled page) and added to --source (the receipt's, which
 * only the caller knows). Every evidence span of every record (carrier, opening words,
 * each target's evidence and scope words, the texts, the commencement and execution
 * clauses) is mapped back to the issue: one outside the region marks the record
 * Q_SRC_OWNER. Each line adds "issue_span", the carrier's bytes in the issue.
 *
 * --repair FILE (policy 3; A2c.6 § 3 A7): the issue's repair map (tools/mk_text.py --respace,
 * DIR/mk/text-repair/ISSUE.json): its "repaired_sha256" must be the issue text's SHA-256, and
 * its "inserted_spaces_at" (characters of the newline-normalised source text) are converted
 * here to byte offsets of the issue text, each checked to be a space, then mapped to the view
 * (cik_pl_repairs_view). The map's digest is the SHA-256 of FILE. Each field's payload line
 * then lists its insertions ("inserted": [offset, class, safe]), and a record with any binds
 * "repair" (the map's digest) and PL_REPAIR_POLICY into cik-record/3. Without --repair the
 * issue text is taken to have no repair: the caller passes the map whenever the issue has one.
 *
 * Every record carries its identities (the source text's digest, its group and its
 * member, the record digest) and its qualification (src/qualify): structural at most,
 * unless an identity witness from WITNESSES, issued for this exact record against the
 * index whose SHA-256 is INDEX_DIGEST, lifts it. A witness line:
 *   W TEXT SPAN_BEGIN SPAN_END GROUP MEMBER INSTRUMENT OWN DATE_AGREES INDEX N
 *     [KEY STATUS]×N RECORD
 * (digests in hex; OWN and STATUS q_id_status numbers).
 *
 * Uses the library's internal headers; not installed.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/amend/amend.h"
#include "../src/ingest/ingest.h"
#include "../src/integrity/integrity.h"
#include "../src/qualify/qualify.h"
#include "../src/payload/typography.h"
#include "../src/qualify/qualify3.h"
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

/* instrument completeness: a byte inside some record's carrier or opening words */
static const am_edits *cover_ed;

/* every formula position no record covers (the own ones included; the account tells them
 * apart), for the uncovered_formula lines */
static size_t *uncov_at;
static size_t uncov_n, uncov_cap;

static bool covered(void *ctx, size_t pos) {
    (void)ctx;
    for (size_t i = 0; i < cover_ed->n; i++) {
        const am_edit *e = &cover_ed->e[i];
        if ((pos >= e->carrier_span.begin && pos < e->carrier_span.end) ||
            (pos >= e->opening_words.begin && pos < e->opening_words.end))
            return true;
    }
    if (uncov_n == uncov_cap) {
        size_t c = uncov_cap ? uncov_cap * 2 : 64;
        size_t *p = realloc(uncov_at, c * sizeof *p);
        if (!p) {
            fprintf(stderr, "amend-dump: out of memory\n");
            exit(1);
        }
        uncov_at = p;
        uncov_cap = c;
    }
    uncov_at[uncov_n++] = pos;
    return false;
}

/* policy 3 (A2c.6): the field rendered with its payload joins (src/payload) */
static void text_field3(const char *name, const unsigned char *t, size_t n, const am_text_ref *r,
                        const pl_payload *p, const ty_payload *y) {
    printf(",\"%s\":", name);
    if (!r->count) {
        printf("null");
        return;
    }
    size_t len = cik_ty_render(t, n, r, p, y, NULL, 0);
    char *buf = malloc(len + 1);
    if (!buf) {
        printf("null");
        return;
    }
    cik_ty_render(t, n, r, p, y, buf, len);
    json_str(buf, len);
    free(buf);
}

/* the joins of a field: [left, right, reason, by, kept, dropped] each */
static void payload_field(const char *name, const pl_payload *p, const pl_provenance *v,
                          const ty_payload *y, int first) {
    printf("%s\"%s\":{\"class\":\"%s\",\"breaks\":%u,\"lexicon\":%s,\"joins\":[", first ? "" : ",",
           name, cik_pl_class_name(p->cls), p->breaks, p->lexicon ? "true" : "false");
    for (uint32_t k = 0; k < p->n; k++)
        printf("%s[%llu,%llu,\"%s\",\"%s\",%u,%u]", k ? "," : "", (unsigned long long)p->j[k].left,
               (unsigned long long)p->j[k].right, cik_pl_reason_name(p->j[k].reason),
               p->j[k].by == PL_BY_LEXICON ? "lexicon" : "characters", p->j[k].kept,
               p->j[k].dropped);
    printf("]%s", p->overflow ? ",\"overflow\":true" : "");
    if (v->n) { /* the repair's inserted spaces in the field's envelope (A2c.6 § 3 A7) */
        printf(",\"inserted\":[");
        for (uint32_t k = 0; k < v->n && k < PL_INS_MAX; k++)
            printf("%s[%llu,\"%s\",%s]", k ? "," : "", (unsigned long long)v->i[k].at,
                   cik_pl_ins_class_name(v->i[k].cls), v->i[k].safe ? "true" : "false");
        printf("]%s", v->overflow ? ",\"inserted_overflow\":true" : "");
    }
    if (y->n || y->overflow) { /* A3 phase 0: script sites (src/payload/typography.h) */
        printf(",\"typography\":\"%s\",\"scripts\":[", TY_TABLE);
        for (uint32_t k = 0; k < y->n; k++)
            printf("%s[%llu,%llu,\"%s\",\"%s\"]", k ? "," : "", (unsigned long long)y->s[k].at,
                   (unsigned long long)y->s[k].right, cik_ty_kind_name(y->s[k].kind),
                   cik_ty_entry(y->s[k].entry));
        printf("]%s", y->overflow ? ",\"scripts_overflow\":true" : "");
    }
    putchar('}');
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

static int unhex(const char *h, uint8_t out[32]) {
    if (strlen(h) != 64)
        return 0;
    for (unsigned i = 0; i < 32; i++) {
        unsigned v;
        if (sscanf(h + 2 * i, "%2x", &v) != 1)
            return 0;
        out[i] = (uint8_t)v;
    }
    return 1;
}

/* a digest in hex, or "-" for none (all zeros) */
static int unhex_opt(const char *h, uint8_t out[32]) {
    if (!strcmp(h, "-")) {
        memset(out, 0, 32);
        return 1;
    }
    return unhex(h, out);
}

/* A version-2 witness line (A2c.5 stage 3; tools/identity_witness.py --v2):
 *   W2 TEXT SPAN_BEGIN SPAN_END GROUP MEMBER INSTRUMENT OWN_EVIDENCE OWN_REF DATE_AGREES
 *      INDEX ISSUE PARTITION REGION_START REGION_END N
 *      [KEY EVIDENCE ISSUE PARTITION REF]×N RECORD
 * (digests in hex, "-" for none; EVIDENCE q_evidence numbers; ISSUE "-" for none) */
static int parse_w2(const char *line, q_witness *x) {
    char th[80], orh[80], ih[80], iss[Q_ISSUE_MAX], ph[80], rh[80];
    unsigned long long sb, se, rs, re;
    unsigned grp, mem, oev, date, nt;
    int used = 0;
    if (sscanf(line, "W2 %79s %llu %llu %u %u %39s %u %79s %u %79s %15s %79s %llu %llu %u%n", th,
               &sb, &se, &grp, &mem, x->instrument, &oev, orh, &date, ih, iss, ph, &rs, &re, &nt,
               &used) != 15 ||
        nt > Q_TARGETS_MAX)
        return 0;
    const char *q = line + used;
    for (unsigned k = 0; k < nt; k++) {
        unsigned ev;
        char tis[Q_ISSUE_MAX], tph[80], trh[80];
        int u2 = 0;
        q_witness_target *t = &x->targets[k];
        if (sscanf(q, " %39s %u %15s %79s %79s%n", t->key, &ev, tis, tph, trh, &u2) != 5 ||
            !unhex_opt(tph, t->partition) || !unhex_opt(trh, t->ref))
            return 0;
        t->evidence = (uint8_t)ev;
        snprintf(t->issue, sizeof t->issue, "%s", strcmp(tis, "-") ? tis : "");
        q += u2;
    }
    if (sscanf(q, " %79s", rh) != 1 || !unhex(th, x->text) || !unhex_opt(orh, x->own_ref) ||
        !unhex(ih, x->index) || !unhex_opt(ph, x->partition) || !unhex(rh, x->record))
        return 0;
    x->version = 2;
    x->span_begin = sb;
    x->span_end = se;
    x->group = grp;
    x->member = mem;
    x->own_evidence = (uint8_t)oev;
    x->own_date_agrees = date != 0;
    snprintf(x->issue, sizeof x->issue, "%s", strcmp(iss, "-") ? iss : "");
    x->region_start = rs;
    x->region_end = re;
    x->ntargets = nt;
    return 1;
}

/* the expected partition digests of the issues (--partitions FILE: "ISSUE sha256:HEX" lines),
 * sorted by issue */
typedef struct {
    char issue[Q_ISSUE_MAX];
    uint8_t digest[32];
} issue_digest;

static issue_digest *expected_parts;
static size_t n_expected_parts;

static int cmp_issue(const void *a, const void *b) {
    return strcmp(((const issue_digest *)a)->issue, ((const issue_digest *)b)->issue);
}

static int load_partitions(const char *path) {
    FILE *g = fopen(path, "r");
    if (!g)
        return 0;
    size_t cap = 4096;
    expected_parts = calloc(cap, sizeof *expected_parts);
    char line[256], iss[64], hex[128];
    while (expected_parts && fgets(line, sizeof line, g)) {
        if (sscanf(line, "%63s %127s", iss, hex) != 2 || strlen(iss) >= Q_ISSUE_MAX)
            continue;
        const char *h = strncmp(hex, "sha256:", 7) ? hex : hex + 7;
        if (n_expected_parts == cap) {
            issue_digest *u = realloc(expected_parts, 2 * cap * sizeof *u);
            if (!u)
                break;
            expected_parts = u;
            cap *= 2;
        }
        issue_digest *d = &expected_parts[n_expected_parts];
        snprintf(d->issue, sizeof d->issue, "%s", iss);
        if (unhex(h, d->digest))
            n_expected_parts++;
    }
    fclose(g);
    if (expected_parts)
        qsort(expected_parts, n_expected_parts, sizeof *expected_parts, cmp_issue);
    return expected_parts != NULL;
}

static bool issue_partition(void *ctx, const char *issue, uint8_t out[32]) {
    (void)ctx;
    issue_digest key;
    snprintf(key.issue, sizeof key.issue, "%s", issue);
    if (!n_expected_parts)
        return false;
    const issue_digest *d =
        bsearch(&key, expected_parts, n_expected_parts, sizeof *expected_parts, cmp_issue);
    if (!d)
        return false;
    memcpy(out, d->digest, 32);
    return true;
}

/* the witnesses of one instrument's records */
static q_witness *load_witnesses(const char *path, size_t *n) {
    FILE *g = fopen(path, "r");
    *n = 0;
    if (!g)
        return NULL;
    size_t cap = 64;
    q_witness *w = calloc(cap, sizeof *w);
    char line[4096];
    while (w && fgets(line, sizeof line, g)) {
        if (line[0] != 'W')
            continue;
        if (*n == cap) {
            q_witness *u = realloc(w, 2 * cap * sizeof *w);
            if (!u)
                break;
            w = u;
            cap *= 2;
        }
        q_witness *x = &w[*n];
        memset(x, 0, sizeof *x);
        if (!strncmp(line, "W2 ", 3)) {
            if (parse_w2(line, x))
                (*n)++;
            continue;
        }
        x->version = 1;
        char th[80], ih[80], rh[80];
        unsigned long long sb, se;
        unsigned grp, mem, own, date, nt;
        int used = 0;
        if (sscanf(line, "W %79s %llu %llu %u %u %39s %u %u %79s %u%n", th, &sb, &se, &grp, &mem,
                   x->instrument, &own, &date, ih, &nt, &used) != 10 ||
            nt > Q_TARGETS_MAX)
            continue;
        const char *q = line + used;
        int ok = 1;
        for (unsigned k = 0; k < nt && ok; k++) {
            unsigned st;
            int u2 = 0;
            ok = sscanf(q, " %39s %u%n", x->targets[k].key, &st, &u2) == 2;
            x->targets[k].status = (uint8_t)st;
            q += u2;
        }
        if (!ok || sscanf(q, " %79s", rh) != 1 || !unhex(th, x->text) || !unhex(ih, x->index) ||
            !unhex(rh, x->record))
            continue;
        x->span_begin = sb;
        x->span_end = se;
        x->group = grp;
        x->member = mem;
        x->own = (uint8_t)own;
        x->own_date_agrees = date != 0;
        x->ntargets = nt;
        (*n)++;
    }
    fclose(g);
    return w;
}

/* every evidence span of e, mapped back to the issue, lies in the owner's region [rs, re) */
static bool span_owned(const cik_ing_view *v, am_span sp, size_t rs, size_t re) {
    if (sp.end <= sp.begin)
        return true; /* {0, 0}: no evidence */
    size_t b = cik_ing_view_source(v, (size_t)sp.begin, false);
    size_t e = cik_ing_view_source(v, (size_t)sp.end, true);
    return b >= rs && e <= re && b <= e;
}

static bool text_owned(const cik_ing_view *v, const am_text_ref *r, size_t rs, size_t re) {
    for (uint32_t k = 0; k < r->count && k < AM_SPANS_MAX; k++)
        if (!span_owned(v, r->spans[k], rs, re))
            return false;
    for (uint32_t k = 0; k < r->excluded_count && k < AM_SPANS_MAX; k++)
        if (!span_owned(v, r->excluded[k], rs, re))
            return false;
    return true;
}

static bool owned(const cik_ing_view *v, const am_edit *e, size_t rs, size_t re) {
    if (!span_owned(v, e->carrier_span, rs, re) || !span_owned(v, e->opening_words, rs, re) ||
        !span_owned(v, e->commences.clause, rs, re) || !span_owned(v, e->executes.clause, rs, re))
        return false;
    for (uint32_t k = 0; k < e->target_count && k < AM_TARGETS_MAX; k++)
        if (!span_owned(v, e->targets[k].ev, rs, re) ||
            !span_owned(v, e->targets[k].scope_ev, rs, re))
            return false;
    return text_owned(v, &e->old_text, rs, re) && text_owned(v, &e->new_text, rs, re) &&
           text_owned(v, &e->opening, rs, re) && text_owned(v, &e->closing, rs, re) &&
           text_owned(v, &e->stated_result, rs, re);
}

/* the repair map's inserted spaces as byte offsets of the issue text t[0..n) (--repair) */
static uint64_t *load_repair(const char *path, const unsigned char *t, size_t n, size_t *count,
                             uint8_t digest[32]) {
    *count = 0;
    FILE *f = fopen(path, "rb");
    if (!f)
        return NULL;
    size_t cap = 1 << 16, len = 0, got;
    char *j = malloc(cap + 1);
    while (j && (got = fread(j + len, 1, cap - len, f)) > 0) {
        len += got;
        if (len == cap) {
            char *u = realloc(j, cap * 2 + 1);
            if (!u) {
                free(j);
                j = NULL;
                break;
            }
            j = u;
            cap *= 2;
        }
    }
    fclose(f);
    if (!j)
        return NULL;
    j[len] = '\0';
    cik_sha256 s;
    cik_sha256_init(&s);
    cik_sha256_update(&s, j, len);
    cik_sha256_final(&s, digest);
    /* the repaired text's digest must be the issue text's */
    uint8_t want[32], have[32];
    const char *h = strstr(j, "\"repaired_sha256\"");
    char hex[65];
    if (!h || sscanf(h, "\"repaired_sha256\" : \"%64[0-9a-f]\"", hex) != 1) {
        free(j);
        return NULL;
    }
    cik_sha256_init(&s);
    cik_sha256_update(&s, t, n);
    cik_sha256_final(&s, have);
    if (!unhex(hex, want) || memcmp(want, have, 32)) {
        fprintf(stderr, "amend-dump: %s is not the repair map of this issue text\n", path);
        free(j);
        return NULL;
    }
    const char *a = strstr(j, "\"inserted_spaces_at\"");
    a = a ? strchr(a, '[') : NULL;
    if (!a) {
        free(j);
        return NULL;
    }
    size_t m = 0;
    for (const char *p = a; *p && *p != ']'; p++)
        m += *p == ',';
    uint64_t *out = malloc((m + 1) * sizeof *out);
    if (!out) {
        free(j);
        return NULL;
    }
    /* the k-th insertion is character ins[k] + k of the repaired text */
    size_t k = 0, b = 0, c = 0;
    const char *p = a + 1;
    for (;;) {
        while (*p == ' ' || *p == '\n')
            p++;
        if (*p == ']')
            break;
        char *end = NULL;
        unsigned long long v = strtoull(p, &end, 10);
        if (end == p || k > m) {
            free(out);
            free(j);
            return NULL;
        }
        unsigned long long want_c = v + k;
        while (c < want_c && b < n) {
            b++;
            while (b < n && (t[b] & 0xC0) == 0x80)
                b++;
            c++;
        }
        if (c != want_c || b >= n || t[b] != ' ') {
            fprintf(stderr, "amend-dump: %s: insertion %zu is no space of the issue text\n", path,
                    k);
            free(out);
            free(j);
            return NULL;
        }
        out[k++] = b;
        p = end;
        while (*p == ' ' || *p == '\n')
            p++;
        if (*p == ',')
            p++;
    }
    free(j);
    *count = k;
    return out;
}

int main(int argc, char **argv) {
    long source = -1; /* -1: none given */
    long region = -1; /* -1: FILE is the instrument's text */
    bool baseline = false;
    const char *partitions = NULL, *lexicon_path = NULL, *repair_path = NULL;
    int policy = 2;
    for (;;) {
        if (argc > 1 && !strcmp(argv[1], "--baseline")) {
            baseline = true;
            argv += 1;
            argc -= 1;
            continue;
        }
        if (argc > 2 && !strcmp(argv[1], "--lexicon")) {
            lexicon_path = argv[2];
            argv += 2;
            argc -= 2;
            continue;
        }
        if (argc > 2 && !strcmp(argv[1], "--repair")) {
            repair_path = argv[2];
            argv += 2;
            argc -= 2;
            continue;
        }
        if (argc > 2 && !strcmp(argv[1], "--policy")) {
            policy = atoi(argv[2]);
            argv += 2;
            argc -= 2;
            continue;
        }
        if (argc > 2 && !strcmp(argv[1], "--partitions")) {
            partitions = argv[2];
            argv += 2;
            argc -= 2;
            continue;
        }
        if (!(argc > 2 && (!strcmp(argv[1], "--source") || !strcmp(argv[1], "--region"))))
            break;
        char *end = NULL;
        long v = strtol(argv[2], &end, 0);
        if (!end || *end || v < 0 || v > 0xFFFFFF) {
            fprintf(stderr, "amend-dump: %s takes a number\n", argv[1]);
            return 2;
        }
        if (!strcmp(argv[1], "--source"))
            source = v;
        else
            region = v;
        argv += 2;
        argc -= 2;
    }
    /* the mode is explicit (A2c.5 stage 3): policy 2 on a region's view, or the baseline */
    if ((argc != 4 && argc != 6) || baseline == (region >= 0) || (baseline && partitions) ||
        (policy != 2 && policy != 3) || ((lexicon_path || repair_path) && policy != 3)) {
        fprintf(stderr,
                "usage: amend-dump --region R [--policy 2|3] [--lexicon FILE] [--repair FILE] "
                "[--source N] "
                "[--partitions FILE] KEY DATE ISSUE [WITNESSES INDEX_DIGEST]\n"
                "       amend-dump --baseline [--source N] KEY DATE FILE "
                "[WITNESSES INDEX_DIGEST]\n");
        return 2;
    }
    if (partitions && !load_partitions(partitions)) {
        fprintf(stderr, "amend-dump: cannot read %s\n", partitions);
        return 2;
    }
    size_t nw = 0;
    q_witness *wit = NULL;
    uint8_t index_digest[32];
    if (argc == 6) {
        wit = load_witnesses(argv[4], &nw);
        if (!unhex(argv[5], index_digest)) {
            fprintf(stderr, "amend-dump: INDEX_DIGEST is not a SHA-256 in hex\n");
            return 2;
        }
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
    /* --region: the region's view, and its source conditions from the partition */
    cik_ing_view *view = NULL;
    cik_context *vctx = NULL;
    pl_repairs repairs;
    memset(&repairs, 0, sizeof repairs);
    uint64_t *rep_issue = NULL, *rep_view = NULL;
    size_t rep_n = 0;
    if (repair_path) {
        rep_issue = load_repair(repair_path, t, n, &rep_n, repairs.digest);
        if (!rep_issue) {
            fprintf(stderr, "amend-dump: cannot read the repair map %s\n", repair_path);
            return 2;
        }
    }
    uint8_t own_partition[32];
    size_t r_start = 0, r_end = 0;
    if (region >= 0) {
        cik_options vo = CIK_OPTIONS_INIT;
        cik_ing_partition *part = NULL;
        if (cik_context_create(&vo, &vctx) ||
            cik_ing_partition_build(vctx, (const char *)t, n, 0, &part)) {
            fprintf(stderr, "amend-dump: %s\n", cik_last_error());
            return 1;
        }
        if ((size_t)region >= part->count || part->regions[region].cls != ING_INSTRUMENT ||
            strcmp(part->regions[region].key, argv[1])) {
            fprintf(stderr, "amend-dump: region %ld of %s is not the established instrument %s\n",
                    region, argv[3], argv[1]);
            return 1;
        }
        const ing_region *g = &part->regions[region];
        r_start = g->start;
        r_end = g->end;
        if (!unhex(part->digest + 7, own_partition)) {
            fprintf(stderr, "amend-dump: partition digest\n");
            return 1;
        }
        uint32_t src = source < 0 ? 0 : (uint32_t)source;
        if ((region > 0 && part->regions[region - 1].cls == ING_UNRESOLVED) ||
            ((size_t)region + 1 < part->count && part->regions[region + 1].cls == ING_UNRESOLVED))
            src |= Q_SRC_UNRESOLVED;
        const char *base = strrchr(argv[3], '/');
        int year = atoi(base ? base + 1 : argv[3]);
        if (cik_ing_view_make(vctx, (const char *)t, n, r_start, r_end, year, 0, &view)) {
            fprintf(stderr, "amend-dump: %s\n", cik_last_error());
            return 1;
        }
        if (view->garbled)
            src |= Q_SRC_GARBLED;
        if (repair_path) {
            rep_view = malloc((rep_n + 1) * sizeof *rep_view);
            if (!rep_view || cik_pl_repairs_view(view, rep_issue, rep_n, rep_view, &repairs.n)) {
                fprintf(stderr, "amend-dump: %s: %s\n", repair_path, cik_last_error());
                return 2;
            }
            repairs.at = rep_view;
        }
        source = (long)src;
        free(t);
        n = view->length;
        t = malloc(n + 1);
        if (!t)
            return 1;
        memcpy(t, view->text, n + 1);
        cik_ing_free(part);
    }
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
    uint8_t text_digest[32];
    cik_q_text_digest(t, n, text_digest);
    /* policy 3 (A2c.6): every record's payload evidence, its instruction and cik-record/3,
     * then instruction atomicity over the instrument's verdicts */
    if (policy == 3 && !view) {
        fprintf(stderr, "amend-dump: --policy 3 needs --region\n");
        return 2;
    }
    pl_lexicon lex;
    memset(&lex, 0, sizeof lex);
    if (lexicon_path) {
        FILE *lf = fopen(lexicon_path, "rb");
        unsigned char *lb = NULL;
        long ln = -1;
        if (lf && !fseek(lf, 0, SEEK_END) && (ln = ftell(lf)) > 0 && !fseek(lf, 0, SEEK_SET) &&
            (lb = malloc((size_t)ln)) && fread(lb, 1, (size_t)ln, lf) == (size_t)ln) {
            if (cik_pl_lexicon_load(&a, lb, (size_t)ln, &lex)) {
                fprintf(stderr, "amend-dump: %s: %s\n", lexicon_path, cik_last_error());
                return 2;
            }
        } else {
            fprintf(stderr, "amend-dump: cannot read %s\n", lexicon_path);
            return 2;
        }
        free(lb);
        fclose(lf);
    }
    const pl_lexicon *lx = lexicon_path ? &lex : NULL;
    uint32_t *inst3 = NULL;
    q_payloads *pay3 = NULL;
    ty_payload(*ty3)[4] = NULL;
    q_verdict *v3 = NULL;
    q_ids *ids3 = NULL;
    uint32_t *src3 = NULL;
    sem_reading *sem3 = NULL;
    vf_chain *chain3 = NULL;
    inv_match *im3 = NULL;
    uint32_t *dep3 = NULL;
    uint32_t *why3 = NULL, *nob3 = NULL;
    inv_instrument acct;
    memset(&acct, 0, sizeof acct);
    if (policy == 3 && ed.n) {
        sem3 = calloc(ed.n, sizeof *sem3);
        chain3 = calloc(1, sizeof *chain3);
        if (!sem3 || !chain3)
            return 1;
        inst3 = calloc(ed.n, sizeof *inst3);
        pay3 = calloc(ed.n, sizeof *pay3);
        ty3 = calloc(ed.n, sizeof *ty3);
        v3 = calloc(ed.n, sizeof *v3);
        ids3 = calloc(ed.n, sizeof *ids3);
        src3 = calloc(ed.n, sizeof *src3);
        if (!inst3 || !pay3 || !ty3 || !v3 || !ids3 || !src3)
            return 1;
        im3 = calloc(ed.n, sizeof *im3);
        dep3 = malloc(ed.n * sizeof *dep3);
        if (!dep3)
            return 1;
        for (size_t i = 0; i < ed.n; i++)
            dep3[i] = UINT32_MAX;
        why3 = calloc(ed.n, sizeof *why3);
        nob3 = calloc(ed.n, sizeof *nob3);
        inv_scratch *isc = calloc(1, sizeof *isc);
        inv_reading *ird = calloc(1, sizeof *ird);
        const am_edit **grp = calloc(ed.n, sizeof *grp);
        if (!im3 || !why3 || !nob3 || !isc || !ird || !grp)
            return 1;
        cik_q_instructions(&ed, inst3);
        /* the independent inventory of every instruction, and the correspondence of its
         * obligations with its records' targets */
        for (size_t i = 0; i < ed.n; i++) {
            if (inst3[i] != i)
                continue;
            size_t m = 0;
            for (size_t j = i; j < ed.n; j++)
                if (inst3[j] == i)
                    grp[m++] = &ed.e[j];
            const am_edit *fe = &ed.e[i];
            cik_inv_read(t, n, (size_t)fe->carrier_span.begin, (size_t)fe->carrier_span.end,
                         (size_t)fe->opening_words.begin, (size_t)fe->opening_words.end, isc, ird);
            inv_match mm;
            cik_inv_match(ird, grp, m, &mm);
            /* cross-carrier dependencies: another instruction's record under a unit this one
             * renumbers, in the same target instrument */
            for (uint32_t k = 0; k < ird->n; k++) {
                if (ird->o[k].op != INV_RENUMBER || !fe->target_count)
                    continue;
                size_t kl = strcspn(fe->targets[0].from, " ");
                for (size_t j = 0; j < ed.n; j++) {
                    const am_edit *g = &ed.e[j];
                    if (inst3[j] == i || dep3[j] != UINT32_MAX || !g->target_count ||
                        strncmp(g->targets[0].from, fe->targets[0].from, kl) ||
                        (g->targets[0].from[kl] != ' ' && g->targets[0].from[kl] != '\0'))
                        continue;
                    for (uint32_t u = 0; u < g->target_count && dep3[j] == UINT32_MAX; u++)
                        if (cik_inv_depends(&ird->o[k], &g->targets[u]))
                            dep3[j] = (uint32_t)i;
                }
            }
            if (getenv("CIK_INV_DEBUG")) { /* the obligations, for development */
                fprintf(stderr, "instruction %s: why %u result %u missing %u surplus %u\n",
                        fe->carrier, ird->why, mm.result, mm.missing, mm.surplus);
                for (uint32_t k = 0; k < ird->n; k++) {
                    const inv_obligation *ob = &ird->o[k];
                    fprintf(stderr, "  op %u%s path", ob->op, ob->instrument ? " instrument" : "");
                    for (unsigned q = 0; q < ob->path.n; q++)
                        fprintf(stderr, " %u:%s%s%s", ob->path.s[q].kind, ob->path.s[q].lo,
                                ob->path.s[q].hi[0] ? "-" : "", ob->path.s[q].hi);
                    fprintf(stderr, " unit %s old %.30s new %.30s\n", ob->unit.label,
                            ob->old_e > ob->old_b ? (const char *)t + ob->old_b : "",
                            ob->new_e > ob->new_b ? (const char *)t + ob->new_b : "");
                }
                for (size_t g = 0; g < m; g++)
                    fprintf(stderr, "  record %u %s\n", grp[g]->operation, grp[g]->targets[0].from);
            }
            for (size_t j = i; j < ed.n; j++)
                if (inst3[j] == i) {
                    im3[j] = mm;
                    why3[j] = ird->why;
                    nob3[j] = ird->n;
                }
        }
        free(isc);
        free(ird);
        free((void *)grp);
        for (size_t i = 0; i < ed.n; i++) {
            const am_edit *e = &ed.e[i];
            cik_q_payloads(t, n, e, lx, repair_path ? &repairs : NULL, &pay3[i]);
            cik_q_ids(t, n, &ed, i, argv[1], text_digest, &ids3[i]);
            cik_q_ids3(&ed, i, inst3, &pay3[i], lx, &ids3[i]);
            /* A3 phase 0: the script sites of the four fields, bound into the record */
            const am_text_ref *tf[4] = {&e->old_text, &e->new_text, &e->opening, &e->closing};
            bool ty_ambiguous = false;
            for (unsigned k = 0; k < 4; k++) {
                cik_ty_read(t, n, tf[k], &ty3[i][k]);
                ty_ambiguous |= ty3[i][k].ambiguous;
            }
            cik_ty_bind(ty3[i], ids3[i].record);
            const q_witness *w = NULL;
            for (size_t k = 0; k < nw && !w; k++)
                if (!memcmp(wit[k].text, ids3[i].text, 32) &&
                    wit[k].span_begin == ids3[i].span_begin &&
                    wit[k].span_end == ids3[i].span_end && wit[k].group == ids3[i].group &&
                    wit[k].member == ids3[i].member)
                    w = &wit[k];
            uint32_t rsrc = source < 0 ? 0 : (uint32_t)source;
            if (!owned(view, e, r_start, r_end))
                rsrc |= Q_SRC_OWNER;
            src3[i] = rsrc;
            q_expect x = {argc == 6 ? index_digest : NULL,
                          own_partition,
                          r_start,
                          r_end,
                          issue_partition,
                          NULL,
                          NULL,
                          NULL};
            cik_sem_check(t, n, e, chain3, &sem3[i]);
            uint32_t integ = cik_q_payload_pre(&pay3[i]);
            if (ty_ambiguous)
                integ |= Q_PRE_PAYLOAD_JOIN; /* a script the table and the marks do not settle */
            if (sem3[i].bits & SEM_DISAGREE)
                integ |= Q_PRE_SEMANTICS;
            if (im3[i].result & INV_MISSING)
                integ |= Q_PRE_INV_MISSING;
            if (im3[i].result & INV_SURPLUS)
                integ |= Q_PRE_INV_SURPLUS;
            if (im3[i].result & INV_UNRESOLVED)
                integ |= Q_PRE_INV_UNRESOLVED;
            v3[i] = cik_q_qualify3(e, argv[1], &ids3[i], w, &x, rsrc, integ);
        }
        cik_q_close(v3, inst3, dep3, ed.n);
    }
    if (policy == 3) { /* instrument completeness, records or none */
        cover_ed = &ed;
        cik_inv_instrument(t, n, covered, NULL, &acct);
    }
    for (size_t i = 0; i < ed.n; i++) {
        const am_edit *e = &ed.e[i];
        q_ids ids;
        cik_q_ids(t, n, &ed, i, argv[1], text_digest, &ids);
        const q_witness *w = NULL;
        for (size_t k = 0; k < nw && !w; k++)
            if (!memcmp(wit[k].text, ids.text, 32) && wit[k].span_begin == ids.span_begin &&
                wit[k].span_end == ids.span_end && wit[k].group == ids.group &&
                wit[k].member == ids.member)
                w = &wit[k];
        uint32_t rsrc = source < 0 ? 0 : (uint32_t)source;
        size_t is0 = 0, is1 = 0;
        if (view) {
            if (!owned(view, e, r_start, r_end))
                rsrc |= Q_SRC_OWNER;
            is0 = cik_ing_view_source(view, (size_t)e->carrier_span.begin, false);
            is1 = cik_ing_view_source(view, (size_t)e->carrier_span.end, true);
        }
        q_verdict qv;
        if (policy == 3) {
            ids = ids3[i];
            rsrc = src3[i];
            qv = v3[i];
        } else if (view) {
            q_expect x = {argc == 6 ? index_digest : NULL,
                          own_partition,
                          r_start,
                          r_end,
                          issue_partition,
                          NULL,
                          NULL,
                          NULL};
            qv = cik_q_qualify2(e, argv[1], &ids, w, &x, rsrc);
        } else
            qv = cik_q_qualify(e, argv[1], &ids, w, argc == 6 ? index_digest : NULL, rsrc);
        char th[65], rh[65];
        cik_sha256_hex(ids.text, th);
        cik_sha256_hex(ids.record, rh);
        printf("{\"ids\":{\"text\":\"%s\",\"span\":[%llu,%llu],\"group\":%u,\"member\":%u,"
               "\"record\":\"%s\"}",
               th, (unsigned long long)ids.span_begin, (unsigned long long)ids.span_end, ids.group,
               ids.member, rh);
        printf(",\"qualification\":{\"level\":\"%s\",\"reasons\":%u", cik_q_level_string(qv.level),
               qv.reasons);
        if (view)
            printf(",\"all\":%u,\"policy\":\"%s\"", qv.all,
                   policy == 3 ? CIK_Q_POLICY3 : CIK_Q_POLICY);
        putchar('}');
        if (source < 0)
            printf(",\"source\":\"baseline\"");
        else
            printf(",\"source\":%u", rsrc);
        if (view)
            printf(",\"issue_span\":[%zu,%zu]", is0, is1);
        printf(",\"group_incomplete\":%s", e->group_incomplete ? "true" : "false");
        if (policy == 3) {
            /* the instruction (its first record) and the payload evidence of every field */
            printf(",\"instruction\":%u,\"payload\":{", inst3[i]);
            static const char *const fields[] = {"old_text", "new_text", "opening", "closing"};
            for (unsigned k = 0, first = 1; k < 4; k++)
                if ((k == 0 && e->old_text.count) || (k == 1 && e->new_text.count) ||
                    (k == 2 && e->opening.count) || (k == 3 && e->closing.count)) {
                    payload_field(fields[k], &pay3[i].field[k], &pay3[i].prov[k], &ty3[i][k],
                                  first);
                    first = 0;
                }
            putchar('}');
            /* the independent operation reading (src/integrity) */
            static const char *const kinds[] = {"",          "book",    "part",    "chapter",
                                                "subtitle",  "section", "article", "annex",
                                                "paragraph", "point"};
            const sem_reading *r = &sem3[i];
            printf(",\"semantics\":{\"bits\":%u,\"verbs\":%u,\"words\":%u,\"lead\":", r->bits,
                   r->verbs, r->scope_words);
            if (r->lead.kind && r->lead.kind < CA_KINDS)
                printf("{\"kind\":\"%s\",\"label\":\"%s\"}", kinds[r->lead.kind], r->lead.label);
            else
                printf(r->lead.heading ? "\"heading\"" : "null");
            printf(",\"clause\":[%llu,%llu]}", (unsigned long long)r->clause_begin,
                   (unsigned long long)r->clause_end);
            printf(",\"inventory\":{\"result\":%u,\"missing\":%u,\"surplus\":%u,\"why\":%u,"
                   "\"obligations\":%u}",
                   im3[i].result, im3[i].missing, im3[i].surplus, why3[i], nob3[i]);
            if (cik_q_payload_lexicon(&pay3[i])) {
                char lh[65];
                cik_sha256_hex(lex.digest, lh);
                printf(",\"lexicon\":\"sha256:%s\"", lh);
            }
            if (cik_q_payload_repaired(&pay3[i])) {
                char rh2[65];
                cik_sha256_hex(repairs.digest, rh2);
                printf(",\"repair\":{\"map\":\"sha256:%s\",\"policy\":\"%s\"}", rh2,
                       PL_REPAIR_POLICY);
            }
        }
        printf(",\"carrier\":");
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
        else if (e->target_count && e->targets[0].scope == AM_SCOPE_UNBOUND)
            printf(",\"scope\":\"unbound\"");
        /* A3 phase 0: how the scope words were bound (amend.h, am_bind), when any were read */
        if (e->target_count && e->targets[0].bind != AM_BIND_LEGACY)
            printf(",\"scope_binding\":\"%s\"", cik_am_bind_name(e->targets[0].bind));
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
        static const char *const vchecks[] = {"address", "carrier", "time", "instrument",
                                              "operation"};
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
        if (e->corrected & AM_CORR_CARRIER) {
            printf(",\"proposed_carrier\":");
            json_str(e->proposed_carrier, strlen(e->proposed_carrier));
        }
        if (e->corrected & AM_CORR_INSTRUMENT)
            printf(",\"proposed_instrument\":\"%s\"", e->proposed_instrument);
        if (e->corrected & AM_CORR_TIME)
            printf(",\"proposed_commences\":{\"date\":\"%s\",\"kind\":%u}",
                   e->proposed_commences.date, (unsigned)e->proposed_commences.kind);
        if (policy == 3) {
            text_field3("old_text", t, n, &e->old_text, &pay3[i].field[0], ty3[i] + 0);
            text_field3("new_text", t, n, &e->new_text, &pay3[i].field[1], ty3[i] + 1);
            text_field3("opening", t, n, &e->opening, &pay3[i].field[2], ty3[i] + 2);
            text_field3("closing", t, n, &e->closing, &pay3[i].field[3], ty3[i] + 3);
        } else {
            text_field("old_text", t, &e->old_text);
            text_field("new_text", t, &e->new_text);
            text_field("opening", t, &e->opening);
            text_field("closing", t, &e->closing);
        }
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
    /* policy 3: every amendment formula of the text accounted for (instrument completeness) */
    if (policy == 3)
        printf("{\"instrument_account\":{\"formulas\":%u,\"covered\":%u,\"own\":%u,"
               "\"uncovered\":%u,\"first_uncovered\":%llu}}\n",
               acct.formulas, acct.covered, acct.own, acct.uncovered,
               (unsigned long long)acct.first_uncovered);
    /* every uncovered formula: its byte in the view and in the issue
     * (tools/uncovered_accounting.py) */
    if (policy == 3)
        for (size_t i = 0; i < uncov_n; i++)
            if (!cik_inv_own(t, uncov_at[i]))
                printf("{\"uncovered_formula\":{\"pos\":%zu,\"issue_pos\":%zu}}\n", uncov_at[i],
                       view ? cik_ing_view_source(view, uncov_at[i], false) : 0);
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
    free(wit);
    free(rep_issue);
    free(rep_view);
    free(uncov_at);
    cik_ing_view_free(view);
    cik_context_free(vctx);
    return 0;
}
