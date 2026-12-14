/*
 * The scanner: a normalised view of the text, matchers for instrument
 * identifiers (milestone C1), the units after them or on their own (C2),
 * abbreviations, short titles, self-references and carried units (C3), and
 * the result API.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 * Grammar: docs/design/scope-and-design.md § 3 and docs/gold-format.md, after
 * 61/2009. (XII. 14.) IRM rendelet § 21. Every matcher reads at most
 * MATCH_MAX bytes from its start, so a scan is linear in the text.
 */
#include <stdio.h>
#include <string.h>

#include "abbrev.h"

#define MATCH_MAX 1200u      /* bytes a single match may span in the view */
#define INST_MAX CIK_KEY_MAX /* longest instrument key, with its NUL */
#define READINGS_MAX 8u      /* instruments an ambiguous abbreviation may stand for */
#define NAMED_MAX 8u         /* instruments of the current sentence kept for carrying */
#define CARRY_MAX 600u       /* bytes between an instrument and a unit carried to it */
#define ADDRESS_MAX 128u     /* longest address */
#define EU_WORDS_MAX 6u      /* adjectives between an EU act's number and its type */
#define LABEL_MAX 24u        /* one unit label as written in an address: "§ 6:519/A" */
#define GROUP_LABELS 12u     /* labels in one list ("a), b) és d) pontja") */
#define CHAIN_GROUPS 5u      /* structure, section, paragraph, point, subpoint */
#define CHAINS_MAX 32u       /* unit chains in one list ("68. §-a és 69. § (1) bekezdése") */
#define TARGETS_MAX 64u      /* targets of one citation */
#define LOOKBACK 48u         /* bytes read before a bare unit to classify its lead */
#define DEFINITION_MAX 160u  /* "(a továbbiakban: ...)" */

/* ---- normalised view ------------------------------------------------------- */

/* The view replaces spacing variants with ' ', dash variants with '-', typographic
 * quotes with ASCII ones, and the Latin-1 lookalikes of older PDFs (õ, û) with ő, ű. map[i] is the
 * original offset of the character view byte i belongs to; map[len] is the text length. */
typedef struct {
    unsigned char *b;
    size_t *map;
    size_t len;
} view;

static cik_status view_build(const cik_alloc *a, const unsigned char *t, size_t n, view *v) {
    size_t cap = n + 1; /* folding never grows the text */
    v->b = cik_malloc(a, cap);
    v->map = cik_calloc(a, cap, sizeof(size_t));
    v->len = 0;
    if (!v->b || !v->map)
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "out of memory building the text view");
    size_t i = 0;
    while (i < n) {
        size_t k = cik_utf8_valid(t + i, n - i);
        if (k == 0)
            return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "invalid UTF-8 at byte %zu", i);
        const unsigned char *s = t + i;
        const char *rep = cik_fold_char(s, k);
        const unsigned char *src = rep ? (const unsigned char *)rep : s;
        size_t m = rep ? strlen(rep) : k;
        for (size_t j = 0; j < m; j++) {
            v->b[v->len] = src[j];
            v->map[v->len] = i;
            v->len++;
        }
        i += k;
    }
    v->map[v->len] = n;
    return CIK_OK;
}

static void view_free(const cik_alloc *a, view *v) {
    cik_free(a, v->b);
    cik_free(a, v->map);
}

/* ---- character classes and readers over the view --------------------------- */

typedef struct {
    const unsigned char *b;
    size_t len;
    size_t limit; /* readers never go past this offset */
} cursor;

static int is_digit(unsigned c) {
    return c >= '0' && c <= '9';
}

/* ASCII letters and any non-ASCII byte (Hungarian letters are 2-byte UTF-8). */
static int is_letter(unsigned c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c >= 0x80;
}

static int is_word(unsigned c) {
    return is_letter(c) || is_digit(c);
}

static int at(const cursor *c, size_t i) {
    return i < c->limit ? c->b[i] : -1;
}

static size_t skip_spaces(const cursor *c, size_t i) {
    while (at(c, i) == ' ')
        i++;
    return i;
}

/* Decimal without a leading zero, at most `digits` digits; 0 on failure. */
static size_t read_uint(const cursor *c, size_t i, unsigned digits, unsigned *value) {
    size_t j = i;
    unsigned v = 0;
    if (at(c, j) == '0')
        return 0;
    while (j - i < digits && at(c, j) >= 0 && is_digit((unsigned)at(c, j)))
        v = v * 10 + (unsigned)(at(c, j++) - '0');
    if (j == i || (at(c, j) >= 0 && is_digit((unsigned)at(c, j))))
        return 0;
    *value = v;
    return j - i;
}

static unsigned roman_digit(int ch) {
    switch (ch) {
    case 'I':
        return 1;
    case 'V':
        return 5;
    case 'X':
        return 10;
    case 'L':
        return 50;
    case 'C':
        return 100;
    case 'D':
        return 500;
    case 'M':
        return 1000;
    default:
        return 0;
    }
}

static void roman_write(unsigned v, char *out) {
    static const unsigned val[] = {1000, 900, 500, 400, 100, 90, 50, 40, 10, 9, 5, 4, 1};
    static const char *sym[] = {"M",  "CM", "D",  "CD", "C",  "XC", "L",
                                "XL", "X",  "IX", "V",  "IV", "I"};
    out[0] = '\0';
    for (size_t k = 0; k < 13; k++)
        while (v >= val[k]) {
            strcat(out, sym[k]);
            v -= val[k];
        }
}

/* A canonical Roman numeral 1..3999 (the written form must equal the
 * canonical spelling of its value, so IIII and VX are rejected). */
static size_t read_roman(const cursor *c, size_t i, unsigned *value) {
    size_t j = i;
    unsigned total = 0;
    while (j - i < 15 && roman_digit(at(c, j))) {
        unsigned d = roman_digit(at(c, j)), next = roman_digit(at(c, j + 1));
        total = next > d ? total - d : total + d; /* unsigned wrap is undone below */
        j++;
    }
    if (j == i || (at(c, j) >= 0 && is_letter((unsigned)at(c, j))) || total == 0 || total > 3999)
        return 0;
    char canon[16];
    roman_write(total, canon);
    if (strlen(canon) != j - i || memcmp(canon, c->b + i, j - i) != 0)
        return 0;
    *value = total;
    return j - i;
}

static size_t lit(const cursor *c, size_t i, const char *s) {
    size_t n = strlen(s);
    if (i + n > c->limit || memcmp(c->b + i, s, n) != 0)
        return 0;
    return n;
}

/* Letters of a suffix after a type word: "rendeletben", "törvényt". */
static size_t letters(const cursor *c, size_t i) {
    size_t j = i;
    while (at(c, j) >= 0 && is_letter((unsigned)at(c, j)))
        j++;
    return j - i;
}

/* "törvény" with a suffix, including the doubled form "törvénnyel". */
static size_t type_word_torveny(const cursor *c, size_t i, const char *stem) {
    size_t n = lit(c, i, stem);
    if (!n)
        return 0;
    if (lit(c, i + n, "y"))
        n += 1;
    else if (lit(c, i + n, "ny"))
        n += 2;
    else
        return 0;
    return n + letters(c, i + n);
}

static size_t type_word(const cursor *c, size_t i, const char *word) {
    size_t n = lit(c, i, word);
    return n ? n + letters(c, i + n) : 0;
}

/* ---- matches ------------------------------------------------------------------ */

typedef struct {
    char from[ADDRESS_MAX];
    char to[ADDRESS_MAX]; /* empty unless the target is a range */
} mtarget;

/* A citation being built. Its instrument is one or more readings: one key,
 * "?" when unknown, or several for an ambiguous abbreviation; none when no
 * address can be formed (a local decree). */
typedef struct {
    size_t start, end; /* view offsets */
    size_t ident_end;  /* where the instrument's name ends */
    cik_citation_status status;
    cik_basis basis;
    unsigned ninst;
    char inst[READINGS_MAX][INST_MAX];
    size_t ntargets;
    mtarget t[TARGETS_MAX];
} match;

static void set_inst(match *m, const char *key, cik_basis basis) {
    m->ninst = 1;
    m->basis = basis;
    snprintf(m->inst[0], INST_MAX, "%s", key);
}

/* The status the readings and targets give. */
static void settle(match *m) {
    if (m->ninst == 0 || (m->ntargets == 0 && strcmp(m->inst[0], "?") == 0)) {
        m->status = CIK_UNRESOLVED;
        m->ntargets = 0;
    } else if (m->ninst > 1) {
        m->status = CIK_AMBIGUOUS;
    } else {
        m->status = strcmp(m->inst[0], "?") ? CIK_RESOLVED : CIK_PARTIAL;
    }
    if (m->status == CIK_UNRESOLVED || m->status == CIK_PARTIAL)
        m->basis = CIK_BASIS_NONE;
}

/* The instruments themselves as targets, for a citation without units. */
static void instrument_targets(match *m) {
    m->ntargets = 0;
    for (unsigned r = 0; r < m->ninst; r++)
        if (strcmp(m->inst[r], "?")) {
            snprintf(m->t[m->ntargets].from, ADDRESS_MAX, "%s", m->inst[r]);
            m->t[m->ntargets++].to[0] = '\0';
        }
}

static int year_ok(unsigned y) {
    return y >= 1800 && y <= 2100;
}

/* 2013. évi V. törvény */
static int match_act(const cursor *c, size_t i, match *m) {
    unsigned year, number;
    size_t j = i, n;
    if (!(n = read_uint(c, j, 4, &year)) || n != 4 || !year_ok(year))
        return 0;
    j += n;
    if (at(c, j) != '.')
        return 0;
    j = skip_spaces(c, j + 1);
    if (!(n = lit(c, j, "évi")))
        return 0;
    j = skip_spaces(c, j + n);
    if (!(n = read_roman(c, j, &number)))
        return 0;
    j += n;
    if (at(c, j) != '.')
        return 0;
    j = skip_spaces(c, j + 1);
    if (!(n = type_word_torveny(c, j, "törvén")))
        return 0;
    char key[INST_MAX];
    snprintf(key, INST_MAX, "TV/%u/%u", year, number);
    m->start = i;
    m->end = j + n;
    m->status = CIK_RESOLVED;
    set_inst(m, key, CIK_BASIS_WRITTEN);
    return 1;
}

/* The issuer of a decree or resolution as an address code: "Korm." -> KORM,
 * "EüM" -> EUM. Accented capitals and lower-case letters fold to ASCII
 * capitals. Returns the bytes read, 0 if there is no issuer token. */
