/*
 * Development driver for the experimental reconstruction engine (src/apply, A3 Phase 2).
 *
 *   amend-apply --split FILE [--kind KIND]
 *       Splits a plain text into a unit tree (KIND act, the default, or section, paragraph,
 *       point, subtitle) and prints the base tree JSON ("cik-apply-base/1"): every unit with
 *       its address, kind, state ("awaiting"), own text, closing text, title and their byte
 *       spans, its ownership ("own": null when established, else the chain's top and number
 *       of possible owners), the named non-normative matter, and every list's end
 *       ("fragments": leaf, top, established owner or null, owners, evidence, the words in
 *       question). Every byte of FILE is accounted for exactly once, or the split is
 *       refused: exit 1 with the refusal and its byte offset.
 *
 *   amend-apply --base BASE.json --events EVENTS.jsonl --out DIR (--date YYYY-MM-DD)...
 *       [--dates FILE] [--payloads FILE]
 *       Applies the events effective by each date to the base and writes DIR/DATE.jsonl, one
 *       line per unit that exists or whose existence is uncertain:
 *       {"address","kind","state","determined","own_determined","existence_determined","partly",
 *        "wording_determined","in_force","in_force_determined","text","own_text",
 *        "title","blockers":[…],"history":[…],"resolved_by","context_unchecked":[…],
 *        "uncertain_descendants":[…]}
 *       "text" is the unit's full text (own words, live descendants, closing words) when it is
 *       determined ("determined": every descendant determined, or only possible owners of
 *       disputed words whose chain lies inside the unit, design § 11), else null; "partly"
 *       when the unit is determined and its full text is not (design § 6 rule 3). A base
 *       unit's "own" marks it a possible owner of disputed words (blocker "ownership").
 *       The three dimensions of a unit (A3 Phase 2.2) are reported separately: "state" its
 *       lifecycle (existence and entry into force, as before), "wording_determined" its text and
 *       title known, "in_force" the entry-into-force dimension of the lifecycle (not_enacted,
 *       not_yet, in_force, no_longer, never) and "in_force_determined" whether it is known (an
 *       unresolved commencement leaves the wording known and the entry into force not). The
 *       registered fields ("determined", "own_determined", "existence_determined", "text") keep
 *       their meaning.
 *       Each line also carries the unit's typed status (correction 7,
 *       docs/design/mt-p21-typed-uncertainty.md § 7):
 *       "status":{"existence","content","structure","time","completeness"}, each "known" or
 *       {"unknown":[blockers]} (completeness: the items' ids), and "conditional_on":[ids].
 *
 *       --typed       reads each held event's evidence (its blockers' "evidence": the record's
 *                     "verify" verdicts, "refusal" and reason names "all"; in mode C a blocker
 *                     code "payload_join" or "payload_head") and gives the engine its content-only
 *                     doubts (cik_ap_content_only). Without it every doubt is operation-level.
 *       --conditional FILE   completeness items, one JSON object per line: {"id", "from"}, the
 *                     date from which the item (a missing issue, an open item) could reach a unit.
 *       --payloads writes each REENACT and INSERT payload's split (its units and their parts,
 *       with each part's ownership, or its refusal) to FILE, one line per event.
 *       --layout FILE writes every occurrence check whose byte-exact and layout-equivalent
 *       counts differ (A3 Phase 2.3, formal/match): {"date","event","target","all","exact",
 *       "exact_positions","layout_positions","overlap","applies"}, one line per run date, event
 *       and target. A change made through a layout-equivalent match carries "layout":true.
 *       It also writes DATE.applied.json (the applied events, in order) and DATE.changes.jsonl:
 *       every change an applied operation made to a unit, with the operation's type
 *       {"address","event","op","type","date","from","to","text","title"} (provenance: a
 *       lifecycle change names a unit-level type, a text change the text type that made it).
 *
 *       It also writes DIR/engine-config.json, the run's configuration record ("cik-ap-config/1",
 *       docs/a3/mt-p23-cfg.md): {"version","date_context","line_evidence","events_with_lines",
 *       "status"}. Line evidence requires the date context: events with "payload_lines" on a
 *       build whose splitter does not apply the date context (an edited scratch copy) are refused
 *       before anything is written, exit status 3 ("configuration refused (lines-without-date)").
 *
 *   amend-apply --engine-config
 *       Prints this build's configuration: {"version","date_context","line_evidence_requires"};
 *       "date_context" is the probe's result (cik_ap_date_context_effective).
 *
 *   amend-apply --heads BASE.json
 *       Prints the sections each subtitle of the base heads, in the base's document order (the
 *       relation a subtitle compound is checked against), one JSON line per subtitle;
 *       tools/a3_heads_check.py compares it with a reference hierarchy.
 *
 *   amend-apply --members BASE.json
 *       Prints each top-level unit of the base (section or container) with the part, chapter and
 *       subtitle it lies in, by the base's document order (cik_ap_base_container, design § 13),
 *       one JSON line per unit; tools/a3_members_check.py compares it with a reference
 *       hierarchy.
 *
 * The event format (one JSON object per line):
 *   {"id", "instruction", "op": REENACT|INSERT|REPLACE_TEXT|REPEAL_TEXT|ANNUL_TEXT|REPEAL|ANNUL|
 *    REPLACE_TITLE|COMMENCE|UNKNOWN (one name per type, src/apply/apply.h), "pre_commencement",
 * "target": "§ 9 (2)" | {"from","to"}, or "targets": [...], "scope": {"kind":
 * whole|opening|closing|sentence|title, "n"}, "all_occurrences", "old", "new", "effective":
 * date|null, "promulgated", "instrument", "position": [carrier, operation], "certain", "blockers":
 * [...], "provenance", "context": {"opening", "closing"}, "anchor": address, "after": [instruction
 * | {"instruction", "rule", ...}] (A3 Phase 2.3: instructions this one must follow when both take
 * effect on its date, an established precedence; the order key is never one), "except": [address]
 * (a COMMENCE's exceptions), "payload_lines": {"bytes", "starts"} (a REENACT's or INSERT's
 * payload line starts in the gazette layout, A3 Phase 2.3), "force_only": bool (a COMMENCE of
 * unresolved date whose doubt is its date only, A3 Phase 2.2), "inventory": {"class":
 * amendment|transitional|reference|commencement| repeal|unclassified, "evidence": {"op", "target",
 * "payload", "time"}} (A3 Phase 2.2: cik_ap_inv_gate; a component is established when present and
 * not null)} An unknown op, scope kind or inventory class stops the run. A type that disagrees with
 * its scope or texts (a REPEAL or ANNUL with "old", a text type without it, a certain UNKNOWN) is
 * refused by the engine with the code "scope" and never applied. The act itself is the target ""
 * (or "*"). Instruments are ordered by their identifiers' bytes; an instruction's operations with
 * one effective date form one atomic group.
 *
 * Uses the library's internal headers; not installed.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#ifdef _WIN32
#include <direct.h>
#define MKDIR(p) _mkdir(p)
#else
#define MKDIR(p) mkdir((p), 0777)
#endif

#include "../src/apply/apply.h"

static void die(const char *fmt, const char *arg) {
    fprintf(stderr, "amend-apply: ");
    fprintf(stderr, fmt, arg);
    fprintf(stderr, "\n");
    exit(1);
}

static void *xmalloc(size_t n) {
    void *p = malloc(n ? n : 1);
    if (!p)
        die("%s", "out of memory");
    return p;
}

static char *read_file(const char *path, size_t *len) {
    FILE *f = fopen(path, "rb");
    if (!f)
        die("cannot read %s", path);
    size_t cap = 1 << 16, n = 0;
    char *b = xmalloc(cap);
    for (;;) {
        if (n == cap) {
            cap *= 2;
            char *q = realloc(b, cap);
            if (!q)
                die("%s", "out of memory");
            b = q;
        }
        size_t r = fread(b + n, 1, cap - n, f);
        if (r == 0)
            break;
        n += r;
    }
    fclose(f);
    *len = n;
    return b;
}

/* ---- a small JSON reader ----------------------------------------------------------------- */

typedef enum { J_NULL, J_BOOL, J_NUM, J_STR, J_ARR, J_OBJ } jtype;

typedef struct jv {
    jtype t;
    bool b;
    double num;
    char *s; /* J_STR: bytes (NUL-terminated; may hold NUL) */
    size_t sn;
    struct jv *items; /* J_ARR, J_OBJ (values) */
    char **keys;      /* J_OBJ */
    size_t n;
    const char *raw; /* the value's source text */
    size_t rawn;
} jv;

