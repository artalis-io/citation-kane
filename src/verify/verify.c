/*
 * The independent evidence verifier (A2c): see verify.h.
 *
 * Written from the design's grammar (docs/design/a2c-evidence.md § 2, § 3,
 * § 7) without the parser's code. It includes no other module's readers:
 * only src/addr (the canonical address type, a shared assumption) and the
 * allocation and UTF-8 helpers of src/core.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "verify.h"

#include <stdio.h>
#include <string.h>

/* ---- bytes ------------------------------------------------------------------------------------
 */

static bool ws(unsigned char c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\f';
}

static bool digit(unsigned char c) {
    return c >= '0' && c <= '9';
}

static bool lower(unsigned char c) {
    return c >= 'a' && c <= 'z';
}

static bool upper(unsigned char c) {
    return c >= 'A' && c <= 'Z';
}

static bool roman(unsigned char c) {
    return c == 'I' || c == 'V' || c == 'X' || c == 'L' || c == 'C' || c == 'D' || c == 'M';
}

/* a byte of a word: ASCII letters and every byte of a multi-byte character */
static bool wordc(unsigned char c) {
    return lower(c) || upper(c) || c >= 0x80;
}

static size_t at(const unsigned char *t, size_t len, size_t i, const char *s) {
    size_t n = strlen(s);
    return i + n <= len && memcmp(t + i, s, n) == 0 ? i + n : 0;
}

static size_t skip_ws(const unsigned char *t, size_t len, size_t i) {
    while (i < len && ws(t[i]))
        i++;
    return i;
}

static size_t skip_word(const unsigned char *t, size_t len, size_t i) {
    while (i < len && (wordc(t[i]) || t[i] == '-'))
        i++;
    return i;
}

#define DASH "\xE2\x80\x93"   /* – */
#define SECT "\xC2\xA7"       /* § */
#define QOPEN "\xE2\x80\x9E"  /* „ */
#define QCLOSE "\xE2\x80\x9D" /* ” */

/* a range dash: "–", "−" (the minus sign, as printed in some issues) or "-" */
static size_t dash(const unsigned char *t, size_t len, size_t i) {
    size_t e = at(t, len, i, DASH);
    if (e)
        return e;
    if ((e = at(t, len, i, "\xE2\x88\x92")))
        return e;
    return i < len && t[i] == '-' ? i + 1 : 0;
}

/* ---- tokens ------------------------------------------------------------------------------------
 */

typedef enum {
    K_END = 0,
    K_NUM,    /* "11", "12/A", "6:519", "3.7" (its ordinal dot read) */
    K_ROMAN,  /* "IV", "V/A" (its dot read) */
    K_PAREN,  /* "(5)", "(6a)" */
    K_LETTER, /* "a)", "ba)" */
    K_TITLE,  /* "„…” alcím": a unit named by its title */
    K_SEP,    /* ",", "és", "valamint", "továbbá", "illetve" */
    K_N_SECTION,
    K_N_PARA,
    K_N_POINT,
    K_N_SUBPOINT,
    K_N_ANNEX,
    K_N_SUBTITLE,
    K_N_CHAPTER
} ktype;

typedef struct {
    uint8_t type;
    char lo[CA_LABEL_MAX], hi[CA_LABEL_MAX];
    size_t b, e;
} tok;

static void put(char dst[CA_LABEL_MAX], const unsigned char *s, size_t n) {
    if (n >= CA_LABEL_MAX)
        n = 0; /* too long: the empty label, which no comparison accepts */
    memcpy(dst, s, n);
    dst[n] = '\0';
}

/* a number's core: digits, then "/A" or ":519", or dotted "3.7" (no final dot) */
static size_t num_core(const unsigned char *t, size_t len, size_t i) {
    size_t k = i;
    while (k < len && digit(t[k]) && k - i < 6)
        k++;
    if (k == i || (t[i] == '0' && k > i + 1))
        return 0;
    if (k + 1 < len && t[k] == '/' && upper(t[k + 1])) {
        k += 2;
        if (k < len && upper(t[k]))
            k++;
        return k;
    }
    if (k + 1 < len && t[k] == ':' && digit(t[k + 1])) {
        k++;
        while (k < len && digit(t[k]))
            k++;
        return k;
    }
    /* dotted: "3.7", "8.2.1" (each part followed by a dot) */
    while (k + 1 < len && t[k] == '.' && digit(t[k + 1])) {
        size_t m = k + 1;
        while (m < len && digit(t[m]))
            m++;
        if (m < len && t[m] == '.')
            k = m;
        else
            break;
    }
    return k;
}

static size_t roman_core(const unsigned char *t, size_t len, size_t i) {
    size_t k = i;
    while (k < len && roman(t[k]) && k - i < 8)
        k++;
    if (k == i)
        return 0;
    if (k + 1 < len && t[k] == '/' && upper(t[k + 1]))
        k += 2;
    return k;
}

static bool word_is(const unsigned char *t, size_t len, size_t i, const char *w) {
    size_t e = at(t, len, i, w);
    return e && (e >= len || !wordc(t[e]));
}

/* The token at i (after white space); its end in tk->e. K_END when none. */
static void lex(const unsigned char *t, size_t len, size_t i, tok *tk) {
    memset(tk, 0, sizeof *tk);
    i = skip_ws(t, len, i);
    /* an article before a designator */
    if ((word_is(t, len, i, "a") || word_is(t, len, i, "az") || word_is(t, len, i, "A") ||
         word_is(t, len, i, "Az")) &&
        !(i + 1 < len && t[i + 1] == ')'))
        i = skip_ws(t, len, skip_word(t, len, i));
    tk->b = i;
    if (i >= len)
        return;
    size_t e;
    if (t[i] == ',') {
        tk->type = K_SEP;
        tk->e = i + 1;
        return;
    }
    if (word_is(t, len, i, "\xC3\xA9s") || word_is(t, len, i, "valamint") ||
        word_is(t, len, i,
                "tov\xC3\xA1"
                "bb\xC3\xA1") ||
        word_is(t, len, i, "illetve")) {
        tk->type = K_SEP;
        tk->e = skip_word(t, len, i);
        return;
    }
    if ((e = at(t, len, i, SECT))) {
        tk->type = K_N_SECTION;
        if (e < len && t[e] == '-')
            e = skip_word(t, len, e + 1);
        else if (e + 1 < len && t[e] == '.' && (t[e + 1] == ',' || t[e + 1] == ';'))
            e++; /* "az 54. §., …": a stray dot before the list goes on */
        tk->e = e;
        return;
    }
    if ((e = at(t, len, i, QOPEN))) {
        /* the quotation's own close, nested „ ” counted */
        unsigned depth = 1;
        size_t k = e, lim = len < e + 600 ? len : e + 600;
        while (k < lim && depth) {
            size_t f;
            if ((f = at(t, len, k, QOPEN))) {
                depth++;
                k = f;
            } else if ((f = at(t, len, k, QCLOSE))) {
                depth--;
                k = f;
            } else
                k++;
        }
        if (depth)
            return;
        size_t w = skip_ws(t, len, k);
        if (at(t, len, w, "c\xC3\xADm\xC5\xB1")) /* "című" */
            w = skip_ws(t, len, skip_word(t, len, w));
        if (at(t, len, w, "alc\xC3\xADm") || at(t, len, w, "fejezet") ||
            at(t, len, w, "r\xC3\xA9sz")) {
            tk->type = K_TITLE;
            tk->e = skip_word(t, len, w);
        }
        return;
    }
    if (t[i] == '(') {
        size_t k = i + 1;
        while (k < len && digit(t[k]) && k - i < 5)
            k++;
        if (k == i + 1)
            return;
        while (k < len && lower(t[k]) && k - i < 7)
            k++;
        if (k >= len || t[k] != ')')
            return;
        tk->type = K_PAREN;
        put(tk->lo, t + i, k + 1 - i);
        tk->e = k + 1;
        size_t d = dash(t, len, tk->e);
        if (d && d < len && t[d] == '(') {
            size_t m = d + 1;
            while (m < len && (digit(t[m]) || lower(t[m])) && m - d < 6)
                m++;
            if (m < len && t[m] == ')') {
                put(tk->hi, t + d, m + 1 - d);
                tk->e = m + 1;
            }
        }
        return;
    }
    if (lower(t[i])) {
        size_t k = i;
        while (k < len && lower(t[k]) && k - i < 3)
            k++;
        if (k >= len || t[k] != ')' ||
            (k + 1 < len && !(ws(t[k + 1]) || t[k + 1] == ',' || dash(t, len, k + 1))))
            goto words;
        tk->type = K_LETTER;
        put(tk->lo, t + i, k + 1 - i);
        tk->e = k + 1;
        size_t d = dash(t, len, tk->e);
        if (d && d < len && lower(t[d])) {
            size_t m = d;
            while (m < len && lower(t[m]) && m - d < 3)
                m++;
            if (m < len && t[m] == ')') {
                put(tk->hi, t + d, m + 1 - d);
                tk->e = m + 1;
            }
        }
        return;
    }
    if (digit(t[i])) {
        size_t k = num_core(t, len, i);
        if (!k)
            return;
        size_t hb = 0, he = 0, lo_end = k;
        size_t d = dash(t, len, k);
        if (d && d + 1 < len && t[d] == ' ' && digit(t[d + 1]))
            d++; /* "a 204– 207. §": a space after the range's dash */
        if (d && d < len && digit(t[d])) {
            size_t k2 = num_core(t, len, d);
            if (k2 && k2 < len && t[k2] == '.') {
                hb = d;
                he = k2;
                k = k2;
            }
        }
        /* "11 . §": a stray space before the dot (an extraction fault, read as written) */
        size_t dot = k;
        if (dot + 1 < len && t[dot] == ' ' && t[dot + 1] == '.')
            dot++;
        if (dot >= len || t[dot] != '.' || (dot + 1 < len && digit(t[dot + 1])))
            return;
        tk->type = K_NUM;
        put(tk->lo, t + i, lo_end - i);
        if (hb)
            put(tk->hi, t + hb, he - hb);
        tk->e = dot + 1;
        return;
    }
    if (roman(t[i])) {
        size_t k = roman_core(t, len, i);
        if (!k || k >= len || t[k] != '.')
            goto words;
        size_t w = skip_ws(t, len, k + 1);
        if (!(at(t, len, w, "Fejezet") || at(t, len, w, "fejezet") || at(t, len, w, "FEJEZET")))
            return;
        tk->type = K_ROMAN;
        put(tk->lo, t + i, k - i);
        tk->e = k + 1;
        return;
    }
words:
    if (at(t, len, i, "bekezd\xC3\xA9s"))
        tk->type = K_N_PARA;
    else if (at(t, len, i, "alpont"))
        tk->type = K_N_SUBPOINT;
    else if (at(t, len, i, "pont"))
        tk->type = K_N_POINT;
    else if (at(t, len, i, "mell\xC3\xA9klet"))
        tk->type = K_N_ANNEX;
    else if (at(t, len, i, "alc\xC3\xADm"))
        tk->type = K_N_SUBTITLE;
    else if (at(t, len, i, "Fejezet") || at(t, len, i, "fejezet") || at(t, len, i, "FEJEZET"))
        tk->type = K_N_CHAPTER;
    else if (word_is(t, len, i, "sz\xC3\xA1m\xC3\xBA")) { /* "8. számú melléklet" */
        size_t w = skip_ws(t, len, skip_word(t, len, i));
        if (at(t, len, w, "mell\xC3\xA9klet")) {
            tk->type = K_N_ANNEX;
            tk->e = skip_word(t, len, w);
        }
        return;
    }
    if (tk->type)
        tk->e = skip_word(t, len, i);
}

/* ---- chains ------------------------------------------------------------------------------------
 */

enum { F_NONE = 0, F_NUM, F_ROMAN, F_PAREN, F_LETTER };

#define RUN_MAX 24u

typedef struct {
    uint8_t kind, level;
    bool title;
    size_t n;
    char lo[RUN_MAX][CA_LABEL_MAX], hi[RUN_MAX][CA_LABEL_MAX];
    bool sep_before; /* a separator between the previous group and this one */
} group;

typedef struct {
    vf_chain *out;
    vf_step ctx[4];
    bool has[4];
    bool title[4];
    /* "(1) és (2) bekezdés b) pontjában": a deeper unit after a list may
     * belong to each member (the distributive reading) or to the last only;
     * both readings are named. alt[l] holds the list's other members. */
    size_t nalt[4];
    char alt_lo[4][RUN_MAX][CA_LABEL_MAX], alt_hi[4][RUN_MAX][CA_LABEL_MAX];
    group prev;
    bool have_prev;
} builder;

static vf_path *new_path(vf_chain *c) {
    if (c->n >= VF_PATHS_MAX) {
        c->overflow = true;
        return NULL;
    }
    vf_path *p = &c->p[c->n++];
    memset(p, 0, sizeof *p);
    return p;
}

static void emit(builder *b, const group *g, size_t k) {
    vf_chain *c = b->out;
    size_t first = c->n;
    vf_path *p = new_path(c);
    if (!p)
        return;
    for (unsigned l = 0; l < g->level && l < 4; l++)
        if (b->has[l]) {
            p->s[p->n++] = b->ctx[l];
            p->title |= b->title[l];
        }
    vf_step *s = &p->s[p->n++];
    s->kind = g->kind;
    s->level = g->level;
    memcpy(s->lo, g->lo[k], CA_LABEL_MAX);
    memcpy(s->hi, g->hi[k], CA_LABEL_MAX);
    p->title |= g->title;
    /* the distributive readings: each ancestor list's other members */
    for (unsigned l = 0; l < g->level && l < 4; l++) {
        if (!b->has[l] || !b->nalt[l])
            continue;
        size_t last = c->n;
        for (size_t q = first; q < last; q++)
            for (size_t a = 0; a < b->nalt[l]; a++) {
                vf_path *v = new_path(c);
                if (!v)
                    return;
                *v = c->p[q];
                for (unsigned m = 0; m < v->n; m++)
                    if (v->s[m].level == l) {
                        memcpy(v->s[m].lo, b->alt_lo[l][a], CA_LABEL_MAX);
                        memcpy(v->s[m].hi, b->alt_hi[l][a], CA_LABEL_MAX);
                    }
            }
    }
}