static size_t read_issuer(const cursor *c, size_t i, char *code, size_t cap) {
    size_t j = i, o = 0;
    int first = at(c, j);
    if (first < 0 || !((first >= 'A' && first <= 'Z') || first == 0xC3 || first == 0xC5))
        return 0;
    while (j < c->limit && j - i < 12 && is_letter(c->b[j])) {
        unsigned ch = c->b[j];
        char out;
        size_t step = 1;
        if (ch < 0x80) {
            out = (char)(ch >= 'a' && ch <= 'z' ? ch - 32 : ch);
        } else {
            /* Two-byte Hungarian vowels: fold to their ASCII base letter. */
            unsigned nx = j + 1 < c->limit ? c->b[j + 1] : 0;
            step = 2;
            if (ch == 0xC3 && (nx == 0x81 || nx == 0xA1))
                out = 'A';
            else if (ch == 0xC3 && (nx == 0x89 || nx == 0xA9))
                out = 'E';
            else if (ch == 0xC3 && (nx == 0x8D || nx == 0xAD))
                out = 'I';
            else if ((ch == 0xC3 && (nx == 0x93 || nx == 0xB3 || nx == 0x96 || nx == 0xB6)) ||
                     (ch == 0xC5 && (nx == 0x90 || nx == 0x91)))
                out = 'O';
            else if ((ch == 0xC3 && (nx == 0x9A || nx == 0xBA || nx == 0x9C || nx == 0xBC)) ||
                     (ch == 0xC5 && (nx == 0xB0 || nx == 0xB1)))
                out = 'U';
            else
                return 0;
        }
        if (o + 1 >= cap)
            return 0;
        code[o++] = out;
        j += step;
    }
    if (o == 0)
        return 0;
    code[o] = '\0';
    if (at(c, j) == '.')
        j++;
    return j - i;
}

/* 338/2011. (XII. 29.) Korm. rendelet, 1383/2026. (XI. 24.) Korm. határozat,
 * 14/2025. (XI.15.) önkormányzati rendelet (recognised, unresolved). */
static int match_decree(const cursor *c, size_t i, match *m) {
    unsigned number, year, month, day;
    size_t j = i, n;
    if (!(n = read_uint(c, j, 5, &number)))
        return 0;
    j += n;
    if (at(c, j) != '/')
        return 0;
    j++;
    if (!(n = read_uint(c, j, 4, &year)) || n != 4 || !year_ok(year))
        return 0;
    j += n;
    if (at(c, j) != '.')
        return 0;
    j = skip_spaces(c, j + 1);
    if (at(c, j) != '(')
        return 0;
    j = skip_spaces(c, j + 1);
    if (!(n = read_roman(c, j, &month)) || month > 12)
        return 0;
    j += n;
    if (at(c, j) != '.')
        return 0;
    j = skip_spaces(c, j + 1);
    if (!(n = read_uint(c, j, 2, &day)) || day > 31)
        return 0;
    j += n;
    if (at(c, j) != '.')
        return 0;
    j = skip_spaces(c, j + 1);
    if (at(c, j) != ')')
        return 0;
    j = skip_spaces(c, j + 1);
    char issuer[48];
    int local = 0, joint = 0;
    if ((n = lit(c, j, "önkormányzati"))) {
        local = 1;
    } else if (!(n = read_issuer(c, j, issuer, sizeof issuer))) {
        return 0;
    } else {
        /* a joint decree: "PM–SZMM együttes rendelet", issuers joined by "–"
         * or "-", keyed in the order printed ("R/2008/PM-SZMM/9",
         * docs/gold-format.md) */
        for (;;) {
            size_t k = j + n, d = 0;
            if (at(c, k) == '-')
                d = 1;
            else if (lit(c, k, "\xE2\x80\x93"))
                d = 3;
            char more[16];
            size_t m2 = d ? read_issuer(c, k + d, more, sizeof more) : 0;
            size_t used = strlen(issuer);
            if (!m2 || used + 1 + strlen(more) >= sizeof issuer)
                break;
            issuer[used] = '-';
            memcpy(issuer + used + 1, more, strlen(more) + 1);
            n += d + m2;
            joint = 1;
        }
    }
    j = skip_spaces(c, j + n);
    if (joint) {
        size_t e = lit(c, j, "együttes");
        if (!e)
            return 0; /* "A–B" without "együttes": not a joint decree's designation */
        j = skip_spaces(c, j + e);
    }
    const char *kind = "R";
    if (!(n = type_word(c, j, "rendelet"))) {
        if (local || !(n = type_word(c, j, "határozat")))
            return 0;
        kind = "H";
    }
    m->start = i;
    m->end = j + n;
    if (local) {
        m->status = CIK_UNRESOLVED;
        m->ninst = 0;
        m->basis = CIK_BASIS_NONE;
    } else {
        char key[INST_MAX];
        snprintf(key, INST_MAX, "%s/%u/%s/%u", kind, year, issuer, number);
        m->status = CIK_RESOLVED;
        set_inst(m, key, CIK_BASIS_WRITTEN);
    }
    return 1;
}

/* Up to EU_WORDS_MAX lower-case words, then rendelet / irányelv / határozat.
 * Returns the end offset and the CELEX type letter, or 0. */
static size_t eu_type(const cursor *c, size_t j, char *letter) {
    for (unsigned w = 0; w <= EU_WORDS_MAX; w++) {
        size_t n;
        if ((n = type_word(c, j, "rendelet"))) {
            *letter = 'R';
            return j + n;
        }
        if ((n = type_word(c, j, "irányelv"))) {
            *letter = 'L';
            return j + n;
        }
        if ((n = type_word(c, j, "határozat"))) {
            *letter = 'D';
            return j + n;
        }
        int ch = at(c, j);
        if (ch < 0 || ch < 'a' || (ch > 'z' && ch < 0x80)) /* words start in lower case */
            return 0;
        n = letters(c, j);
        if (!n)
            return 0;
        j = skip_spaces(c, j + n);
    }
    return 0;
}

/* (EU) 2016/679 európai parlamenti és tanácsi rendelet */
static int match_eu_new(const cursor *c, size_t i, match *m) {
    unsigned year, number;
    size_t j = i, n;
    if (!(n = lit(c, j, "(EU)")))
        return 0;
    j = skip_spaces(c, j + n);
    if (!(n = read_uint(c, j, 4, &year)) || n != 4 || !year_ok(year))
        return 0;
    j += n;
    if (at(c, j) != '/')
        return 0;
    j++;
    if (!(n = read_uint(c, j, 5, &number)))
        return 0;
    j = skip_spaces(c, j + n);
    char letter;
    size_t end = eu_type(c, j, &letter);
    if (!end || number > 9999)
        return 0;
    char key[INST_MAX];
    snprintf(key, INST_MAX, "EU/3%u%c%04u", year, letter, number);
    m->start = i;
    m->end = end;
    m->status = CIK_RESOLVED;
    set_inst(m, key, CIK_BASIS_WRITTEN);
    return 1;
}

/* 651/2014/EU bizottsági rendelet (number/year), 2011/83/EU irányelv
 * (year/number); EK and EGK as well. */
static int match_eu_old(const cursor *c, size_t i, match *m) {
    unsigned a, b;
    size_t j = i, n;
    if (!(n = read_uint(c, j, 5, &a)))
        return 0;
    j += n;
    if (at(c, j) != '/')
        return 0;
    j++;
    if (!(n = read_uint(c, j, 5, &b)))
        return 0;
    j += n;
    if (at(c, j) != '/')
        return 0;
    j++;
    if (!(n = lit(c, j, "EGK")) && !(n = lit(c, j, "EK")) && !(n = lit(c, j, "EU")))
        return 0;
    j += n;
    if (at(c, j) >= 0 && is_word((unsigned)at(c, j)))
        return 0;
    j = skip_spaces(c, j);
    char letter;
    size_t end = eu_type(c, j, &letter);
    if (!end)
        return 0;
    unsigned year = letter == 'R' ? b : a, number = letter == 'R' ? a : b;
    if (!year_ok(year) || number > 9999)
        return 0;
    char key[INST_MAX];
    snprintf(key, INST_MAX, "EU/3%u%c%04u", year, letter, number);
    m->start = i;
    m->end = end;
    m->status = CIK_RESOLVED;
    set_inst(m, key, CIK_BASIS_WRITTEN);
    return 1;
}

/* Alaptörvény, Magyarország Alaptörvénye (not "Alaptörvény-ellenes"). */
static int match_alaptorveny(const cursor *c, size_t i, match *m) {
    size_t j = i, n;
    if ((n = lit(c, j, "Magyarország"))) {
        size_t k = skip_spaces(c, j + n);
        if (k > j + n && lit(c, k, "Alaptörvén"))
            j = k;
        else
            return 0;
    }
    if (!(n = type_word_torveny(c, j, "Alaptörvén")))
        return 0;
    if (at(c, j + n) == '-')
        return 0;
    m->start = i;
    m->end = j + n;
    m->status = CIK_RESOLVED;
    set_inst(m, "ALAPTV", CIK_BASIS_WRITTEN);
    return 1;
}

static int match_at(const cursor *c, size_t i, match *m) {
    int ch = at(c, i);
    if (ch == '(')
        return match_eu_new(c, i, m);
    if (ch == 'A' || ch == 'M')
        return match_alaptorveny(c, i, m);
    if (ch >= 0 && is_digit((unsigned)ch))
        return match_act(c, i, m) || match_decree(c, i, m) || match_eu_old(c, i, m);
    return 0;
}

/* ---- units (C2) -------------------------------------------------------------- */

/* Unit kinds. Structure units sit above sections; a section, article or annex
 * heads a chain; paragraphs, points and subpoints refine it (Jszr. §§ 36-49). */
enum {
    K_KONYV,
    K_FEJEZET,
    K_ALCIM,
    K_SECTION,
    K_ARTICLE,
    K_ANNEX,
    K_PARA,
    K_POINT,
    K_SUB,
    K_COUNT
};

#define BIT(k) (1u << (k))
#define CHAIN_HEADS (BIT(K_FEJEZET) | BIT(K_ALCIM) | BIT(K_SECTION) | BIT(K_ARTICLE) | BIT(K_ANNEX))

static const unsigned kind_level[K_COUNT] = {0, 0, 0, 1, 1, 1, 2, 3, 4};

/* One level of a chain: a list of items, each a label or a range, and the
 * unit word: "68. §-a", "a), b) és d)–g) pontja", "12–15. §". */