typedef struct {
    const char *p, *e;
    const char *err;
} jp;

static void ws(jp *x) {
    while (x->p < x->e && (*x->p == ' ' || *x->p == '\n' || *x->p == '\r' || *x->p == '\t'))
        x->p++;
}

static void put_utf8(char *o, size_t *n, unsigned long c) {
    if (c < 0x80)
        o[(*n)++] = (char)c;
    else if (c < 0x800) {
        o[(*n)++] = (char)(0xC0 | (c >> 6));
        o[(*n)++] = (char)(0x80 | (c & 0x3F));
    } else if (c < 0x10000) {
        o[(*n)++] = (char)(0xE0 | (c >> 12));
        o[(*n)++] = (char)(0x80 | ((c >> 6) & 0x3F));
        o[(*n)++] = (char)(0x80 | (c & 0x3F));
    } else {
        o[(*n)++] = (char)(0xF0 | (c >> 18));
        o[(*n)++] = (char)(0x80 | ((c >> 12) & 0x3F));
        o[(*n)++] = (char)(0x80 | ((c >> 6) & 0x3F));
        o[(*n)++] = (char)(0x80 | (c & 0x3F));
    }
}

static int hex4(const char *p, unsigned long *v) {
    *v = 0;
    for (int i = 0; i < 4; i++) {
        char c = p[i];
        int d = c >= '0' && c <= '9'   ? c - '0'
                : c >= 'a' && c <= 'f' ? c - 'a' + 10
                : c >= 'A' && c <= 'F' ? c - 'A' + 10
                                       : -1;
        if (d < 0)
            return 0;
        *v = *v * 16 + (unsigned long)d;
    }
    return 1;
}

static bool jstring(jp *x, char **out, size_t *on) {
    if (x->p >= x->e || *x->p != '"')
        return false;
    x->p++;
    char *o = xmalloc((size_t)(x->e - x->p) + 1);
    size_t n = 0;
    while (x->p < x->e && *x->p != '"') {
        char c = *x->p++;
        if (c != '\\') {
            o[n++] = c;
            continue;
        }
        if (x->p >= x->e)
            break;
        c = *x->p++;
        switch (c) {
        case 'n':
            o[n++] = '\n';
            break;
        case 't':
            o[n++] = '\t';
            break;
        case 'r':
            o[n++] = '\r';
            break;
        case 'b':
            o[n++] = '\b';
            break;
        case 'f':
            o[n++] = '\f';
            break;
        case 'u': {
            unsigned long v;
            if (x->e - x->p < 4 || !hex4(x->p, &v)) {
                free(o);
                return false;
            }
            x->p += 4;
            if (v >= 0xD800 && v < 0xDC00 && x->e - x->p >= 6 && x->p[0] == '\\' &&
                x->p[1] == 'u') {
                unsigned long w;
                if (hex4(x->p + 2, &w) && w >= 0xDC00 && w < 0xE000) {
                    v = 0x10000 + ((v - 0xD800) << 10) + (w - 0xDC00);
                    x->p += 6;
                }
            }
            put_utf8(o, &n, v);
            break;
        }
        default:
            o[n++] = c;
            break;
        }
    }
    if (x->p >= x->e) {
        free(o);
        return false;
    }
    x->p++;
    o[n] = '\0';
    *out = o;
    *on = n;
    return true;
}

static bool jvalue(jp *x, jv *v, int depth) {
    memset(v, 0, sizeof *v);
    ws(x);
    if (x->p >= x->e || depth > 64)
        return false;
    const char *start = x->p;
    char c = *x->p;
    if (c == '"') {
        v->t = J_STR;
        if (!jstring(x, &v->s, &v->sn))
            return false;
    } else if (c == '{' || c == '[') {
        bool obj = c == '{';
        v->t = obj ? J_OBJ : J_ARR;
        x->p++;
        size_t cap = 4;
        v->items = xmalloc(cap * sizeof *v->items);
        if (obj)
            v->keys = xmalloc(cap * sizeof *v->keys);
        ws(x);
        if (x->p < x->e && *x->p == (obj ? '}' : ']'))
            x->p++;
        else
            for (;;) {
                if (v->n == cap) {
                    cap *= 2;
                    v->items = realloc(v->items, cap * sizeof *v->items);
                    if (obj)
                        v->keys = realloc(v->keys, cap * sizeof *v->keys);
                    if (!v->items || (obj && !v->keys))
                        die("%s", "out of memory");
                }
                if (obj) {
                    ws(x);
                    size_t kn;
                    if (!jstring(x, &v->keys[v->n], &kn))
                        return false;
                    ws(x);
                    if (x->p >= x->e || *x->p != ':')
                        return false;
                    x->p++;
                }
                if (!jvalue(x, &v->items[v->n], depth + 1))
                    return false;
                v->n++;
                ws(x);
                if (x->p < x->e && *x->p == ',') {
                    x->p++;
                    continue;
                }
                if (x->p < x->e && *x->p == (obj ? '}' : ']')) {
                    x->p++;
                    break;
                }
                return false;
            }
    } else if (!strncmp(x->p, "true", 4) && x->e - x->p >= 4) {
        v->t = J_BOOL;
        v->b = true;
        x->p += 4;
    } else if (!strncmp(x->p, "false", 5) && x->e - x->p >= 5) {
        v->t = J_BOOL;
        x->p += 5;
    } else if (!strncmp(x->p, "null", 4) && x->e - x->p >= 4) {
        v->t = J_NULL;
        x->p += 4;
    } else {
        char *end;
        char tmp[64];
        size_t k = 0;
        while (x->p + k < x->e && k < 63 && strchr("+-0123456789.eE", x->p[k]))
            k++;
        if (k == 0)
            return false;
        memcpy(tmp, x->p, k);
        tmp[k] = '\0';
        v->t = J_NUM;
        v->num = strtod(tmp, &end);
        x->p += k;
    }
    v->raw = start;
    v->rawn = (size_t)(x->p - start);
    return true;
}

static void jfree(jv *v) {
    free(v->s);
    for (size_t i = 0; i < v->n; i++) {
        jfree(&v->items[i]);
        if (v->keys)
            free(v->keys[i]);
    }
    free(v->items);
    free(v->keys);
}

static const jv *jget(const jv *o, const char *k) {
    if (!o || o->t != J_OBJ)
        return NULL;
    for (size_t i = 0; i < o->n; i++)
        if (!strcmp(o->keys[i], k))
            return &o->items[i];
    return NULL;
}

static const char *jstr(const jv *o, const char *k) {
    const jv *v = jget(o, k);
    return v && v->t == J_STR ? v->s : NULL;
}

static bool jbool(const jv *o, const char *k, bool def) {
    const jv *v = jget(o, k);
    return v && v->t == J_BOOL ? v->b : def;
}

/* ---- JSON output ------------------------------------------------------------------------- */

static void out_str(FILE *f, const char *s, size_t n) {
    fputc('"', f);
    for (size_t i = 0; i < n; i++) {
        unsigned char c = (unsigned char)s[i];
        if (c == '"' || c == '\\')
            fprintf(f, "\\%c", c);
        else if (c == '\n')
            fputs("\\n", f);
        else if (c == '\t')
            fputs("\\t", f);
        else if (c == '\r')
            fputs("\\r", f);
        else if (c < 0x20)
            fprintf(f, "\\u%04x", c);
        else
            fputc(c, f);
    }
    fputc('"', f);
}

static const char *const kind_names[] = {"act",     "part",      "chapter", "subtitle",
                                         "section", "paragraph", "point",   "subpoint"};

static uint8_t kind_of(const char *s) {
    for (uint8_t k = 0; k < AP_K_KINDS; k++)
        if (!strcmp(s, kind_names[k]))
            return k;
    die("unknown kind %s", s);
    return 0;
}

static void addr_str(const ap_addr *a, char *buf, size_t cap) {
    if (a->n == 0) {
        buf[0] = '\0';
        return;
    }
    if (!cik_ap_addr_format(a, buf, cap))
        snprintf(buf, cap, "?");
}

/* ---- --split ----------------------------------------------------------------------------- */

static const char *const split_status[] = {"ok", "ambiguous", "no_label", "accounting", "sequence"};

