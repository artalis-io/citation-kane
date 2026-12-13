/*
 * The scanner: a normalised view of the text, matchers for instrument
 * identifiers (milestone C1), and the result API.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 * Grammar: docs/design/scope-and-design.md § 3 and docs/gold-format.md, after
 * 61/2009. (XII. 14.) IRM rendelet § 21. Every matcher reads at most
 * MATCH_MAX bytes from its start, so a scan is linear in the text.
 */
#include <stdio.h>
#include <string.h>

#include "../core/internal.h"

#define MATCH_MAX 400u   /* bytes a single match may span in the view */
#define ADDRESS_MAX 64u  /* longest address a C1 matcher writes */
#define EU_WORDS_MAX 6u  /* adjectives between an EU act's number and its type */

/* ---- normalised view ------------------------------------------------------- */

/* The view replaces spacing variants with ' ', dash variants with '-', and the
 * Latin-1 lookalikes of older PDFs (õ, û) with ő, ű. map[i] is the original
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
    size_t start, end; /* view offsets */
    csw_citation_status status;
    char address[ADDRESS_MAX]; /* empty for an unresolved citation */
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
    snprintf(m->address, ADDRESS_MAX, "TV/%u/%u", year, number);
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
        m->address[0] = '\0';
    } else {
        m->status = CSW_RESOLVED;
        snprintf(m->address, ADDRESS_MAX, "%s/%u/%s/%u", kind, year, issuer, number);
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
    snprintf(m->address, ADDRESS_MAX, "EU/3%u%c%04u", year, letter, number);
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
    snprintf(m->address, ADDRESS_MAX, "EU/3%u%c%04u", year, letter, number);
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
    snprintf(m->address, ADDRESS_MAX, "ALAPTV");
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

csw_status csw_scan(const csw_context *ctx, const char *text, size_t length,
                    const csw_scan_options *options, csw_result **out) {
    if (!out)
        return csw_fail(CSW_ERROR_INVALID_ARGUMENT, "csw_scan: out is NULL");
    *out = NULL;
    if (!ctx || (!text && length))
        return csw_fail(CSW_ERROR_INVALID_ARGUMENT, "csw_scan: context or text is NULL");
    if (options && options->struct_size < sizeof(csw_scan_options))
        return csw_fail(CSW_ERROR_INVALID_ARGUMENT, "csw_scan_options.struct_size is too small");
    if (length > CSW_MAX_TEXT_BYTES)
        return csw_fail(CSW_ERROR_LIMIT, "text of %zu bytes exceeds CSW_MAX_TEXT_BYTES", length);
    const csw_alloc *a = &ctx->alloc;
    csw_result *r = csw_calloc(a, 1, sizeof *r);
    if (!r)
        return csw_fail(CSW_ERROR_OUT_OF_MEMORY, "out of memory creating the result");
    r->alloc = *a;
    view v = {0};
    csw_status st = view_build(a, (const unsigned char *)(text ? text : ""), length, &v);
    size_t cap_c = 0, cap_s = 0, used_s = 0;
    size_t *string_at = NULL, cap_idx = 0; /* string offset per citation, fixed up at the end */
    if (st)
        goto fail;
    cursor full = {v.b, v.len, v.len};
    for (size_t i = 0; i < v.len;) {
        if (i > 0 && is_word(v.b[i - 1])) {
            i++;
            continue;
        }
        cursor c = full;
        c.limit = v.len - i > MATCH_MAX ? i + MATCH_MAX : v.len;
        match m;
        if (!match_at(&c, i, &m)) {
            i++;
            continue;
        }
        size_t alen = strlen(m.address) + 1;
        if (!grow(a, (void **)&r->citations, &cap_c, r->count + 1, sizeof(csw_citation)) ||
            !grow(a, (void **)&string_at, &cap_idx, r->count + 1, sizeof(size_t)) ||
            !grow(a, (void **)&r->strings, &cap_s, used_s + alen, 1)) {
            st = csw_fail(CSW_ERROR_OUT_OF_MEMORY, "out of memory recording citations");
            goto fail;
        }
        memcpy(r->strings + used_s, m.address, alen);
        string_at[r->count] = used_s;
        used_s += alen;
        r->citations[r->count] = (csw_citation){sizeof(csw_citation), v.map[m.start],
                                                v.map[m.end], m.status, 0, NULL};
        r->count++;
        i = m.end;
    }
    /* Targets: one per resolved C1 citation. Pointers are set once nothing
     * moves any more. */
    if (r->count) {
        r->targets = csw_calloc(a, r->count, sizeof(csw_target));
        if (!r->targets) {
            st = csw_fail(CSW_ERROR_OUT_OF_MEMORY, "out of memory recording targets");
            goto fail;
        }
        for (size_t k = 0; k < r->count; k++) {
            if (r->citations[k].status == CSW_UNRESOLVED)
                continue;
            r->targets[k].from = r->strings + string_at[k];
            r->citations[k].target_count = 1;
            r->citations[k].targets = &r->targets[k];
        }
    }
    csw_free(a, string_at);
    view_free(a, &v);
    *out = r;
    return CSW_OK;
fail:
    csw_free(a, string_at);
    view_free(a, &v);
    csw_result_free(r);
    return st;
}