static void add_group(builder *b, group *g) {
    if (b->have_prev) {
        group *p = &b->prev;
        if (!g->sep_before && g->level > p->level && p->n) {
            for (size_t k = 0; k + 1 < p->n; k++)
                emit(b, p, k);
            vf_step *s = &b->ctx[p->level];
            s->kind = p->kind;
            s->level = p->level;
            memcpy(s->lo, p->lo[p->n - 1], CA_LABEL_MAX);
            memcpy(s->hi, p->hi[p->n - 1], CA_LABEL_MAX);
            b->has[p->level] = true;
            b->title[p->level] = p->title;
            b->nalt[p->level] = p->n - 1;
            for (size_t k = 0; k + 1 < p->n; k++) {
                memcpy(b->alt_lo[p->level][k], p->lo[k], CA_LABEL_MAX);
                memcpy(b->alt_hi[p->level][k], p->hi[k], CA_LABEL_MAX);
            }
        } else
            for (size_t k = 0; k < p->n; k++)
                emit(b, p, k);
    }
    for (unsigned l = g->level; l < 4; l++) {
        b->has[l] = b->title[l] = false;
        b->nalt[l] = 0;
    }
    b->prev = *g;
    b->have_prev = true;
}

static void finish(builder *b) {
    if (b->have_prev)
        for (size_t k = 0; k < b->prev.n; k++)
            emit(b, &b->prev, k);
    b->have_prev = false;
}

static size_t chain_at(const unsigned char *t, size_t len, size_t from, vf_chain *out) {
    memset(out, 0, sizeof *out);
    builder b;
    memset(&b, 0, sizeof b);
    b.out = out;
    group run;
    memset(&run, 0, sizeof run);
    uint8_t form = F_NONE;
    bool sep = false, run_sep_before = false, any = false;
    size_t i = from, last_end = from;
    tok tk;
    for (unsigned guard = 0; guard < 256; guard++) {
        lex(t, len, i, &tk);
        uint8_t f = tk.type == K_NUM      ? F_NUM
                    : tk.type == K_ROMAN  ? F_ROMAN
                    : tk.type == K_PAREN  ? F_PAREN
                    : tk.type == K_LETTER ? F_LETTER
                                          : F_NONE;
        if (f) {
            if (form != F_NONE && (f != form || !sep)) {
                if (form != F_PAREN)
                    break; /* a number or letter run without its noun */
                run.kind = CA_PARAGRAPH;
                run.level = 1;
                add_group(&b, &run);
                any = true;
                memset(&run, 0, sizeof run);
                form = F_NONE;
            }
            if (form == F_NONE) {
                memset(&run, 0, sizeof run);
                run_sep_before = sep;
                form = f;
            }
            if (run.n >= RUN_MAX) {
                out->overflow = true;
                break;
            }
            memcpy(run.lo[run.n], tk.lo, CA_LABEL_MAX);
            memcpy(run.hi[run.n], tk.hi, CA_LABEL_MAX);
            run.n++;
            sep = false;
            i = last_end = tk.e;
            continue;
        }
        if (tk.type == K_SEP) {
            sep = true;
            i = tk.e;
            continue;
        }
        if (tk.type == K_TITLE) {
            if (form == F_PAREN) {
                run.kind = CA_PARAGRAPH;
                run.level = 1;
                add_group(&b, &run);
                any = true;
            } else if (form != F_NONE)
                break;
            memset(&run, 0, sizeof run);
            run.kind = CA_SUBTITLE;
            run.level = 0;
            run.title = true;
            run.n = 1;
            run.sep_before = sep;
            add_group(&b, &run);
            any = true;
            memset(&run, 0, sizeof run);
            form = F_NONE;
            sep = false;
            i = last_end = tk.e;
            continue;
        }
        if (tk.type >= K_N_SECTION && form != F_NONE) {
            uint8_t kind = CA_NONE, level = 0;
            switch (tk.type) {
            case K_N_SECTION:
                if (form == F_NUM)
                    kind = CA_SECTION;
                break;
            case K_N_PARA:
                if (form == F_PAREN)
                    kind = CA_PARAGRAPH, level = 1;
                break;
            case K_N_POINT:
            case K_N_SUBPOINT:
                if (form == F_NUM || form == F_LETTER) {
                    kind = CA_POINT;
                    level = tk.type == K_N_SUBPOINT ? 3 : 2;
                    /* a point directly under a point is its subpoint */
                    if (level == 2 && b.have_prev && b.prev.level == 2 && !run_sep_before)
                        level = 3;
                }
                break;
            case K_N_ANNEX:
                if (form == F_NUM || form == F_ROMAN)
                    kind = CA_ANNEX;
                break;
            case K_N_SUBTITLE:
                if (form == F_NUM)
                    kind = CA_SUBTITLE;
                break;
            case K_N_CHAPTER:
                if (form == F_ROMAN)
                    kind = CA_CHAPTER;
                break;
            default:
                break;
            }
            if (kind == CA_NONE)
                break;
            run.kind = kind;
            run.level = level;
            run.sep_before = run_sep_before;
            /* "az 58. §–65. §", "a 141. § –146. §": a range written with both designators */
            if (kind == CA_SECTION && run.n && run.hi[run.n - 1][0] == '\0') {
                size_t p = tk.e;
                while (p < len && (t[p] == ' ' || t[p] == '\t'))
                    p++;
                size_t d = dash(t, len, p);
                if (d) {
                    while (d < len && (t[d] == ' ' || t[d] == '\t'))
                        d++;
                    tok t2, t3;
                    lex(t, len, d, &t2);
                    if (t2.type == K_NUM && t2.b == d && !t2.hi[0]) {
                        lex(t, len, t2.e, &t3);
                        if (t3.type == K_N_SECTION) {
                            memcpy(run.hi[run.n - 1], t2.lo, CA_LABEL_MAX);
                            tk.e = t3.e;
                        }
                    }
                }
            }
            if (kind == CA_POINT && form == F_NUM)
                for (size_t k = 0; k < run.n; k++) { /* "3.7." as the canonical point label */
                    size_t l = strlen(run.lo[k]);
                    if (l + 1 < CA_LABEL_MAX) {
                        run.lo[k][l] = '.';
                        run.lo[k][l + 1] = '\0';
                    } else
                        run.lo[k][0] = '\0';
                    l = strlen(run.hi[k]);
                    if (l && l + 1 < CA_LABEL_MAX) {
                        run.hi[k][l] = '.';
                        run.hi[k][l + 1] = '\0';
                    }
                }
            add_group(&b, &run);
            any = true;
            memset(&run, 0, sizeof run);
            form = F_NONE;
            sep = false;
            i = last_end = tk.e;
            continue;
        }
        break;
    }
    if (form == F_PAREN) {
        run.kind = CA_PARAGRAPH;
        run.level = 1;
        run.sep_before = run_sep_before;
        add_group(&b, &run);
        any = true;
    }
    finish(&b);
    if (!any)
        out->n = 0;
    out->begin = from;
    out->end = last_end;
    return out->n;
}

size_t cik_vf_chain(const unsigned char *t, size_t len, size_t from, size_t limit, vf_chain *out) {
    memset(out, 0, sizeof *out);
    if (!t || from >= len)
        return 0;
    if (limit > len)
        limit = len;
    for (size_t i = from; i < limit; i++) {
        if (i > from && wordc(t[i - 1]) && !(t[i - 1] >= 0x80))
            continue; /* not at a word's start */
        if (!(digit(t[i]) || t[i] == '(' || lower(t[i]) || roman(t[i]) || t[i] == 0xE2))
            continue;
        if (chain_at(t, len, i, out))
            return out->n;
    }
    memset(out, 0, sizeof *out);
    return 0;
}

/* ---- matching a target address against a chain (scope.c, formal/scope) ------------------- */

/* The label of a new unit at i ("3.7.", "48/M. §", "(6a)", "b)", "IV/A. FEJEZET"), as the
 * canonical label of a unit of kind `kind`. */
static bool label_here(const unsigned char *t, size_t len, size_t i, uint8_t kind,
                       char out[CA_LABEL_MAX]) {
    tok tk;
    lex(t, len, i, &tk);
    if (tk.b != skip_ws(t, len, i))
        return false; /* an article: not a label */
    switch (tk.type) {
    case K_NUM:
        if (kind == CA_POINT) {
            size_t l = strlen(tk.lo);
            if (l + 1 >= CA_LABEL_MAX)
                return false;
            memcpy(out, tk.lo, l);
            out[l] = '.';
            out[l + 1] = '\0';
        } else
            memcpy(out, tk.lo, CA_LABEL_MAX);
        return true;
    case K_PAREN:
    case K_LETTER:
    case K_ROMAN:
        memcpy(out, tk.lo, CA_LABEL_MAX);
        return true;
    default:
        return false;
    }
}

static const char *last_label(const cik_addr *a, uint8_t *kind) {
    if (a->n == 0)
        return NULL;
    *kind = a->e[a->n - 1].kind;
    return a->e[a->n - 1].label;
}

/* the carrier's own text after its label ("f) " in "f) 84. § …") */
static size_t after_own_label(const unsigned char *t, size_t len, size_t b, size_t e) {
    size_t i = skip_ws(t, len, b);
    tok tk;
    lex(t, len, i, &tk);
    if ((tk.type == K_LETTER || tk.type == K_PAREN) && tk.b == i)
        return tk.e;
    if (tk.type == K_NUM && tk.b == i) {
        tok n2;
        lex(t, len, tk.e, &n2);
        if (n2.type == K_N_SECTION)
            return n2.e;
        return tk.e;
    }
    return i < e ? i : e;
}

/* After the verifier's chain, before the instruction's own words ("szövegrész",
 * "helyébe", "hatályát", "a következő", "kiegészül", "lép") and outside quotation marks:
 * does a designator word follow (a point, row, sentence, column, a named part)? Then the
 * chain stopped short of the unit the text designates ("2. § (1) bekezdés 36g. pontjában",
 * "1. számú melléklet „A változat” rész F. pont III/1. sor"): the address is not
 * established. */
static bool designation_continues(const unsigned char *t, size_t len, size_t from) {
    static const char *const stop[] = {"sz\xC3\xB6veg",   "hely\xC3\xA9\x62\x65", "hat\xC3\xA1ly",
                                       "k\xC3\xB6vetkez", "kieg\xC3\xA9sz",       "l\xC3\xA9p",
                                       "helyett",         "megsz\xC3\xBCn"};
    static const char *const des[] = {"pont",   "alpont", "sor",        "mondat",
                                      "oszlop", "cell",   "r\xC3\xA9sz"};
    size_t end = from + 240 < len ? from + 240 : len;
    bool quoted = false;
    /* the chain's own head noun ("b) | pontja", "(1) | bekezdésében") is not a continuation */
    from = skip_ws(t, len, from);
    for (size_t k = 0; k < sizeof des / sizeof des[0]; k++)
        if (at(t, len, from, des[k]) || at(t, len, from, "bekezd")) {
            from = skip_word(t, len, from);
            break;
        }
    for (size_t i = from; i < end; i++) {
        if (i + 2 < len && t[i] == 0xE2 && t[i + 1] == 0x80 && t[i + 2] == 0x9E) { /* „ */
            quoted = true;
            continue;
        }
        if (i + 2 < len && t[i] == 0xE2 && t[i + 1] == 0x80 && t[i + 2] == 0x9D) { /* ” */
            quoted = false;
            continue;
        }
        if (quoted)
            continue;
        /* a list item's end: ",", ";", "." before a digit, a capital or a line break; a
         * new unit's "§" */
        if (t[i] == ',' || t[i] == ';' || (t[i] == 0xC2 && i + 1 < len && t[i + 1] == 0xA7))
            return false;
        if (t[i] == '.' && i + 1 < len && (t[i + 1] == '\n' || t[i + 1] == '\r'))
            return false;
        if (t[i] == '.' && i + 2 < len && t[i + 1] == ' ' && (digit(t[i + 2]) || upper(t[i + 2])))
            return false;
        if (i > 0 && wordc(t[i - 1]))
            continue;
        for (size_t k = 0; k < sizeof stop / sizeof stop[0]; k++)
            if (at(t, len, i, stop[k]))
                return false;
        for (size_t k = 0; k < sizeof des / sizeof des[0]; k++)
            if (at(t, len, i, des[k]))
                return true;
    }
    return false;
}

/* Which paths of a chain are exact. The last unit path is inexact when the designation
 * goes on past the chain's end (designation_continues); a unit path followed by a title
 * path (a named part, "„A változat” rész") is inexact. */
static void exactness(const vf_context *c, const vf_chain *ch, size_t end, bool *exact) {
    for (size_t k = 0; k < ch->n; k++)
        exact[k] = !(k + 1 < ch->n && ch->p[k + 1].title);
    size_t last = ch->n;
    while (last > 0 && ch->p[last - 1].title)
        last--;
    if (last > 0 && designation_continues(c->t, c->len, end))
        exact[last - 1] = false;
}

/* The target (or both ends of a range) against the paths: contradicted if either is
 * named by no path, unread if either only by an inexact one. */
static uint8_t scope_of(const vf_path *p, size_t n, const bool *exact, const cik_addr *from,
                        const cik_addr *to, bool range) {
    vf_levels lf, lt;
    if (!cik_vf_levels(from, &lf) || (range && !cik_vf_levels(to, &lt)))
        return VF_CONTRADICTED;
    uint8_t a = cik_vf_scope(p, n, exact, &lf),
            b = range ? cik_vf_scope(p, n, exact, &lt) : VF_CONFIRMED;
    if (a == VF_CONTRADICTED || b == VF_CONTRADICTED)
        return VF_CONTRADICTED;
    return a == VF_UNREAD || b == VF_UNREAD ? VF_UNREAD : VF_CONFIRMED;
}

/* Is the chain ending at `end` an establishing reference ("159. § (22) bekezdésével
 * megállapított …", "16. §-ával módosított …")? It names the provision that set the wording,
 * not a target. */
static bool establishing_word(const unsigned char *t, size_t len, size_t i) {
    return at(t, len, i, "meg\xC3\xA1llap\xC3\xADtott") ||
           at(t, len, i, "m\xC3\xB3\x64os\xC3\xADtott") || at(t, len, i, "beiktatott");
}