static int do_split(const char *path, const char *kind) {
    size_t n;
    char *t = read_file(path, &n);
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    ap_split sp;
    uint8_t k = kind_of(kind);
    if (cik_ap_split(&a, k, t, n, &sp) != CIK_OK)
        die("%s", cik_last_error());
    if (sp.status != AP_SPLIT_OK) {
        fprintf(stderr, "amend-apply: split refused: %s at byte %zu: %s\n", split_status[sp.status],
                sp.at, sp.why);
        cik_ap_split_free(&a, &sp);
        free(t);
        return 1;
    }
    /* addresses: containers alone; sections and below by their path from the section */
    printf("{\"format\":\"cik-apply-base/1\",\"bytes\":%zu,\"units\":[", n);
    ap_addr *addr = xmalloc((sp.n + 1) * sizeof *addr);
    for (size_t i = 0; i < sp.n; i++) {
        const ap_piece *p = &sp.p[i];
        ap_addr x;
        memset(&x, 0, sizeof x);
        if (p->parent != UINT32_MAX && sp.p[p->parent].kind >= AP_K_SECTION)
            x = addr[p->parent];
        if (p->kind != AP_K_ROOT && x.n < AP_DEPTH_MAX) {
            x.s[x.n].kind = p->kind;
            memcpy(x.s[x.n].label, p->label, AP_LABEL_MAX);
            x.n++;
        }
        addr[i] = x;
        char as[256];
        addr_str(&x, as, sizeof as);
        printf("%s\n {\"address\":", i ? "," : "");
        out_str(stdout, as, strlen(as));
        printf(",\"kind\":\"%s\",\"state\":\"awaiting\",\"text\":", kind_names[p->kind]);
        out_str(stdout, t + p->text.b, p->text.e - p->text.b);
        printf(",\"close\":");
        out_str(stdout, t + p->close.b, p->close.e - p->close.b);
        printf(",\"title\":");
        if (p->has_title)
            out_str(stdout, t + p->title.b, p->title.e - p->title.b);
        else
            printf("null");
        printf(",\"spans\":{\"text\":[%zu,%zu],\"close\":[%zu,%zu]", p->text.b, p->text.e,
               p->close.b, p->close.e);
        if (p->has_title)
            printf(",\"title\":[%zu,%zu]", p->title.b, p->title.e);
        printf("},\"possible_close\":%s,\"own\":", p->possible_close ? "true" : "false");
        if (p->own_top != UINT32_MAX && p->own_top < i + 1) {
            char ts[256];
            addr_str(&addr[p->own_top], ts, sizeof ts);
            printf("{\"top\":");
            out_str(stdout, ts, strlen(ts));
            printf(",\"n\":%u}", p->own_n);
        } else
            printf("null");
        putchar('}');
    }
    static const char *const evidence[] = {"one_line", "one_word", "no_opening", "block_break",
                                           "undecided"};
    printf("],\n\"fragments\":[");
    for (size_t i = 0; i < sp.nfrag; i++) {
        const ap_frag *f = &sp.frag[i];
        char ls[256], ts[256], os[256];
        addr_str(&addr[f->leaf], ls, sizeof ls);
        addr_str(&addr[f->top], ts, sizeof ts);
        printf("%s\n {\"leaf\":", i ? "," : "");
        out_str(stdout, ls, strlen(ls));
        printf(",\"top\":");
        out_str(stdout, ts, strlen(ts));
        printf(",\"owner\":");
        if (f->owner != UINT32_MAX) {
            addr_str(&addr[f->owner], os, sizeof os);
            out_str(stdout, os, strlen(os));
        } else
            printf("null");
        printf(",\"n\":%u,\"evidence\":\"%s\",\"span\":[%zu,%zu],\"words\":", f->n,
               evidence[f->evidence], f->span.b, f->span.e);
        out_str(stdout, t + f->span.b, f->span.e - f->span.b);
        putchar('}');
    }
    printf("],\n\"named\":[");
    for (size_t i = 0; i < sp.nnamed; i++)
        printf("%s{\"name\":\"%s\",\"span\":[%zu,%zu]}", i ? "," : "", sp.named[i].name,
               sp.named[i].span.b, sp.named[i].span.e);
    printf("]}\n");
    free(addr);
    cik_ap_split_free(&a, &sp);
    free(t);
    return 0;
}

/* ---- --base / --events ------------------------------------------------------------------- */

static uint32_t parse_date(const char *s) {
    if (!s || strlen(s) != 10 || s[4] != '-' || s[7] != '-')
        die("bad date %s", s ? s : "(null)");
    int y = atoi(s), m = atoi(s + 5), d = atoi(s + 8);
    if (y < 1000 || m < 1 || m > 12 || d < 1 || d > 31)
        die("bad date %s", s);
    return (uint32_t)(y * 10000 + m * 100 + d);
}

static void date_str(uint32_t d, char *buf) {
    snprintf(buf, 16, "%04u-%02u-%02u", d / 10000 % 10000, d / 100 % 100, d % 100);
}

static void parse_addr(const char *s, ap_addr *out) {
    if (!s || !strcmp(s, "*")) {
        memset(out, 0, sizeof *out);
        return;
    }
    if (!cik_ap_addr_parse(s, strlen(s), out))
        die("bad address %s", s);
}

static void parse_target(const jv *v, ap_target *t) {
    memset(t, 0, sizeof *t);
    if (v->t == J_STR || v->t == J_NULL) {
        parse_addr(v->t == J_STR ? v->s : NULL, &t->from);
        t->to = t->from;
        return;
    }
    if (v->t != J_OBJ)
        die("%s", "a target is an address or a range");
    parse_addr(jstr(v, "from"), &t->from);
    parse_addr(jstr(v, "to"), &t->to);
    t->range = true;
}

typedef struct {
    char *id;
    char *blockers; /* the record's own blockers, as JSON */
} ev_meta;

/* The records' reason bits by name (tools/mt_reconstruct_auto.py, REASONS). */
static const char *const reason_names[] = {"no_witness",
                                           "witness_record",
                                           "witness_text",
                                           "witness_place",
                                           "witness_instrument",
                                           "witness_stale",
                                           "own_not_unique",
                                           "own_date",
                                           "targets_differ",
                                           "target_ambiguous",
                                           "target_unknown",
                                           "witness_version",
                                           "witness_partition",
                                           "witness_interval",
                                           "id_designation_only",
                                           "target_unestablished",
                                           "pre_target_commencement",
                                           "pre_second_order",
                                           "pre_division",
                                           "pre_time",
                                           "pre_group",
                                           "pre_source",
                                           "evidence_untrusted",
                                           "pre_instruction",
                                           "pre_payload_join",
                                           "pre_semantics",
                                           "pre_inv_missing",
                                           "pre_inv_surplus",
                                           "pre_inv_unresolved",
                                           "pre_payload_repair"};

static uint32_t reason_bit(const char *name) {
    for (uint32_t k = 0; k < sizeof reason_names / sizeof reason_names[0]; k++)
        if (!strcmp(name, reason_names[k]))
            return 1u << k;
    if (!strncmp(name, "bit", 3)) {
        int b = atoi(name + 3);
        if (b >= 0 && b < 32)
            return 1u << b;
    }
    return 1u << 31; /* an unknown name is never a payload reason */
}

/* One blocker's evidence of a held event (design § 3). */
static void blocker_doubt(const jv *b, ap_doubt *d) {
    memset(d, 0, sizeof *d);
    const char *code = jstr(b, "code");
    /* a ledger payload the primary evidence contradicts (tools/mt_ledger_primary.py) is held at
     * operation level, never content only: the contradiction may concern the unit's structure
     * (a missing paragraph), not only its words */
    if (code && !strcmp(code, "payload_contradicted"))
        return;
    if (code && (!strcmp(code, "payload_join") || !strcmp(code, "payload_head"))) {
        d->payload_blocker = true;
        return;
    }
    const jv *ev = jget(b, "evidence");
    if (!ev || ev->t != J_OBJ)
        return;
    const jv *vf = jget(ev, "verify"), *all = jget(ev, "all"), *rf = jget(ev, "refusal");
    if (!vf || vf->t != J_OBJ || !all || all->t != J_ARR)
        return;
    d->record = true;
    d->verify_confirmed = vf->n > 0;
    for (size_t k = 0; k < vf->n; k++)
        if (vf->items[k].t != J_STR || strcmp(vf->items[k].s, "confirmed") != 0)
            d->verify_confirmed = false;
    d->refusal = rf && ((rf->t == J_ARR && rf->n > 0) || rf->t == J_STR || rf->t == J_OBJ);
    for (size_t k = 0; k < all->n; k++)
        if (all->items[k].t == J_STR)
            d->reasons |= reason_bit(all->items[k].s);
}

