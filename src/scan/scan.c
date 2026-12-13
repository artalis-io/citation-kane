/*
 * The scanner: a normalised view of the text, matchers for instrument
 * identifiers (milestone C1) and for the units after them or on their own
 * (C2), and the result API.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 * Grammar: docs/design/scope-and-design.md § 3 and docs/gold-format.md, after
 * 61/2009. (XII. 14.) IRM rendelet § 21. Every matcher reads at most
 * MATCH_MAX bytes from its start, so a scan is linear in the text.
 */
#include <stdio.h>
#include <string.h>

#include "../core/internal.h"

#define MATCH_MAX 1200u   /* bytes a single match may span in the view */
#define INST_MAX 48u      /* longest instrument key */
#define ADDRESS_MAX 128u  /* longest address */
#define EU_WORDS_MAX 6u   /* adjectives between an EU act's number and its type */
#define LABEL_MAX 24u     /* one unit label as written in an address: "§ 6:519/A" */
#define GROUP_LABELS 12u  /* labels in one list ("a), b) és d) pontja") */
#define CHAIN_GROUPS 5u   /* structure, section, paragraph, point, subpoint */
#define CHAINS_MAX 32u    /* unit chains in one list ("68. §-a és 69. § (1) bekezdése") */
#define TARGETS_MAX 64u   /* targets of one citation */
#define LOOKBACK 48u      /* bytes read before a bare unit to classify its lead */
#define DEFINITION_MAX 160u /* "(a továbbiakban: ...)" */

/* ---- normalised view ------------------------------------------------------- */

/* The view replaces spacing variants with ' ', dash variants with '-', typographic
 * quotes with ASCII ones, and the Latin-1 lookalikes of older PDFs (õ, û) with ő, ű. map[i] is the original
 * offset of the character view byte i belongs to; map[len] is the text length. */
typedef struct {
    unsigned char *b;
    size_t *map;
    size_t len;
} view;

static int seq_is(const unsigned char *p, size_t avail, const char *s) {
    size_t n = strlen(s);
    return avail >= n && memcmp(p, s, n) == 0;
}