static bool establishing_after(const unsigned char *t, size_t len, size_t end) {
    size_t i = skip_ws(t, len, end);
    if (establishing_word(t, len, i))
        return true;
    if (i < len && t[i] == '-') /* "§-ával" */
        i++;
    i = skip_word(t, len, i); /* the head noun, inflected ("bekezdésével") */
    i = skip_ws(t, len, i);
    return establishing_word(t, len, i);
}

static uint8_t check_address(const vf_context *c, const am_edit *e) {
    if (e->target_count == 0 || e->target_count > AM_TARGETS_MAX)
        return VF_UNREAD;
    bool unread = false;
    for (uint32_t k = 0; k < e->target_count; k++) {
        const am_target *tg = &e->targets[k];
        cik_addr from, to;
        if (!cik_addr_parse(tg->from, strlen(tg->from), &from))
            return VF_CONTRADICTED; /* not a canonical address */
        bool range = tg->to[0] != '\0';
        if (range && !cik_addr_parse(tg->to, strlen(tg->to), &to))
            return VF_CONTRADICTED;
        size_t eb = (size_t)tg->ev.begin, ee = (size_t)tg->ev.end;
        if (ee <= eb || ee > c->len) {
            unread = true;
            continue;
        }
        switch (tg->ev_kind) {
        case AC_EV_INSTRUMENT:
            if (from.n != 0)
                return VF_CONTRADICTED; /* a whole-instrument target names no unit */
            continue;
        case AC_EV_LABEL: {
            uint8_t kind;
            const char *want = last_label(&from, &kind);
            char got[CA_LABEL_MAX];
            if (!want || !label_here(c->t, c->len, eb, kind, got)) {
                unread = true;
                continue;
            }
            if (cik_label_cmp(kind, got, want) != 0)
                return VF_CONTRADICTED; /* "3.7." given as "3." */
            continue;
        }
        case AC_EV_CITED:
        case AC_EV_CONTEXT: {
            vf_chain *chp = &c->scratch[0];
#define ch (*chp)
            if (!cik_vf_chain(c->t, c->len, eb, ee, &ch) || ch.overflow) {
                unread = true;
                continue;
            }
            /* a chain that went on into the next list item's label ("pontja,\nb)") ends at
             * the item's separator */
            size_t cend = ch.end;
            for (size_t i = ee; i < ch.end; i++)
                if (c->t[i] == ',' || c->t[i] == ';' || c->t[i] == '\n') {
                    cend = i;
                    break;
                }
            /* at the evidence's end: the verifier's chain reads on past the verb */
            if (establishing_after(c->t, c->len, ee)) {
                unread = true;
                continue;
            }
            bool *ex = c->exact;
            exactness(c, &ch, cend, ex);
            uint8_t st = scope_of(ch.p, ch.n, ex, &from, &to, range);
            if (st == VF_CONTRADICTED)
                return VF_CONTRADICTED;
            if (st == VF_UNREAD)
                unread = true;
#undef ch
            continue;
        }
        case AC_EV_PARENT: {
            /* the parent's chain, refined by the item's own designators */
            vf_chain *pcp = &c->scratch[1], *icp = &c->scratch[2];
#define pc (*pcp)
#define ic (*icp)
            size_t np = cik_vf_chain(c->t, c->len, eb, ee, &pc);
            size_t ib = after_own_label(c->t, c->len, (size_t)e->carrier_span.begin,
                                        (size_t)e->carrier_span.end);
            size_t ni = 0;
            tok first;
            lex(c->t, c->len, ib, &first);
            if (first.type != K_END && first.type != K_SEP && first.type < K_N_SECTION)
                ni = chain_at(c->t, c->len, first.b, &ic);
            if (pc.overflow || (ni && ic.overflow)) {
                unread = true;
                continue;
            }
            /* a pending instruction's provision ("Étv. mód. 62. § (2) bekezdésével
             * megállapított Étv. a) 62. § (6) …"): the target is the parent's unit; the
             * item names what the instruction acts on (kept apart, instruction_acts_on) */
            if (e->instruction_acts_on[0])
                ni = 0;
            if (!ni) {
                if (!np) {
                    unread = true;
                    continue;
                }
                bool *ex = c->exact;
                exactness(c, &pc, pc.end, ex);
                uint8_t st = scope_of(pc.p, pc.n, ex, &from, &to, range);
                if (st == VF_CONTRADICTED)
                    return VF_CONTRADICTED;
                if (st == VF_UNREAD)
                    unread = true;
                continue;
            }
            /* the item's paths, under the parent's (one parent path at most) */
            if (np > 1) {
                unread = true;
                continue;
            }
            bool *ex = c->exact;
            exactness(c, &ic, ic.end, ex); /* before the paths are joined: titles are the item's */
            for (size_t q = 0; q < ic.n && np; q++) {
                vf_path p = ic.p[q], m = pc.p[0];
                unsigned minl = p.n ? p.s[0].level : 0;
                vf_path j;
                memset(&j, 0, sizeof j);
                for (unsigned s = 0; s < m.n && j.n < VF_STEPS_MAX; s++)
                    if (m.s[s].level < minl)
                        j.s[j.n++] = m.s[s];
                for (unsigned s = 0; s < p.n && j.n < VF_STEPS_MAX; s++)
                    j.s[j.n++] = p.s[s];
                j.title = m.title || p.title;
                ic.p[q] = j;
            }
            uint8_t st = scope_of(ic.p, ic.n, ex, &from, &to, range);
            if (st == VF_CONTRADICTED)
                return VF_CONTRADICTED;
            if (st == VF_UNREAD)
                unread = true;
#undef pc
#undef ic
            continue;
        }
        default:
            unread = true;
            continue;
        }
    }
    return unread ? VF_UNREAD : VF_CONFIRMED;
}

/* ---- the governing instrument (C2) ------------------------------------------------------- */

/* The instrument of a target address: "TV/2011/85 § 2 (2)" -> "TV/2011/85". */
static void inst_of(const char *addr, char out[VF_KEY_MAX]) {
    size_t n = 0;
    while (addr[n] && addr[n] != ' ' && n + 1 < VF_KEY_MAX)
        n++;
    memcpy(out, addr, n);
    out[n] = '\0';
}

static uint8_t check_instrument(const vf_context *c, const char *key, const am_edit *e,
                                char inst[8][VF_KEY_MAX]) {
    if (e->target_count == 0 || e->target_count > AM_TARGETS_MAX)
        return VF_UNREAD;
    bool unread = false, contradicted = false;
    for (uint32_t k = 0; k < e->target_count; k++) {
        const am_target *tg = &e->targets[k];
        char want[VF_KEY_MAX], got[VF_KEY_MAX], want_to[VF_KEY_MAX];
        inst_of(tg->from, want);
        if (k < 8)
            inst[k][0] = '\0';
        if (tg->to[0]) {
            inst_of(tg->to, want_to);
            if (strcmp(want, want_to) != 0)
                return VF_CONTRADICTED; /* a range across instruments */
        }
        size_t eb = (size_t)tg->ev.begin, ee = (size_t)tg->ev.end;
        if (ee <= eb || ee > c->len) {
            unread = true;
            continue;
        }
        size_t cb = (size_t)e->carrier_span.begin, at = eb;
        if (tg->ev_kind == AC_EV_INSTRUMENT) {
            /* the evidence is the designation or short name itself */
            vf_inst d;
            if (cik_vf_designation(c->t, c->len, eb, &d))
                memcpy(got, d.key, VF_KEY_MAX);
            else if (cik_vf_governing(c, key, eb, eb, got) != VF_CONFIRMED) {
                unread = true;
                continue;
            }
            if (k < 8)
                memcpy(inst[k], got, VF_KEY_MAX);
            if (strcmp(got, want) != 0)
                contradicted = true;
            continue;
        }
        if (tg->ev_kind == AC_EV_LABEL) {
            /* an inserted unit's label: the instruction's words, up to their colon ("…
             * egészül ki:") or the quotation; the frame after it ("(E rendelet
             * alkalmazásában:)") is the amended unit's, not a designation */
            at = cb;
            while (at < c->len && at < (size_t)e->carrier_span.end && !cik_vf_quoted(c, at) &&
                   c->t[at] != ':')
                at++;
        }
        if (cik_vf_governing(c, key, cb, at, got) != VF_CONFIRMED) {
            unread = true;
            continue;
        }
        if (k < 8)
            memcpy(inst[k], got, VF_KEY_MAX);
        if (strcmp(got, want) != 0)
            contradicted = true; /* read on: a correction needs every target's instrument */
    }
    return contradicted ? VF_CONTRADICTED : unread ? VF_UNREAD : VF_CONFIRMED;
}

/* ---- the carrier's address, rebuilt (item S) ------------------------------------------------- */

static int line_cmp_pos(const vf_line *l, size_t pos) {
    return l->at < pos ? -1 : l->at > pos ? 1 : 0;
}

/* the last line opening at or before pos */
static size_t line_before(const vf_context *c, size_t pos) {
    size_t lo = 0, hi = c->nlines;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        if (line_cmp_pos(&c->lines[mid], pos) <= 0)
            lo = mid + 1;
        else
            hi = mid;
    }
    return lo ? lo - 1 : SIZE_MAX;
}

/* Item Q: is the carrier's quotation boundary established? Not when the carrier holds the
 * opening mark of a quotation the verifier had to close by recovery (its own quotation's
 * end is not in the text), nor when it overlaps a doubtful recovery: one followed, before the
 * next own section, by a closing mark at depth 0 (the quotation went on past the recovery
 * point: the recovery may have cut it). */
static bool quote_uncertain(const vf_context *c, size_t b, size_t e) {
    for (size_t r = 0; r < c->nrecover; r++) {
        size_t o = c->recover[r][0], p = c->recover[r][1];
        if (o >= b && o < e)
            return true;      /* the operation whose quotation never closed */
        size_t next = c->len; /* the next own section after the recovery */
        for (size_t k = 0; k < c->nlines; k++)
            if (c->lines[k].at > p && c->lines[k].kind == CA_SECTION) {
                next = c->lines[k].at;
                break;
            }
        for (size_t q = 0; q < c->norphan; q++)
            if (c->orphan[q] > p && c->orphan[q] < next && b < c->orphan[q] && e > o)
                return true; /* a doubtful recovery, and the carrier lies in its region */
    }
    return false;
}

static uint8_t check_carrier(const vf_context *c, const char *key, const am_edit *e) {
    if (quote_uncertain(c, (size_t)e->carrier_span.begin, (size_t)e->carrier_span.end))
        return VF_UNREAD;
    cik_addr a;
    if (!cik_addr_parse(e->carrier, strlen(e->carrier), &a) ||
        strncmp(a.instrument, key, CA_KEY_MAX) != 0)
        return VF_CONTRADICTED;
    size_t u = cik_addr_first_unit(&a);
    if (a.n == 0)
        return VF_CONFIRMED; /* the instrument itself (a court's decision): the key matched */
    if (u == a.n)
        return VF_UNREAD;
    size_t b = skip_ws(c->t, c->len, (size_t)e->carrier_span.begin);
    size_t li = line_before(c, b);
    if (li == SIZE_MAX || c->lines[li].at != b)
        return VF_CONTRADICTED; /* the carrier does not open with a unit's label */
    /* the carrier's own label, then each ancestor, nearest first */
    size_t j = a.n;
    size_t pos = li;
    bool own = true;
    while (j-- > u) {
        const ca_elem *want = &a.e[j];
        /* the nearest line at or before pos of the wanted kind (points by letters or numbers) */
        size_t k = pos;
        bool found = false;
        for (;;) {
            const vf_line *l = &c->lines[k];
            bool same_kind = l->kind == want->kind;
            if (same_kind) {
                if (cik_label_cmp(want->kind, l->label, want->label) == 0) {
                    found = true;
                    break;
                }
                /* a different label of the same kind: for the carrier's own label, or for an
                 * ancestor that is not a point (points of several levels interleave), it is
                 * not this unit */
                if (own || want->kind != CA_POINT)
                    break;
            }
            /* an annex lies outside every section: a section is never found past one */
            if (!own && l->kind == CA_ANNEX && want->kind == CA_SECTION)
                break;
            /* passing a section (or annex) boundary ends every search below it */
            if (!own && (l->kind == CA_SECTION || l->kind == CA_ANNEX) &&
                want->kind != CA_SECTION && want->kind != CA_ANNEX)
                break;
            if (k == 0)
                break;
            k--;
        }
        if (!found)
            return VF_CONTRADICTED;
        own = false;
        pos = k;
    }
    /* no paragraph between the section and a point the address puts directly under it */
    bool has_para = false;
    for (size_t q = u; q < a.n; q++)
        has_para |= a.e[q].kind == CA_PARAGRAPH;
    if (!has_para && a.e[u].kind == CA_SECTION && a.n > u + 1)
        for (size_t k = pos + 1; k <= li; k++)
            if (c->lines[k].kind == CA_PARAGRAPH && c->lines[k].at < b)
                return VF_CONTRADICTED;
    return VF_CONFIRMED;
}

/* ---- per-instrument context ---------------------------------------------------------------- */

/* Does a unit's own text open at i (after its label)? A heading line ends
 * there; a provision opens with a capital, a paragraph, a number, a quotation
 * or brackets. A reference broken over a line ("… a 37/A. §\n(3)
 * bekezdésének …") continues in lower case. */
static bool opens_text(const unsigned char *t, size_t len, size_t i) {
    while (i < len && (t[i] == ' ' || t[i] == '\t'))
        i++;
    if (i >= len || t[i] == '\n' || t[i] == '\r')
        return true;
    unsigned char c = t[i];
    if (c == '(') { /* "(1) A …": a paragraph label, then its own text */
        size_t k = i + 1;
        while (k < len && digit(t[k]))
            k++;
        while (k < len && lower(t[k]) && k - i < 6)
            k++;
        if (k == i + 1 || k >= len || t[k] != ')' || k + 1 >= len || !ws(t[k + 1]))
            return false;
        i = k + 1;
        while (i < len && (t[i] == ' ' || t[i] == '\t'))
            i++;
        if (i >= len || t[i] == '\n' || t[i] == '\r')
            return true;
        c = t[i];
        if (upper(c) || at(t, len, i, QOPEN))
            return true;
        return (c == 0xC3 && i + 1 < len && t[i + 1] >= 0x80 && t[i + 1] <= 0x9F) ||
               (c == 0xC5 && i + 1 < len && (t[i + 1] == 0x90 || t[i + 1] == 0xB0));
    }
    if (digit(c)) {
        /* "145. § 1–4. pontja, …": a citation going on over a line, not a provision's text */
        size_t k = i;
        while (k < len && (digit(t[k]) || t[k] == '.' || t[k] == '/' || dash(t, len, k)))
            k = dash(t, len, k) ? dash(t, len, k) : k + 1;
        while (k < len && (t[k] == ' ' || t[k] == '\t'))
            k++;
        return !(at(t, len, k, "pont") || at(t, len, k, "alpont") || at(t, len, k, SECT) ||
                 at(t, len, k, "bekezd\xC3\xA9s") || (k < len && t[k] == ',') ||
                 at(t, len, k, "\xC3\xA9s "));
    }
    if (upper(c) || c == '[')
        return true;
    if (at(t, len, i, QOPEN))
        return true;
    if (c == 0xC3 && i + 1 < len && t[i + 1] >= 0x80 && t[i + 1] <= 0x9F)
        return true; /* Á É Í Ó Ö Ú Ü */
    if (c == 0xC5 && i + 1 < len && (t[i + 1] == 0x90 || t[i + 1] == 0xB0))
        return true; /* Ő Ű */
    return false;
}