static bool typed_mode = false;

static char **interned;
static size_t ninterned;

static uint32_t intern(const char *s) {
    for (size_t i = 0; i < ninterned; i++)
        if (!strcmp(interned[i], s))
            return (uint32_t)i;
    interned = realloc(interned, (ninterned + 1) * sizeof *interned);
    if (!interned)
        die("%s", "out of memory");
    interned[ninterned] = xmalloc(strlen(s) + 1);
    strcpy(interned[ninterned], s);
    return (uint32_t)ninterned++;
}

static int cmp_str(const void *a, const void *b) {
    return strcmp(*(const char *const *)a, *(const char *const *)b);
}

static void set_buf(const cik_alloc *a, ap_buf *b, const char *s) {
    b->p = NULL;
    b->n = 0;
    if (!s || !*s)
        return;
    b->n = strlen(s);
    b->p = cik_malloc(a, b->n);
    if (!b->p)
        die("%s", "out of memory");
    memcpy(b->p, s, b->n);
}

static ap_event *load_events(const cik_alloc *a, const char *path, size_t *count, ev_meta **meta) {
    size_t n;
    char *t = read_file(path, &n);
    size_t cap = 64, m = 0;
    ap_event *ev = xmalloc(cap * sizeof *ev);
    ev_meta *mt = xmalloc(cap * sizeof *mt);
    char **inst_ids = NULL;
    size_t ninst = 0;
    jv *objs = xmalloc(cap * sizeof *objs);
    for (const char *p = t, *e = t + n; p < e;) {
        const char *le = memchr(p, '\n', (size_t)(e - p));
        if (!le)
            le = e;
        jp x = {p, le, NULL};
        ws(&x);
        if (x.p < le) {
            if (m == cap) {
                cap *= 2;
                ev = realloc(ev, cap * sizeof *ev);
                mt = realloc(mt, cap * sizeof *mt);
                objs = realloc(objs, cap * sizeof *objs);
                if (!ev || !mt || !objs)
                    die("%s", "out of memory");
            }
            if (!jvalue(&x, &objs[m], 0) || objs[m].t != J_OBJ)
                die("bad event line %s", "(not a JSON object)");
            const char *ins = jstr(&objs[m], "instrument");
            if (!ins)
                die("%s", "an event without an instrument");
            bool seen = false;
            for (size_t i = 0; i < ninst; i++)
                seen |= !strcmp(inst_ids[i], ins);
            if (!seen) {
                inst_ids = realloc(inst_ids, (ninst + 1) * sizeof *inst_ids);
                inst_ids[ninst++] = (char *)ins;
            }
            m++;
        }
        p = le + 1;
    }
    qsort(inst_ids, ninst, sizeof *inst_ids, cmp_str);
    static const char *const scopes[] = {"whole", "opening", "closing", "sentence", "title"};
    for (size_t i = 0; i < m; i++) {
        const jv *o = &objs[i];
        ap_event *e = &ev[i];
        memset(e, 0, sizeof *e);
        e->id = (uint32_t)i;
        const char *id = jstr(o, "id");
        mt[i].id = xmalloc(strlen(id ? id : "") + 24);
        if (id)
            strcpy(mt[i].id, id);
        else
            snprintf(mt[i].id, strlen("") + 24, "#%zu", i);
        mt[i].blockers = NULL;
        const jv *bl = jget(o, "blockers");
        if (bl && bl->t != J_NULL) {
            mt[i].blockers = xmalloc(bl->rawn + 1);
            memcpy(mt[i].blockers, bl->raw, bl->rawn);
            mt[i].blockers[bl->rawn] = '\0';
        }
        /* the type, by its one name (no aliases, no conversion: src/apply/apply.h) */
        const char *op = jstr(o, "op");
        int opk = -1;
        for (int k = 0; k < AP_OP_KINDS && op; k++)
            if (!strcmp(op, cik_ap_op_name((uint8_t)k)))
                opk = k;
        if (opk < 0)
            die("unknown op %s", op ? op : "(none)");
        e->op = (uint8_t)opk;
        e->pre = jbool(o, "pre_commencement", false);
        const char *eff = jstr(o, "effective");
        e->eff = eff ? parse_date(eff) : 0;
        e->prom = parse_date(jstr(o, "promulgated"));
        const char *ins = jstr(o, "instrument");
        for (size_t k = 0; k < ninst; k++)
            if (!strcmp(inst_ids[k], ins))
                e->inst = (uint32_t)k;
        const jv *pos = jget(o, "position");
        if (pos && pos->t == J_ARR)
            for (size_t k = 0; k < pos->n && k < 2; k++)
                e->pos[k] = (uint32_t)pos->items[k].num;
        e->certain = jbool(o, "certain", true);
        /* the instruction inventory's class and evidence (A3 Phase 2.2): a component is
         * established when its evidence is present and not null; an unknown class stops */
        const jv *iv = jget(o, "inventory");
        if (iv && iv->t != J_NULL) {
            static const char *const cls[] = {"none",        "amendment",    "transitional",
                                              "reference",   "commencement", "repeal",
                                              "unclassified"};
            static const char *const comp[] = {"op", "target", "payload", "time"};
            const char *c = iv->t == J_OBJ ? jstr(iv, "class") : NULL;
            int ck = -1;
            for (int k = 0; k < AP_INV_KINDS && c; k++)
                if (!strcmp(c, cls[k]))
                    ck = k;
            if (ck < 0)
                die("event %s: unknown inventory class", mt[i].id);
            e->inv = (uint8_t)ck;
            const jv *evd = jget(iv, "evidence");
            for (unsigned k = 0; k < 4 && evd && evd->t == J_OBJ; k++) {
                const jv *x = jget(evd, comp[k]);
                if (x && x->t != J_NULL)
                    e->inv_ev |= (uint8_t)(1u << k);
            }
        }
        if (typed_mode && !e->certain && bl && bl->t == J_ARR && bl->n > 0) {
            bool co = true;
            for (size_t k = 0; k < bl->n && co; k++) {
                ap_doubt d;
                blocker_doubt(&bl->items[k], &d);
                co = cik_ap_content_only(&d);
            }
            e->content_only = co;
        }
        /* a commencement's doubt on its date only, and its exceptions (A3 Phase 2.2) */
        e->force_only = jbool(o, "force_only", false);
        const jv *exc = jget(o, "except");
        if (exc && exc->t != J_NULL) {
            if (exc->t != J_ARR || e->op != AP_OP_COMMENCE)
                die("event %s: \"except\" is a list, on a COMMENCE only", mt[i].id);
            e->nexcept = (uint32_t)exc->n;
            e->except = exc->n ? cik_calloc(a, exc->n, sizeof *e->except) : NULL;
            for (size_t k = 0; k < exc->n; k++) {
                if (exc->items[k].t != J_STR)
                    die("event %s: an exception is an address", mt[i].id);
                parse_addr(exc->items[k].s, &e->except[k]);
            }
        }
        const jv *tg = jget(o, "targets");
        const jv *t1 = jget(o, "target");
        if (tg && tg->t == J_ARR && tg->n) {
            e->nt = (uint32_t)tg->n;
            e->t = cik_calloc(a, tg->n, sizeof *e->t);
            for (size_t k = 0; k < tg->n; k++)
                parse_target(&tg->items[k], &e->t[k]);
        } else if (t1) {
            e->nt = 1;
            e->t = cik_calloc(a, 1, sizeof *e->t);
            parse_target(t1, &e->t[0]);
        } else
            die("event %s without a target", mt[i].id);
        /* the scope: absent is whole; a kind the engine does not know is refused, never read
         * as whole (a scope is never widened) */
        const jv *sc = jget(o, "scope");
        if (sc && sc->t != J_NULL && sc->t != J_OBJ)
            die("event %s: a scope is an object", mt[i].id);
        const char *sk = sc ? jstr(sc, "kind") : NULL;
        int sck = sk ? -1 : 0;
        for (int k = 0; k < 5 && sk; k++)
            if (!strcmp(sk, scopes[k]))
                sck = k;
        if (sck < 0)
            die("unknown scope kind %s", sk);
        e->scope = (uint8_t)sck;
        const jv *sn = sc ? jget(sc, "n") : NULL;
        e->sentence = sn && sn->t == J_NUM ? (uint32_t)sn->num : 0;
        e->all = jbool(o, "all_occurrences", false);
        set_buf(a, &e->old, jstr(o, "old"));
        set_buf(a, &e->new_, jstr(o, "new"));
        /* the payload's gazette line starts (A3 Phase 2.3, tools/a3_payload_lines.py):
         * {"bytes": the flat payload's length, "starts": [byte offsets]}; each start is 0 or
         * follows white space; a mismatch stops the run (the lines belong to another text) */
        const jv *pl = jget(o, "payload_lines");
        if (pl && pl->t != J_NULL) {
            const jv *by = pl->t == J_OBJ ? jget(pl, "bytes") : NULL;
            const jv *ss = pl->t == J_OBJ ? jget(pl, "starts") : NULL;
            if (!by || by->t != J_NUM || !ss || ss->t != J_ARR ||
                (e->op != AP_OP_REENACT && e->op != AP_OP_INSERT) || by->num != (double)e->new_.n ||
                e->new_.n == 0)
                die("event %s: \"payload_lines\" does not fit the payload", mt[i].id);
            e->lines = cik_calloc(a, e->new_.n, 1);
            if (!e->lines)
                die("out of memory%s", "");
            for (size_t k = 0; k < ss->n; k++) {
                const jv *x = &ss->items[k];
                if (x->t != J_NUM || x->num < 0 || x->num >= (double)e->new_.n)
                    die("event %s: a line start outside the payload", mt[i].id);
                size_t off = (size_t)x->num;
                if (off > 0 && !strchr(" \t\n", e->new_.p[off - 1]))
                    die("event %s: a line start not after white space", mt[i].id);
                e->lines[off] = 1;
            }
        }
        const char *an = jstr(o, "anchor");
        if (an) {
            e->has_anchor = true;
            parse_addr(an, &e->anchor);
        }
        const jv *cx = jget(o, "context");
        if (cx && cx->t == J_OBJ) {
            const char *op1 = jstr(cx, "opening"), *cl = jstr(cx, "closing");
            if (op1) {
                e->has_ctx_open = true;
                set_buf(a, &e->ctx_open, op1);
            }
            if (cl) {
                e->has_ctx_close = true;
                set_buf(a, &e->ctx_close, cl);
            }
        }
        /* the atomic group: instruction and effective date */
        const char *ins_id = jstr(o, "instruction");
        char key[1024];
        snprintf(key, sizeof key, "%s\x1f%s", ins_id ? ins_id : mt[i].id, eff ? eff : "-");
        e->group = intern(key);
        /* A3 Phase 2.3: the instructions this one must follow on the same date ("after": an
         * instruction identifier, or an object naming one with its rule and provenance) */
        const jv *af = jget(o, "after");
        if (af && af->t != J_NULL) {
            if (af->t != J_ARR)
                die("event %s: \"after\" is a list", mt[i].id);
            e->nafter = (uint32_t)af->n;
            e->after = af->n ? cik_calloc(a, af->n, sizeof *e->after) : NULL;
            if (af->n && !e->after)
                die("%s", "out of memory");
            for (size_t k = 0; k < af->n; k++) {
                const jv *x = &af->items[k];
                const char *bi = x->t == J_STR   ? x->s
                                 : x->t == J_OBJ ? jstr(x, "instruction")
                                                 : NULL;
                if (!bi)
                    die("event %s: an \"after\" entry names no instruction", mt[i].id);
                char bk[1024];
                snprintf(bk, sizeof bk, "%s\x1f%s", bi, eff ? eff : "-");
                e->after[k] = intern(bk);
            }
        }
    }
    for (size_t i = 0; i < m; i++)
        jfree(&objs[i]);
    free(objs);
    free(inst_ids);
    free(t);
    *count = m;
    *meta = mt;
    return ev;
}