typedef struct {
    int kind;
    unsigned n;   /* items */
    int ranges;   /* some item is a range */
    int suffixed; /* the unit word carries a suffix: "§-a", "bekezdése" */
    char lab[GROUP_LABELS][LABEL_MAX];
    char to[GROUP_LABELS][LABEL_MAX]; /* the end of a range item, or "" */
} group;

/* Descending levels: "96. § (3) bekezdés b) pontja". */
typedef struct {
    unsigned n;
    group g[CHAIN_GROUPS];
} chain;

/* Chains joined into one expression: "116. § d) pontja és a 146. § (5) bekezdése". */
typedef struct {
    unsigned n;
    chain ch[CHAINS_MAX];
} units;

static const char *const ORDINAL[8][2] = {{"Első", "első"},         {"Második", "második"},
                                          {"Harmadik", "harmadik"}, {"Negyedik", "negyedik"},
                                          {"Ötödik", "ötödik"},     {"Hatodik", "hatodik"},
                                          {"Hetedik", "hetedik"},   {"Nyolcadik", "nyolcadik"}};

/* Reads one label of a kind at i and writes it as it appears in an address
 * ("§ 12/A", "(4c)", "ha)", "cikk:XV"). *closed is 0 for a numeric label
 * whose dot is missing, which only the first end of a range may omit
 * ("12–15. §"). Returns the bytes read, 0 if there is no such label. */
static size_t read_label(const cursor *c, size_t i, int kind, char *out, int *closed) {
    size_t j = i, n;
    unsigned v, w;
    *closed = 1;
    switch (kind) {
    case K_PARA: {
        if (at(c, j) != '(' || !(n = read_uint(c, j + 1, 4, &v)))
            return 0;
        size_t k = j + 1 + n, l = 0;
        while (l < 2 && at(c, k + l) >= 'a' && at(c, k + l) <= 'z')
            l++;
        if (at(c, k + l) != ')')
            return 0;
        snprintf(out, LABEL_MAX, "(%u%.*s)", v, (int)l, (const char *)c->b + k);
        return k + l + 1 - i;
    }
    case K_POINT:
    case K_SUB: {
        size_t l = 0;
        while (l < 3 && at(c, j + l) >= 'a' && at(c, j + l) <= 'z')
            l++;
        if (l) {
            size_t p = at(c, j + l) == ' ' ? j + l + 1 : j + l; /* "f )" in some PDFs */
            if (at(c, p) != ')')
                return 0;
            snprintf(out, LABEL_MAX, "%.*s)", (int)l, (const char *)c->b + j);
            return p + 1 - i;
        }
        if (!(n = read_uint(c, j, 4, &v)))
            return 0;
        snprintf(out, LABEL_MAX, "%u.", v);
        break;
    }
    case K_KONYV:
        for (unsigned k = 0; k < 8; k++)
            for (unsigned f = 0; f < 2; f++)
                if ((n = lit(c, j, ORDINAL[k][f])) &&
                    !(at(c, j + n) >= 0 && is_letter((unsigned)at(c, j + n)))) {
                    snprintf(out, LABEL_MAX, "konyv:%u", k + 1);
                    return n;
                }
        return 0;
    case K_SECTION: {
        char book[8] = "", ins[4] = "";
        if (!(n = read_uint(c, j, 5, &v)))
            return 0;
        j += n;
        if (at(c, j) == ':') {
            if (!(n = read_uint(c, j + 1, 4, &w)))
                return 0;
            snprintf(book, sizeof book, "%u:", v);
            v = w;
            j += 1 + n;
        }
        if (at(c, j) == '/') {
            size_t l = 0;
            while (l < 2 && at(c, j + 1 + l) >= 'A' && at(c, j + 1 + l) <= 'Z')
                l++;
            if (!l)
                return 0;
            snprintf(ins, sizeof ins, "/%.*s", (int)l, (const char *)c->b + j + 1);
            j += 1 + l;
        }
        snprintf(out, LABEL_MAX, "§ %s%u%s", book, v, ins);
        n = j - i;
        break;
    }
    case K_ARTICLE:
        if (at(c, j) >= 'A' && at(c, j) <= 'Z' && at(c, j + 1) == ')') {
            snprintf(out, LABEL_MAX, "cikk:%c", (char)at(c, j));
            return 2;
        }
        /* fall through - numeric or Roman, as for an annex or a chapter */
    case K_ANNEX:
    case K_FEJEZET:
    case K_ALCIM: {
        const char *prefix = kind == K_ARTICLE   ? "cikk:"
                             : kind == K_ANNEX   ? "melleklet:"
                             : kind == K_FEJEZET ? "fejezet:"
                                                 : "alcim:";
        if ((n = read_uint(c, j, 5, &v)))
            snprintf(out, LABEL_MAX, "%s%u", prefix, v);
        else if (kind != K_ALCIM && (n = read_roman(c, j, &v)) && n < 10)
            snprintf(out, LABEL_MAX, "%s%.*s", prefix, (int)n, (const char *)c->b + j);
        else
            return 0;
        break;
    }
    default:
        return 0;
    }
    if (at(c, i + n) == '.')
        return n + 1;
    *closed = 0;
    return n;
}

/* The unit word after a label, with its suffix. */
static size_t unit_word(const cursor *c, size_t i, int kind, int *suffixed) {
    size_t base = 0;
    *suffixed = 0;
    switch (kind) {
    case K_SECTION:
        if (!(base = lit(c, i, "\xC2\xA7")))
            return 0;
        if (at(c, i + base) == '-') {
            size_t l = letters(c, i + base + 1);
            if (l) {
                *suffixed = 1;
                return base + 1 + l;
            }
        }
        return base;
    case K_ARTICLE:
        base = lit(c, i, "cikk");
        break;
    case K_ANNEX:
        base = lit(c, i, "melléklet");
        if (!base) {
            /* the older style: "3. számú melléklete" */
            size_t s = lit(c, i, "számú");
            if (s && at(c, i + s) == ' ') {
                size_t k = skip_spaces(c, i + s), m = lit(c, k, "melléklet");
                if (m)
                    base = k + m - i;
            }
        }
        break;
    case K_ALCIM:
        base = lit(c, i, "alcím");
        break;
    case K_FEJEZET:
        if (!(base = lit(c, i, "fejezet")))
            base = lit(c, i, "Fejezet");
        break;
    case K_KONYV:
        if (!(base = lit(c, i, "könyv")))
            base = lit(c, i, "Könyv");
        break;
    case K_PARA:
        base = lit(c, i, "bekezdés");
        break;
    case K_POINT:
        base = lit(c, i, "pont");
        break;
    case K_SUB:
        base = lit(c, i, "alpont");
        break;
    default:
        return 0;
    }
    if (!base)
        return 0;
    size_t l = letters(c, i + base);
    if ((kind == K_POINT || kind == K_SUB) && l && at(c, i + base) == 'o')
        return 0; /* pontos, pontosan */
    *suffixed = l > 0;
    return base + l;
}

/* A list separator: ", ", " és ", ", valamint ", " illetve ", " vagy ",
 * " továbbá ", " és/vagy ". Returns its length, 0 if there is none; *conj
 * says whether it has a conjunction or is a bare comma. */
static size_t list_sep(const cursor *c, size_t i, int *conj) {
    static const char *const words[] = {"és/vagy", "és", "valamint", "illetve", "vagy", "továbbá"};
    size_t j = i;
    int comma = at(c, j) == ',';
    if (comma)
        j++;
    size_t k = skip_spaces(c, j);
    *conj = 0;
    if (k == j)
        return 0;
    for (size_t w = 0; w < sizeof words / sizeof words[0]; w++) {
        size_t n = lit(c, k, words[w]);
        if (n && at(c, k + n) == ' ') {
            *conj = 1;
            return skip_spaces(c, k + n) - i;
        }
    }
    return comma ? k - i : 0;
}

/* "a " or "az " before a unit in a list. */
static size_t article_word(const cursor *c, size_t i) {
    size_t n = lit(c, i, "az");
    if (!n)
        n = lit(c, i, "a");
    return n && at(c, i + n) == ' ' ? skip_spaces(c, i + n) - i : 0;
}

/* A short-title definition, "(a továbbiakban: Mttv.)", or the bracketed form
 * of the 2025–26 gazette, "[a továbbiakban: 38/2011. (X. 5.) NGM rendelet]",
 * which may hold parentheses and ends at its "]". */
static size_t definition(const cursor *c, size_t i) {
    size_t n = lit(c, i, "[a továbbiakban");
    if (n) {
        for (size_t j = i + n; j < c->limit && j - i < DEFINITION_MAX; j++) {
            if (c->b[j] == ']')
                return j + 1 - i;
            if (c->b[j] == '[')
                return 0;
        }
        return 0;
    }
    n = lit(c, i, "(a továbbiakban");
    if (!n)
        return 0;
    for (size_t j = i + n; j < c->limit && j - i < DEFINITION_MAX; j++) {
        if (c->b[j] == ')')
            return j + 1 - i;
        if (c->b[j] == '(')
            return 0;
    }
    return 0;
}

/* One item of a list at i: a label, or a range "12–15." / "(8)–(10)". */
static size_t parse_item(const cursor *c, size_t i, int kind, group *g, int *closed) {
    size_t n = read_label(c, i, kind, g->lab[g->n], closed);
    g->to[g->n][0] = '\0';
    if (!n)
        return 0;
    size_t k = skip_spaces(c, i + n);
    if (kind != K_KONYV && at(c, k) == '-') {
        int closed2;
        size_t k2 = skip_spaces(c, k + 1);
        size_t n2 = read_label(c, k2, kind, g->to[g->n], &closed2);
        if (n2) {
            *closed = closed2;
            g->ranges = 1;
            return k2 + n2 - i;
        }
        g->to[g->n][0] = '\0';
    }
    return n;
}

/* One group of a kind at i: items, then the unit word. */
static size_t parse_group(const cursor *c, size_t i, int kind, group *g) {
    int closed;
    g->kind = kind;
    g->n = 0;
    g->ranges = 0;
    size_t n = parse_item(c, i, kind, g, &closed);
    if (!n)
        return 0;
    g->n = 1;
    size_t j = i + n;
    while (closed && kind != K_KONYV && g->n < GROUP_LABELS) {
        int conj, closed2;
        size_t s = list_sep(c, j, &conj);
        size_t n2 = s ? parse_item(c, j + s, kind, g, &closed2) : 0;
        if (!n2)
            break;
        g->n++;
        j += s + n2;
        closed = closed2;
    }
    if (!closed)
        return 0;
    size_t k = skip_spaces(c, j);
    size_t w = unit_word(c, k, kind, &g->suffixed);
    return w ? k + w - i : 0;
}