static csw_status view_build(const csw_alloc *a, const unsigned char *t, size_t n, view *v) {
    size_t cap = n + 1; /* folding never grows the text */
    v->b = csw_malloc(a, cap);
    v->map = csw_calloc(a, cap, sizeof(size_t));
    v->len = 0;
    if (!v->b || !v->map)
        return csw_fail(CSW_ERROR_OUT_OF_MEMORY, "out of memory building the text view");
    size_t i = 0;
    while (i < n) {
        size_t k = csw_utf8_valid(t + i, n - i);
        if (k == 0)
            return csw_fail(CSW_ERROR_INVALID_ARGUMENT, "invalid UTF-8 at byte %zu", i);
        const char *rep = NULL;
        const unsigned char *s = t + i;
        if (k == 1 && (s[0] == '\t' || s[0] == '\n' || s[0] == '\r' || s[0] == '\f' || s[0] == '\v'))
            rep = " ";
        else if (seq_is(s, k, "\xC2\xA0") || seq_is(s, k, "\xE2\x80\x89") ||
                 seq_is(s, k, "\xE2\x80\xAF"))
            rep = " "; /* no-break, thin and narrow no-break spaces */
        else if (seq_is(s, k, "\xE2\x80\x93") || seq_is(s, k, "\xE2\x88\x92"))
            rep = "-"; /* en dash, minus sign */
        else if (seq_is(s, k, "\xE2\x80\x9E") || seq_is(s, k, "\xE2\x80\x9D") ||
                 seq_is(s, k, "\xE2\x80\x9C") || seq_is(s, k, "\xC2\xAB") ||
                 seq_is(s, k, "\xC2\xBB"))
            rep = "\""; /* „ ” “ « »: not letters at a word boundary */
        else if (seq_is(s, k, "\xE2\x80\x98") || seq_is(s, k, "\xE2\x80\x99"))
            rep = "'";
        else if (seq_is(s, k, "\xC3\xB5"))
            rep = "\xC5\x91"; /* õ -> ő */
        else if (seq_is(s, k, "\xC3\x95"))
            rep = "\xC5\x90"; /* Õ -> Ő */
        else if (seq_is(s, k, "\xC3\xBB"))
            rep = "\xC5\xB1"; /* û -> ű */
        else if (seq_is(s, k, "\xC3\x9B"))
            rep = "\xC5\xB0"; /* Û -> Ű */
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
    return CSW_OK;
}

static void view_free(const csw_alloc *a, view *v) {
    csw_free(a, v->b);
    csw_free(a, v->map);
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
    static const char *sym[] = {"M", "CM", "D", "CD", "C", "XC", "L", "XL", "X", "IX", "V", "IV", "I"};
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

typedef struct {
    size_t start, end; /* view offsets */
    csw_citation_status status;
    char inst[INST_MAX]; /* instrument key, "?" when unknown, "" when unresolved */
    size_t ntargets;
    mtarget t[TARGETS_MAX];
} match;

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
    m->start = i;
    m->end = j + n;
    m->status = CSW_RESOLVED;
    snprintf(m->inst, INST_MAX, "TV/%u/%u", year, number);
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
    char issuer[16];
    int local = 0;
    if ((n = lit(c, j, "önkormányzati"))) {
        local = 1;
    } else if (!(n = read_issuer(c, j, issuer, sizeof issuer))) {
        return 0;
    }
    j = skip_spaces(c, j + n);
    const char *kind = "R";
    if (!(n = type_word(c, j, "rendelet"))) {
        if (local || !(n = type_word(c, j, "határozat")))
            return 0;
        kind = "H";
    }
    m->start = i;
    m->end = j + n;
    if (local) {
        m->status = CSW_UNRESOLVED;
        m->inst[0] = '\0';
    } else {
        m->status = CSW_RESOLVED;
        snprintf(m->inst, INST_MAX, "%s/%u/%s/%u", kind, year, issuer, number);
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
    m->start = i;
    m->end = end;
    m->status = CSW_RESOLVED;
    snprintf(m->inst, INST_MAX, "EU/3%u%c%04u", year, letter, number);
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
    m->start = i;
    m->end = end;
    m->status = CSW_RESOLVED;
    snprintf(m->inst, INST_MAX, "EU/3%u%c%04u", year, letter, number);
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
    m->status = CSW_RESOLVED;
    snprintf(m->inst, INST_MAX, "ALAPTV");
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
enum { K_KONYV, K_FEJEZET, K_ALCIM, K_SECTION, K_ARTICLE, K_ANNEX, K_PARA, K_POINT, K_SUB, K_COUNT };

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

static const char *const ORDINAL[8][2] = {
    {"Első", "első"},       {"Második", "második"}, {"Harmadik", "harmadik"},
    {"Negyedik", "negyedik"}, {"Ötödik", "ötödik"},   {"Hatodik", "hatodik"},
    {"Hetedik", "hetedik"}, {"Nyolcadik", "nyolcadik"}};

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
                if ((n = lit(c, j, ORDINAL[k][f])) && !(at(c, j + n) >= 0 && is_letter((unsigned)at(c, j + n)))) {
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
        const char *prefix = kind == K_ARTICLE ? "cikk:" : kind == K_ANNEX ? "melleklet:"
                           : kind == K_FEJEZET ? "fejezet:" : "alcim:";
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

/* A short-title definition, "(a továbbiakban: Mttv.)". */
static size_t definition(const cursor *c, size_t i) {
    size_t n = lit(c, i, "(a továbbiakban");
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

/* The targets of a unit expression under an instrument key. A list on an
 * upper level multiplies out ("68. és 69. § (1) bekezdése"); a range is kept
 * as a range and allowed on the last level only. Returns 0 when the
 * expression has no address (a range on an upper level, too many targets). */
static int emit(const units *u, const char *inst, match *m) {
    m->ntargets = 0;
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

/* Units after an instrument, past a short-title definition:
 * "2010. évi CLXXXV. törvény (a továbbiakban: Mttv.) 108. § (1) bekezdése". */
static void attach_units(const cursor *c, match *m, units *u) {
    int resolved = m->status == CSW_RESOLVED;
    m->ntargets = 0;
    if (resolved) {
        snprintf(m->t[0].from, ADDRESS_MAX, "%s", m->inst);
        m->t[0].to[0] = '\0';
        m->ntargets = 1;
    }
    size_t j = skip_spaces(c, m->end), d;
    if (j == m->end)
        return;
    if ((d = definition(c, j)))
        j = skip_spaces(c, j + d);
    unsigned heads = CHAIN_HEADS | BIT(K_KONYV);
    if (m->inst[0] == 'H')
        heads |= BIT(K_POINT); /* a resolution's numbered points */
    size_t n = parse_units(c, j, heads, u);
    if (!n)
        return;
    m->end = j + n;
    if (resolved && (deeper_follows(c, m->end) || !emit(u, m->inst, m))) {
        m->status = CSW_UNRESOLVED;
        m->ntargets = 0;
    }
}

/* ---- bare units ---------------------------------------------------------------- */

/* What the scan knows about the text before the current position: where the
 * sentence started and which instruments it has named, for units written
 * without one (docs/gold-format.md, "Context"). */
typedef struct {
    const unsigned char *text; /* the caller's bytes */
    const size_t *map;         /* view offset -> text offset */
    const char *context;       /* csw_scan_options.instrument, or NULL */
    size_t sentence;           /* view offset where the current sentence starts */
    size_t scanned;            /* sentence ends are known up to this view offset */
    size_t named_at;           /* the latest instrument named, SIZE_MAX: none */
} scan_state;

/* Lower-case abbreviations that end in a dot without ending a sentence. */
static int short_form(const unsigned char *b, size_t dot) {
    static const char *const words[] = {"vö", "pl", "stb", "ill", "ún", "kb", "ld", "tv", "sz", "ti", "vagyis"};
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
 * in lower case, and not after "vö.", "pl.", "stb.". Matched spans are
 * skipped by the caller, so "Korm. rendelet" never ends a sentence. */
static void advance_sentences(scan_state *st, const view *v, size_t i) {
    for (size_t p = st->scanned; p < i; p++) {
        unsigned ch = v->b[p];
        if (!(ch == '.' || ch == ';' || ch == '!' || ch == '?') || p == 0 || p + 1 >= v->len ||
            v->b[p + 1] != ' ' || !((v->b[p - 1] >= 'a' && v->b[p - 1] <= 'z') || v->b[p - 1] >= 0x80))
            continue;
        size_t q = p + 1;
        while (q < v->len && q - p < LOOKBACK && v->b[q] == ' ')
            q++;
        if (q < v->len && v->b[q] >= 'a' && v->b[q] <= 'z')
            continue;
        if (ch == '.' && short_form(v->b, p))
            continue;
        st->sentence = p + 1;
    }
    if (i > st->scanned)
        st->scanned = i;
}

static void note_instrument(scan_state *st, const match *m) {
    st->named_at = m->start;
}

static int in_sentence(const scan_state *st, size_t at_) {
    return at_ != SIZE_MAX && at_ >= st->sentence;
}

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

static int tok_is(const unsigned char *t, size_t n, const char *w) {
    return strlen(w) == n && memcmp(t, w, n) == 0;
}

static int upper_initial(const unsigned char *t, size_t n) {
    if (t[0] >= 'A' && t[0] <= 'Z')
        return 1;
    if (n < 2)
        return 0;
    if (t[0] == 0xC3)
        return t[1] == 0x81 || t[1] == 0x89 || t[1] == 0x8D || t[1] == 0x93 || t[1] == 0x96 ||
               t[1] == 0x9A || t[1] == 0x9C;
    return t[0] == 0xC5 && (t[1] == 0x90 || t[1] == 0xB0);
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

static int starts_with(const unsigned char *t, size_t n, const char *w) {
    size_t k = strlen(w);
    return n >= k && memcmp(t, w, k) == 0;
}

enum { LEAD_NONE, LEAD_ARTICLE, LEAD_WORD, LEAD_TYPE, LEAD_SKIP };

/* Whether an abbreviation-like token starts at view offset i. */
static int abbreviation_at(const view *v, size_t i) {
    size_t e = i;
    while (e < v->len && e - i < LOOKBACK && v->b[e] != ' ')
        e++;
    while (e > i + 1 && (v->b[e - 1] == ',' || v->b[e - 1] == ';' || v->b[e - 1] == ')' ||
                         v->b[e - 1] == ':'))
        e--;
    return e > i && abbreviation_like(v->b + i, e - i);
}

/* What precedes a bare unit. LEAD_SKIP: an abbreviation, a self-reference or
 * an amendment's new unit, which C2 leaves alone; LEAD_TYPE: an instrument
 * named by its type word only ("rendelet 26. cikke"), so the unit is partial. */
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

static int has_sections(const char *key) {
    return strncmp(key, "TV/", 3) == 0 || strncmp(key, "R/", 2) == 0;
}

static int has_articles(const char *key) {
    return strcmp(key, "ALAPTV") == 0 || strncmp(key, "EU/", 3) == 0;
}

/* The instrument of a bare unit expression, or "?": the context instrument
 * when it has such units and the sentence names no instrument before the
 * unit. A unit after an instrument named in the same sentence usually
 * belongs to it, but not always ("a Módtv.-vel megállapított 3. §", a
 * decree's preamble "…alapján, a 6. § tekintetében"), so carrying it is left
 * to C3 and the unit stays partial. */
static const char *bare_instrument(const scan_state *st, const units *u) {
    int sections = 0, articles = 0;
    for (unsigned k = 0; k < u->n; k++) {
        int kind = u->ch[k].g[0].kind;
        sections |= kind == K_SECTION || kind_level[kind] == 0;
        articles |= kind == K_ARTICLE;
    }
    const char *ctx = st->context;
    if (in_sentence(st, st->named_at) || !ctx || (sections && !has_sections(ctx)) ||
        (articles && !has_articles(ctx)))
        return "?";
    return ctx;
}

/* Whether the instrument ending at view offset e is in the allative case
 * ("rendelethez", "határozathoz"), as after an annex's own title. */
static int allative(const cursor *c, size_t e) {
    return (e >= 3 && (memcmp(c->b + e - 3, "hoz", 3) == 0 || memcmp(c->b + e - 3, "hez", 3) == 0)) ||
           (e >= 4 && memcmp(c->b + e - 4, "h\xC3\xB6z", 4) == 0);
}

/* Working memory of one scan, allocated once: too large for small stacks. */
typedef struct {
    match m;  /* the citation being built */
    match im; /* an instrument after an annex ("1. melléklet a … rendelethez") */
    units u;
} scratch;

/* A unit expression with no instrument before it. Returns 1 with a citation
 * in m; or 0, with *skip_to past text that must not be read again (an
 * abbreviated citation left to C3, a heading). */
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
    int lone = u->n == 1 && u->ch[0].n == 1 && g0->n == 1 && !g0->suffixed;
    m->start = i;
    m->end = end;
    /* "1. melléklet az 1383/2026. (XI. 24.) Korm. határozathoz" */
    size_t k = skip_spaces(c, end), a;
    if (lone && g0->kind == K_ANNEX && k > end && (a = article_word(c, k))) {
        match *im = &sc->im;
        if (match_at(c, k + a, im) && im->status == CSW_RESOLVED && allative(c, im->end)) {
            m->end = im->end;
            m->status = CSW_RESOLVED;
            snprintf(m->inst, INST_MAX, "%s", im->inst);
            if (deeper_follows(c, end) || !emit(u, m->inst, m)) {
                m->status = CSW_UNRESOLVED;
                m->ntargets = 0;
            }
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
    snprintf(m->inst, INST_MAX, "%s", lead == LEAD_TYPE ? "?" : bare_instrument(st, u));
    m->status = strcmp(m->inst, "?") ? CSW_RESOLVED : CSW_PARTIAL;
    if (deeper_follows(c, end) || !emit(u, m->inst, m)) {
        m->status = CSW_UNRESOLVED;
        m->ntargets = 0;
    }
    return 1;
}

/* ---- results ----------------------------------------------------------------- */

struct csw_context {
    csw_alloc alloc;
};

struct csw_result {
    csw_alloc alloc;
    csw_citation *citations;
    size_t count;
    csw_target *targets;
    char *strings;
};

csw_status csw_context_create(const csw_options *options, csw_context **out) {
    if (!out)
        return csw_fail(CSW_ERROR_INVALID_ARGUMENT, "csw_context_create: out is NULL");
    *out = NULL;
    if (options && options->struct_size < sizeof(csw_options))
        return csw_fail(CSW_ERROR_INVALID_ARGUMENT, "csw_options.struct_size is too small");
    if (options && options->api_version != CSW_API_VERSION)
        return csw_fail(CSW_ERROR_INVALID_ARGUMENT, "csw_options.api_version %u is not %u",
                        options->api_version, CSW_API_VERSION);
    csw_alloc a;
    csw_status st = csw_alloc_init(&a, options ? &options->allocator : NULL);
    if (st)
        return st;
    csw_context *ctx = csw_malloc(&a, sizeof *ctx);
    if (!ctx)
        return csw_fail(CSW_ERROR_OUT_OF_MEMORY, "out of memory creating the context");
    ctx->alloc = a;
    *out = ctx;
    return CSW_OK;
}

void csw_context_free(csw_context *context) {
    if (context) {
        csw_alloc a = context->alloc;
        csw_free(&a, context);
    }
}

void csw_result_free(csw_result *r) {
    if (!r)
        return;
    csw_alloc a = r->alloc;
    csw_free(&a, r->citations);
    csw_free(&a, r->targets);
    csw_free(&a, r->strings);
    csw_free(&a, r);
}

size_t csw_result_count(const csw_result *r) {
    return r ? r->count : 0;
}

const csw_citation *csw_result_get(const csw_result *r, size_t i) {
    return r && i < r->count ? &r->citations[i] : NULL;
}

/* Grows *p to hold at least need elements of size bytes. */
static int grow(const csw_alloc *a, void **p, size_t *cap, size_t need, size_t size) {
    if (need <= *cap)
        return 1;
    size_t next = *cap ? *cap : 16;
    while (next < need) {
        if (next > SIZE_MAX / 2)
            return 0;
        next *= 2;
    }
    size_t bytes;
    if (csw_mul_overflow(next, size, &bytes))
        return 0;
    void *q = csw_realloc(a, *p, bytes);
    if (!q)
        return 0;
    *p = q;
    *cap = next;
    return 1;
}

/* An instrument key from the caller: printable ASCII without spaces. */
static int key_ok(const char *k) {
    size_t n = 0;
    for (; k[n]; n++)
        if (n + 1 >= INST_MAX || k[n] <= ' ' || k[n] > '~')
            return 0;
    return n > 0;
}

/* Collects citations while scanning. Target strings live in one buffer and
 * are referred to by offset until nothing moves any more. */
typedef struct {
    const csw_alloc *a;
    csw_result *r;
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
    csw_result *r = col->r;
    if (!grow(col->a, (void **)&r->citations, &col->cap_c, r->count + 1, sizeof(csw_citation)) ||
        !grow(col->a, (void **)&col->first, &col->cap_f, r->count + 1, sizeof(size_t)) ||
        !grow(col->a, (void **)&col->toff, &col->cap_t, 2 * (col->used_t + m->ntargets), sizeof(size_t)))
        return 0;
    r->citations[r->count] = (csw_citation){sizeof(csw_citation), v->map[m->start], v->map[m->end],
                                            m->status, m->ntargets, NULL};
    col->first[r->count] = col->used_t;
    for (size_t k = 0; k < m->ntargets; k++) {
        size_t *slot = &col->toff[2 * col->used_t];
        slot[1] = SIZE_MAX;
        if (!add_string(col, m->t[k].from, &slot[0]) || (m->t[k].to[0] && !add_string(col, m->t[k].to, &slot[1])))
            return 0;
        col->used_t++;
    }
    r->count++;
    return 1;
}

csw_status csw_scan(const csw_context *ctx, const char *text, size_t length,
                    const csw_scan_options *options, csw_result **out) {
    if (!out)
        return csw_fail(CSW_ERROR_INVALID_ARGUMENT, "csw_scan: out is NULL");
    *out = NULL;
    if (!ctx || (!text && length))
        return csw_fail(CSW_ERROR_INVALID_ARGUMENT, "csw_scan: context or text is NULL");
    if (options && options->struct_size < sizeof(csw_scan_options))
        return csw_fail(CSW_ERROR_INVALID_ARGUMENT, "csw_scan_options.struct_size is too small");
    const char *context = options ? options->instrument : NULL;
    if (context && !key_ok(context))
        return csw_fail(CSW_ERROR_INVALID_ARGUMENT,
                        "csw_scan_options.instrument is not an instrument key");
    if (length > CSW_MAX_TEXT_BYTES)
        return csw_fail(CSW_ERROR_LIMIT, "text of %zu bytes exceeds CSW_MAX_TEXT_BYTES", length);
    const csw_alloc *a = &ctx->alloc;
    csw_result *r = csw_calloc(a, 1, sizeof *r);
    if (!r)
        return csw_fail(CSW_ERROR_OUT_OF_MEMORY, "out of memory creating the result");
    r->alloc = *a;
    view v = {0};
    collector col = {a, r, 0, 0, 0, 0, 0, 0, NULL, NULL};
    scratch *sc = csw_malloc(a, sizeof *sc);
    match *m = sc ? &sc->m : NULL;
    csw_status st = sc ? view_build(a, (const unsigned char *)(text ? text : ""), length, &v)
                       : csw_fail(CSW_ERROR_OUT_OF_MEMORY, "out of memory scanning");
    if (st)
        goto fail;
    scan_state ss = {(const unsigned char *)text, v.map, context, 0, 0, SIZE_MAX};
    cursor full = {v.b, v.len, v.len};
    for (size_t i = 0; i < v.len;) {
        if (i > 0 && is_word(v.b[i - 1])) {
            i++;
            continue;
        }
        cursor c = full;
        c.limit = v.len - i > MATCH_MAX ? i + MATCH_MAX : v.len;
        size_t d = definition(&c, i), skip_to = i;
        if (d) {
            i += d;
            continue;
        }
        advance_sentences(&ss, &v, i);
        if (abbreviation_at(&v, i))
            ss.named_at = i; /* an instrument C3 will resolve: "A PM6. rendelet 1. 3. § …" */
        if (match_at(&c, i, m)) {
            attach_units(&c, m, &sc->u);
            note_instrument(&ss, m);
        } else if (!match_bare(&c, i, &ss, sc, &skip_to)) {
            i = skip_to > i ? skip_to : i + 1;
            ss.scanned = ss.scanned > i ? ss.scanned : i;
            continue;
        }
        if (!collect(&col, &v, m)) {
            st = csw_fail(CSW_ERROR_OUT_OF_MEMORY, "out of memory recording citations");
            goto fail;
        }
        i = m->end;
        ss.scanned = i;
    }
    if (col.used_t) {
        r->targets = csw_calloc(a, col.used_t, sizeof(csw_target));
        if (!r->targets) {
            st = csw_fail(CSW_ERROR_OUT_OF_MEMORY, "out of memory recording targets");
            goto fail;
        }
        for (size_t k = 0; k < col.used_t; k++) {
            r->targets[k].from = r->strings + col.toff[2 * k];
            r->targets[k].to = col.toff[2 * k + 1] == SIZE_MAX ? NULL : r->strings + col.toff[2 * k + 1];
        }
    }
    for (size_t k = 0; k < r->count; k++) {
        csw_citation *ci = &r->citations[k];
        ci->targets = ci->target_count ? r->targets + col.first[k] : NULL;
    }
    csw_free(a, col.toff);
    csw_free(a, col.first);
    csw_free(a, sc);
    view_free(a, &v);
    *out = r;
    return CSW_OK;
fail:
    csw_free(a, col.toff);
    csw_free(a, col.first);
    csw_free(a, sc);
    view_free(a, &v);
    csw_result_free(r);
    return st;
}