static void load_base(const char *path, ap_state *st) {
    size_t n;
    char *t = read_file(path, &n);
    jp x = {t, t + n, NULL};
    jv root;
    if (!jvalue(&x, &root, 0) || root.t != J_OBJ)
        die("bad base %s", path);
    const jv *units = jget(&root, "units");
    if (!units || units->t != J_ARR)
        die("base %s without units", path);
    static const char *const lifes[] = {"absent", "awaiting", "in_force", "repealed",
                                        "never_commenced"};
    for (size_t i = 0; i < units->n; i++) {
        const jv *u = &units->items[i];
        ap_addr a;
        parse_addr(jstr(u, "address"), &a);
        const char *ls = jstr(u, "state");
        uint8_t life = AP_AWAITING;
        for (uint8_t k = 0; k <= AP_NEVER && ls; k++)
            if (!strcmp(ls, lifes[k]))
                life = k;
        const jv *tx = jget(u, "text"), *cl = jget(u, "close"), *ti = jget(u, "title");
        bool ht = ti && ti->t == J_STR;
        if (cik_ap_state_add(st, &a, life, tx && tx->t == J_STR ? tx->s : NULL,
                             tx && tx->t == J_STR ? tx->sn : 0, cl && cl->t == J_STR ? cl->s : NULL,
                             cl && cl->t == J_STR ? cl->sn : 0, ht ? ti->s : NULL, ht ? ti->sn : 0,
                             ht) != CIK_OK)
            die("%s", cik_last_error());
        /* document order: where the unit's text starts (the list is nested, not in order) */
        const jv *sp = jget(u, "spans"), *st0 = sp && sp->t == J_OBJ ? jget(sp, "text") : NULL;
        if (st0 && st0->t == J_ARR && st0->n == 2 && st0->items[0].t == J_NUM &&
            st0->items[0].num >= 0)
            cik_ap_state_set_doc(st, (size_t)st0->items[0].num);
    }
    /* ownership (notes of 2026-12-18): every possible owner of disputed words */
    for (size_t i = 0; i < units->n; i++) {
        const jv *u = &units->items[i];
        const jv *ow = jget(u, "own");
        if (!ow || ow->t != J_OBJ)
            continue;
        const jv *nv = jget(ow, "n");
        ap_addr a, top;
        parse_addr(jstr(u, "address"), &a);
        parse_addr(jstr(ow, "top"), &top);
        if (!nv || nv->t != J_NUM || cik_ap_state_own(st, &a, &top, (uint32_t)nv->num) != CIK_OK)
            die("bad ownership in base %s", path);
    }
    jfree(&root);
    free(t);
}

static void out_blk(FILE *f, const ap_state *st, const ap_blk *b, const ev_meta *mt) {
    if (b->kind == AP_B_OWNER) {
        char ts[256] = "";
        if (b->ev < st->n)
            addr_str(&st->node[b->ev].addr, ts, sizeof ts);
        fprintf(f, "{\"code\":\"%s\",\"top\":", cik_ap_blk_name(b->kind));
        out_str(f, ts, strlen(ts));
        fprintf(f, ",\"owners\":%u}", b->n);
        return;
    }
    fprintf(f, "{\"code\":\"%s\",\"event\":", cik_ap_blk_name(b->kind));
    out_str(f, mt[b->ev].id, strlen(mt[b->ev].id));
    if (b->kind == AP_B_REFUSED)
        fprintf(f, ",\"refusal\":\"%s\"", cik_ap_refusal_name(b->code));
    if ((b->kind == AP_B_HELD || b->kind == AP_B_TIME) && mt[b->ev].blockers)
        fprintf(f, ",\"input\":%s", mt[b->ev].blockers);
    fputc('}', f);
}

/* A blocker named compactly (the status lists): its code and event, or the chain's top. */
static void out_blk_ref(FILE *f, const ap_state *st, const ap_blk *b, const ev_meta *mt) {
    if (b->kind == AP_B_OWNER) {
        char ts[256] = "";
        if (b->ev < st->n)
            addr_str(&st->node[b->ev].addr, ts, sizeof ts);
        fprintf(f, "{\"code\":\"%s\",\"top\":", cik_ap_blk_name(b->kind));
        out_str(f, ts, strlen(ts));
        fputc('}', f);
        return;
    }
    fprintf(f, "{\"code\":\"%s\",\"event\":", cik_ap_blk_name(b->kind));
    out_str(f, mt[b->ev].id, strlen(mt[b->ev].id));
    if (b->kind == AP_B_REFUSED)
        fprintf(f, ",\"refusal\":\"%s\"", cik_ap_refusal_name(b->code));
    fputc('}', f);
}

/* The completeness items (--conditional). */
static ap_kitem *kitems;
static char **kids;
static size_t nkitems;