/* After a label at e: a designator word or a list connective continues a
 * reference broken over a line ("f) pontjában,", "9.1. és 10.1. pontjában"),
 * which opens no unit. */
static bool continues_reference(const unsigned char *t, size_t len, size_t e) {
    size_t w = e;
    while (w < len && (t[w] == ' ' || t[w] == '\t'))
        w++;
    if (w < len && (t[w] == ',' || t[w] == ';'))
        return true;
    if (dash(t, len, e)) /* "1–4.": attached; "14. – az …" is an item's text */
        return true;
    static const char *const words[] = {"pont",
                                        "alpont",
                                        "bekezd\xC3\xA9s",
                                        SECT,
                                        "mell\xC3\xA9klet",
                                        "sz\xC3\xA1m\xC3\xBA",
                                        "alc\xC3\xADm",
                                        "\xC3\xA9s ",
                                        "valamint",
                                        "illetve",
                                        "tov\xC3\xA1\x62\x62\xC3\xA1"};
    for (size_t k = 0; k < sizeof words / sizeof words[0]; k++)
        if (at(t, len, w, words[k]))
            return true;
    return false;
}

/* After a number at e: a month or "évi" ("2013. szeptember 1-jén", "2011. évi"): a
 * date or a year, broken over a line, never a point's label. */
static bool date_follows(const unsigned char *t, size_t len, size_t e) {
    static const char *const words[] = {"janu\xC3\xA1r",        "febru\xC3\xA1r", "m\xC3\xA1rcius",
                                        "\xC3\xA1prilis",       "m\xC3\xA1jus",   "j\xC3\xBAnius",
                                        "j\xC3\xBAlius",        "augusztus",      "szeptember",
                                        "okt\xC3\xB3\x62\x65r", "november",       "december",
                                        "\xC3\xA9vi ",          "napon",          "napj\xC3\xA1n",
                                        "h\xC3\xB3nap"};
    size_t w = e;
    while (w < len && (t[w] == ' ' || t[w] == '\t'))
        w++;
    for (size_t k = 0; k < sizeof words / sizeof words[0]; k++)
        if (at(t, len, w, words[k]))
            return true;
    return false;
}

/* An annex's heading: "1. melléklet a 12/2020. (I. 5.) FM rendelethez", its
 * line ending in "-hoz", "-hez" or "-höz". */
static bool annex_heading(const unsigned char *t, size_t len, size_t from) {
    size_t e = from;
    while (e < len && t[e] != '\n')
        e++;
    while (e > from && ws(t[e - 1]))
        e--;
    return (e >= from + 3 &&
            (memcmp(t + e - 3, "hoz", 3) == 0 || memcmp(t + e - 3, "hez", 3) == 0)) ||
           (e >= from + 4 && memcmp(t + e - 4, "h\xC3\xB6z", 4) == 0);
}

/* the label opening a line at i, outside quotations */
static bool line_label(const unsigned char *t, size_t len, size_t i, vf_line *l) {
    memset(l, 0, sizeof *l);
    l->at = i;
    tok tk;
    lex(t, len, i, &tk);
    if (tk.b != i || tk.hi[0])
        return false;
    tok n2;
    switch (tk.type) {
    case K_NUM: {
        size_t w = skip_ws(t, len, tk.e), se = at(t, len, w, SECT);
        if (se && (se >= len || ws(t[se])) && opens_text(t, len, se)) {
            l->kind = CA_SECTION;
            memcpy(l->label, tk.lo, CA_LABEL_MAX);
            return true;
        }
        lex(t, len, tk.e, &n2);
        if (n2.type == K_N_ANNEX && annex_heading(t, len, n2.e)) {
            l->kind = CA_ANNEX;
            memcpy(l->label, tk.lo, CA_LABEL_MAX);
            return true;
        }
        if (tk.e < len && ws(t[tk.e]) && !continues_reference(t, len, tk.e) &&
            !date_follows(t, len, tk.e)) {
            /* "3." opening a numbered point */
            size_t n = strlen(tk.lo);
            if (n + 1 >= CA_LABEL_MAX || strchr(tk.lo, '/') || strchr(tk.lo, ':'))
                return false;
            l->kind = CA_POINT;
            memcpy(l->label, tk.lo, n);
            l->label[n] = '.';
            return true;
        }
        return false;
    }
    case K_ROMAN: /* "IV. FEJEZET", "IV/A. Fejezet": a chapter's heading, alone on its line */
        lex(t, len, tk.e, &n2);
        if (n2.type == K_N_CHAPTER) {
            size_t e2 = n2.e;
            while (e2 < len && (t[e2] == ' ' || t[e2] == '\t' || t[e2] == '\r'))
                e2++;
            if (e2 >= len || t[e2] == '\n') {
                l->kind = CA_CHAPTER;
                memcpy(l->label, tk.lo, CA_LABEL_MAX);
                return true;
            }
        }
        return false;
    case K_PAREN:
        if (tk.e < len && ws(t[tk.e]) && opens_text(t, len, tk.e)) {
            l->kind = CA_PARAGRAPH;
            memcpy(l->label, tk.lo, CA_LABEL_MAX);
            return true;
        }
        return false;
    case K_LETTER:
        if (tk.e < len && ws(t[tk.e]) && !continues_reference(t, len, tk.e)) {
            l->kind = CA_POINT;
            memcpy(l->label, tk.lo, CA_LABEL_MAX);
            return true;
        }
        return false;
    default:
        return false;
    }
}

/* The label after l in a list: "f)" → "g)", "fa)" → "fb)", "20." → "21."; false when none. */
static bool next_label(const char *l, char out[CA_LABEL_MAX]) {
    size_t n = strlen(l);
    if (n < 2 || n + 2 > CA_LABEL_MAX)
        return false;
    memcpy(out, l, n + 1);
    if (l[n - 1] == ')') {
        if (!lower((unsigned char)l[n - 2]) || l[n - 2] == 'z')
            return false;
        out[n - 2]++;
        return true;
    }
    if (l[n - 1] != '.' || strchr(l, '.') != l + n - 1)
        return false;
    unsigned v = 0;
    for (size_t i = 0; i + 1 < n; i++) {
        if (!digit((unsigned char)l[i]) || v > 100000u)
            return false;
        v = v * 10 + (unsigned)(l[i] - '0');
    }
    int w = snprintf(out, CA_LABEL_MAX, "%u.", v + 1);
    return w > 0 && (size_t)w < CA_LABEL_MAX;
}

/* Does the line before position i end an instruction's item ("… szöveg,",
 * "… szövegrész;")? */
static bool ends_item(const unsigned char *t, size_t i) {
    size_t k = i;
    while (k > 0 && ws(t[k - 1]))
        k--;
    if (k == 0 || !(t[k - 1] == ',' || t[k - 1] == ';' || t[k - 1] == '.'))
        return false;
    k--;
    static const char *const ends[] = {"sz\xC3\xB6veg", "sz\xC3\xB6vegr\xC3\xA9sz",
                                       "sz\xC3\xB6vegek", "sz\xC3\xB6vegr\xC3\xA9szek",
                                       "sz\xC3\xB6veggel"};
    if (k >= 3 && (memcmp(t + k - 3, QCLOSE, 3) == 0))
        return true; /* "… helyébe „az Nkt. 3. mellékletében”," */
    for (size_t e = 0; e < sizeof ends / sizeof ends[0]; e++) {
        size_t n = strlen(ends[e]);
        if (k >= n && memcmp(t + k - n, ends[e], n) == 0 && (k == n || !wordc(t[k - n - 1])))
            return true;
    }
    return false;
}

/* The paragraph after "(12)": "(13)"; false for "(6a)" and the like. */
static bool next_paragraph(const char *l, char out[CA_LABEL_MAX]) {
    size_t n = strlen(l);
    if (n < 3 || l[0] != '(' || l[n - 1] != ')')
        return false;
    unsigned v = 0;
    for (size_t i = 1; i + 1 < n; i++) {
        if (!digit((unsigned char)l[i]) || v > 100000u)
            return false;
        v = v * 10 + (unsigned)(l[i] - '0');
    }
    int w = snprintf(out, CA_LABEL_MAX, "(%u)", v + 1);
    return w > 0 && (size_t)w < CA_LABEL_MAX;
}

/* Does the line before position i end with a closing quotation mark ("…”",
 * "…”.", "…”;")? */
static bool ends_quote(const unsigned char *t, size_t i) {
    size_t k = i;
    while (k > 0 && ws(t[k - 1]))
        k--;
    if (k > 0 && (t[k - 1] == '.' || t[k - 1] == ';' || t[k - 1] == ','))
        k--;
    return k >= 3 && memcmp(t + k - 3, QCLOSE, 3) == 0;
}

/* a plain section number ("12"), or 0 for "12/A", "6:519" */
static unsigned section_number(const char *l) {
    unsigned v = 0;
    for (size_t i = 0; l[i]; i++) {
        if (!digit((unsigned char)l[i]) || v > 100000u)
            return 0;
        v = v * 10 + (unsigned)(l[i] - '0');
    }
    return v;
}

/* Records a quotation [b, e); nonzero when out of memory. */
static int push_span(const cik_alloc *a, vf_context *c, size_t *cap, size_t b, size_t e) {
    if (c->nq == *cap) {
        size_t nc = *cap ? *cap * 2 : 64, bytes;
        if (cik_mul_overflow(nc, 2 * sizeof *c->qspan, &bytes))
            return 1;
        size_t *p = cik_realloc(a, c->qspan, bytes);
        if (!p)
            return 1;
        c->qspan = p;
        *cap = nc;
    }
    c->qspan[2 * c->nq] = b;
    c->qspan[2 * c->nq + 1] = e;
    c->nq++;
    return 0;
}

bool cik_vf_quoted(const vf_context *c, size_t i) {
    size_t lo = 0, hi = c->nq;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        if (c->qspan[2 * mid + 1] <= i)
            lo = mid + 1;
        else
            hi = mid;
    }
    return lo < c->nq && c->qspan[2 * lo] <= i;
}

static int push_recovery(const cik_alloc *a, vf_context *c, size_t *cap, size_t open, size_t at_) {
    if (c->nrecover == *cap) {
        size_t nc = *cap ? *cap * 2 : 8, bytes;
        if (cik_mul_overflow(nc, sizeof *c->recover, &bytes))
            return 1;
        size_t (*p)[2] = cik_realloc(a, c->recover, bytes);
        if (!p)
            return 1;
        c->recover = p;
        *cap = nc;
    }
    c->recover[c->nrecover][0] = open;
    c->recover[c->nrecover][1] = at_;
    c->nrecover++;
    return 0;
}

static int push_orphan(const cik_alloc *a, vf_context *c, size_t *cap, size_t at_) {
    if (c->norphan == *cap) {
        size_t nc = *cap ? *cap * 2 : 8, bytes;
        if (cik_mul_overflow(nc, sizeof *c->orphan, &bytes))
            return 1;
        size_t *p = cik_realloc(a, c->orphan, bytes);
        if (!p)
            return 1;
        c->orphan = p;
        *cap = nc;
    }
    c->orphan[c->norphan++] = at_;
    return 0;
}

/* Is the line at s an own instruction ("Az R3. 1. §-a a következő (2a) bekezdéssel egészül
 * ki:", "… helyébe a következő rendelkezés lép:", "Hatályát veszti …")? Read to its end,
 * outside any quotation it opens. */
static bool instruction_line(const unsigned char *t, size_t len, size_t s) {
    size_t e = s;
    while (e < len && t[e] != '\n')
        e++;
    static const char *const verbs[] = {"a k\xC3\xB6vetkez\xC5\x91", "hely\xC3\xA9\x62\x65",
                                        "hat\xC3\xA1ly\xC3\xA1t veszti",
                                        "eg\xC3\xA9sz\xC3\xBCl ki"};
    for (size_t i = s; i < e; i++) {
        if (at(t, e, i, QOPEN))
            return false; /* a quotation on the line before any verb: not a bare instruction */
        for (size_t k = 0; k < sizeof verbs / sizeof verbs[0]; k++)
            if (at(t, e, i, verbs[k]))
                return true;
    }
    return false;
}