/* The kinds that may follow a group of kind k in the same chain. */
static unsigned next_kinds(int k) {
    switch (k) {
    case K_KONYV:
    case K_FEJEZET:
    case K_ALCIM:
        return BIT(K_SECTION);
    case K_SECTION:
    case K_ARTICLE:
        return BIT(K_PARA) | BIT(K_POINT);
    case K_PARA:
    case K_ANNEX:
        return BIT(K_POINT);
    case K_POINT:
        return BIT(K_SUB);
    default:
        return 0;
    }
}

static size_t try_group(const cursor *c, size_t i, unsigned kinds, group *g) {
    for (int k = 0; k < K_COUNT; k++) {
        size_t n;
        if ((kinds & BIT(k)) && (n = parse_group(c, i, k, g)))
            return n;
    }
    return 0;
}

/* A chain at i whose first group is one of `first`, appended to the groups
 * ch already holds (inherited ones). */
static size_t parse_chain(const cursor *c, size_t i, unsigned first, chain *ch) {
    size_t n = try_group(c, i, first, &ch->g[ch->n]);
    if (!n)
        return 0;
    ch->n++;
    size_t end = i + n;
    while (ch->n < CHAIN_GROUPS) {
        unsigned nk = next_kinds(ch->g[ch->n - 1].kind);
        size_t k = skip_spaces(c, end), m;
        if (!nk || !(m = try_group(c, k, nk, &ch->g[ch->n])))
            break;
        ch->n++;
        end = k + m;
    }
    return end - i;
}

/* Starts next with the groups of prev above a kind's level, so that a list
 * may continue lower down: "(2) bekezdése és (3) bekezdése". The inherited
 * groups must be single labels. */
static int inherit(const chain *prev, int kind, chain *next) {
    next->n = 0;
    for (unsigned g = 0; g < prev->n && kind_level[prev->g[g].kind] < kind_level[kind]; g++) {
        if (prev->g[g].n != 1)
            return 0;
        next->g[next->n++] = prev->g[g];
    }
    if (next->n == 0)
        return prev->n > 0 && prev->g[0].kind == kind; /* points of a resolution */
    return (next_kinds(next->g[next->n - 1].kind) & BIT(kind)) != 0;
}

/* A unit expression at i: chains joined by list separators. A list closes
 * with a conjunction ("a 2. §, a 3. §, valamint az 1. melléklet"), so a
 * single chain after the last conjunction that only a comma joins is
 * dropped: in "…n) pontjában, a 10. § tekintetében" the 10. § is the
 * decree's own. A longer comma run is a list cut short by CHAINS_MAX or
 * MATCH_MAX and stays. Before "tekintetében" (a decree's preamble naming its
 * own units), the expression ends at its first chain with a case suffix. */
/* Does [from, to) hold the older annex style, "N. számú melléklet"? */
static int old_annex_in(const cursor *c, size_t from, size_t to) {
    static const char word[] = "számú";
    for (size_t i = from; i + sizeof word - 1 <= to; i++)
        if (lit(c, i, word) && at(c, i + sizeof word - 1) == ' ' &&
            lit(c, skip_spaces(c, i + sizeof word), "melléklet"))
            return 1;
    return 0;
}

static size_t parse_units(const cursor *c, size_t i, unsigned first, units *u) {
    u->n = 0;
    u->ch[0].n = 0;
    size_t n = parse_chain(c, i, first, &u->ch[0]);
    if (!n)
        return 0;
    u->n = 1;
    size_t end = i + n, closed_end = end;
    size_t chain_end[CHAINS_MAX];
    unsigned closed_n = 1;
    chain_end[0] = end;
    while (u->n < CHAINS_MAX) {
        int conj;
        size_t s = list_sep(c, end, &conj);
        if (!s)
            break;
        size_t k = end + s;
        k += article_word(c, k);
        chain *next = &u->ch[u->n];
        next->n = 0;
        size_t m = parse_chain(c, k, CHAIN_HEADS, next);
        static const int lower[] = {K_PARA, K_POINT, K_SUB};
        for (size_t l = 0; !m && l < 3; l++)
            if (inherit(&u->ch[u->n - 1], lower[l], next))
                m = parse_chain(c, k, BIT(lower[l]), next);
        if (!m)
            break;
        /* the older annex style, read additively, may open a citation's units
         * but never extends a list of them ("72. § (4) bekezdés o) pontja, 1.
         * számú melléklet 4.4. pontja" stops before it, as it did before) */
        if (old_annex_in(c, k, k + m))
            break;
        chain_end[u->n++] = k + m;
        end = k + m;
        if (conj) {
            closed_n = u->n;
            closed_end = end;
        }
    }
    if (u->n - closed_n == 1) {
        u->n = closed_n;
        end = closed_end;
    }
    size_t f = skip_spaces(c, end);
    if (f > end && (lit(c, f, "tekintetében") || lit(c, f, "vonatkozásában")))
        for (unsigned k = 0; k + 1 < u->n; k++) {
            const chain *ch = &u->ch[k];
            if (ch->g[ch->n - 1].suffixed) {
                u->n = k + 1;
                end = chain_end[k];
                break;
            }
        }
    return end - i;
}

/* Whether a deeper unit the grammar does not read follows: the decimal
 * points of an annex ("6. pont 6.2. alpont 6.2.9. pontja"). The citation is
 * then unresolved rather than a confident answer one level too shallow. */
static int deeper_follows(const cursor *c, size_t end) {
    size_t k = skip_spaces(c, end), n;
    unsigned v;
    return k > end && (n = read_uint(c, k, 4, &v)) && at(c, k + n) == '.' &&
           at(c, k + n + 1) >= 0 && is_digit((unsigned)at(c, k + n + 1));
}

static int append(char *buf, size_t *len, const char *s) {
    size_t n = strlen(s);
    if (*len + n + 1 > ADDRESS_MAX)
        return 0;
    memcpy(buf + *len, s, n + 1);
    *len += n;
    return 1;
}

/* Appends the targets of a unit expression under an instrument key. A list
 * on an upper level multiplies out ("68. és 69. § (1) bekezdése"); a range is
 * kept as a range and allowed on the last level only. Returns 0 when the
 * expression has no address (a range on an upper level, too many targets). */
static int emit_reading(const units *u, const char *inst, match *m) {
    for (unsigned k = 0; k < u->n; k++) {
        const chain *ch = &u->ch[k];
        size_t total = 1;
        for (unsigned g = 0; g < ch->n; g++) {
            if (ch->g[g].ranges && g + 1 < ch->n)
                return 0;
            total *= ch->g[g].n;
            if (total > TARGETS_MAX)
                return 0;
        }
        for (size_t idx = 0; idx < total; idx++) {
            if (m->ntargets == TARGETS_MAX)
                return 0;
            unsigned pick[CHAIN_GROUPS];
            size_t rem = idx;
            for (unsigned g = ch->n; g-- > 0;) {
                pick[g] = (unsigned)(rem % ch->g[g].n);
                rem /= ch->g[g].n;
            }
            mtarget *t = &m->t[m->ntargets++];
            size_t len = 0;
            t->from[0] = t->to[0] = '\0';
            if (!append(t->from, &len, inst))
                return 0;
            for (unsigned g = 0; g < ch->n; g++)
                if (!append(t->from, &len, " ") || !append(t->from, &len, ch->g[g].lab[pick[g]]))
                    return 0;
            const group *last = &ch->g[ch->n - 1];
            const char *to = last->to[pick[ch->n - 1]];
            if (*to) {
                memcpy(t->to, t->from, ADDRESS_MAX);
                len -= strlen(last->lab[pick[ch->n - 1]]);
                t->to[len] = '\0';
                if (!append(t->to, &len, to))
                    return 0;
            }
        }
    }
    return 1;
}

/* The targets of every reading, one reading after another. */
static int emit(const units *u, match *m) {
    m->ntargets = 0;
    for (unsigned r = 0; r < m->ninst; r++)
        if (!emit_reading(u, m->inst[r], m))
            return 0;
    return 1;
}

/* The 2013 Civil Code numbers every section book:section ("6:519. §"); no
 * other instrument in the table does. Among several readings, the units
 * rule out those that number the other way (docs/gold-format.md). */
static int book_numbered(const char *key) {
    return strcmp(key, "TV/2013/5") == 0;
}

static void filter_readings(match *m, const units *u) {
    int book = -1;
    for (unsigned k = 0; k < u->n && book < 0; k++)
        for (unsigned g = 0; g < u->ch[k].n && book < 0; g++) {
            const group *gr = &u->ch[k].g[g];
            if (gr->kind == K_KONYV)
                book = 1;
            else if (gr->kind == K_SECTION)
                book = strchr(gr->lab[0], ':') != NULL;
        }
    if (book < 0 || m->ninst < 2)
        return;
    unsigned kept = 0;
    for (unsigned r = 0; r < m->ninst; r++)
        kept += book_numbered(m->inst[r]) == book;
    if (kept == 0)
        return;
    unsigned o = 0;
    for (unsigned r = 0; r < m->ninst; r++)
        if (book_numbered(m->inst[r]) == book) {
            if (o != r)
                memcpy(m->inst[o], m->inst[r], INST_MAX);
            o++;
        }
    m->ninst = o;
}

/* Targets and status for a unit expression ending at units_end. Several
 * readings are first narrowed by the units' numbering. */
/* Does [from, to) hold a form read since 2026-12-15, additively: the older
 * annex style "N. számú melléklet", or a bracketed short-title definition
 * "[a továbbiakban: …]" before the units? */
static int additive_form(const cursor *c, size_t from, size_t to) {
    if (old_annex_in(c, from, to))
        return 1;
    for (size_t i = from; i < to; i++)
        if (lit(c, i, "[a továbbiakban"))
            return 1;
    return 0;
}

static void finish(const cursor *c, match *m, const units *u, size_t units_end) {
    filter_readings(m, u);
    if (deeper_follows(c, units_end) || !emit(u, m)) {
        /* The older annex style and the bracketed definition are read
         * additively: where the units cannot be addressed (a deeper unit the
         * grammar has no form for, "8.28. alpontja"), the citation stays what
         * it was before those forms were read, the named instrument alone,
         * rather than becoming unresolved. Other forms keep their rule
         * (unresolved). */
        if (m->ninst == 1 && strcmp(m->inst[0], "?") && m->ident_end > m->start &&
            additive_form(c, m->ident_end, units_end)) {
            m->end = m->ident_end;
            instrument_targets(m);
            settle(m);
            return;
        }
        m->ninst = 0;
    }
    settle(m);
}