enum { SEL_NONSTRUCT, SEL_STRUCT, SEL_TIME };

static void out_component(FILE *f, const ap_state *st, const ap_node *u, const ev_meta *mt,
                          const char *name, bool known, int sel) {
    fprintf(f, "\"%s\":", name);
    if (known) {
        fprintf(f, "\"known\"");
        return;
    }
    fprintf(f, "{\"unknown\":[");
    bool first = true;
    for (uint32_t k = 0; k < u->nblk; k++) {
        const ap_blk *b = &u->blk[k];
        bool s = cik_ap_blk_structural(b);
        bool take = sel == SEL_STRUCT ? s
                    : sel == SEL_TIME ? b->kind == AP_B_TIME
                                      : b->kind != AP_B_OWNER;
        if (!take)
            continue;
        if (!first)
            fputc(',', f);
        first = false;
        out_blk_ref(f, st, b, mt);
    }
    fprintf(f, "]}");
}

/* The typed status (design § 7) and the completeness label. */
static void write_status(FILE *f, const ap_state *st, const ap_node *u, const ev_meta *mt,
                         uint32_t date) {
    ap_status ts;
    cik_ap_status(st, u, kitems, nkitems, date, &ts);
    fprintf(f, ",\"status\":{");
    out_component(f, st, u, mt, "existence", ts.e, SEL_NONSTRUCT);
    fputc(',', f);
    out_component(f, st, u, mt, "content", ts.c, SEL_NONSTRUCT);
    fputc(',', f);
    out_component(f, st, u, mt, "structure", ts.s, SEL_STRUCT);
    fputc(',', f);
    out_component(f, st, u, mt, "time", ts.t, SEL_TIME);
    fprintf(f, ",\"completeness\":");
    if (ts.k == 0)
        fprintf(f, "\"known\"");
    else {
        fprintf(f, "{\"unknown\":[");
        bool first = true;
        for (size_t q = 0; q < nkitems; q++)
            if (kitems[q].from <= date) {
                if (!first)
                    fputc(',', f);
                first = false;
                out_str(f, kids[q], strlen(kids[q]));
            }
        fprintf(f, "]}");
    }
    fprintf(f, "},\"conditional_on\":[");
    bool first = true;
    for (size_t q = 0; q < nkitems; q++)
        if (kitems[q].from <= date) {
            if (!first)
                fputc(',', f);
            first = false;
            out_str(f, kids[q], strlen(kids[q]));
        }
    fputc(']', f);
}

static void load_conditional(const char *path) {
    size_t n;
    char *t = read_file(path, &n);
    for (const char *p = t, *e = t + n; p < e;) {
        const char *le = memchr(p, '\n', (size_t)(e - p));
        if (!le)
            le = e;
        jp x = {p, le, NULL};
        ws(&x);
        if (x.p < le) {
            jv o;
            if (!jvalue(&x, &o, 0) || o.t != J_OBJ || !jstr(&o, "id") || !jstr(&o, "from"))
                die("bad completeness item in %s", path);
            kitems = realloc(kitems, (nkitems + 1) * sizeof *kitems);
            kids = realloc(kids, (nkitems + 1) * sizeof *kids);
            if (!kitems || !kids)
                die("%s", "out of memory");
            kids[nkitems] = xmalloc(strlen(jstr(&o, "id")) + 1);
            strcpy(kids[nkitems], jstr(&o, "id"));
            kitems[nkitems].id = (uint32_t)nkitems;
            kitems[nkitems].from = parse_date(jstr(&o, "from"));
            nkitems++;
            jfree(&o);
        }
        p = le + 1;
    }
    free(t);
}

/* The entry-into-force dimension of a lifecycle (A3 Phase 2.2): not enacted, not yet in force,
 * in force, no longer in force (repealed), never in force (repealed before commencement). */
static const char *const force_names[] = {"not_enacted", "not_yet", "in_force", "no_longer",
                                          "never"};

static void write_units(const ap_state *st, FILE *f, const ev_meta *mt, uint32_t date) {
    for (size_t i = 0; i < st->n; i++) {
        const ap_node *u = &st->node[i];
        if (u->life == AP_ABSENT && u->det)
            continue;
        char as[256];
        addr_str(&u->addr, as, sizeof as);
        bool sub = cik_ap_full_det(st, u);
        fprintf(f, "{\"address\":");
        out_str(f, as, strlen(as));
        fprintf(f,
                ",\"kind\":\"%s\",\"state\":\"%s\",\"determined\":%s,\"own_determined\":%s,"
                "\"existence_determined\":%s,\"partly\":%s,\"wording_determined\":%s,"
                "\"in_force\":\"%s\",\"in_force_determined\":%s,\"text\":",
                kind_names[u->addr.n ? u->addr.s[u->addr.n - 1].kind : 0],
                cik_ap_life_name(u->life), sub ? "true" : "false", u->det ? "true" : "false",
                u->ex ? "true" : "false", u->det && !sub ? "true" : "false",
                u->wd ? "true" : "false", force_names[u->life <= AP_NEVER ? u->life : 0],
                u->ex ? "true" : "false");
        if (sub && u->life != AP_ABSENT) {
            size_t n = cik_ap_render(st, u, NULL, 0);
            char *b = xmalloc(n + 1);
            cik_ap_render(st, u, b, n);
            out_str(f, b, n);
            free(b);
        } else
            fprintf(f, "null");
        fprintf(f, ",\"own_text\":");
        if (u->det) {
            out_str(f, u->text.p ? u->text.p : "", u->text.n);
        } else
            fprintf(f, "null");
        fprintf(f, ",\"title\":");
        if (u->det && u->has_title)
            out_str(f, u->title.p ? u->title.p : "", u->title.n);
        else
            fprintf(f, "null");
        fprintf(f, ",\"blockers\":[");
        for (uint32_t k = 0; k < u->nblk; k++) {
            if (k)
                fputc(',', f);
            out_blk(f, st, &u->blk[k], mt);
        }
        fprintf(f, "],\"history\":[");
        for (uint32_t k = 0; k < u->nhist; k++) {
            char d1[16], d2[16];
            date_str(u->hist[k].from, d1);
            date_str(u->hist[k].to, d2);
            fprintf(f, "%s{\"from\":\"%s\",\"to\":\"%s\",\"resolved_by\":", k ? "," : "", d1, d2);
            out_str(f, mt[u->hist[k].by].id, strlen(mt[u->hist[k].by].id));
            fprintf(f, ",\"blockers\":[");
            for (uint32_t q = 0; q < u->hist[k].nblk; q++) {
                if (q)
                    fputc(',', f);
                out_blk(f, st, &u->hist[k].blk[q], mt);
            }
            fprintf(f, "]}");
        }
        fprintf(f, "],\"resolved_by\":");
        if (u->det && u->nhist)
            out_str(f, mt[u->hist[u->nhist - 1].by].id, strlen(mt[u->hist[u->nhist - 1].by].id));
        else
            fprintf(f, "null");
        fprintf(f, ",\"context_unchecked\":[");
        for (uint32_t k = 0; k < u->nnote; k++) {
            if (k)
                fputc(',', f);
            out_str(f, mt[u->note[k]].id, strlen(mt[u->note[k]].id));
        }
        fprintf(f, "],\"uncertain_descendants\":[");
        bool first = true;
        for (size_t j = 0; j < st->n; j++) {
            const ap_node *v = &st->node[j];
            if (v == u || v->det || !cik_ap_prefix(&u->addr, &v->addr))
                continue;
            char vs[256];
            addr_str(&v->addr, vs, sizeof vs);
            if (!first)
                fputc(',', f);
            first = false;
            out_str(f, vs, strlen(vs));
        }
        fputc(']', f);
        write_status(f, st, u, mt, date);
        fprintf(f, "}\n");
    }
}

/* --payloads: each REENACT and INSERT payload's split, one JSON line per event:
 * {"id","refusal": the payload's refusal or null,"units":[{"label","kind","parts":
 * [{"rel","text","close","title","own"}]}]}; "own" is null when the part's own text is
 * established, else {"top": the chain's top, relative to the unit, "n": its possible owners} */