cik_status cik_vf_prepare(const cik_alloc *a, const unsigned char *t, size_t len, vf_context *out) {
    memset(out, 0, sizeof *out);
    out->t = t;
    out->len = len;
    out->scratch = cik_calloc(a, 3, sizeof *out->scratch);
    out->exact = cik_calloc(a, VF_PATHS_MAX, sizeof *out->exact);
    if (!out->scratch || !out->exact) {
        cik_vf_free(a, out);
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "verify: out of memory");
    }
    size_t cap = 0, qcap = 0, qopen = 0, rcap = 0, ocap = 0;
    bool inline_open = false;
    unsigned depth = 0, last_section = 0;
    char last_point[CA_LABEL_MAX] = "", last_para[CA_LABEL_MAX] = "";
    for (size_t i = 0; i < len;) {
        size_t f;
        if ((f = at(t, len, i, QOPEN))) {
            if (depth++ == 0) {
                qopen = i;
                /* a block quotation opens a line (new wording); an inline one is a text operand */
                size_t k = i;
                while (k > 0 && (t[k - 1] == ' ' || t[k - 1] == '\t'))
                    k--;
                inline_open = !(k == 0 || t[k - 1] == '\n');
            }
            i = f;
            continue;
        }
        if ((f = at(t, len, i, QCLOSE))) {
            if (!depth && push_orphan(a, out, &ocap, i))
                goto oom;
            if (depth && --depth == 0 && push_span(a, out, &qcap, qopen, f))
                goto oom;
            i = f;
            continue;
        }
        if (t[i] == '"' && depth) { /* a typewriter mark closing „ (a typesetting slip) */
            if (--depth == 0 && push_span(a, out, &qcap, qopen, i + 1))
                goto oom;
            i++;
            continue;
        }
        if (i == 0 || t[i - 1] == '\n') {
            size_t s = i;
            while (s < len && (t[s] == ' ' || t[s] == '\t'))
                s++;
            vf_line l;
            vf_line two[2];
            size_t nl = 0;
            /* A runaway quotation (its closing mark missing in the gazette):
             * a line opening the instrument's own next section, by number,
             * closes it. Counted: a resync is a fact the record can report. */
            if (depth > 0 && line_label(t, len, s, &l) && l.kind == CA_SECTION &&
                section_number(l.label) == last_section + 1 && last_section) {
                depth = 0;
                out->resyncs++;
                if (push_span(a, out, &qcap, qopen, i) || push_recovery(a, out, &rcap, qopen, i))
                    goto oom;
            }
            /* ... or a line opening the instrument's own list's next item, after a line
             * that ends an instruction ("… szöveg,") */
            char want[CA_LABEL_MAX];
            if (depth > 0 && last_point[0] && line_label(t, len, s, &l) && l.kind == CA_POINT &&
                next_label(last_point, want) && strcmp(l.label, want) == 0 && ends_item(t, i)) {
                depth = 0;
                out->resyncs++;
                if (push_span(a, out, &qcap, qopen, i) || push_recovery(a, out, &rcap, qopen, i))
                    goto oom;
            }
            /* ... or the own section's next paragraph, after a line that closes a quotation */
            if (depth > 0 && last_para[0] && line_label(t, len, s, &l) && l.kind == CA_PARAGRAPH &&
                next_paragraph(last_para, want) && strcmp(l.label, want) == 0 && ends_quote(t, i)) {
                depth = 0;
                out->resyncs++;
                if (push_span(a, out, &qcap, qopen, i) || push_recovery(a, out, &rcap, qopen, i))
                    goto oom;
            }
            /* ... or, for an inline quotation (a text operand, never a provision's wording;
             * its outermost mark opened mid-line, whatever unbalanced marks it holds), the own
             * section's next paragraph or list item at all ("„Nemzeti … (a
             * továbbiakban: NÉBIH) szöveg lép.⏎(2) Az R40. …", R/2012/KORM/23) */
            if (depth > 0 && inline_open && line_label(t, len, s, &l) &&
                ((l.kind == CA_PARAGRAPH && last_para[0] && next_paragraph(last_para, want) &&
                  strcmp(l.label, want) == 0) ||
                 (l.kind == CA_POINT && last_point[0] && next_label(last_point, want) &&
                  strcmp(l.label, want) == 0) ||
                 (l.kind == CA_SECTION && last_section &&
                  section_number(l.label) == last_section + 1))) {
                depth = 0;
                out->resyncs++;
                if (push_span(a, out, &qcap, qopen, i) || push_recovery(a, out, &rcap, qopen, i))
                    goto oom;
            }
            /* ... or the own section's next paragraph or section on a line that is itself an
             * own instruction, after a quotation whose closing mark is missing ("e) tárgya a Kbt.
             * 9. § (8) bekezdése szerinti szolgáltatás.⏎(3) Az R3. 1. §-a a következő (2a)
             * bekezdéssel egészül ki:", R/2020/KORM/649) */
            if (depth > 0 && line_label(t, len, s, &l) && instruction_line(t, len, s) &&
                ((l.kind == CA_PARAGRAPH && last_para[0] && next_paragraph(last_para, want) &&
                  strcmp(l.label, want) == 0) ||
                 (l.kind == CA_SECTION && last_section &&
                  section_number(l.label) == last_section + 1))) {
                depth = 0;
                out->resyncs++;
                if (push_span(a, out, &qcap, qopen, i) || push_recovery(a, out, &rcap, qopen, i))
                    goto oom;
            }
            if (depth == 0 && line_label(t, len, s, &l)) {
                if (l.kind == CA_SECTION && section_number(l.label))
                    last_section = section_number(l.label);
                if (l.kind == CA_SECTION)
                    last_para[0] = '\0';
                if (l.kind == CA_PARAGRAPH)
                    memcpy(last_para, l.label, CA_LABEL_MAX);
                if (l.kind == CA_POINT)
                    memcpy(last_point, l.label, CA_LABEL_MAX);
                else
                    last_point[0] = '\0';
                two[nl++] = l;
                /* "63. § (1) A …": the first paragraph on the section's own line */
                if (l.kind == CA_SECTION) {
                    size_t p = s;
                    while (p < len && p < s + 24 && !at(t, len, p, SECT))
                        p++;
                    p = at(t, len, p, SECT) ? p + 2 : len;
                    while (p < len && (t[p] == ' ' || t[p] == '\t'))
                        p++;
                    vf_line l2;
                    if (p < len && t[p] == '(' && line_label(t, len, p, &l2) &&
                        l2.kind == CA_PARAGRAPH)
                        two[nl++] = l2;
                }
            }
            for (size_t q = 0; q < nl; q++) {
                l = two[q];
                if (l.kind == CA_PARAGRAPH)
                    memcpy(last_para, l.label, CA_LABEL_MAX);
                if (out->nlines == cap) {
                    size_t nc = cap ? cap * 2 : 256, bytes;
                    if (cik_mul_overflow(nc, sizeof *out->lines, &bytes))
                        goto oom;
                    vf_line *p = cik_realloc(a, out->lines, bytes);
                    if (!p)
                        goto oom;
                    out->lines = p;
                    cap = nc;
                }
                out->lines[out->nlines++] = l;
            }
        }
        i++;
    }
    out->qdepth_end = depth;
    if (depth && (push_span(a, out, &qcap, qopen, len) || push_recovery(a, out, &rcap, qopen, len)))
        goto oom;
    /* An orphan closing mark at a line's end, before an own unit's line ("… állapítja meg.”⏎(2)
     * Az Ehat. Tv. …", TV/2020/160): the quotation it closes lost its start. Either a block
     * quotation (one opening a line) closed too early on an inner mark, with no own instruction
     * line since: it is extended to the mark; or the opening mark is missing: the quotation
     * runs from the end of the last own instruction line ending with ":" ("… egészül ki:"),
     * when no mark opens and no other instruction line stands between. The lines inside stop
     * being own lines; the recovery is recorded (its operation's boundary is uncertain). The
     * mark stays an orphan when neither holds. */
    for (size_t q = 0; q < out->norphan; q++) {
        size_t o = out->orphan[q], z = o + 3;
        while (z < len &&
               (t[z] == ' ' || t[z] == '\t' || t[z] == '.' || t[z] == ',' || t[z] == ';'))
            z++;
        if (z >= len || t[z] != '\n')
            continue;
        vf_line nl0;
        size_t ns = z + 1;
        while (ns < len && (t[ns] == ' ' || t[ns] == '\t'))
            ns++;
        if (!line_label(t, len, ns, &nl0))
            continue;
        size_t k = SIZE_MAX; /* the last quotation ending before the mark */
        for (size_t j = 0; j < out->nq && out->qspan[2 * j + 1] <= o; j++)
            k = j;
        size_t start = SIZE_MAX, rec_open = SIZE_MAX,
               ke = k == SIZE_MAX ? 0 : out->qspan[2 * k + 1];
        bool instr_between = false;
        size_t last_instr = SIZE_MAX, n_instr = 0, last_ls = SIZE_MAX;
        for (size_t j = 0; j < out->nlines; j++) {
            size_t la = out->lines[j].at, ls = la; /* counted once per text line ("14. § (1) …") */
            while (ls > 0 && t[ls - 1] != '\n')
                ls--;
            if (la >= ke && la < o && ls != last_ls && instruction_line(t, len, la)) {
                instr_between = true;
                last_instr = la;
                last_ls = ls;
                n_instr++;
            }
        }
        if (k != SIZE_MAX && !instr_between) {
            size_t kb = out->qspan[2 * k], w = kb;
            while (w > 0 && (t[w - 1] == ' ' || t[w - 1] == '\t'))
                w--;
            if (w == 0 || t[w - 1] == '\n')
                start = kb; /* a block quotation closed too early */
        } else if (n_instr == 1) {
            size_t le = last_instr; /* that instruction line's end, which must be ":" */
            while (le < len && t[le] != '\n')
                le++;
            size_t lt = le;
            while (lt > last_instr && (t[lt - 1] == ' ' || t[lt - 1] == '\t' || t[lt - 1] == '\r'))
                lt--;
            if (lt > last_instr && t[lt - 1] == ':' &&
                (k == SIZE_MAX || out->qspan[2 * k + 1] <= le)) {
                start = le + 1;    /* the opening mark missing */
                rec_open = lt - 1; /* recorded at the instruction's ":", its operation's words */
            }
        }
        if (start == SIZE_MAX)
            continue;
        /* room for one more span; then the spans inside [start, mark) are replaced by one, or,
         * if none, it is inserted in order */
        if (push_span(a, out, &qcap, 0, 0))
            goto oom;
        out->nq--;
        size_t j0 = 0, j1;
        while (j0 < out->nq && out->qspan[2 * j0] < start)
            j0++;
        j1 = j0;
        while (j1 < out->nq && out->qspan[2 * j1] < z && out->qspan[2 * j1 + 1] <= z)
            j1++;
        if (j1 > j0) {
            memmove(out->qspan + 2 * (j0 + 1), out->qspan + 2 * j1,
                    (out->nq - j1) * 2 * sizeof *out->qspan);
            out->nq -= j1 - j0 - 1;
        } else {
            memmove(out->qspan + 2 * (j0 + 1), out->qspan + 2 * j0,
                    (out->nq - j0) * 2 * sizeof *out->qspan);
            out->nq++;
        }
        out->qspan[2 * j0] = start;
        out->qspan[2 * j0 + 1] = z;
        size_t nl = 0;
        for (size_t j = 0; j < out->nlines; j++)
            if (!(out->lines[j].at >= start && out->lines[j].at < o))
                out->lines[nl++] = out->lines[j];
        out->nlines = nl;
        if (push_recovery(a, out, &rcap, rec_open != SIZE_MAX ? rec_open : start, o))
            goto oom;
        out->resyncs++;
        memmove(out->orphan + q, out->orphan + q + 1, (out->norphan - q - 1) * sizeof *out->orphan);
        out->norphan--;
        q--;
    }
    {
        cik_status ns = cik_vf_names_collect(a, out);
        if (ns != CIK_OK) {
            cik_vf_free(a, out);
            return ns;
        }
    }
    return CIK_OK;
oom:
    cik_vf_free(a, out);
    return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "verify: out of memory");
}

void cik_vf_free(const cik_alloc *a, vf_context *c) {
    if (c->lines)
        cik_free(a, c->lines);
    if (c->qspan)
        cik_free(a, c->qspan);
    if (c->scratch)
        cik_free(a, c->scratch);
    if (c->exact)
        cik_free(a, c->exact);
    if (c->names)
        cik_free(a, c->names);
    if (c->recover)
        cik_free(a, c->recover);
    if (c->orphan)
        cik_free(a, c->orphan);
    memset(c, 0, sizeof *c);
}

/* ---- checks ------------------------------------------------------------------------------------
 */

/* ---- the carrier's time (C1) ---------------------------------------------------------------- */

/* The time the proposal states, as the verifier's vf_time; false when it is
 * not a calendar time (a target's commencement, a condition, unresolved). */
static bool proposed_time(const am_edit *e, vf_time *t) {
    memset(t, 0, sizeof *t);
    if (e->commences.kind != AM_TIME_ABSOLUTE && e->commences.kind != AM_TIME_RELATIVE)
        return false;
    t->kind = VT_DATE;
    memcpy(t->date, e->commences.date, 10);
    t->hour = e->commences.hour;
    return true;
}

/* Does the carrier's section amend by "… szöveggel lép hatályba", "… kiegészülve lép
 * hatályba" (outside quotations)? Such a change is made to a provision before it
 * commences and takes effect with it: its time is the target's commencement, which no
 * clause of this instrument gives, whatever operation the proposer read (cor-196: a
 * list of 26 points sharing the verb of the last). */
static bool takes_effect_form(const vf_context *c, size_t cb, size_t ce) {
    /* the carrier's own words must be of that form ("… szövegrész helyett …", "…
     * kiegészülve …", or the verb itself): a "helyébe" item of a mixed list is an ordinary
     * replacement (TV/2017/45 § 51 (1) b)) */
    bool own_form = false;
    for (size_t i = cb; i < ce && i < c->len && !own_form; i++)
        own_form = !cik_vf_quoted(c, i) &&
                   (at(c->t, ce, i, "helyett") || at(c->t, ce, i, "kieg\xC3\xA9sz\xC3\xBClve") ||
                    at(c->t, ce, i, "l\xC3\xA9p hat\xC3\xA1lyba"));
    if (!own_form)
        return false;
    size_t sb = 0, se = c->len;
    for (size_t k = 0; k < c->nlines; k++) {
        if (c->lines[k].kind != CA_SECTION || cik_vf_quoted(c, c->lines[k].at))
            continue;
        if (c->lines[k].at <= cb)
            sb = c->lines[k].at;
        else {
            se = c->lines[k].at;
            break;
        }
    }
    static const char *const v[] = {"l\xC3\xA9p hat\xC3\xA1lyba", "hat\xC3\xA1lyba l\xC3\xA9p"};
    for (size_t i = sb; i < se; i++)
        for (size_t k = 0; k < 2; k++) {
            size_t n = strlen(v[k]);
            if (i + n <= se && memcmp(c->t + i, v[k], n) == 0 && !cik_vf_quoted(c, i)) {
                /* not a commencement clause of this instrument's own ("Ez a törvény …",
                 * "E rendelet …"): those sit in their own sections; here the subject is
                 * a quoted text or an amended unit */
                size_t b = i > 200 ? i - 200 : sb;
                if (b < sb)
                    b = sb;
                bool own = false;
                for (size_t j = b; j + 3 < i && !own; j++)
                    own = (memcmp(c->t + j, "Ez a ", 5) == 0 && j + 5 < i) ||
                          memcmp(c->t + j, "E rendelet", 10) == 0;
                if (!own)
                    return true;
            }
        }
    return false;
}

