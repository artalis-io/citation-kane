/*
 * The governing instrument (A2c, C2): the verifier's own reading of which
 * instrument a unit designation belongs to, independent of the citation
 * scanner (src/scan) that the proposer binds with. Only the canonical key
 * format is shared (docs/gold-format.md): TV/YEAR/N for an act, R/YEAR/ISSUER/N
 * for a decree and H/YEAR/ISSUER/N for a resolution, the issuer folded to ASCII
 * capitals and a joint decree's issuers joined by "-".
 *
 * The designation grammar: "2011. évi LXXXV. törvény"; "343/2011. (XII. 29.)
 * Korm. rendelet", "21/2003. (IV. 1.) HM–ESZCSM együttes rendelet",
 * "97/2009. (XII. 15.) OGY határozat"; "e törvény", "e rendelet" (the
 * instrument's own); a short name declared "(a továbbiakban: Kkt.)" after a
 * designation, as of its declaration. A nested title ("a … szóló 2011. évi
 * LXXXV. törvény végrehajtásáról szóló 343/2011. (XII. 29.) Korm. rendelet")
 * is governed by its last designation, the decree: the act is part of its
 * title. The governing instrument of a unit designation is the last
 * designation or short name before it, outside quotations, in the carrier's
 * own text, else in its list parent's opening words; an undeclared
 * abbreviation right before the units, or no instrument named at all, leaves
 * it unread.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "verify.h"

#include <stdio.h>
#include <string.h>

static bool b_ws(unsigned char c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r';
}

static bool b_digit(unsigned char c) {
    return c >= '0' && c <= '9';
}

static bool b_letter(unsigned char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c >= 0x80;
}

static size_t b_at(const unsigned char *t, size_t len, size_t i, const char *s) {
    size_t n = strlen(s);
    return i + n <= len && memcmp(t + i, s, n) == 0 ? n : 0;
}

static size_t b_skip_ws(const unsigned char *t, size_t len, size_t i) {
    while (i < len && b_ws(t[i]))
        i++;
    return i;
}

/* digits: their value, at most `max` of them */
static size_t b_uint(const unsigned char *t, size_t len, size_t i, unsigned max, unsigned *v) {
    size_t n = 0;
    *v = 0;
    while (i + n < len && b_digit(t[i + n]) && n < max)
        *v = *v * 10 + (unsigned)(t[i + n++] - '0');
    return i + n < len && b_digit(t[i + n]) ? 0 : n;
}

/* a Roman numeral in capitals, its value (up to 3999) */
static size_t b_roman(const unsigned char *t, size_t len, size_t i, unsigned *v) {
    static const char sym[] = "IVXLCDM";
    static const unsigned val[] = {1, 5, 10, 50, 100, 500, 1000};
    size_t n = 0;
    unsigned total = 0, prev = 0;
    while (i + n < len) {
        const char *p = memchr(sym, t[i + n], 7);
        if (!p || !t[i + n])
            break;
        unsigned x = val[p - sym];
        total += x;
        if (x > prev && prev)
            total -= 2 * prev;
        prev = x;
        n++;
    }
    *v = total;
    return n && total < 4000 ? n : 0;
}

/* The issuer as a code: letters folded to ASCII capitals ("EüM" -> EUM, "Korm." -> KORM).
 * Returns the bytes read (with a closing dot), 0 for none. */