static void write_payloads(const char *path, const ap_event *ev, const ev_meta *mt, size_t n) {
    FILE *f = fopen(path, "wb");
    if (!f)
        die("cannot write %s", path);
    for (size_t i = 0; i < n; i++) {
        const ap_event *e = &ev[i];
        if (e->op != AP_OP_REENACT && e->op != AP_OP_INSERT)
            continue;
        fprintf(f, "{\"id\":");
        out_str(f, mt[i].id, strlen(mt[i].id));
        fprintf(f, ",\"refusal\":");
        if (e->label_bad) {
            const char *r = cik_ap_refusal_name(e->bad_code ? e->bad_code : AP_R_LABEL);
            out_str(f, r, strlen(r));
        } else
            fprintf(f, "null");
        if (e->lines) {
            static const char *const lc[] = {"flat", "lines", "refuse"};
            fprintf(f, ",\"lines\":\"%s\"", lc[e->lines_choice < 3 ? e->lines_choice : 0]);
        }
        fprintf(f, ",\"units\":[");
        for (uint32_t j = 0; j < e->ntop && !e->label_bad; j++) {
            const ap_part *t = &e->pay[e->top[j]];
            fprintf(f, "%s{\"label\":", j ? "," : "");
            out_str(f, t->label, strlen(t->label));
            fprintf(f, ",\"kind\":\"%s\",\"parts\":[",
                    kind_names[t->kind < AP_K_KINDS ? t->kind : 0]);
            for (uint32_t q = e->top[j]; q < e->top[j + 1]; q++) {
                const ap_part *pt = &e->pay[q];
                char rs[256];
                addr_str(&pt->rel, rs, sizeof rs);
                fprintf(f, "%s{\"rel\":", q > e->top[j] ? "," : "");
                out_str(f, rs, strlen(rs));
                fprintf(f, ",\"text\":");
                out_str(f, pt->text.p ? pt->text.p : "", pt->text.n);
                fprintf(f, ",\"close\":");
                out_str(f, pt->close.p ? pt->close.p : "", pt->close.n);
                fprintf(f, ",\"title\":");
                if (pt->has_title)
                    out_str(f, pt->title.p ? pt->title.p : "", pt->title.n);
                else
                    fprintf(f, "null");
                fprintf(f, ",\"own\":");
                if (pt->own_n >= 2 && pt->own >= 0 && (uint32_t)pt->own < e->npay) {
                    char os[256];
                    addr_str(&e->pay[pt->own].rel, os, sizeof os);
                    fprintf(f, "{\"top\":");
                    out_str(f, os, strlen(os));
                    fprintf(f, ",\"n\":%u}", pt->own_n);
                } else
                    fprintf(f, "null");
                fputc('}', f);
            }
            fprintf(f, "]}");
        }
        fprintf(f, "]}\n");
    }
    fclose(f);
}

/* --members: each base top-level unit's containers (container membership, design § 13):
 * {"unit","part","chapter","subtitle"}, null where it lies in none of the kind. */
static int do_members(const char *base) {
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    ap_state st;
    cik_ap_state_init(&a, &st);
    load_base(base, &st);
    if (cik_ap_prepare(&st, NULL, 0) != CIK_OK)
        die("%s", cik_last_error());
    static const char *const kn[] = {"part", "chapter", "subtitle"};
    for (size_t i = 0; i < st.n; i++) {
        const ap_addr *x = &st.node[i].addr;
        if (x->n != 1)
            continue;
        char xs[256];
        addr_str(x, xs, sizeof xs);
        printf("{\"unit\":");
        out_str(stdout, xs, strlen(xs));
        for (uint8_t k = 0; k < 3; k++) {
            ap_addr c;
            printf(",\"%s\":", kn[k]);
            if (cik_ap_base_container(&st, x, (uint8_t)(AP_K_PART + k), &c)) {
                char cs[256];
                addr_str(&c, cs, sizeof cs);
                out_str(stdout, cs, strlen(cs));
            } else
                printf("null");
        }
        printf("}\n");
    }
    cik_ap_state_free(&st);
    return 0;
}

/* --heads: the sections each base subtitle heads (the compound check's relation), one JSON line
 * per subtitle: {"subtitle","sections":[…]} ("sections" null when it cannot be read). */
static int do_heads(const char *base) {
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    ap_state st;
    cik_ap_state_init(&a, &st);
    load_base(base, &st);
    if (cik_ap_prepare(&st, NULL, 0) != CIK_OK)
        die("%s", cik_last_error());
    for (size_t i = 0; i < st.n; i++) {
        const ap_addr *s = &st.node[i].addr;
        if (s->n != 1 || s->s[0].kind != AP_K_SUBTITLE)
            continue;
        printf("{\"subtitle\":");
        out_str(stdout, s->s[0].label, strlen(s->s[0].label));
        printf(",\"sections\":");
        const char *lo, *hi;
        if (!cik_ap_subtitle_heads(&st, s, &lo, &hi)) {
            printf("null}\n");
            continue;
        }
        /* the live sections in [lo, hi), in label order */
        const char *done = NULL;
        bool first = true;
        putchar('[');
        for (;;) {
            const char *best = NULL;
            for (size_t j = 0; j < st.n; j++) {
                const ap_addr *x = &st.node[j].addr;
                if (x->n != 1 || x->s[0].kind != AP_K_SECTION || st.node[j].life == AP_ABSENT)
                    continue;
                const char *l = x->s[0].label;
                if (cik_ap_label_cmp(l, lo) < 0 || (hi && cik_ap_label_cmp(l, hi) >= 0) ||
                    (done && cik_ap_label_cmp(l, done) <= 0))
                    continue;
                if (!best || cik_ap_label_cmp(l, best) < 0)
                    best = l;
            }
            if (!best)
                break;
            if (!first)
                putchar(',');
            first = false;
            out_str(stdout, best, strlen(best));
            done = best;
        }
        printf("]}\n");
    }
    cik_ap_state_free(&st);
    return 0;
}

static void write_changes(const ap_state *st, FILE *f, const ev_meta *mt) {
    for (size_t i = 0; i < st->n; i++) {
        const ap_node *u = &st->node[i];
        if (!u->nchg)
            continue;
        char as[256];
        addr_str(&u->addr, as, sizeof as);
        for (uint32_t k = 0; k < u->nchg; k++) {
            const ap_chg *c = &u->chg[k];
            char ds[16];
            date_str(c->date, ds);
            fprintf(f, "{\"address\":");
            out_str(f, as, strlen(as));
            fprintf(f, ",\"event\":");
            out_str(f, mt[c->ev].id, strlen(mt[c->ev].id));
            fprintf(f,
                    ",\"op\":\"%s\",\"type\":\"%s\",\"date\":\"%s\",\"from\":\"%s\",\"to\":\"%s\","
                    "\"text\":%s,\"title\":%s%s}\n",
                    cik_ap_op_name(c->op), cik_ap_op_type(c->op), ds,
                    cik_ap_life_name(c->life_from), cik_ap_life_name(c->life_to),
                    c->text ? "true" : "false", c->title ? "true" : "false",
                    c->layout ? ",\"layout\":true" : "");
        }
    }
}

/* --layout: every occurrence check whose byte-exact and layout-equivalent counts differ, one
 * JSON line per run date, event and target (repeated checks of one event on one date once). */
static void write_layout(FILE *f, const ap_laylog *lg, const ev_meta *mt, uint32_t date) {
    char ds[16];
    date_str(date, ds);
    for (size_t i = 0; i < lg->n; i++) {
        const ap_layrec *r = &lg->r[i];
        bool seen = false;
        for (size_t j = 0; j < i && !seen; j++)
            seen = lg->r[j].ev == r->ev && cik_ap_addr_eq(&lg->r[j].target, &r->target) &&
                   lg->r[j].ok == r->ok && lg->r[j].occ.eq_pos == r->occ.eq_pos &&
                   lg->r[j].occ.ex_pos == r->occ.ex_pos;
        if (seen)
            continue;
        char as[256];
        addr_str(&r->target, as, sizeof as);
        fprintf(f, "{\"date\":\"%s\",\"event\":", ds);
        out_str(f, mt[r->ev].id, strlen(mt[r->ev].id));
        fprintf(f, ",\"target\":");
        out_str(f, as, strlen(as));
        fprintf(f,
                ",\"all\":%s,\"exact\":%zu,\"exact_positions\":%zu,\"layout_positions\":%zu,"
                "\"overlap\":%s,\"applies\":%s}\n",
                r->all ? "true" : "false", r->occ.ex, r->occ.ex_pos, r->occ.eq_pos,
                r->occ.overlap ? "true" : "false", r->ok ? "true" : "false");
    }
    if (lg->oom)
        fprintf(f, "{\"date\":\"%s\",\"lost\":true}\n", ds);
}