/* Does the carrier's span run into the instrument's own commencement ("9.§ Ez a rendelet
 * a kihirdetését követő napon lép hatályba, és … hatályát veszti", cor-203: a section
 * label printed without its space, so the proposer's carrier swallowed the next
 * section)? Its operation may have been read from that sentence: nothing is confirmed. */
static bool carrier_runs_into_own_clause(const vf_context *c, const am_edit *e) {
    size_t b = (size_t)e->carrier_span.begin, en = (size_t)e->carrier_span.end;
    if (en > c->len)
        en = c->len;
    static const char *const own[] = {"Ez a rendelet", "Ez a t\xC3\xB6rv\xC3\xA9ny", "E rendelet",
                                      "Ez a hat\xC3\xA1rozat"};
    for (size_t i = b; i < en; i++)
        for (size_t k = 0; k < sizeof own / sizeof own[0]; k++)
            if (at(c->t, en, i, own[k]) && !cik_vf_quoted(c, i)) {
                size_t z = i + 400 < en ? i + 400 : en;
                for (size_t j = i; j + 8 < z; j++)
                    if (memcmp(c->t + j, "hat\xC3\xA1lyba", 9) == 0)
                        return true;
            }
    return false;
}

static uint8_t check_time(const vf_context *c, const vf_clauses *cl, const am_edit *e,
                          vf_resolved *r) {
    memset(r, 0, sizeof *r);
    r->status = VR_UNREAD;
    /* a target's commencement or a court's statutory default: not a clause's time */
    if (e->operation == AM_PRE_COMMENCEMENT_CHANGE || e->operation == AM_ANNUL ||
        e->commences.kind == AM_TIME_TARGET_COMMENCEMENT ||
        e->commences.kind == AM_TIME_STATUTORY_DEFAULT)
        return VF_UNREAD;
    if (!cl || cl->unreadable)
        return VF_UNREAD; /* a commencement sentence it could not read: nothing is confirmed */
    if (carrier_runs_into_own_clause(c, e))
        return VF_UNREAD;
    if (e->operation != AM_CANCEL_COMMENCEMENT && e->operation != AM_CHANGE_COMMENCEMENT &&
        takes_effect_form(c, (size_t)e->carrier_span.begin, (size_t)e->carrier_span.end))
        return VF_UNREAD;
    vf_loc x;
    if (!cik_vf_loc(c, e->carrier, (size_t)e->carrier_span.begin, &x))
        return VF_UNREAD;
    /* a container selector the location cannot place (a chapter; a subtitle not found) */
    for (size_t k = 0; k < cl->n; k++)
        for (size_t q = 0; q < cl->c[k].nsel; q++) {
            const vf_sel *s = &cl->c[k].sel[q];
            if (s->type != VS_CONTAINER)
                continue;
            bool placed = false;
            for (size_t j = 0; j < x.ncont; j++)
                placed |= x.cont[j].kind == s->s[0].kind;
            if (!placed)
                return VF_UNREAD;
        }
    /* a selector that agrees with the carrier's path and then skips a level the carrier
     * has ("a 15. § c)–i) pontja" where § 15 has paragraphs): which paragraph it means is
     * not stated, so the carrier's time is not established */
    for (size_t k = 0; k < cl->n; k++)
        for (size_t q = 0; q < cl->c[k].nsel; q++) {
            const vf_sel *sl = &cl->c[k].sel[q];
            /* only a selector anchored at a section: a bare point ("a 2. pont") is the
             * clause's own section's, not every carrier's */
            if (sl->type != VS_UNITS || sl->n == 0 || sl->s[0].level != 0)
                continue;
            for (unsigned j = 0; j < sl->n && j < x.units.n; j++) {
                const vf_step *a = &sl->s[j], *u = &x.units.s[j];
                if (a->level > u->level)
                    return VF_UNREAD;
                if (a->level != u->level || a->kind != u->kind)
                    break;
                int lo = cik_label_cmp(a->kind, a->lo, u->lo),
                    hi = cik_label_cmp(a->kind, u->lo, a->hi[0] ? a->hi : a->lo);
                if (!((lo == -1 || lo == 0) && (hi == -1 || hi == 0)))
                    break;
            }
        }
    /* a set-aside sentence naming the carrier's unit: the classification is not trusted */
    if (cik_vf_foreign_names(c, cl, &x))
        return VF_UNREAD;
    *r = cik_vf_resolve(cl->c, cl->n, &x);
    vf_time p;
    if (r->status != VR_TIME)
        return proposed_time(e, &p) ? VF_CONTRADICTED : VF_UNREAD;
    if (!proposed_time(e, &p))
        return VF_CONTRADICTED; /* the proposal has no date; the verifier has one */
    return memcmp(p.date, r->time.date, 10) == 0 && p.hour == r->time.hour ? VF_CONFIRMED
                                                                           : VF_CONTRADICTED;
}

/* ---- the carrier's address, read by the verifier (a correction's candidate) ----------------- */

/* The carrier's address from the verifier's own unit lines: the line opening at the carrier's
 * first byte, and its section, paragraph and (for a subpoint) parent point, nearest first,
 * within its section. Sections, paragraphs and points only (an annex or a container: false).
 * A subpoint is a point whose label is longer than its parent's ("ab)" under "a)"). */
bool cik_vf_carrier_of(const vf_context *c, const char *key, size_t begin, char *out, size_t cap) {
    size_t b = skip_ws(c->t, c->len, begin), li = line_before(c, b);
    if (li == SIZE_MAX || c->lines[li].at != b)
        return false;
    const vf_line *own = &c->lines[li];
    const vf_line *sec = NULL, *par = NULL, *pt = NULL;
    for (size_t k = li + 1; k-- > 0;) {
        const vf_line *l = &c->lines[k];
        if (l->kind == CA_ANNEX)
            return false;
        if (l->kind == CA_SECTION) {
            sec = l;
            break;
        }
        if (k == li)
            continue;
        if (l->kind == CA_PARAGRAPH && !par && own->kind == CA_POINT)
            par = l;
        if (l->kind == CA_POINT && !pt && !par && own->kind == CA_POINT &&
            strlen(l->label) < strlen(own->label))
            pt = l;
    }
    if (!sec || (own->kind != CA_SECTION && own->kind != CA_PARAGRAPH && own->kind != CA_POINT))
        return false;
    int n;
    if (own->kind == CA_SECTION)
        n = snprintf(out, cap, "%s \xC2\xA7 %s", key, sec->label);
    else if (own->kind == CA_PARAGRAPH)
        n = snprintf(out, cap, "%s \xC2\xA7 %s %s", key, sec->label, own->label);
    else
        n = snprintf(out, cap, "%s \xC2\xA7 %s%s%s%s%s %s", key, sec->label, par ? " " : "",
                     par ? par->label : "", pt ? " " : "", pt ? pt->label : "", own->label);
    return n > 0 && (size_t)n < cap;
}

/* ---- the operation (step 4, item Q's semantic layer) ---------------------------------------- */

/* The verifier's own quotation spans ([b, e) of the outermost marks) starting at or after p,
 * before lim: the first one's index, or nq. */
static size_t quote_after(const vf_context *c, size_t p, size_t lim) {
    for (size_t k = 0; k < c->nq; k++)
        if (c->qspan[2 * k] >= p && c->qspan[2 * k] < lim)
            return k;
    return c->nq;
}

/* the words between p and q, outside quotations, hold s */
static bool says(const vf_context *c, size_t p, size_t q, const char *s) {
    for (size_t i = p; i < q && i < c->len; i++)
        if (!cik_vf_quoted(c, i) && at(c->t, q, i, s))
            return true;
    return false;
}

/* ---- the destructive predicate's subject (A3 phase 0b) ------------------------------------- */

/* Words after a designation that make it a criterion or a locator of something else: a
 * postposition ("alapján", "szerint"), a participle that the designation modifies ("szerinti",
 * "meghatározott", "megelőző", "követő", "megállapító"), an exception ("kivételével"), or the
 * provision's application or commencement ("alkalmazásában", "hatálybalépésével"). */
static const char *const subj_criterion[] = {
    "alapj\xC3\xA1n", /* alapján */
    "szerint",
    "szerinti",
    "\xC3\xA9rtelm\xC3\xA9\x62\x65n",     /* értelmében */
    "tekintet\xC3\xA9\x62\x65n",          /* tekintetében */
    "vonatkoz\xC3\xA1s\xC3\xA1\x62\x61n", /* vonatkozásában */
    "tekintettel",
    "alapul\xC3\xB3", /* alapuló */
    "foglalt",
    "foglaltak",
    "foglaltakat",
    "meghat\xC3\xA1rozott",    /* meghatározott */
    "megjel\xC3\xB6lt",        /* megjelölt */
    "eml\xC3\xADtett",         /* említett */
    "el\xC5\x91\xC3\xADrt",    /* előírt */
    "r\xC3\xB6gz\xC3\xADtett", /* rögzített */
    "felsorolt",
    "kiv\xC3\xA9tel\xC3\xA9vel",           /* kivételével */
    "alkalmaz\xC3\xA1s\xC3\xA1\x62\x61n",  /* alkalmazásában */
    "alkalmaz\xC3\xA1sakor",               /* alkalmazásakor */
    "alkalmaz\xC3\xA1s\xC3\xA1r\xC3\xB3l", /* alkalmazásáról */
    "alkalmaz\xC3\xA1sa",                  /* alkalmazása */
    "alkalmazni",
    "alkalmazand\xC3\xB3",                           /* alkalmazandó */
    "rendelkez\xC3\xA9seit",                         /* rendelkezéseit */
    "rendelkez\xC3\xA9seinek",                       /* rendelkezéseinek */
    "el\xC5\x91tti",                                 /* előtti */
    "ut\xC3\xA1ni",                                  /* utáni */
    "megel\xC5\x91z\xC5\x91",                        /* megelőző */
    "megel\xC5\x91z\xC5\x91\x65n",                   /* megelőzően */
    "k\xC3\xB6vet\xC5\x91",                          /* követő */
    "k\xC3\xB6vet\xC5\x91\x65n",                     /* követően */
    "tartoz\xC3\xB3",                                /* tartozó */
    "kapcsol\xC3\xB3\x64\xC3\xB3",                   /* kapcsolódó */
    "meg\xC3\xA1llap\xC3\xADtott",                   /* megállapított */
    "meg\xC3\xA1llap\xC3\xADt\xC3\xB3",              /* megállapító */
    "m\xC3\xB3\x64os\xC3\xADtott",                   /* módosított */
    "m\xC3\xB3\x64os\xC3\xADt\xC3\xB3",              /* módosító */
    "hat\xC3\xA1lya",                                /* hatálya */
    "hat\xC3\xA1ly\xC3\xA1n",                        /* hatályán */
    "hat\xC3\xA1lybal\xC3\xA9p\xC3\xA9s\xC3\xA9vel", /* hatálybalépésével */
    "hat\xC3\xA1lybal\xC3\xA9p\xC3\xA9sekor",        /* hatálybalépésekor */
    "hat\xC3\xA1lyveszt\xC3\xA9s\xC3\xA9vel",        /* hatályvesztésével */
    "egyidej\xC5\xB1leg",                            /* egyidejűleg */
    "magában",
    "foglaltakt\xC3\xB3l",        /* foglaltaktól */
    "elt\xC3\xA9r\xC5\x91\x65n"}; /* eltérően */

/* A unit's head noun, as a designation's last word ("§-a", "bekezdésében", "pontja",
 * "mellékletének", "alcíme"). */
static const char *const subj_head[] = {"bekezd",           "pont",         "alpont",
                                        "mell\xC3\xA9klet", "alc\xC3\xADm", "fejezet",
                                        "Fejezet",          "r\xC3\xA9sz",  "cikk"};
/* bare heads, which a further label may continue ("1. melléklet 5. pontja", "6. § (2)") */
static const char *const subj_bare[] = {"bekezd\xC3\xA9s",  "pont",         "alpont",
                                        "mell\xC3\xA9klet", "alc\xC3\xADm", "fejezet",
                                        "Fejezet",          "r\xC3\xA9sz",  "cikk"};

/* Positional words: the designation locates another unit ("a 8. §-t megelőző alcím"); they
 * govern only the designation before them, never earlier conjuncts. */
static const char *const subj_positional[] = {
    "megel\xC5\x91z\xC5\x91", "megel\xC5\x91z\xC5\x91\x65n",
    "k\xC3\xB6vet\xC5\x91",   "k\xC3\xB6vet\xC5\x91\x65n",
    "el\xC5\x91tti",          "ut\xC3\xA1ni",
    "tartoz\xC3\xB3",         "mag\xC3\xA1\x62\x61n"};

/* The words that coordinate designations in a list. */
static const char *const subj_coord[] = {
    "\xC3\xA9s", "valamint", "tov\xC3\xA1\x62\x62\xC3\xA1", "illetve", "illet\xC5\x91leg",
    "s",         "ill"};

/* The words naming a part of the designated unit, which the destructive predicate may have
 * as its subject ("bekezdésének második mondata", "bekezdés nyitó szövegrésze"). */
static const char *const subj_part[] = {"els\xC5\x91",
                                        "m\xC3\xA1sodik",
                                        "harmadik",
                                        "negyedik",
                                        "\xC3\xB6t\xC3\xB6\x64ik",
                                        "hatodik",
                                        "hetedik",
                                        "nyolcadik",
                                        "kilencedik",
                                        "tizedik",
                                        "utols\xC3\xB3",
                                        "nyit\xC3\xB3",
                                        "z\xC3\xA1r\xC3\xB3",
                                        "\x62\x65vezet\xC5\x91",
                                        "felvezet\xC5\x91"};