/* The chain heads an instrument's units may start with. */
static unsigned heads_for(const match *m) {
    unsigned heads = CHAIN_HEADS | BIT(K_KONYV);
    int resolutions = m->ninst > 0;
    for (unsigned r = 0; r < m->ninst; r++)
        resolutions &= m->inst[r][0] == 'H';
    if (resolutions)
        heads |= BIT(K_POINT); /* a resolution's numbered points */
    return heads;
}

/* A single unit without a suffix ("68. §", "II. Fejezet"): at the start of a
 * line it is a heading, not a citation. */
static int lone_group(const units *u) {
    const group *g0 = &u->ch[0].g[0];
    return u->n == 1 && u->ch[0].n == 1 && g0->n == 1 && !g0->suffixed;
}

/* Units after an instrument, past a short-title definition:
 * "2010. évi CLXXXV. törvény (a továbbiakban: Mttv.) 108. § (1) bekezdése". */
static void attach_units(const cursor *c, match *m, units *u) {
    m->ident_end = m->end;
    instrument_targets(m);
    size_t j = skip_spaces(c, m->end), d;
    if (j == m->end)
        return;
    if ((d = definition(c, j)))
        j = skip_spaces(c, j + d);
    size_t n = parse_units(c, j, heads_for(m), u);
    if (!n)
        return;
    m->end = j + n;
    if (m->ninst)
        finish(c, m, u, m->end);
}

/* The abbreviation a definition of len bytes at i defines, as [*s, *e):
 * "(a továbbiakban: Mttv.)" gives "Mttv.". 0 for "(a továbbiakban együtt:
 * …)", which names several, and for an empty or overlong one. */
static int definition_abbr(const cursor *c, size_t i, size_t len, size_t *s, size_t *e) {
    size_t p = i + strlen("(a továbbiakban");
    if (at(c, p) != ':')
        return 0;
    p = skip_spaces(c, p + 1);
    if (at(c, p) == '"')
        p++;
    size_t q = i + len - 1; /* the closing parenthesis */
    while (q > p && (c->b[q - 1] == ' ' || c->b[q - 1] == '"'))
        q--;
    if (q <= p || q - p >= CIK_ABBR_MAX)
        return 0;
    *s = p;
    *e = q;
    return 1;
}

/* One whitespace-delimited token at i, as [i, *base) without trailing
 * punctuation or a case suffix after an abbreviation ("Art.-vel"), and
 * [i, *full) with the suffix. *suffixed tells whether there is one; *clean
 * whether nothing was cut, so the name may go on in the next token. */
static int read_token(const cursor *c, size_t i, size_t *base, size_t *full, int *suffixed,
                      int *clean) {
    size_t e = i;
    while (at(c, e) > ' ' && e - i < CIK_ABBR_MAX)
        e++;
    if (e == i || e - i >= CIK_ABBR_MAX)
        return 0;
    size_t f = e;
    while (f > i && strchr(",;:)]!?\"'", c->b[f - 1]))
        f--;
    if (f == i)
        return 0;
    *full = *base = f;
    *suffixed = 0;
    for (size_t k = i; k + 2 < f; k++)
        if (c->b[k] == '.' && c->b[k + 1] == '-' && is_letter(c->b[k + 2])) {
            *base = k + 1;
            *suffixed = 1;
            break;
        }
    *clean = f == e && !*suffixed;
    return 1;
}

/* ---- sentence state and carrying ----------------------------------------------- */

/* An instrument named in the current sentence, for units carried to it. */
typedef struct {
    size_t at, end; /* view offsets of its name */
    int amending;   /* in the instrumental case or before "által": it amends,
                       and units after it belong to the amended act */
    unsigned n;
    char key[READINGS_MAX][INST_MAX]; /* "?" when unknown */
} named;

/* What the scan knows about the text before the current position: the
 * sentence and clause it is in, the instruments they name, the short titles
 * defined so far (docs/gold-format.md, "Context"). */
typedef struct {
    const unsigned char *text; /* the caller's bytes */
    const size_t *map;         /* view offset -> text offset */
    const char *context;       /* cik_scan_options.instrument, or NULL */
    const cik_abbrev_table *table;
    uint32_t date;   /* cik_scan_options.date as YYYYMMDD, or 0 */
    cik_defs *defs;  /* the text's short titles */
    size_t sentence; /* view offset where the current sentence starts */
    size_t clause;   /* view offset after the latest ';' outside braces */
    unsigned depth;  /* braces open in the sentence: "{…; vö. …}" */
    size_t scanned;  /* sentence ends are known up to this view offset */
    size_t named_at; /* the latest instrument named, SIZE_MAX: none */
    size_t def_done; /* a definition already recorded with its instrument */
    unsigned nnamed; /* instruments named so far; the latest NAMED_MAX in ring */
    named ring[NAMED_MAX];
} scan_state;

/* Lower-case abbreviations that end in a dot without ending a sentence. */
static int short_form(const unsigned char *b, size_t dot) {
    static const char *const words[] = {"vö", "pl", "stb", "ill", "ún",    "kb",
                                        "ld", "tv", "sz",  "ti",  "vagyis"};
    size_t s = dot;
    while (s > 0 && dot - s < 8 && b[s - 1] != ' ')
        s--;
    for (size_t w = 0; w < sizeof words / sizeof words[0]; w++)
        if (strlen(words[w]) == dot - s && memcmp(b + s, words[w], dot - s) == 0)
            return 1;
    return 0;
}

/* Moves the sentence start up to view offset i: a sentence ends at . ; ! ?
 * after a lower-case letter, before a space and a word that does not start
 * in lower case, and not after "vö.", "pl.", "stb.". A clause also ends at a
 * ';' outside braces. Matched spans are skipped by the caller, so
 * "Korm. rendelet" never ends a sentence. */
static void advance_sentences(scan_state *st, const view *v, size_t i) {
    for (size_t p = st->scanned; p < i; p++) {
        unsigned ch = v->b[p];
        if (ch == '{')
            st->depth++;
        else if (ch == '}' && st->depth)
            st->depth--;
        else if (ch == ';' && !st->depth)
            st->clause = p + 1;
        if (!(ch == '.' || ch == ';' || ch == '!' || ch == '?') || p == 0 || p + 1 >= v->len ||
            v->b[p + 1] != ' ' ||
            !((v->b[p - 1] >= 'a' && v->b[p - 1] <= 'z') || v->b[p - 1] >= 0x80))
            continue;
        size_t q = p + 1;
        while (q < v->len && q - p < LOOKBACK && v->b[q] == ' ')
            q++;
        if (q < v->len && v->b[q] >= 'a' && v->b[q] <= 'z')
            continue;
        if (ch == '.' && short_form(v->b, p))
            continue;
        st->sentence = p + 1;
        st->depth = 0;
    }
    if (i > st->scanned)
        st->scanned = i;
}

static int ends_with(const unsigned char *b, size_t s, size_t e, const char *w) {
    size_t n = strlen(w);
    return e - s >= n && memcmp(b + e - n, w, n) == 0;
}

/* An instrument in the instrumental case: "törvénnyel", "rendelettel",
 * "Módtv.-vel". It is the amending one: "a … törvénnyel megállapított 3. §". */
static int instrumental(const unsigned char *b, size_t s, size_t e) {
    if (ends_with(b, s, e, "vel") || ends_with(b, s, e, "val") || ends_with(b, s, e, "nnyel") ||
        ends_with(b, s, e, "nnyal"))
        return 1;
    return e - s >= 5 && (ends_with(b, s, e, "el") || ends_with(b, s, e, "al")) &&
           b[e - 3] == b[e - 4] && b[e - 3] < 0x80 && is_letter(b[e - 3]);
}

/* Records an instrument named at [at, end) with m's readings, or "?". */
static void note_named(scan_state *st, const cursor *c, size_t pos, size_t end, const match *m) {
    named *nm = &st->ring[st->nnamed++ % NAMED_MAX];
    size_t k = skip_spaces(c, end);
    nm->at = pos;
    nm->end = end;
    nm->amending =
        instrumental(c->b, pos, end) ||
        (lit(c, k, "által") && !(at(c, k + 6) >= 0 && is_letter((unsigned)at(c, k + 6))));
    nm->n = 1;
    snprintf(nm->key[0], INST_MAX, "?");
    if (m && m->ninst) {
        nm->n = m->ninst;
        memcpy(nm->key, m->inst, sizeof nm->key);
    }
    st->named_at = pos;
}

static int in_sentence(const scan_state *st, size_t at_) {
    return at_ != SIZE_MAX && at_ >= st->sentence;
}

static int has_sections(const char *key) {
    return strncmp(key, "TV/", 3) == 0 || strncmp(key, "R/", 2) == 0;
}

static int has_articles(const char *key) {
    return strcmp(key, "ALAPTV") == 0 || strncmp(key, "EU/", 3) == 0;
}

/* Words between an instrument and a unit that make the unit another
 * instrument's: amendments ("a Módtv.-vel megállapított 3. §", "helyébe a
 * következő rendelkezés lép: „… 3. §"), a legal basis or a preamble's
 * empowerment ("… 36. § (5) bekezdése alapján … a 4. §", "feladatkörömben
 * eljárva, az 1. §"). A quote opens new wording. */
static int carry_blocked(const unsigned char *b, size_t from, size_t to) {
    static const char *const stems[] = {"megállapít",     "módosít",  "beiktat", "kiegészít",
                                        "hatályon kívül", "hatályát", "helyébe", "felhatalmaz",
                                        "következő",      "számoz",   "alapján", "eljárva"};
    if (to < from || to - from > CARRY_MAX)
        return 1;
    for (size_t p = from; p < to; p++) {
        if (b[p] == '"')
            return 1;
        for (size_t w = 0; w < sizeof stems / sizeof stems[0]; w++) {
            size_t n = strlen(stems[w]);
            if (to - p >= n && memcmp(b + p, stems[w], n) == 0)
                return 1;
        }
    }
    return 0;
}

static int tok_is(const unsigned char *t, size_t n, const char *w) {
    return strlen(w) == n && memcmp(t, w, n) == 0;
}

static int starts_with(const unsigned char *t, size_t n, const char *w) {
    size_t k = strlen(w);
    return n >= k && memcmp(t, w, k) == 0;
}

/* Whether the text between a section's instrument and the section is list
 * material only: units, item labels, conjunctions, articles ("Hatályát
 * veszti a Tpt. a) 21. § (2) bekezdés c) pontja, b) 215. §", "a Vht. a
 * 226. §-t"). In legislative text a bare section is the text's own (Jszr.
 * § 18(3)) once other words intervene ("az MRP tv. szerinti … szervezetben
 * … a 15. § (3)"), so a section is carried only across such a gap. */