/* The configuration record (AP_CONFIG_RECORD) of a run, DIR/engine-config.json: what the states
 * beside it were produced under. Readers refuse states whose record is invalid, missing while
 * their events carry line evidence, or other than the one they expect
 * (tools/a3_engine_config.py, docs/a3/mt-p23-cfg.md). */
static void write_config(const char *out, const ap_config *c, const ap_event *ev, size_t n) {
    size_t k = 0;
    for (size_t i = 0; i < n; i++)
        k += ev[i].lines != NULL;
    char path[4096];
    snprintf(path, sizeof path, "%s/engine-config.json", out);
    FILE *f = fopen(path, "wb");
    if (!f)
        die("cannot write %s", path);
    fprintf(f,
            "{\"version\":\"%s\",\"date_context\":%s,\"line_evidence\":%s,"
            "\"events_with_lines\":%zu,\"status\":\"%s\"}\n",
            AP_CONFIG_RECORD, c->date_context ? "true" : "false",
            c->line_evidence ? "true" : "false", k,
            c->status == AP_CFG_OK ? "ok" : "lines-without-date");
    fclose(f);
}

/* --engine-config: this build's configuration (the date-context probe). */
static int do_engine_config(void) {
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    bool date = false;
    if (cik_ap_date_context_effective(&a, &date) != CIK_OK)
        die("%s", cik_last_error());
    printf("{\"version\":\"%s\",\"date_context\":%s,\"line_evidence_requires\":\"date_context\"}\n",
           AP_CONFIG_RECORD, date ? "true" : "false");
    return 0;
}

static int do_apply(const char *base, const char *events, const char *out, uint32_t *dates,
                    size_t nd, const char *payloads, const char *layout) {
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    ap_state st0;
    cik_ap_state_init(&a, &st0);
    load_base(base, &st0);
    size_t n;
    ev_meta *mt;
    ap_event *ev = load_events(&a, events, &n, &mt);
    if (cik_ap_prepare(&st0, ev, n) != CIK_OK) {
        if (st0.cfg.status != AP_CFG_OK) {
            /* an invalid configuration: no output at all, a distinct exit status */
            fprintf(stderr, "amend-apply: %s\n", cik_last_error());
            exit(3);
        }
        die("%s", cik_last_error());
    }
    if (payloads)
        write_payloads(payloads, ev, mt, n);
    if (MKDIR(out) != 0 && errno != EEXIST)
        die("cannot create %s", out);
    write_config(out, &st0.cfg, ev, n);
    FILE *lf = NULL;
    if (layout && !(lf = fopen(layout, "wb")))
        die("cannot write %s", layout);
    for (size_t k = 0; k < nd; k++) {
        ap_state st;
        ap_laylog lg = {NULL, 0, 0, false};
        if (cik_ap_state_clone(&st0, &st) != CIK_OK)
            die("%s", cik_last_error());
        st.laylog = lf ? &lg : NULL;
        if (cik_ap_run(&st, ev, n, dates[k]) != CIK_OK)
            die("%s", cik_last_error());
        if (lf)
            write_layout(lf, &lg, mt, dates[k]);
        cik_ap_laylog_free(&a, &lg);
        char ds[16], path[4096];
        date_str(dates[k], ds);
        snprintf(path, sizeof path, "%s/%s.jsonl", out, ds);
        FILE *f = fopen(path, "wb");
        if (!f)
            die("cannot write %s", path);
        write_units(&st, f, mt, dates[k]);
        fclose(f);
        /* The events applied, in application order: provenance for the scorer. */
        /* Every change an applied operation made, with its type: provenance for the scope
         * census (tools/mt_scope_census.py). */
        snprintf(path, sizeof path, "%s/%s.changes.jsonl", out, ds);
        f = fopen(path, "wb");
        if (!f)
            die("cannot write %s", path);
        write_changes(&st, f, mt);
        fclose(f);
        snprintf(path, sizeof path, "%s/%s.applied.json", out, ds);
        f = fopen(path, "wb");
        if (!f)
            die("cannot write %s", path);
        fputc('[', f);
        for (size_t i = 0; i < st.napplied; i++) {
            fputs(i ? "," : "", f);
            out_str(f, mt[st.applied[i]].id, strlen(mt[st.applied[i]].id));
        }
        fputs("]\n", f);
        fclose(f);
        size_t det = 0, total = 0;
        for (size_t i = 0; i < st.n; i++)
            if (st.node[i].life != AP_ABSENT || !st.node[i].det) {
                total++;
                det += st.node[i].det;
            }
        size_t inert = 0;
        for (size_t i = 0; i < n; i++)
            inert += ev[i].inert;
        fprintf(stderr,
                "amend-apply: %s: %zu units, %zu determined, %zu events applied, %zu inert\n", ds,
                total, det, st.napplied, inert);
        cik_ap_state_free(&st);
    }
    for (size_t i = 0; i < n; i++) {
        cik_ap_event_free(&a, &ev[i]);
        free(mt[i].id);
        free(mt[i].blockers);
    }
    free(ev);
    free(mt);
    cik_ap_state_free(&st0);
    if (lf)
        fclose(lf);
    for (size_t i = 0; i < ninterned; i++)
        free(interned[i]);
    free(interned);
    return 0;
}

int main(int argc, char **argv) {
    const char *split = NULL, *kind = "act", *base = NULL, *events = NULL, *out = NULL,
               *cond = NULL;
    const char *payloads = NULL, *heads = NULL, *members = NULL, *layout = NULL;
    bool engine_config = false;
    uint32_t dates[4096];
    size_t nd = 0;
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--split") && i + 1 < argc)
            split = argv[++i];
        else if (!strcmp(argv[i], "--kind") && i + 1 < argc)
            kind = argv[++i];
        else if (!strcmp(argv[i], "--base") && i + 1 < argc)
            base = argv[++i];
        else if (!strcmp(argv[i], "--events") && i + 1 < argc)
            events = argv[++i];
        else if (!strcmp(argv[i], "--out") && i + 1 < argc)
            out = argv[++i];
        else if (!strcmp(argv[i], "--heads") && i + 1 < argc)
            heads = argv[++i];
        else if (!strcmp(argv[i], "--members") && i + 1 < argc)
            members = argv[++i];
        else if (!strcmp(argv[i], "--payloads") && i + 1 < argc)
            payloads = argv[++i];
        else if (!strcmp(argv[i], "--layout") && i + 1 < argc)
            layout = argv[++i];
        else if (!strcmp(argv[i], "--typed"))
            typed_mode = true;
        else if (!strcmp(argv[i], "--engine-config"))
            engine_config = true;
        else if (!strcmp(argv[i], "--conditional") && i + 1 < argc)
            cond = argv[++i];
        else if (!strcmp(argv[i], "--date") && i + 1 < argc && nd < 4096)
            dates[nd++] = parse_date(argv[++i]);
        else if (!strcmp(argv[i], "--dates") && i + 1 < argc) {
            size_t n;
            char *t = read_file(argv[++i], &n);
            for (char *p = t; p < t + n && nd < 4096;) {
                while (p < t + n && (*p == '\n' || *p == ' ' || *p == '\r'))
                    p++;
                if (p + 10 <= t + n) {
                    char d[11];
                    memcpy(d, p, 10);
                    d[10] = '\0';
                    dates[nd++] = parse_date(d);
                    p += 10;
                } else
                    break;
            }
            free(t);
        } else {
            fprintf(stderr, "usage: amend-apply --split FILE [--kind KIND]\n"
                            "       amend-apply --base BASE.json --events EVENTS.jsonl --out DIR "
                            "(--date YYYY-MM-DD)... [--dates FILE] [--payloads FILE] [--typed] "
                            "[--conditional FILE] [--layout FILE]\n"
                            "       amend-apply --heads BASE.json\n"
                            "       amend-apply --members BASE.json\n"
                            "       amend-apply --engine-config\n");
            return 2;
        }
    }
    if (engine_config)
        return do_engine_config();
    if (split)
        return do_split(split, kind);
    if (heads)
        return do_heads(heads);
    if (members)
        return do_members(members);
    if (!base || !events || !out || nd == 0)
        die("%s", "--base, --events, --out and a date are required");
    if (cond)
        load_conditional(cond);
    int rc = do_apply(base, events, out, dates, nd, payloads, layout);
    for (size_t i = 0; i < nkitems; i++)
        free(kids[i]);
    free(kids);
    free(kitems);
    return rc;
}