/* prefixes of such parts' nouns */
static const char *const subj_part_noun[] = {
    "mondat", "fordulat", "sz\xC3\xB6vegr\xC3\xA9sz", "c\xC3\xADm", "rendelkez\xC3\xA9se",
    /* a table's or an annex's parts ("2. melléklet 5. sora", "6. számú melléklet függeléke"):
     * their addresses are the scope check's (formal/scope), not this reading's */
    "sor", "t\xC3\xA1\x62l\xC3\xA1", "f\xC3\xBCgg\xC3\xA9l\xC3\xA9k", "oszlop", "mez\xC5\x91",
    "pont", "alpont", "alc\xC3\xADm", "r\xC3\xA9sz", "fejezet", "v\xC3\xA9gjegyzet"};

static bool word_of(const unsigned char *t, size_t b, size_t e, const char *const *list, size_t n) {
    for (size_t k = 0; k < n; k++) {
        size_t l = strlen(list[k]);
        if (e - b == l && memcmp(t + b, list[k], l) == 0)
            return true;
        /* a capital first letter (sentence-initial) */
        if (e - b == l && l > 0 && upper(t[b]) && t[b] + 32 == (unsigned char)list[k][0] &&
            memcmp(t + b + 1, list[k] + 1, l - 1) == 0)
            return true;
    }
    return false;
}

static bool prefix_of(const unsigned char *t, size_t b, size_t e, const char *const *list,
                      size_t n) {
    for (size_t k = 0; k < n; k++) {
        size_t l = strlen(list[k]);
        if (e - b >= l && memcmp(t + b, list[k], l) == 0)
            return true;
    }
    return false;
}

#define NOF(a) (sizeof(a) / sizeof(a)[0])

/* The case a designation's head noun carries, from its ending ("bekezdés|ében", "§-|ára"). */
typedef enum {
    HC_NOM = 0, /* unmarked: "bekezdése", "§-a", "pontja", "§", "melléklet", "rendelet" */
    HC_LOC,     /* "bekezdésében", "§-ában": the words inside it */
    HC_ELA,     /* "bekezdéséből" */
    HC_GEN,     /* "bekezdésének": the possessor of a part */
    HC_ACC,     /* "§-át", "bekezdését": a court's object, or a locator's */
    HC_OBLIQUE  /* "bekezdésére", "§-ával", "§-ához", "§-ától", "§-áig": never a subject */
} head_case;

static bool ends(const unsigned char *t, size_t b, size_t e, const char *s) {
    size_t l = strlen(s);
    return e - b >= l && memcmp(t + e - l, s, l) == 0;
}

static uint8_t head_case_of(const unsigned char *t, size_t b, size_t e) {
    size_t h = e;
    while (h > b && !ws(t[h - 1]))
        h--;
    for (size_t k = e; k > h; k--)
        if (t[k - 1] == '-') { /* "§-ára": the suffix after the hyphen */
            h = k;
            break;
        }
    if (h == e)
        return HC_NOM;
    if (ends(t, h, e, "ban") || ends(t, h, e, "ben"))
        return HC_LOC;
    if (ends(t, h, e, "b\xC3\xB3l") || ends(t, h, e, "b\xC5\x91l"))
        return HC_ELA;
    if (ends(t, h, e, "nak") || ends(t, h, e, "nek"))
        return HC_GEN;
    if (ends(t, h, e, "ra") || ends(t, h, e, "re") || ends(t, h, e, "val") ||
        ends(t, h, e, "vel") || ends(t, h, e, "hoz") || ends(t, h, e, "hez") ||
        ends(t, h, e, "h\xC3\xB6z") || ends(t, h, e, "t\xC3\xB3l") || ends(t, h, e, "t\xC5\x91l") ||
        ends(t, h, e, "ig"))
        return HC_OBLIQUE;
    if (ends(t, h, e, "\xC3\xA1t") || ends(t, h, e, "\xC3\xA9t") || ends(t, h, e, "ait") ||
        ends(t, h, e, "eit") || ends(t, h, e, "okat") || ends(t, h, e, "eket") ||
        (h > b && t[h - 1] == '-' && t[e - 1] == 't'))
        return HC_ACC;
    return HC_NOM;
}

/* The next word of t[i, lim) outside white space: [*b, *e), or false at lim. A punctuation
 * mark, a quotation mark or a dash is a word of its own. */
static bool next_word(const unsigned char *t, size_t lim, size_t i, size_t *b, size_t *e) {
    i = skip_ws(t, lim, i);
    if (i >= lim)
        return false;
    *b = i;
    size_t k;
    if ((k = at(t, lim, i, QOPEN)) || (k = at(t, lim, i, QCLOSE)) || (k = at(t, lim, i, DASH)) ||
        (k = at(t, lim, i, "\xE2\x88\x92"))) {
        *e = k;
        return true;
    }
    if (wordc(t[i]) || digit(t[i])) {
        k = i;
        while (k < lim && (wordc(t[k]) || digit(t[k]) || t[k] == '-' || t[k] == '/') &&
               !at(t, lim, k, QOPEN) && !at(t, lim, k, QCLOSE) && !at(t, lim, k, DASH))
            k++;
        *e = k;
        return true;
    }
    *e = i + 1;
    return true;
}

/* t[b, e) is the word w exactly */
static bool span_is(const unsigned char *t, size_t b, size_t e, const char *w) {
    size_t l = strlen(w);
    return e - b == l && memcmp(t + b, w, l) == 0;
}

/* the word [b, e) ends the clause: ";" or a sentence's full stop (not an ordinal's: "1. §") */
static bool clause_end(const unsigned char *t, size_t lim, size_t b, size_t e) {
    if (e != b + 1)
        return false;
    if (t[b] == ';')
        return true;
    if (t[b] != '.' || (b > 0 && digit(t[b - 1])))
        return false;
    size_t k = skip_ws(t, lim, e);
    /* "évi I. törvény", "Korm. rendelet": a lower-case word goes on */
    return k >= lim || upper(t[k]) || (t[k] == 0xC3 && k + 1 < lim && t[k + 1] < 0xA0) ||
           (t[k] == 0xC5 && k + 1 < lim && (t[k + 1] == 0x90 || t[k + 1] == 0xB0));
}

static bool punct_end(const unsigned char *t, size_t b, size_t e) {
    return e == b + 1 && (t[b] == ',' || t[b] == ';' || t[b] == '.' || t[b] == ':');
}

/* Looks on from i (after coordinated designations in an oblique or possessive case) for what
 * the list belongs to, up to the clause's end: a quotation (the words in those units: their
 * part), or a criterion word. */
static uint8_t subject_ahead(const unsigned char *t, size_t lim, size_t i) {
    size_t b, e;
    bool left = false; /* a word that is no part of the list of designations was read */
    for (unsigned n = 0; n < 512 && next_word(t, lim, i, &b, &e); n++, i = e) {
        if (at(t, lim, b, QOPEN))
            return VD_UNIT;
        /* a criterion word governs the list it follows, not a later designation ("… 44. § (1)
         * bekezdésében a … törvény 207. §-ával megállapított „…” szövegrész") */
        if (!left && word_of(t, b, e, subj_criterion, NOF(subj_criterion)))
            return VD_CRITERION;
        if (clause_end(t, lim, b, e))
            break;
        bool listy = (e == b + 1 && (t[b] == ',' || t[b] == '(' || t[b] == ')')) ||
                     word_of(t, b, e, subj_coord, NOF(subj_coord)) || span_is(t, b, e, "a") ||
                     span_is(t, b, e, "az") || digit(t[b]) || t[e - 1] == '.' ||
                     (e < lim && t[e] == ')') || dash(t, lim, b) || at(t, lim, b, SECT) ||
                     prefix_of(t, b, e, subj_head, NOF(subj_head));
        if (!listy)
            left = true;
    }
    return VD_UNREAD;
}

/* The end of the next designation in [i, lim) outside quotations: just after a head noun that
 * no further label continues; SIZE_MAX when there is none. */
static size_t head_end(const vf_context *c, size_t i, size_t lim) {
    const unsigned char *t = c->t;
    size_t b, e, b2, e2, pb = 0, pe = 0;
    for (unsigned n = 0; n < 256 && next_word(t, lim, i, &b, &e); n++, i = e, pb = b, pe = e) {
        if (cik_vf_quoted(c, b))
            continue;
        bool sect = at(t, lim, b, SECT) != 0;
        if (!sect && !prefix_of(t, b, e, subj_head, NOF(subj_head)))
            continue;
        /* a designation's head follows its label ("5. §-a", "(2) bekezdése", "b) pontja",
         * "IV. Fejezete"); a noun after other words ("az azt megelőző alcím") is none */
        bool labelled = pe > pb && (digit(t[pb]) || t[pe - 1] == ')' || t[pe - 1] == '.' ||
                                    t[pb] == '(' || at(t, lim, pb, SECT));
        if (!labelled && !(sect && pe > pb))
            continue;
        bool bare = (sect && e == b + 2) || word_of(t, b, e, subj_bare, NOF(subj_bare));
        if (bare && next_word(t, lim, e, &b2, &e2) &&
            (t[b2] == '(' || digit(t[b2]) || dash(t, lim, b2) || at(t, lim, b2, SECT) ||
             (e2 - b2 <= 2 && e2 < lim && t[e2] == ')' && lower(t[b2])) ||
             (roman(t[b2]) && e2 < lim && t[e2] == '.')))
            continue; /* "6. § (2) bekezdése", "1. melléklet 5. pontja" */
        return e;
    }
    return SIZE_MAX;
}

#define VD_HOP 3u
static uint8_t subject_here(const vf_context *c, uint8_t op, size_t ce, size_t db, size_t de);

/* What the designation [db, de) is to the destructive predicate of a carrier ending at ce.
 * Designations coordinated in the same case share what their last conjunct is ("az Átmtv.
 * 2. § (1) bekezdése, 6. § (1) bekezdése, valamint 7. § (1) bekezdése alapján"). */
static uint8_t subject_of(const vf_context *c, uint8_t op, size_t ce, size_t db, size_t de) {
    for (unsigned hop = 0; hop < 64; hop++) {
        uint8_t r = subject_here(c, op, ce, db, de);
        if (r != VD_HOP)
            return r;
        size_t nx = head_end(c, de, ce);
        if (nx == SIZE_MAX || head_case_of(c->t, de, nx) != HC_NOM)
            return VD_UNIT; /* the list's last conjunct, or the next is in another case */
        size_t b, e;
        bool stop = false;
        for (size_t i = de; next_word(c->t, nx, i, &b, &e); i = e)
            if (clause_end(c->t, nx, b, e))
                stop = true;
        /* "15. §-a és a § előtti alcím": the next conjunct locates another unit */
        if (!stop && next_word(c->t, ce, nx, &b, &e) &&
            word_of(c->t, b, e, subj_positional, NOF(subj_positional)))
            stop = true;
        if (stop)
            return VD_UNIT;
        db = de;
        de = nx;
    }
    return VD_UNREAD;
}

/* subject_of for one designation, or VD_HOP: a nominative designation followed by a comma or
 * a coordinator, whose class is its next conjunct's. */
static uint8_t subject_here(const vf_context *c, uint8_t op, size_t ce, size_t db, size_t de) {
    const unsigned char *t = c->t;
    uint8_t hc = head_case_of(t, db, de);
    size_t b, e, b2 = 0, e2 = 0;
    bool any = next_word(t, ce, de, &b, &e);
    /* "(a továbbiakban: Tv.)" after an instrument */
    if (any && t[b] == '(' && at(t, ce, skip_ws(t, ce, b + 1), "a tov\xC3\xA1\x62\x62iakban")) {
        size_t k = b;
        while (k < ce && t[k] != ')')
            k++;
        any = next_word(t, ce, k + 1, &b, &e);
    }
    bool any2 = any && next_word(t, ce, e, &b2, &e2);
    if (any && word_of(t, b, e, subj_criterion, NOF(subj_criterion)))
        return VD_CRITERION;
    if (hc == HC_OBLIQUE)
        return VD_CRITERION; /* "a 14. § (1) bekezdésére, …", "2. §-ával megállapított" */
    bool end = !any || punct_end(t, b, e) || (any && word_of(t, b, e, subj_coord, NOF(subj_coord)));
    bool quote =
        any && (at(t, ce, b, QOPEN) ||
                ((span_is(t, b, e, "a") || span_is(t, b, e, "az") || span_is(t, b, e, "Az")) &&
                 any2 && at(t, ce, b2, QOPEN)));
    bool part = any && (word_of(t, b, e, subj_part, NOF(subj_part)) ||
                        prefix_of(t, b, e, subj_part_noun, NOF(subj_part_noun)));
    bool pred = any && (span_is(t, b, e, "hat\xC3\xA1ly\xC3\xA1t") ||
                        span_is(t, b, e, "hat\xC3\xA1lyukat") ||
                        span_is(t, b, e, "Hat\xC3\xA1ly\xC3\xA1t") ||
                        (span_is(t, b, e, "nem") && any2 && span_is(t, b2, e2, "l\xC3\xA9p")) ||
                        ((span_is(t, b, e, "a") || span_is(t, b, e, "az")) && any2 &&
                         span_is(t, b2, e2, "hat\xC3\xA1ly\xC3\xA1t")));
    /* a time before the predicate ("2013. január 1-jén hatályát veszti", "a hatálybalépését
     * követő napon"), the next list item's label ("b)", "12."), or a proviso ("azzal, hogy") */
    bool time_or_label =
        any && (digit(t[b]) || (e - b <= 2 && e < ce && t[e] == ')' && lower(t[b])) ||
                span_is(t, b, e, "azzal") ||
                ((span_is(t, b, e, "a") || span_is(t, b, e, "az")) && any2 &&
                 (at(t, ce, b2, "hat\xC3\xA1lyba") || at(t, ce, b2, "kihirdet") ||
                  span_is(t, b2, e2, "e") || span_is(t, b2, e2, "ezen"))));
    if (op == AM_ANNUL && any) {
        /* "… 5. §-a [az Alaptörvény … alapján] alaptörvény-ellenes, ezért azt megsemmisíti" */
        if (hc == HC_NOM || hc == HC_GEN)
            for (size_t i = de, n = 0; n < 48 && next_word(t, ce, i, &b2, &e2); n++, i = e2) {
                if (at(t, ce, b2, "alapt\xC3\xB6rv\xC3\xA9ny-") ||
                    at(t, ce, b2, "alkotm\xC3\xA1nyellenes") ||
                    span_is(t, b2, e2, "s\xC3\xA9rti") ||
                    at(t, ce, b2, "nemzetk\xC3\xB6zi szerz\xC5\x91\x64\xC3\xA9s\x62\x65"))
                    return VD_UNIT;
                if (clause_end(t, ce, b2, e2))
                    break;
            }
        if (hc == HC_ACC && end)
            return VD_UNIT; /* "megsemmisíti a … 5. §-át" */
    }
    switch (hc) {
    case HC_NOM:
        if (any && e == b + 1 && t[b] == ',' && any2 &&
            (span_is(t, b2, e2, "\xC3\xA9s") || word_of(t, b2, e2, subj_coord, NOF(subj_coord))))
            return VD_HOP;
        if (any && (word_of(t, b, e, subj_coord, NOF(subj_coord)) || (e == b + 1 && t[b] == ',')))
            return VD_HOP;
        if (end || pred || time_or_label || quote || part)
            return VD_UNIT;
        break;
    case HC_GEN:
        if (quote || part)
            return VD_UNIT;
        /* "35. §-ának a … 38. § (1) bekezdését megállapító rendelkezése" */
        if (end || span_is(t, b, e, "a") || span_is(t, b, e, "az"))
            for (size_t i = de, n = 0; n < 96 && next_word(t, ce, i, &b2, &e2); n++, i = e2) {
                size_t b3, e3;
                if (span_is(t, b2, e2, "meg\xC3\xA1llap\xC3\xADt\xC3\xB3") &&
                    next_word(t, ce, e2, &b3, &e3) && at(t, ce, b3, "rendelkez"))
                    return VD_UNIT;
                if (clause_end(t, ce, b2, e2))
                    break;
            }
        if (end)
            return subject_ahead(t, ce, e);
        break;
    case HC_LOC:
    case HC_ELA:
        if (quote || part || pred)
            return VD_UNIT;
        /* "szereplő a „…” szövegrész" */
        if ((at(t, ce, b, "szerepl\xC5\x91") || at(t, ce, b, "tal\xC3\xA1lhat\xC3\xB3")) && any2 &&
            (at(t, ce, b2, QOPEN) || span_is(t, b2, e2, "a") || span_is(t, b2, e2, "az")))
            return VD_UNIT;
        /* the words in it: what follows up to its quotation ("2. számú mellékletében a … leírásban
         * az „…” szövegrész"), unless a criterion word comes first */
        return subject_ahead(t, ce, de);
    default:
        break;
    }
    return VD_UNREAD;
}