static int gap_is_list(const unsigned char *b, size_t from, size_t to) {
    static const char *const words[] = {"a",       "az",   "és",      "valamint", "illetve",
                                        "továbbá", "vagy", "és/vagy", "§"};
    static const char *const stems[] = {"\xC2\xA7-", "bekezdés", "pont",
                                        "alpont",    "cikk",     "melléklet"};
    for (size_t p = from; p < to;) {
        while (p < to && b[p] == ' ')
            p++;
        size_t e = p;
        while (e < to && b[e] != ' ')
            e++;
        size_t n = e;
        while (n > p && (b[n - 1] == ',' || b[n - 1] == ';'))
            n--;
        const unsigned char *t = b + p;
        size_t len = n - p;
        int ok = len == 0 || is_digit(t[0]) || t[0] == '(';
        for (size_t w = 0; !ok && w < sizeof words / sizeof words[0]; w++)
            ok = tok_is(t, len, words[w]);
        for (size_t w = 0; !ok && w < sizeof stems / sizeof stems[0]; w++)
            ok = starts_with(t, len, stems[w]);
        if (!ok && len >= 2 && len <= 4 && t[len - 1] == ')') { /* an item label "b)", "ba)" */
            ok = 1;
            for (size_t k = 0; k + 1 < len; k++)
                ok &= t[k] >= 'a' && t[k] <= 'z';
        }
        if (!ok)
            return 0;
        p = e;
    }
    return 1;
}

/* Whether "tekintetében" or "vonatkozásában" follows the units at end within
 * the clause: a preamble naming its own units ("az 1. § (2) bekezdése,
 * valamint a 2. melléklet tekintetében"). */
static int regarding_follows(const unsigned char *b, size_t len, size_t end) {
    static const char *const words[] = {"tekintetében", "vonatkozásában"};
    for (size_t p = end; p < len && p - end < CARRY_MAX / 4 && b[p] != ';'; p++)
        for (size_t w = 0; w < 2; w++) {
            size_t n = strlen(words[w]);
            if (len - p >= n && memcmp(b + p, words[w], n) == 0)
                return 1;
        }
    return 0;
}

/* The instrument of a bare unit expression [start, end) (Jszr. § 18(3)):
 * - no instrument named earlier in the sentence: the context instrument when
 *   it has such units, else "?";
 * - otherwise the nearest instrument named earlier in the same clause that
 *   has such units (sections: acts and decrees; articles: the Alaptörvény
 *   and EU acts), unless an unknown one comes first, it amends, or words
 *   between make the unit another instrument's (carry_blocked); a section
 *   only across list material (gap_is_list). When the
 *   context also has such units and differs, both are readings: the unit is
 *   ambiguous. Annexes are never carried, since every instrument has them,
 *   nor structure units, which in budget texts name the budget's titles.
 * Anything else stays "?". */
static void resolve_bare(const cursor *c, const scan_state *st, const units *u, size_t start,
                         size_t end, match *m) {
    int sections = 0, articles = 0, other = 0, structure = 0;
    for (unsigned k = 0; k < u->n; k++) {
        int kind = u->ch[k].g[0].kind;
        structure |= kind_level[kind] == 0;
        if (kind == K_SECTION || kind_level[kind] == 0)
            sections = 1;
        else if (kind == K_ARTICLE)
            articles = 1;
        else
            other = 1;
    }
    set_inst(m, "?", CIK_BASIS_NONE);
    const char *ctx = st->context;
    int ctx_fits = ctx && !(sections && !has_sections(ctx)) && !(articles && !has_articles(ctx));
    if (!in_sentence(st, st->named_at)) {
        if (ctx_fits)
            set_inst(m, ctx, CIK_BASIS_CONTEXT);
        return;
    }
    size_t scope = st->sentence > st->clause ? st->sentence : st->clause;
    if (st->named_at < scope || other || structure || sections == articles ||
        regarding_follows(c->b, c->len, end))
        return;
    for (unsigned k = 0; k < NAMED_MAX && k < st->nnamed; k++) {
        const named *nm = &st->ring[(st->nnamed - 1 - k) % NAMED_MAX];
        if (nm->at < scope || nm->at >= start)
            break;
        int fits = 1;
        for (unsigned r = 0; r < nm->n; r++) {
            if (strcmp(nm->key[r], "?") == 0)
                return; /* an unknown instrument comes first */
            fits &= sections ? has_sections(nm->key[r]) : has_articles(nm->key[r]);
        }
        if (!fits)
            continue;
        if (nm->amending || carry_blocked(c->b, nm->end, start) ||
            (sections && !gap_is_list(c->b, nm->end, start)))
            return;
        m->ninst = nm->n;
        memcpy(m->inst, nm->key, sizeof m->inst);
        m->basis = CIK_BASIS_CARRIED;
        if (ctx_fits && m->ninst == 1 && strcmp(m->inst[0], ctx)) {
            snprintf(m->inst[1], INST_MAX, "%s", ctx);
            m->ninst = 2;
        }
        return;
    }
}

/* ---- leads ----------------------------------------------------------------------- */

/* The token that ends before view offset i, spaces skipped: [*s, *e). */
static int token_before(const unsigned char *b, size_t i, size_t *s, size_t *e) {
    size_t lim = i > LOOKBACK ? i - LOOKBACK : 0, j = i;
    while (j > lim && b[j - 1] == ' ')
        j--;
    *e = j;
    while (j > lim && b[j - 1] != ' ')
        j--;
    *s = j;
    return *e > *s;
}

static int upper_initial(const unsigned char *t, size_t n) {
    return cik_upper_initial(t, n);
}

/* An abbreviation or an all-capital name: "Mt.", "Áfa tv.", "Ptk.-ban", "GDPR". */
static int abbreviation_like(const unsigned char *t, size_t n) {
    if (tok_is(t, n, "tv.") || tok_is(t, n, "tv"))
        return 1;
    if (!upper_initial(t, n))
        return 0;
    if (t[n - 1] == '.')
        return 1;
    for (size_t k = 0; k + 1 < n; k++)
        if (t[k] == '.' && t[k + 1] == '-')
            return 1;
    if (n < 2)
        return 0;
    for (size_t k = 0; k < n; k++)
        if (t[k] >= 'a' && t[k] <= 'z')
            return 0;
    return 1;
}

enum { LEAD_NONE, LEAD_ARTICLE, LEAD_WORD, LEAD_TYPE, LEAD_SKIP };

/* Words naming an instrument the scanner does not resolve: a treaty, the
 * former constitution, rules of procedure ("szóló szerződés 107. cikke",
 * "az Alkotmány 59. §-a", "az Ügyrend 36. §-a"). */
static int other_instrument_word(const unsigned char *t, size_t n) {
    static const char *const stems[] = {"szerződés",    "Szerződés",    "egyezmény", "Egyezmény",
                                        "megállapodás", "Megállapodás", "alkotmány", "Alkotmány",
                                        "jegyzőkönyv",  "Jegyzőkönyv",  "charta",    "Charta",
                                        "szabályzat",   "Szabályzat",   "ügyrend",   "Ügyrend"};
    for (size_t w = 0; w < sizeof stems / sizeof stems[0]; w++)
        if (starts_with(t, n, stems[w]))
            return 1;
    return 0;
}

/* What precedes units at view offset i. LEAD_SKIP: an abbreviation or a
 * self-reference whose own match declined the units, or an amendment's new
 * unit; LEAD_TYPE: an instrument named by its type word only ("rendelet
 * 26. cikke") or by a word or capitalised name the scanner does not resolve
 * ("szerződés", "Alkotmány", "Ügyrend"), so the unit is partial. */
static int classify_lead(const unsigned char *b, size_t i) {
    size_t s, e;
    if (!token_before(b, i, &s, &e))
        return LEAD_NONE;
    while (e - s > 1 && (b[s] == '[' || b[s] == '(' || b[s] == '"' || b[s] == '{'))
        s++; /* "[Htv. 52. §" */
    const unsigned char *t = b + s;
    size_t n = e - s;
    if (t[n - 1] == ')') { /* an item label "b)" or "(2)"; "Mttv.)" is not */
        size_t k = t[0] == '(' ? 1 : 0, m = k;
        while (m < n - 1 && ((t[m] >= 'a' && t[m] <= 'z') || is_digit(t[m])))
            m++;
        return m == n - 1 && m > k && m - k <= 4 ? LEAD_NONE : LEAD_SKIP;
    }
    if (tok_is(t, n, "a") || tok_is(t, n, "az") || tok_is(t, n, "A") || tok_is(t, n, "Az"))
        return LEAD_ARTICLE;
    if (tok_is(t, n, "következő"))
        return LEAD_SKIP;
    if (starts_with(t, n, "törvén") || starts_with(t, n, "rendelet") ||
        starts_with(t, n, "határozat") || starts_with(t, n, "irányelv")) {
        size_t s2, e2;
        if (token_before(b, s, &s2, &e2)) {
            const unsigned char *t2 = b + s2;
            size_t n2 = e2 - s2;
            if (tok_is(t2, n2, "e") || tok_is(t2, n2, "E") || tok_is(t2, n2, "ezen") ||
                tok_is(t2, n2, "Ezen") || tok_is(t2, n2, "jelen") || tok_is(t2, n2, "Jelen") ||
                abbreviation_like(t2, n2))
                return LEAD_SKIP;
        }
        return LEAD_TYPE;
    }
    if (abbreviation_like(t, n))
        return LEAD_SKIP;
    if (!is_letter(t[n - 1]) && t[n - 1] != '.')
        return LEAD_NONE; /* punctuation */
    if (other_instrument_word(t, n) || upper_initial(t, n))
        return LEAD_TYPE;
    return LEAD_WORD;
}

/* Whether view offset i starts a line of the caller's text. */
static int at_line_start(const scan_state *st, size_t i) {
    size_t o = st->map[i], k = 0;
    while (o > 0 && k < LOOKBACK) { /* spaces and an opening quote: „29. § (1) Ha */
        if (st->text[o - 1] == ' ' || st->text[o - 1] == '\t' || st->text[o - 1] == '"')
            o--, k++;
        else if (o >= 3 && memcmp(st->text + o - 3, "\xE2\x80\x9E", 3) == 0)
            o -= 3, k += 3;
        else
            break;
    }
    return o == 0 || st->text[o - 1] == '\n' || st->text[o - 1] == '\r';
}