static size_t b_issuer(const unsigned char *t, size_t len, size_t i, char *code, size_t cap) {
    size_t j = i, o = 0;
    if (j >= len || !((t[j] >= 'A' && t[j] <= 'Z') || t[j] == 0xC3 || t[j] == 0xC5))
        return 0;
    /* ASCII letters and the two-byte Hungarian vowels only: a dash ("IM–BM") ends it */
    while (j < len && j - i < 14 &&
           ((t[j] >= 'A' && t[j] <= 'Z') || (t[j] >= 'a' && t[j] <= 'z') || t[j] == 0xC3 ||
            t[j] == 0xC5)) {
        unsigned ch = t[j], nx = j + 1 < len ? t[j + 1] : 0;
        char out;
        size_t step = 1;
        if (ch < 0x80)
            out = (char)(ch >= 'a' && ch <= 'z' ? ch - 32 : ch);
        else {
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
    if (j < len && t[j] == '.')
        j++;
    return j - i;
}

/* a type word and its inflection: "rendelet", "rendelete", "rendelettel", "törvénnyel" */
static size_t b_type(const unsigned char *t, size_t len, size_t i, const char *stem) {
    size_t n = b_at(t, len, i, stem);
    if (!n)
        return 0;
    while (i + n < len && b_letter(t[i + n]))
        n++;
    return n;
}

#define TORVENY "t\xC3\xB6rv\xC3\xA9ny"
#define TORVENN "t\xC3\xB6rv\xC3\xA9nn" /* "törvénnyel" */
#define HATAROZAT "hat\xC3\xA1rozat"

size_t cik_vf_designation(const unsigned char *t, size_t len, size_t i, vf_inst *out) {
    memset(out, 0, sizeof *out);
    unsigned a, year;
    size_t j = i, n;
    if (i > 0 && (b_digit(t[i - 1]) || b_letter(t[i - 1])))
        return 0;
    if (!(n = b_uint(t, len, j, 5, &a)) || a == 0)
        return 0;
    j += n;
    /* an act: "2011. évi LXXXV. törvény" (or an Arabic number, "1988. évi 1. törvény") */
    if (n == 4 && j + 1 < len && t[j] == '.' && a >= 1867 && a <= 2100) {
        size_t k = b_skip_ws(t, len, j + 1);
        size_t e = b_at(t, len, k, "\xC3\xA9vi");
        if (!e)
            return 0;
        k = b_skip_ws(t, len, k + e);
        unsigned num = 0;
        size_t m = b_roman(t, len, k, &num);
        if (!m)
            m = b_uint(t, len, k, 4, &num);
        if (!m || num == 0 || k + m >= len || t[k + m] != '.')
            return 0;
        k = b_skip_ws(t, len, k + m + 1);
        size_t w = b_type(t, len, k, TORVENY);
        if (!w)
            w = b_type(t, len, k, TORVENN);
        if (!w || b_at(t, len, k, TORVENY "erej")) /* "törvényerejű rendelet": not keyed */
            return 0;
        snprintf(out->key, sizeof out->key, "TV/%u/%u", a, num);
        out->begin = i;
        out->end = k + w;
        return out->end;
    }
    /* a decree or resolution: "343/2011. (XII. 29.) Korm. rendelet" */
    if (j >= len || t[j] != '/')
        return 0;
    j++;
    if ((n = b_uint(t, len, j, 4, &year)) != 4 || year < 1867 || year > 2100)
        return 0;
    j += n;
    if (j >= len || t[j] != '.')
        return 0;
    j = b_skip_ws(t, len, j + 1);
    if (j >= len || t[j] != '(')
        return 0;
    j = b_skip_ws(t, len, j + 1);
    unsigned month, day;
    if (!(n = b_roman(t, len, j, &month)) || month < 1 || month > 12)
        return 0;
    j += n;
    if (j >= len || t[j] != '.')
        return 0;
    j = b_skip_ws(t, len, j + 1);
    if (!(n = b_uint(t, len, j, 2, &day)) || day < 1 || day > 31)
        return 0;
    j += n;
    if (j >= len || t[j] != '.')
        return 0;
    j = b_skip_ws(t, len, j + 1);
    if (j >= len || t[j] != ')')
        return 0;
    j = b_skip_ws(t, len, j + 1);
    char issuer[48];
    if (!(n = b_issuer(t, len, j, issuer, sizeof issuer)))
        return 0;
    bool joint = false;
    for (;;) { /* "HM–ESZCSM együttes rendelet" */
        size_t k = j + n, d = k < len && t[k] == '-' ? 1 : b_at(t, len, k, "\xE2\x80\x93");
        char more[16];
        size_t m2 = d ? b_issuer(t, len, k + d, more, sizeof more) : 0;
        size_t used = strlen(issuer);
        if (!m2 || used + 1 + strlen(more) >= sizeof issuer)
            break;
        issuer[used] = '-';
        memcpy(issuer + used + 1, more, strlen(more) + 1);
        n += d + m2;
        joint = true;
    }
    j = b_skip_ws(t, len, j + n);
    if (joint) {
        size_t e = b_at(t, len, j, "egy\xC3\xBCttes");
        if (!e)
            return 0;
        j = b_skip_ws(t, len, j + e);
    }
    const char *kind = "R";
    size_t w = b_type(t, len, j, "rendelet");
    if (!w) {
        w = b_type(t, len, j, HATAROZAT);
        kind = "H";
    }
    if (!w)
        return 0;
    snprintf(out->key, sizeof out->key, "%s/%u/%s/%u", kind, year, issuer, a);
    out->month = (uint8_t)month;
    out->day = (uint8_t)day;
    out->begin = i;
    out->end = j + w;
    return out->end;
}

/* ---- short names --------------------------------------------------------------------------- */

/* "(a továbbiakban: Kkt.)" right after a designation (whitespace between): the name and its
 * instrument, from its position on. The bracketed form naming a designation
 * ("[a továbbiakban: 38/2011. (X. 5.) NGM rendelet]") declares nothing new. */
cik_status cik_vf_names_collect(const cik_alloc *a, vf_context *c) {
    static const char decl[] = "a tov\xC3\xA1"
                               "bbiakban:";
    size_t cap = 0;
    vf_inst last;
    memset(&last, 0, sizeof last);
    bool have = false;
    for (size_t i = 0; i < c->len; i++) {
        if (cik_vf_quoted(c, i))
            continue;
        vf_inst d;
        size_t e = cik_vf_designation(c->t, c->len, i, &d);
        if (e) {
            last = d;
            have = true;
            i = e - 1;
            continue;
        }
        if ((c->t[i] != '(' && c->t[i] != '[') || !have)
            continue;
        size_t k = i + 1, m = b_at(c->t, c->len, k, decl);
        if (!m) /* "(továbbiakban: R.)", the article left out */
            m = b_at(c->t, c->len, k, decl + 2);
        if (!m)
            continue;
        /* only whitespace between the designation and the declaration */
        bool adjacent = b_skip_ws(c->t, c->len, last.end) == i;
        k = b_skip_ws(c->t, c->len, k + m);
        size_t s = k;
        unsigned char close = c->t[i] == '(' ? ')' : ']';
        while (k < c->len && c->t[k] != close && k - s < 120)
            k++;
        if (k >= c->len || c->t[k] != close || k == s)
            continue;
        if (k - s >= VF_NAME_MAX)
            continue; /* a designation declared as its own name, or no short name */
        size_t z = k;
        while (z > s && b_ws(c->t[z - 1]))
            z--;
        vf_inst self;
        if (!adjacent || cik_vf_designation(c->t, z, s, &self))
            continue;
        if (c->nnames == cap) {
            size_t ncap = cap ? cap * 2 : 16;
            vf_name *p = cik_realloc(a, c->names, ncap * sizeof *p);
            if (!p)
                return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "verify: out of memory");
            c->names = p;
            cap = ncap;
        }
        vf_name *nm = &c->names[c->nnames++];
        memset(nm, 0, sizeof *nm);
        size_t o = 0; /* whitespace runs as one space: "221/2004.\nKorm. rendelet" */
        for (size_t q = s; q < z && o + 1 < VF_NAME_MAX; q++) {
            if (b_ws(c->t[q])) {
                if (o && nm->name[o - 1] != ' ')
                    nm->name[o++] = ' ';
            } else
                nm->name[o++] = (char)c->t[q];
        }
        memcpy(nm->key, last.key, sizeof nm->key);
        nm->from = k;
    }
    return CIK_OK;
}

/* A declared short name used at i ("Kkt.", "R2.", "Szabs. tv."): its instrument as of i, the
 * longest name that matches. Returns its end, 0 if none. */
/* s at i, ASCII letters compared without case ("Hvt.vhr." declared, "Hvt.Vhr." used) and a
 * space in s matching any whitespace run ("221/2004.\nKorm. rendelet"). Returns the bytes
 * of t matched, 0 for none. */
static size_t b_at_fold(const unsigned char *t, size_t len, size_t i, const char *s) {
    size_t j = i;
    for (size_t k = 0; s[k]; k++) {
        if (s[k] == ' ') {
            if (j >= len || !b_ws(t[j]))
                return 0;
            while (j < len && b_ws(t[j]))
                j++;
            continue;
        }
        if (j >= len)
            return 0;
        unsigned char a = t[j], b = (unsigned char)s[k];
        if (a >= 'A' && a <= 'Z')
            a = (unsigned char)(a + 32);
        if (b >= 'A' && b <= 'Z')
            b = (unsigned char)(b + 32);
        if (a != b)
            return 0;
        j++;
    }
    return j - i;
}

static size_t name_at(const vf_context *c, size_t i, char key[VF_KEY_MAX]) {
    /* at a word's start: not after a letter, a digit or "/" ("6/2013. Korm. r." is not a name
     * inside "246/2013. Korm. r.") */
    if (i > 0 && (b_letter(c->t[i - 1]) || b_digit(c->t[i - 1]) || c->t[i - 1] == '/'))
        return 0;
    size_t best = 0, bl = 0;
    for (size_t k = 0; k < c->nnames; k++) {
        const vf_name *nm = &c->names[k];
        size_t n;
        if (nm->from > i || !(n = b_at_fold(c->t, c->len, i, nm->name)))
            continue;
        if (i + n < c->len && b_letter(c->t[i + n]))
            continue; /* a longer word */
        if (n > bl || (n == bl && nm->from >= c->names[best].from)) {
            best = k;
            bl = n;
        }
    }
    if (!bl)
        return 0;
    memcpy(key, c->names[best].key, VF_KEY_MAX);
    return i + bl;
}

/* "e törvény", "e rendelet", "E rendelet", "ezen rendelet": the instrument's own */
static size_t self_at(const vf_context *c, size_t i) {
    static const char *const s[] = {"e " TORVENY,   "E " TORVENY,    "e rendelet",
                                    "E rendelet",   "ezen rendelet", "ezen " TORVENY,
                                    "e " HATAROZAT, "E " HATAROZAT};
    if (i > 0 && b_letter(c->t[i - 1]))
        return 0;
    for (size_t k = 0; k < sizeof s / sizeof s[0]; k++) {
        size_t n = b_at(c->t, c->len, i, s[k]);
        if (n) {
            while (i + n < c->len && b_letter(c->t[i + n]))
                n++;
            /* only as a designation: units follow ("e törvény 5. §-a"); "az e törvény
             * hatálybalépésekor hatályos …" names no unit */
            size_t j = b_skip_ws(c->t, c->len, i + n);
            if (j < c->len && (b_digit(c->t[j]) || c->t[j] == '('))
                return i + n;
            return 0;
        }
    }
    return 0;
}

/* The last instrument named in [b, e), outside quotations; 0 if none. */
static bool last_named(const vf_context *c, const char *own, size_t b, size_t e,
                       char key[VF_KEY_MAX], size_t *where) {
    bool found = false;
    for (size_t i = b; i < e; i++) {
        if (cik_vf_quoted(c, i))
            continue;
        /* a declaration's words name the instrument before it, not a new one */
        if ((c->t[i] == '(' || c->t[i] == '[') && (b_at(c->t, c->len, i + 1,
                                                        "a tov\xC3\xA1"
                                                        "bbiakban:") ||
                                                   b_at(c->t, c->len, i + 1,
                                                        "tov\xC3\xA1"
                                                        "bbiakban:"))) {
            unsigned char close = c->t[i] == '(' ? ')' : ']';
            size_t q = i + 1;
            while (q < e && q < i + 160 && c->t[q] != close)
                q++;
            i = q;
            continue;
        }
        vf_inst d;
        size_t n = cik_vf_designation(c->t, c->len, i, &d); /* it may run past e: the evidence
                                                              may open inside it */
        if (n) {
            memcpy(key, d.key, VF_KEY_MAX);
            *where = n;
            found = true;
            i = n - 1;
            continue;
        }
        if ((n = name_at(c, i, key))) {
            *where = n;
            found = true;
            i = n - 1;
            continue;
        }
        if ((n = self_at(c, i))) {
            snprintf(key, VF_KEY_MAX, "%s", own);
            *where = n;
            found = true;
            i = n - 1;
        }
    }
    return found;
}

/* An abbreviation right before the units ("Az Xyz. 5. §-a") that is no declared name and no
 * designation: the instrument is unknown. */
static bool unknown_abbrev_before(const vf_context *c, size_t at, size_t named_end) {
    size_t i = at;
    while (i > 0 && b_ws(c->t[i - 1]))
        i--;
    if (i == 0 || c->t[i - 1] != '.' || i <= named_end)
        return false;
    size_t w = i - 1;
    while (w > 0 && (b_letter(c->t[w - 1]) || c->t[w - 1] == '.'))
        w--;
    if (w >= i - 1 || !((c->t[w] >= 'A' && c->t[w] <= 'Z') || c->t[w] == 0xC3 || c->t[w] == 0xC5))
        return false;
    return true;
}

/* An establishing reference between the instrument found and the units ("a 2011. évi CXCVIII.
 * törvény 16. §-ával megállapított 17. § (2) bekezdése", "… törvénnyel megállapított\na) …",
 * "… Korm. rendelet\na) 159. § (17) bekezdésével megállapított 18. § (3a)"): the instrument
 * found established the units' wording; the units belong to another, named before it. The
 * verifier does not read that grammar: unread. */
static bool establishing(const vf_context *c, size_t b, size_t e) {
    static const char *const w[] = {"meg\xC3\xA1llap\xC3\xADtott", "m\xC3\xB3\x64os\xC3\xADtott",
                                    "beiktatott", "meg\xC3\xA1llap\xC3\xADtva"};
    for (size_t i = b; i < e && i < c->len; i++) {
        if (cik_vf_quoted(c, i) || (i > 0 && b_letter(c->t[i - 1])))
            continue;
        for (size_t k = 0; k < sizeof w / sizeof w[0]; k++)
            if (b_at(c->t, c->len, i, w[k]))
                return true;
    }
    return false;
}

uint8_t cik_vf_governing(const vf_context *c, const char *own, size_t carrier_begin, size_t at,
                         char key[VF_KEY_MAX]) {
    size_t where = 0;
    key[0] = '\0';
    if (at > c->len)
        return VF_UNREAD;
    if (carrier_begin > at) { /* evidence in the list parent's opening words */
        size_t lb = SIZE_MAX;
        for (size_t k = 0; k < c->nlines && c->lines[k].at <= at; k++)
            if ((c->lines[k].kind == CA_SECTION || c->lines[k].kind == CA_PARAGRAPH) &&
                !cik_vf_quoted(c, c->lines[k].at))
                lb = c->lines[k].at;
        if (lb == SIZE_MAX)
            return VF_UNREAD;
        carrier_begin = lb;
    }
    /* the evidence itself may open with the designation or short name ("Ve. 173. §",
     * "2011. évi CLXXIX. törvény 95. § (3)"): the units follow it */
    {
        vf_inst d;
        size_t n;
        if (cik_vf_designation(c->t, c->len, at, &d)) {
            memcpy(key, d.key, VF_KEY_MAX);
            return VF_CONFIRMED;
        }
        if ((n = name_at(c, at, key)))
            return VF_CONFIRMED;
        if ((n = self_at(c, at))) {
            snprintf(key, VF_KEY_MAX, "%s", own);
            return VF_CONFIRMED;
        }
    }
    /* the carrier's own text before the units */
    if (last_named(c, own, carrier_begin, at, key, &where))
        return unknown_abbrev_before(c, at, where) || establishing(c, where, at) ? VF_UNREAD
                                                                                 : VF_CONFIRMED;
    /* its list parent's opening words: from the nearest section or paragraph line at or
     * before the carrier to the first point line after it */
    size_t ob = SIZE_MAX, oe = carrier_begin;
    for (size_t k = 0; k < c->nlines && c->lines[k].at <= carrier_begin; k++)
        if ((c->lines[k].kind == CA_SECTION || c->lines[k].kind == CA_PARAGRAPH) &&
            !cik_vf_quoted(c, c->lines[k].at))
            ob = c->lines[k].at;
    if (ob == SIZE_MAX)
        return VF_UNREAD;
    for (size_t k = 0; k < c->nlines; k++)
        if (c->lines[k].at > ob && c->lines[k].at <= carrier_begin &&
            c->lines[k].kind == CA_POINT && !cik_vf_quoted(c, c->lines[k].at)) {
            oe = c->lines[k].at;
            break;
        }
    if (unknown_abbrev_before(c, at, carrier_begin))
        return VF_UNREAD;
    if (ob < oe && last_named(c, own, ob, oe, key, &where))
        return establishing(c, where, oe) || establishing(c, carrier_begin, at) ? VF_UNREAD
                                                                                : VF_CONFIRMED;
    /* no instrument named in the carrier or its parent's opening words: unread (an
     * undeclared conventional name, "a Pp.", reads as nothing; a guess of the instrument's
     * own would confirm a parser's same guess) */
    return VF_UNREAD;
}