/* What target tg of edit e is to its destructive predicate (vf_subject). The evidence's span
 * may hold several designations ("11–13. §-a és a 11. §-át megelőző"): each designation in it
 * that names the target (the verifier's own chain, read up to that designation's end) is read,
 * and the target is the subject when one of them is. */
static uint8_t target_subject(const vf_context *c, const am_edit *e, const am_target *tg, size_t cb,
                              size_t ce) {
    size_t eb = (size_t)tg->ev.begin, ee = (size_t)tg->ev.end;
    if (tg->ev_kind != AC_EV_CITED && tg->ev_kind != AC_EV_CONTEXT &&
        tg->ev_kind != AC_EV_INSTRUMENT)
        return VD_UNIT; /* a list parent's citation or a new unit's label: no subject here */
    if (ee <= eb || eb < cb || ee > ce)
        return VD_UNREAD; /* the designation is not in the carrier's own words */
    uint8_t op = (uint8_t)e->operation;
    if (tg->ev_kind == AC_EV_INSTRUMENT) {
        vf_inst ins;
        size_t d = cik_vf_designation(c->t, c->len, eb, &ins);
        return subject_of(c, op, ce, eb, d > ee && d <= ce ? d : ee);
    }
    /* the evidence's end, extended by the chain where it goes on within the same designation
     * ("a) pont af) pontjában", "146/B. §−146/D. §-a"); a chain runs on over a list's
     * separators and over a following year, so only a label, a range dash or "§" may */
    size_t xe = ee;
    /* the designation's head noun after a span that stops at its label ("22. § (2)|
     * bekezdése") */
    {
        size_t hb, he2;
        if (next_word(c->t, ce, xe, &hb, &he2) && !digit(c->t[hb]) &&
            prefix_of(c->t, hb, he2, subj_head, NOF(subj_head)))
            xe = he2;
    }
    vf_chain *ch = &c->scratch[0];
    if (cik_vf_chain(c->t, c->len, eb, ee, ch) && ch->end > xe && ch->end <= ce) {
        size_t q = skip_ws(c->t, ce, xe);
        bool label =
            q + 1 < ce && lower(c->t[q]) &&
            (c->t[q + 1] == ')' || (q + 2 < ce && lower(c->t[q + 1]) && c->t[q + 2] == ')'));
        if (label || c->t[q] == '(' || dash(c->t, ce, q) || at(c->t, ce, q, SECT) ||
            at(c->t, ce, q, "-"))
            xe = ch->end;
    }
    cik_addr from;
    vf_levels lv;
    bool named = false;
    bool crit = false;
    if (cik_addr_parse(tg->from, strlen(tg->from), &from) && cik_vf_levels(&from, &lv)) {
        size_t sb = eb;
        for (unsigned n = 0; n < 64; n++) {
            size_t he = head_end(c, sb, xe);
            if (he == SIZE_MAX || he > xe)
                break;
            bool names = false;
            if (cik_vf_chain(c->t, he, sb, he, ch) && !ch->overflow)
                for (size_t p = 0; p < ch->n && !names; p++)
                    names = cik_vf_names(&ch->p[p], &lv);
            if (names) {
                named = true;
                uint8_t s = subject_of(c, op, ce, sb, he);
                if (s == VD_UNIT)
                    return VD_UNIT;
                if (s == VD_CRITERION)
                    crit = true;
            }
            sb = he;
        }
    }
    if (!named)
        return subject_of(c, op, ce, eb, xe);
    return crit ? VD_CRITERION : VD_UNREAD;
}

/* Does the record's operation agree with the verifier's reading of the instruction?
 *   a unit repeal with a quotation in its item ("b) pontjában a „honvéd”"): a text deletion,
 *     never the unit's repeal (destructive scope)
 *   a text operation's old text: the first quotation after its own target's designation; a
 *     replacement's new text: the first quotation after "helyébe" / "helyett" (pairing)
 *   an insertion needs "egészül ki" / "kiegészül", a re-enactment "helyébe … lép", outside
 *     quotations (the verb decides)
 *   a cited target lies outside quotations (an embedded or historical amendment is no
 *     current instruction)
 *   a closing mark at depth 0 in the carrier: the quotation boundary is not established
 *   an annulment by an instrument that is no court decision
 * Operations no rule covers are not contradicted (VF_CONFIRMED means no inconsistency read). */
static uint8_t check_operation(const vf_context *c, const char *key, const am_edit *e,
                               uint8_t *subject) {
    size_t cb = (size_t)e->carrier_span.begin, ce = (size_t)e->carrier_span.end;
    *subject = VD_UNIT;
    if (ce > c->len || ce <= cb)
        return VF_UNREAD;
    vf_op_facts f;
    memset(&f, 0, sizeof f);
    f.op = (uint8_t)e->operation;
    /* only a court annuls ("megsemmisíti a … jegyzéket": an official destroys documents,
     * R/2025/IM/12) */
    f.court = strstr(key, "/AB/") != NULL;
    for (size_t q = 0; q < c->norphan; q++)
        if (c->orphan[q] >= cb && c->orphan[q] < ce)
            f.orphan = true;
    for (uint32_t k = 0; k < e->target_count && k < AM_TARGETS_MAX; k++) {
        const am_target *tg = &e->targets[k];
        size_t eb = (size_t)tg->ev.begin, ee = (size_t)tg->ev.end;
        if ((tg->ev_kind == AC_EV_CITED || tg->ev_kind == AC_EV_CONTEXT) && ee > eb &&
            cik_vf_quoted(c, eb))
            f.target_quoted = true;
        if (tg->ev_kind != AC_EV_CITED && tg->ev_kind != AC_EV_CONTEXT &&
            tg->ev_kind != AC_EV_PARENT)
            continue;
        size_t from = ee > cb && ee <= ce ? ee : cb;
        size_t first = quote_after(c, from, ce);
        if (e->operation == AM_REPEAL) {
            /* the item's end: a separator outside quotations, or a line opening an item */
            size_t end = from;
            while (end < ce && !(c->t[end] == ';' || (c->t[end] == ',' && !cik_vf_quoted(c, end)) ||
                                 c->t[end] == '\n'))
                end++;
            /* a quotation naming a unit ("az azt megelőző „60. …” alcím címe", "„A változat”
             * rész") is no payload; a quoted word to delete is */
            if (first < c->nq && c->qspan[2 * first] < end) {
                size_t after = skip_ws(c->t, c->len, c->qspan[2 * first + 1]);
                bool name = at(c->t, c->len, after, "alc\xC3\xADm") ||
                            at(c->t, c->len, after, "c\xC3\xADm") ||
                            at(c->t, c->len, after, "r\xC3\xA9sz") ||
                            at(c->t, c->len, after, "fejezet");
                if (!name)
                    f.payload_in_item = true;
            }
        }
        if ((e->operation == AM_REPLACE_TEXT || e->operation == AM_REPEAL_TEXT) &&
            e->old_text.count) {
            /* the designation's pairs: the first quotation after it, and each further pair
             * that follows the previous one with no new designation between ("… az „A”
             * szövegrész helyébe a „B” szöveg, a „C” szövegrész helyébe a „D” szöveg"); the
             * record's old text is one of them, its new text that pair's */
            size_t ob = (size_t)e->old_text.spans[0].begin, q = first;
            uint8_t pr = VP_OTHER_OLD;
            while (q < c->nq) {
                size_t qb = c->qspan[2 * q], qe = c->qspan[2 * q + 1];
                if (ob >= qb && ob < qe) {
                    pr = VP_OWN;
                    if (e->operation == AM_REPLACE_TEXT && e->new_text.count) {
                        size_t nb = (size_t)e->new_text.spans[0].begin,
                               second = quote_after(c, qe, ce);
                        if (second >= c->nq || nb < c->qspan[2 * second] ||
                            nb >= c->qspan[2 * second + 1] ||
                            !(says(c, qe, c->qspan[2 * second], "hely\xC3\xA9\x62\x65") ||
                              says(c, qe, c->qspan[2 * second], "helyett")))
                            pr = VP_OTHER_NEW;
                    }
                    break;
                }
                size_t nxt = quote_after(c, qe, ce);
                if (e->operation == AM_REPLACE_TEXT && nxt < c->nq &&
                    (says(c, qe, c->qspan[2 * nxt], "hely\xC3\xA9\x62\x65") ||
                     says(c, qe, c->qspan[2 * nxt], "helyett")))
                    nxt = quote_after(c, c->qspan[2 * nxt + 1], ce);
                if (nxt >= c->nq)
                    break;
                /* a new designation between: the pair belongs to it, not to this target */
                size_t gb = c->qspan[2 * (nxt == 0 ? 0 : nxt - 1) + 1], ge = c->qspan[2 * nxt];
                if (says(c, gb, ge, SECT) || says(c, gb, ge, "bekezd") ||
                    says(c, gb, ge, "pontj") || says(c, gb, ge, "pontb") ||
                    says(c, gb, ge, "mell\xC3\xA9klet") || says(c, gb, ge, ")"))
                    break;
                q = nxt;
            }
            if (pr != VP_OWN || f.pairing == VP_NONE)
                f.pairing = pr;
        }
    }
    if (e->operation == AM_INSERT || e->operation == AM_REENACT) {
        size_t q0 = quote_after(c, cb, ce), lim = q0 < c->nq ? c->qspan[2 * q0] : ce;
        f.verb_insert = says(c, cb, lim, "eg\xC3\xA9sz\xC3\xBCl ki") ||
                        says(c, cb, lim, "kieg\xC3\xA9sz\xC3\xBCl") ||
                        says(c, cb, lim, "eg\xC3\xA9sz\xC3\xBClnek ki");
        f.verb_replace = says(c, cb, lim, "hely\xC3\xA9\x62\x65") || says(c, cb, lim, "helyett");
        /* the list parent's words may hold the verb ("A Kttv. … a következő … egészül ki:") */
        if (!f.verb_insert && !f.verb_replace && e->opening_words.end > e->opening_words.begin) {
            size_t ob = (size_t)e->opening_words.begin, oe = (size_t)e->opening_words.end;
            f.verb_insert = says(c, ob, oe, "eg\xC3\xA9sz\xC3\xBCl ki") ||
                            says(c, ob, oe, "kieg\xC3\xA9sz\xC3\xBCl");
            f.verb_replace = says(c, ob, oe, "hely\xC3\xA9\x62\x65");
        }
    }
    /* phase 0b: a destructive operation's every target must be the predicate's subject */
    if (e->operation == AM_REPEAL || e->operation == AM_REPEAL_TEXT ||
        e->operation == AM_CANCEL_COMMENCEMENT || e->operation == AM_ANNUL)
        for (uint32_t k = 0; k < e->target_count && k < AM_TARGETS_MAX; k++) {
            uint8_t s = target_subject(c, e, &e->targets[k], cb, ce);
            if (s == VD_CRITERION || (s == VD_UNREAD && f.subject == VD_UNIT))
                f.subject = s;
        }
    *subject = f.subject;
    return cik_vf_op_decide(&f);
}

void cik_vf_edit(const vf_context *c, const vf_clauses *cl, const char *key, const am_edit *e,
                 vf_result *out) {
    memset(out, 0, sizeof *out);
    out->status[0] = check_address(c, e);
    out->status[1] = check_carrier(c, key, e);
    out->status[2] = check_time(c, cl, e, &out->time);
    out->status[3] = check_instrument(c, key, e, out->inst);
    out->status[4] = check_operation(c, key, e, &out->subject);
}

uint32_t cik_vf_confirmed(const vf_result *r) {
    /* the kernel's three confirmations; an address is confirmed only with its governing
     * instrument (C2) */
    uint32_t bits = 0;
    for (unsigned k = 0; k < 3; k++)
        if (r->status[k] == VF_CONFIRMED)
            bits |= 1u << k;
    if (r->status[3] != VF_CONFIRMED)
        bits &= ~(uint32_t)VF_ADDRESS;
    /* the carrier's reading is confirmed only with its operation's (step 4) */
    if (r->status[4] != VF_CONFIRMED)
        bits &= ~(uint32_t)VF_CARRIER;
    return bits;
}