/* Whether the instrument ending at view offset e is in the allative case
 * ("rendelethez", "határozathoz"), as after an annex's own title. */
static int allative(const cursor *c, size_t e) {
    return (e >= 3 &&
            (memcmp(c->b + e - 3, "hoz", 3) == 0 || memcmp(c->b + e - 3, "hez", 3) == 0)) ||
           (e >= 4 && memcmp(c->b + e - 4, "h\xC3\xB6z", 4) == 0);
}

/* Working memory of one scan, allocated once: too large for small stacks. */
typedef struct {
    match m;  /* the citation being built */
    match im; /* an instrument after an annex ("1. melléklet a … rendelethez") */
    units u;
    scan_state ss;
} scratch;

/* ---- self-references and abbreviations ----------------------------------------- */

/* Whether a context key is of the type a self-reference names: 'T' törvény,
 * 'R' rendelet, 'H' határozat (an EU key carries its type after the year). */
static int self_type_fits(const char *key, char type) {
    if (!key)
        return 0;
    int eu = strncmp(key, "EU/3", 4) == 0 && strlen(key) > 8;
    switch (type) {
    case 'T':
        return strncmp(key, "TV/", 3) == 0;
    case 'R':
        return strncmp(key, "R/", 2) == 0 || (eu && key[8] == 'R');
    default:
        return strncmp(key, "H/", 2) == 0 || (eu && key[8] == 'D');
    }
}

/* "e törvény 12. § (3) bekezdése", "jelen rendelet 2. melléklete": units of
 * the context instrument when its type matches, partial otherwise. Without
 * units a self-reference is not a citation ("E törvény … lép hatályba"). */
static int match_self(const cursor *c, size_t i, scan_state *st, scratch *sc, size_t *skip_to) {
    static const char *const leads[] = {"e", "E", "ezen", "Ezen", "jelen", "Jelen"};
    size_t n = 0;
    for (size_t k = 0; k < sizeof leads / sizeof leads[0] && !n; k++)
        if (!((n = lit(c, i, leads[k])) && at(c, i + n) == ' '))
            n = 0;
    if (!n)
        return 0;
    size_t j = skip_spaces(c, i + n), w;
    char type;
    const char *word;
    if ((w = type_word_torveny(c, j, "törvén")))
        type = 'T', word = "törvény";
    else if ((w = type_word(c, j, "rendelet")))
        type = 'R', word = "rendelet";
    else if ((w = type_word(c, j, "határozat")))
        type = 'H', word = "határozat";
    else
        return 0;
    match *m = &sc->m;
    size_t name_end = j + w;
    m->start = i;
    m->end = m->ident_end = name_end;
    if (self_type_fits(st->context, type))
        set_inst(m, st->context, CIK_BASIS_CONTEXT);
    else
        set_inst(m, "?", CIK_BASIS_NONE);
    note_named(st, c, i, name_end, m);
    *skip_to = name_end;
    size_t k = skip_spaces(c, name_end), u_n;
    if (w != strlen(word) || k == name_end || !(u_n = parse_units(c, k, heads_for(m), &sc->u)))
        return 0;
    m->end = k + u_n;
    finish(c, m, &sc->u, m->end);
    return 1;
}

/* Type words an unknown abbreviation may carry: "Xyz. tv.", "Korm. rendelet". */
static int type_token(const unsigned char *t, size_t n) {
    static const char *const words[] = {"tv.",  "törvény", "rendelet", "határozat",
                                        "vhr.", "Vhr.",    "r.",       "rend."};
    for (size_t w = 0; w < sizeof words / sizeof words[0]; w++)
        if (tok_is(t, n, words[w]))
            return 1;
    return 0;
}

static int lookup_definition(const scan_state *st, const unsigned char *key, size_t len, match *m) {
    const char *def = cik_defs_get(st->defs, key, len);
    if (def)
        set_inst(m, def, CIK_BASIS_DEFINITION);
    return def != NULL;
}

/* The readings of an abbreviation key[0..len): the text's own definition
 * first, then the table entries valid on the date (all of them without a
 * date). Returns 0 when neither knows it. */
static int lookup_abbreviation(const scan_state *st, const unsigned char *key, size_t len,
                               match *m) {
    if (lookup_definition(st, key, len, m))
        return 1;
    size_t first, count = cik_abbrev_find(st->table, key, len, &first);
    if (!count)
        return 0;
    m->ninst = 0;
    m->basis = CIK_BASIS_TABLE;
    for (size_t e = first; e < first + count; e++) {
        const cik_abbrev_entry *x = &st->table->e[e];
        if (st->date && (st->date < x->from || st->date > x->to))
            continue;
        int dup = 0;
        for (unsigned r = 0; r < m->ninst; r++)
            dup |= strcmp(m->inst[r], x->inst) == 0;
        if (dup)
            continue;
        if (m->ninst == READINGS_MAX) { /* too many to list: the instrument is unknown */
            m->ninst = 0;
            break;
        }
        snprintf(m->inst[m->ninst++], INST_MAX, "%s", x->inst);
    }
    if (m->ninst == 0)
        set_inst(m, "?", CIK_BASIS_NONE); /* known, but not on this date */
    return 1;
}

/* An abbreviation with its units ("Mt. 68. § (2) bekezdése", "Áfa tv.
 * 268. §-a"), or alone with a case suffix or none ("Art.-vel", "a Tpt.
 * módosításával"). Names of up to three tokens are looked up, the longest
 * first. An abbreviation neither the text nor the table knows is reported,
 * partial, only with units and after an article ("a GDPR 6. cikke"); alone it
 * is not a citation, and a known one alone only when it resolves. */
static int match_abbrev(const cursor *c, size_t i, scan_state *st, scratch *sc, size_t *skip_to) {
    if (at(c, i) < 0)
        return 0;
    int numbered = is_digit((unsigned)at(c, i)); /* "232/1996. Korm. rendelet": defined only */
    if (!numbered && !(upper_initial(c->b + i, c->limit - i) || lit(c, i, "tv.")))
        return 0;
    size_t start[3], base[3], full[3];
    int suf[3], clean[3];
    unsigned nt = 0;
    for (size_t p = i; nt < 3 && read_token(c, p, &base[nt], &full[nt], &suf[nt], &clean[nt]);) {
        start[nt] = p;
        if (!clean[nt++])
            break;
        size_t q = skip_spaces(c, full[nt - 1]);
        if (q == full[nt - 1] || at(c, q) == '(' || (at(c, q) >= 0 && is_digit((unsigned)at(c, q))))
            break;
        if (numbered && !st->defs->n)
            break;
        p = q;
    }
    if (!nt)
        return 0;
    match *m = &sc->m;
    unsigned char key[3 * CIK_ABBR_MAX];
    int found = 0;
    unsigned last = 0;
    for (unsigned l = nt; l-- > 0 && !found;) {
        size_t len = 0;
        for (unsigned k = 0; k <= l; k++) {
            size_t tl = base[k] - start[k];
            if (k)
                key[len++] = ' ';
            memcpy(key + len, c->b + start[k], tl);
            len += tl;
        }
        if (len < CIK_ABBR_MAX && (numbered ? lookup_definition(st, key, len, m)
                                            : lookup_abbreviation(st, key, len, m))) {
            found = 1;
            last = l;
        }
    }
    int unknown = !found;
    if (unknown && numbered)
        return 0;
    unsigned roman;
    size_t rn = read_roman(c, i, &roman);
    if (unknown) { /* not a unit label: "a XV. cikk", "IV. Fejezet" */
        if (!abbreviation_like(c->b + i, full[0] - i) ||
            (rn && (rn == full[0] - i || rn + 1 == full[0] - i)))
            return 0;
        set_inst(m, "?", CIK_BASIS_NONE);
        if (nt > 1 && type_token(c->b + start[1], base[1] - start[1]))
            last = 1;
    }
    size_t name_end = full[last];
    m->start = i;
    m->end = m->ident_end = name_end;
    note_named(st, c, i, name_end, m);
    if (!unknown)
        *skip_to = name_end; /* the rest of a known name is not read again */
    if (!suf[last] && (!unknown || classify_lead(c->b, i) == LEAD_ARTICLE)) {
        units *u = &sc->u;
        size_t k = skip_spaces(c, name_end), n;
        if (k > name_end && clean[last] && (n = parse_units(c, k, heads_for(m), u)) &&
            !(lone_group(u) && at_line_start(st, k))) {
            m->end = k + n;
            finish(c, m, u, m->end);
            return 1;
        }
    }
    /* alone: a dotted or multi-word name that resolves; not an acronym ("GET") */
    if (unknown || m->ninst != 1 || strcmp(m->inst[0], "?") == 0 ||
        (!memchr(c->b + i, '.', name_end - i) && !memchr(c->b + i, ' ', name_end - i)))
        return 0;
    instrument_targets(m);
    settle(m);
    return 1;
}

/* ---- bare units ------------------------------------------------------------------ */

/* A unit expression with no instrument before it. Returns 1 with a citation
 * in m; or 0, with *skip_to past text that must not be read again (units an
 * abbreviation's match declined, a heading). */
static int match_bare(const cursor *c, size_t i, scan_state *st, scratch *sc, size_t *skip_to) {
    int ch = at(c, i);
    if (ch < 0 || !(is_digit((unsigned)ch) || roman_digit(ch)))
        return 0;
    units *u = &sc->u;
    match *m = &sc->m;
    size_t n = parse_units(c, i, CHAIN_HEADS, u);
    if (!n)
        return 0;
    size_t end = i + n;
    const group *g0 = &u->ch[0].g[0];
    int lone = lone_group(u);
    m->start = i;
    m->end = end;
    m->ident_end = i;
    /* "1. melléklet az 1383/2026. (XI. 24.) Korm. határozathoz" */
    size_t k = skip_spaces(c, end), a;
    if (lone && g0->kind == K_ANNEX && k > end && (a = article_word(c, k))) {
        match *im = &sc->im;
        if (match_at(c, k + a, im) && im->status == CIK_RESOLVED && allative(c, im->end)) {
            m->end = im->end;
            set_inst(m, im->inst[0], CIK_BASIS_WRITTEN);
            finish(c, m, u, end);
            return 1;
        }
    }
    int lead = classify_lead(c->b, i);
    if (lead == LEAD_SKIP) {
        st->named_at = i;
        *skip_to = end;
        return 0;
    }
    if (lone && lead != LEAD_ARTICLE && lead != LEAD_TYPE && at_line_start(st, i)) {
        *skip_to = end; /* a heading: "68. §", "II. Fejezet" */
        return 0;
    }
    if (kind_level[g0->kind] == 0 && lead != LEAD_ARTICLE)
        return 0; /* "a 2. alcím" only; budget chapters and titles are not citations */
    if (lead == LEAD_TYPE)
        set_inst(m, "?", CIK_BASIS_NONE);
    else
        resolve_bare(c, st, u, i, end, m);
    finish(c, m, u, end);
    return 1;
}

/* Records the short title a definition of len bytes at view offset i defines. */
static int record_definition(scan_state *st, const cursor *c, size_t i, size_t len,
                             const char *key) {
    size_t s, e;
    if (!definition_abbr(c, i, len, &s, &e))
        return 1;
    return cik_defs_put(st->defs, c->b + s, e - s, key);
}

/* ---- results ----------------------------------------------------------------- */

struct cik_context {
    cik_alloc alloc;
    cik_abbrev_table table;
};

struct cik_result {
    cik_alloc alloc;
    cik_citation *citations;
    size_t count;
    cik_target *targets;
    char *strings;
};

const cik_alloc *cik_context_alloc(const cik_context *context) {
    return &context->alloc;
}

cik_status cik_context_create(const cik_options *options, cik_context **out) {
    cik_clear_error(); /* a success leaves no stale message */
    if (!out)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_context_create: out is NULL");
    *out = NULL;
    /* Callers built before C3 end their options before the abbreviations. */
    if (options && options->struct_size < offsetof(cik_options, abbreviations))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_options.struct_size is too small");
    int has_abbreviations = options && options->struct_size >= sizeof(cik_options);
    if (options && options->api_version != CIK_API_VERSION)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_options.api_version %u is not %u",
                        options->api_version, CIK_API_VERSION);
    cik_alloc a;
    cik_status st = cik_alloc_init(&a, options ? &options->allocator : NULL);
    if (st)
        return st;
    cik_context *ctx = cik_malloc(&a, sizeof *ctx);
    if (!ctx)
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "out of memory creating the context");
    ctx->alloc = a;
    st = cik_abbrev_build(&ctx->alloc, has_abbreviations ? options->abbreviations : NULL,
                          has_abbreviations ? options->abbreviation_count : 0,
                          has_abbreviations ? options->abbreviation_flags : 0, &ctx->table);
    if (st) {
        cik_free(&a, ctx);
        return st;
    }
    *out = ctx;
    return CIK_OK;
}

void cik_context_free(cik_context *context) {
    if (context) {
        cik_alloc a = context->alloc;
        cik_abbrev_free(&a, &context->table);
        cik_free(&a, context);
    }
}

void cik_result_free(cik_result *r) {
    if (!r)
        return;
    cik_alloc a = r->alloc;
    cik_free(&a, r->citations);
    cik_free(&a, r->targets);
    cik_free(&a, r->strings);
    cik_free(&a, r);
}

size_t cik_result_count(const cik_result *r) {
    return r ? r->count : 0;
}

const cik_citation *cik_result_get(const cik_result *r, size_t i) {
    return r && i < r->count ? &r->citations[i] : NULL;
}

/* Grows *p to hold at least need elements of size bytes. */
static int grow(const cik_alloc *a, void **p, size_t *cap, size_t need, size_t size) {
    if (need <= *cap)
        return 1;
    size_t next = *cap ? *cap : 16;
    while (next < need) {
        if (next > SIZE_MAX / 2)
            return 0;
        next *= 2;
    }
    size_t bytes;
    if (cik_mul_overflow(next, size, &bytes))
        return 0;
    void *q = cik_realloc(a, *p, bytes);
    if (!q)
        return 0;
    *p = q;
    *cap = next;
    return 1;
}

/* Collects citations while scanning. Target strings live in one buffer and
 * are referred to by offset until nothing moves any more. */
typedef struct {
    const cik_alloc *a;
    cik_result *r;
    size_t cap_c, cap_f, cap_s, used_s, cap_t, used_t;
    size_t *toff;  /* per target: from offset, to offset (SIZE_MAX: none) */
    size_t *first; /* per citation: index of its first target */
} collector;

static int add_string(collector *col, const char *s, size_t *off) {
    size_t n = strlen(s) + 1;
    if (!grow(col->a, (void **)&col->r->strings, &col->cap_s, col->used_s + n, 1))
        return 0;
    memcpy(col->r->strings + col->used_s, s, n);
    *off = col->used_s;
    col->used_s += n;
    return 1;
}

static int collect(collector *col, const view *v, const match *m) {
    cik_result *r = col->r;
    if (!grow(col->a, (void **)&r->citations, &col->cap_c, r->count + 1, sizeof(cik_citation)) ||
        !grow(col->a, (void **)&col->first, &col->cap_f, r->count + 1, sizeof(size_t)) ||
        !grow(col->a, (void **)&col->toff, &col->cap_t, 2 * (col->used_t + m->ntargets),
              sizeof(size_t)))
        return 0;
    size_t readings = m->status == CIK_AMBIGUOUS ? m->ninst : m->ntargets ? 1 : 0;
    r->citations[r->count] = (cik_citation){sizeof(cik_citation),
                                            v->map[m->start],
                                            v->map[m->end],
                                            m->status,
                                            m->ntargets,
                                            NULL,
                                            readings,
                                            m->basis};
    col->first[r->count] = col->used_t;
    for (size_t k = 0; k < m->ntargets; k++) {
        size_t *slot = &col->toff[2 * col->used_t];
        slot[1] = SIZE_MAX;
        if (!add_string(col, m->t[k].from, &slot[0]) ||
            (m->t[k].to[0] && !add_string(col, m->t[k].to, &slot[1])))
            return 0;
        col->used_t++;
    }
    r->count++;
    return 1;
}

cik_status cik_scan(const cik_context *ctx, const char *text, size_t length,
                    const cik_scan_options *options, cik_result **out) {
    cik_clear_error(); /* a success leaves no stale message */
    if (!out)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_scan: out is NULL");
    *out = NULL;
    if (!ctx || (!text && length))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_scan: context or text is NULL");
    if (options && options->struct_size < sizeof(cik_scan_options))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_scan_options.struct_size is too small");
    const char *context = options ? options->instrument : NULL;
    if (context && !cik_key_ok(context))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT,
                        "cik_scan_options.instrument is not an instrument key");
    uint32_t date = 0;
    if (options && options->date && !(date = cik_date_parse(options->date)))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_scan_options.date is not YYYY-MM-DD");
    if (length > CIK_MAX_TEXT_BYTES)
        return cik_fail(CIK_ERROR_LIMIT, "text of %zu bytes exceeds CIK_MAX_TEXT_BYTES", length);
    const cik_alloc *a = &ctx->alloc;
    cik_result *r = cik_calloc(a, 1, sizeof *r);
    if (!r)
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "out of memory creating the result");
    r->alloc = *a;
    view v = {0};
    collector col = {a, r, 0, 0, 0, 0, 0, 0, NULL, NULL};
    cik_defs defs = {a, NULL, 0, NULL, 0, 0, NULL, 0, 0};
    scratch *sc = cik_malloc(a, sizeof *sc);
    match *m = sc ? &sc->m : NULL;
    cik_status st = sc ? view_build(a, (const unsigned char *)(text ? text : ""), length, &v)
                       : cik_fail(CIK_ERROR_OUT_OF_MEMORY, "out of memory scanning");
    if (st)
        goto fail;
    scan_state *ss = &sc->ss;
    memset(ss, 0, sizeof *ss);
    ss->text = (const unsigned char *)text;
    ss->map = v.map;
    ss->context = context;
    ss->table = &ctx->table;
    ss->date = date;
    ss->defs = &defs;
    ss->named_at = ss->def_done = SIZE_MAX;
    cursor full = {v.b, v.len, v.len};
    for (size_t i = 0; i < v.len;) {
        if (i > 0 && is_word(v.b[i - 1])) {
            i++;
            continue;
        }
        cursor c = full;
        c.limit = v.len - i > MATCH_MAX ? i + MATCH_MAX : v.len;
        size_t d = definition(&c, i), skip_to = i;
        if (d) { /* a definition after something that is not an instrument */
            if (i != ss->def_done && !record_definition(ss, &c, i, d, "?"))
                goto oom;
            i += d;
            continue;
        }
        advance_sentences(ss, &v, i);
        int got = 0;
        if (match_at(&c, i, m)) {
            size_t j = skip_spaces(&c, m->end);
            note_named(ss, &c, m->start, m->end, m);
            if (j > m->end && (d = definition(&c, j))) {
                if (!record_definition(ss, &c, j, d, m->ninst == 1 ? m->inst[0] : "?"))
                    goto oom;
                ss->def_done = j;
            }
            attach_units(&c, m, &sc->u);
            got = 1;
        } else {
            got = match_self(&c, i, ss, sc, &skip_to);
            if (!got && skip_to == i)
                got = match_abbrev(&c, i, ss, sc, &skip_to);
            if (!got && skip_to == i)
                got = match_bare(&c, i, ss, sc, &skip_to);
        }
        if (!got) {
            i = skip_to > i ? skip_to : i + 1;
            ss->scanned = ss->scanned > i ? ss->scanned : i;
            continue;
        }
        if (!collect(&col, &v, m))
            goto oom;
        i = m->end;
        ss->scanned = i;
    }
    if (col.used_t) {
        r->targets = cik_calloc(a, col.used_t, sizeof(cik_target));
        if (!r->targets) {
            st = cik_fail(CIK_ERROR_OUT_OF_MEMORY, "out of memory recording targets");
            goto fail;
        }
        for (size_t k = 0; k < col.used_t; k++) {
            r->targets[k].from = r->strings + col.toff[2 * k];
            r->targets[k].to =
                col.toff[2 * k + 1] == SIZE_MAX ? NULL : r->strings + col.toff[2 * k + 1];
        }
    }
    for (size_t k = 0; k < r->count; k++) {
        cik_citation *ci = &r->citations[k];
        ci->targets = ci->target_count ? r->targets + col.first[k] : NULL;
    }
    cik_free(a, col.toff);
    cik_free(a, col.first);
    cik_free(a, sc);
    cik_defs_free(&defs);
    view_free(a, &v);
    *out = r;
    return CIK_OK;
oom:
    st = cik_fail(CIK_ERROR_OUT_OF_MEMORY, "out of memory recording citations");
fail:
    cik_defs_free(&defs);
    cik_free(a, col.toff);
    cik_free(a, col.first);
    cik_free(a, sc);
    view_free(a, &v);
    cik_result_free(r);
    return st;
}
