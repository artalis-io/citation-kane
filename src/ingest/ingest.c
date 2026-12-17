/*
 * Issue-level boundary verification (A2c.5): see ingest.h.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 * Steps, each over the issue's lines (offsets are bytes of the original text;
 * matching reads a normalized copy: font substitutes folded, spaces collapsed):
 *   1. lines, pages (form feeds), page furniture and printed page numbers;
 *   2. the issue date; the contents ("Tartalomjegyzék") up to the first part
 *      heading; its entries, each a designation (or not) and a page;
 *   3. body headings: part headings, the imprint, acts, decrees and
 *      resolutions, each with its structural evidence;
 *   4. reconciliation by address key; contents items without a key located
 *      by their designation on their page, never at the caption of the
 *      preceding instrument's own annex;
 *   5. regions from the boundaries; entries without a heading make every
 *      region on their page unresolved; an annex caption naming another
 *      instrument of the issue makes its region unresolved;
 *   6. conservation (the regions tile the text) and the digests.
 */
#include "ingest.h"

#include <stdlib.h>
#include <string.h>

#include "../core/sha256.h"

/* ---- growable arrays ------------------------------------------------------------------------ */

#define GROW(a, arr, n, cap, type, fail)                                                           \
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

/* ---- lines ---------------------------------------------------------------------------------- */

typedef struct {
    size_t start, end; /* the line's bytes, its newline included */
    size_t page;       /* index of the page (form feeds before it) */
    size_t norm, nlen; /* the normalized text in the arena */
    bool furn;         /* page furniture */
} line_t;

typedef struct {
    const cik_context *ctx;
    const cik_alloc *a;
    const char *text;
    size_t len;
    uint32_t rules_off;
    line_t *L;
    size_t nl, capl;
    char *arena; /* normalized lines */
    size_t npages;
    uint32_t *pageno; /* printed number per page index, 0 unknown */
    uint32_t pmin, pmax;
    int year, month, day; /* issue date, 0 unknown */
} ing_t;

static const char *NS(const ing_t *g, size_t i) {
    return g->arena + g->L[i].norm;
}

/* Appends the normalized form of text[s, e) to the arena at *w: font substitutes folded
 * (õ û and 2011's Ę ŋ Ħ ť), control characters and Unicode spaces as spaces, runs of
 * spaces collapsed, trimmed. Form feeds vanish. Returns the length. */
static size_t normalize(const char *t, size_t s, size_t e, char *out) {
    size_t n = 0;
    bool space = false;
    size_t i = s;
    while (i < e) {
        unsigned char c = (unsigned char)t[i];
        const char *rep = NULL;
        size_t clen = 1;
        bool sp = false;
        if (c == '\f' || c == '\n' || c == '\r') {
            i++;
            if (c != '\f')
                sp = true;
            else
                continue;
        } else if (c < 0x20 || c == 0x7f) {
            sp = true;
            i++;
        } else if (c < 0x80) {
            i++;
        } else {
            clen = cik_utf8_valid((const unsigned char *)t + i, e - i);
            if (clen == 0)
                clen = 1; /* validated earlier; defensive */
            unsigned char d = clen > 1 ? (unsigned char)t[i + 1] : 0;
            unsigned char f = clen > 2 ? (unsigned char)t[i + 2] : 0;
            if (c == 0xC3 && d == 0xB5)
                rep = "\xC5\x91"; /* õ -> ő */
            else if (c == 0xC3 && d == 0x95)
                rep = "\xC5\x90"; /* Õ -> Ő */
            else if (c == 0xC3 && d == 0xBB)
                rep = "\xC5\xB1"; /* û -> ű */
            else if (c == 0xC3 && d == 0x9B)
                rep = "\xC5\xB0"; /* Û -> Ű */
            else if ((c == 0xC4 && d == 0x98) || (c == 0xC5 && d == 0x8B))
                rep = "\xC5\x91"; /* Ę ŋ -> ő (2011 fonts) */
            else if ((c == 0xC4 && d == 0xA6) || (c == 0xC5 && d == 0xA5))
                rep = "\xC5\xB1"; /* Ħ ť -> ű */
            else if (c == 0xC2 && d == 0xA0)
                sp = true; /* no-break space */
            else if (c == 0xE2 && d == 0x80 && (f <= 0x8B || f == 0xAF))
                sp = true; /* U+2000-U+200B, U+202F */
            else if (c == 0xE3 && d == 0x80 && f == 0x80)
                sp = true; /* U+3000 */
            if (!sp && !rep) {
                if (space && n) {
                    out[n++] = ' ';
                }
                space = false;
                memcpy(out + n, t + i, clen);
                n += clen;
                i += clen;
                continue;
            }
            i += clen;
        }
        if (sp || (c == ' ')) {
            space = true;
            continue;
        }
        if (space && n)
            out[n++] = ' ';
        space = false;
        if (rep) {
            memcpy(out + n, rep, 2);
            n += 2;
        } else {
            out[n++] = (char)c;
        }
    }
    return n;
}

/* ---- small matchers over normalized text ---------------------------------------------------- */

static bool is_digit(char c) {
    return c >= '0' && c <= '9';
}

static bool is_roman(char c) {
    return c == 'I' || c == 'V' || c == 'X' || c == 'L' || c == 'C' || c == 'D' || c == 'M';
}

static bool starts(const char *s, size_t n, const char *p) {
    size_t k = strlen(p);
    return n >= k && memcmp(s, p, k) == 0;
}

static bool ends(const char *s, size_t n, const char *p) {
    size_t k = strlen(p);
    return n >= k && memcmp(s + n - k, p, k) == 0;
}

static bool equals(const char *s, size_t n, const char *p) {
    return n == strlen(p) && !memcmp(s, p, n);
}

static bool contains(const char *s, size_t n, const char *p) {
    size_t k = strlen(p);
    if (k == 0)
        return true;
    for (size_t i = 0; i + k <= n; i++)
        if (s[i] == p[0] && !memcmp(s + i, p, k))
            return true;
    return false;
}

/* A letter continues a word: ASCII letters, digits and any non-ASCII byte. */
static bool word_char(char c) {
    unsigned char u = (unsigned char)c;
    return u >= 0x80 || (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || is_digit(c);
}

static size_t digits(const char *s, size_t n, size_t p) {
    size_t q = p;
    while (q < n && is_digit(s[q]))
        q++;
    return q - p;
}

static size_t romans(const char *s, size_t n, size_t p) {
    size_t q = p;
    while (q < n && is_roman(s[q]))
        q++;
    return q - p;
}

static const char *const MONTH_ROMAN[12] = {"I",   "II",   "III", "IV", "V",  "VI",
                                            "VII", "VIII", "IX",  "X",  "XI", "XII"};

/* "N/YYYY. (M. D.)" with the printed variants; returns the end, or 0. */
typedef struct {
    size_t num0, num1; /* "N/YYYY" */
    int month, day, year;
} desig_t;

static size_t parse_desig(const char *s, size_t n, size_t p, uint32_t off, desig_t *d) {
    size_t q = p, k = digits(s, n, q);
    if (k == 0 || k > 6)
        return 0;
    q += k;
    if (q >= n || s[q] != '/')
        return 0;
    q++;
    if (digits(s, n, q) != 4)
        return 0;
    d->year =
        (s[q] - '0') * 1000 + (s[q + 1] - '0') * 100 + (s[q + 2] - '0') * 10 + (s[q + 3] - '0');
    q += 4;
    d->num0 = p;
    d->num1 = q;
    if (q < n && s[q] == '.')
        q++;
    else if (off & ING_RULE_NUMBER_DOT)
        return 0;
    if (q < n && s[q] == ' ')
        q++;
    if (q >= n || s[q] != '(')
        return 0;
    q++;
    k = romans(s, n, q);
    if (k == 0 || k > 4)
        return 0;
    d->month = 0;
    for (int m = 0; m < 12; m++)
        if (strlen(MONTH_ROMAN[m]) == k && !memcmp(s + q, MONTH_ROMAN[m], k))
            d->month = m + 1;
    if (!d->month)
        return 0;
    q += k;
    if (q >= n || s[q] != '.')
        return 0;
    q++;
    if (q < n && s[q] == ' ')
        q++;
    k = digits(s, n, q);
    if (k == 0 || k > 2)
        return 0;
    d->day = k == 1 ? s[q] - '0' : (s[q] - '0') * 10 + (s[q + 1] - '0');
    q += k;
    if (q < n && s[q] == '.')
        q++;
    else if (off & ING_RULE_DATE_DOT)
        return 0;
    if (q < n && s[q] == ' ') {
        if (off & ING_RULE_DATE_SPACE)
            return 0;
        q++;
    }
    if (q >= n || s[q] != ')')
        return 0;
    return q + 1;
}

/* "YYYY. évi ROMAN. [évi ]törvény" at p; returns the end or 0 and the year and numeral. */
static size_t parse_act(const char *s, size_t n, size_t p, bool allow_evi, int *year, size_t *r0,
                        size_t *r1) {
    size_t q = p;
    if (digits(s, n, q) != 4)
        return 0;
    *year = (s[q] - '0') * 1000 + (s[q + 1] - '0') * 100 + (s[q + 2] - '0') * 10 + (s[q + 3] - '0');
    q += 4;
    if (!starts(s + q, n - q, ". évi "))
        return 0;
    q += strlen(". évi ");
    size_t k = romans(s, n, q);
    if (k == 0)
        return 0;
    *r0 = q;
    *r1 = q + k;
    q += k;
    if (!starts(s + q, n - q, ". "))
        return 0;
    q += 2;
    if (allow_evi && starts(s + q, n - q, "évi "))
        q += strlen("évi ");
    if (!starts(s + q, n - q, "törvény"))
        return 0;
    return q + strlen("törvény");
}

/* The kinds a contents entry may name, longest first; base is the scanner's form. */
typedef struct {
    const char *printed, *base;
} kind_t;

static const kind_t ENTRY_KINDS[] = {
    {"rendelete", "rendelet"},
    {"rendelet", "rendelet"},
    {"határozata", "határozat"},
    {"határozat", "határozat"},
    {"határoza", "határozat"}, /* a contents misprint, 2017-178 */
    {"végzése", "végzés"},
    {"végzés", "végzés"},
    {"közleménye", "közlemény"},
    {"közlemény", "közlemény"},
    {"állásfoglalása", "állásfoglalás"},
    {"állásfoglalás", "állásfoglalás"},
};
#define N_ENTRY_KINDS (sizeof ENTRY_KINDS / sizeof ENTRY_KINDS[0])

static const kind_t HEAD_KINDS[] = {
    {"rendelete", "rendelet"}, {"határozata", "határozat"}, {"végzése", "végzés"},
    {"rendelet", "rendelet"},  {"határozat", "határozat"},  {"végzés", "végzés"},
};

/* Writes "N/YYYY. (M. D.) ABBR base" into out (ING_KEY_MAX). */
static bool format_desig(char *out, const char *s, const desig_t *d, const char *abbr, size_t alen,
                         const char *base) {
    size_t nlen = d->num1 - d->num0, blen = strlen(base);
    const char *mon = MONTH_ROMAN[d->month - 1];
    char day[4];
    size_t dl = 0;
    if (d->day >= 10)
        day[dl++] = (char)('0' + d->day / 10);
    day[dl++] = (char)('0' + d->day % 10);
    size_t need = nlen + 3 + strlen(mon) + 2 + dl + 3 + alen + 1 + blen;
    if (need + 1 > ING_KEY_MAX - 2)
        return false;
    size_t w = 0;
    memcpy(out + w, s + d->num0, nlen);
    w += nlen;
    memcpy(out + w, ". (", 3);
    w += 3;
    memcpy(out + w, mon, strlen(mon));
    w += strlen(mon);
    memcpy(out + w, ". ", 2);
    w += 2;
    memcpy(out + w, day, dl);
    w += dl;
    memcpy(out + w, ".) ", 3);
    w += 3;
    memcpy(out + w, abbr, alen);
    w += alen;
    out[w++] = ' ';
    memcpy(out + w, base, blen);
    w += blen;
    out[w] = 0;
    return true;
}

static bool format_act(char *out, int year, const char *s, size_t r0, size_t r1) {
    size_t rl = r1 - r0;
    if (rl + 32 > ING_KEY_MAX)
        return false;
    size_t w = 0;
    out[w++] = (char)('0' + year / 1000);
    out[w++] = (char)('0' + year / 100 % 10);
    out[w++] = (char)('0' + year / 10 % 10);
    out[w++] = (char)('0' + year % 10);
    memcpy(out + w, ". évi ", strlen(". évi "));
    w += strlen(". évi ");
    memcpy(out + w, s + r0, rl);
    w += rl;
    memcpy(out + w, ". törvény", strlen(". törvény"));
    w += strlen(". törvény");
    out[w] = 0;
    return true;
}

/* A contents entry's designation (text of the whole entry). */
static bool entry_designation(const char *s, size_t n, char *out, desig_t *dd, bool *is_act,
                              int *act_year) {
    size_t p = 0, r0, r1;
    int year;
    if (starts(s, n, "A "))
        p = 2;
    if (parse_act(s, n, p, true, &year, &r0, &r1)) {
        *is_act = true;
        *act_year = year;
        return format_act(out, year, s, r0, r1);
    }
    desig_t d;
    size_t q = parse_desig(s, n, 0, 0, &d);
    if (!q)
        return false;
    if (q < n && s[q] == ' ')
        q++;
    /* (.{1,60}?) (kind)\b : the first kind word after at least one character */
    size_t limit = q + 60 * 4;
    for (size_t k = q + 1; k < n && k <= limit; k++) {
        if (s[k] != ' ')
            continue;
        for (size_t j = 0; j < N_ENTRY_KINDS; j++) {
            size_t kl = strlen(ENTRY_KINDS[j].printed);
            if (k + 1 + kl <= n && !memcmp(s + k + 1, ENTRY_KINDS[j].printed, kl) &&
                (k + 1 + kl == n || !word_char(s[k + 1 + kl]))) {
                *is_act = false;
                *dd = d;
                return format_desig(out, s, &d, s + q, k - q, ENTRY_KINDS[j].base);
            }
        }
    }
    return false;
}

/* Issuers end in one of these (the last word, lower-cased). */
static const char *const ISSUER_END[] = {"kormány",       "elnök",         "elnöke",
                                         "elnökének",     "miniszter",     "minisztere",
                                         "miniszterének", "országgyűlés",  "alkotmánybíróság",
                                         "bizottság",     "bizottsága",    "bizottságának",
                                         "ülésének",      "ülése",         "kabinetfőnökének",
                                         "kabinetfőnöke", "helyettesének", "helyettese",
                                         "kúria",         "bírósága",      "tanácsa",
                                         "tanácsának",    "hatóság",       "hatósága",
                                         "hatóságának",   "vezetője",      "vezetőjének"};

static bool issuer_ok(const char *s, size_t n) {
    size_t w = n;
    while (w > 0 && s[w - 1] != ' ')
        w--;
    char low[64];
    size_t wl = n - w;
    if (wl == 0 || wl >= sizeof low)
        return false;
    for (size_t i = 0; i < wl; i++) {
        char c = s[w + i];
        low[i] = (c >= 'A' && c <= 'Z') ? (char)(c - 'A' + 'a') : c;
    }
    for (size_t i = 0; i < sizeof ISSUER_END / sizeof ISSUER_END[0]; i++)
        if (ends(low, wl, ISSUER_END[i]))
            return true;
    return false;
}

/* A body heading of a decree or resolution:
 * ^(?:Az?) (issuer{2,}) DESIG (abbr{1,60}) (kind)\**\d?$ with the issuer non-greedy. */
static bool body_decree(const char *s, size_t n, uint32_t off, char *out, desig_t *dd) {
    size_t p0;
    if (starts(s, n, "Az "))
        p0 = 3;
    else if (starts(s, n, "A "))
        p0 = 2;
    else
        return false;
    /* the kind at the end */
    size_t e = n;
    if (e && is_digit(s[e - 1]))
        e--;
    while (e && s[e - 1] == '*')
        e--;
    const kind_t *kind = NULL;
    size_t nk = (off & ING_RULE_BARE_KIND) ? 3 : sizeof HEAD_KINDS / sizeof HEAD_KINDS[0];
    for (size_t j = 0; j < nk; j++) {
        size_t kl = strlen(HEAD_KINDS[j].printed);
        if (e > kl && s[e - kl - 1] == ' ' && !memcmp(s + e - kl, HEAD_KINDS[j].printed, kl)) {
            kind = &HEAD_KINDS[j];
            e -= kl + 1; /* abbr ends here */
            break;
        }
    }
    if (!kind)
        return false;
    size_t chars = 0;
    for (size_t p = p0 + 2; p < e; p++) {
        if (((unsigned char)s[p - 1] & 0xC0) != 0x80)
            chars++; /* characters of the issuer so far */
        if (chars > 201)
            return false; /* the issuer is at most 200 characters */
        if (s[p - 1] != ' ' || !is_digit(s[p]))
            continue;
        desig_t d;
        size_t q = parse_desig(s, n, p, off, &d);
        if (!q || q >= e || s[q] != ' ')
            continue;
        size_t a0 = q + 1;
        if (a0 >= e || e - a0 > 60 * 4)
            continue;
        if (!issuer_ok(s + p0, p - 1 - p0) || contains(s + p0, p - 1 - p0, ". "))
            return false; /* the first designation decides; an issuer is not a sentence */
        *dd = d;
        return format_desig(out, s, &d, s + a0, e - a0, kind->base);
    }
    return false;
}

/* The part headings of the gazette, as whole lines after "ROMAN. ". */
typedef struct {
    const char *stem;
    const char *const *suffixes;
} part_t;

static const char *const SUF_NONE[] = {"", NULL};
static const char *const SUF_VALAMINT[] = {"", ",", " valamint", ", valamint", NULL};
static const char *const SUF_AB[] = {"", ",", " és végzései", ", teljes ülési", NULL};
static const part_t PARTS[] = {
    {"Az Alaptörvény és annak módosításai", SUF_VALAMINT},
    {"Az Alkotmány és annak módosításai", SUF_NONE},
    {"Törvények", SUF_NONE},
    {"Kormányrendeletek", SUF_NONE},
    {"A Magyar Nemzeti Bank elnökének rendeletei", SUF_VALAMINT},
    {"A Magyar Nemzeti Bank, a Pénzügyi Szervezetek", SUF_NONE},
    {"A Kormány tagjainak rendeletei", SUF_NONE},
    {"Az Alkotmánybíróság határozatai", SUF_AB},
    {"Az Alkotmánybíróság döntései", SUF_AB},
    {"A Kúria határozatai", SUF_NONE},
    {"Jogegységi határozatok", SUF_NONE},
    {"Határozatok Tára", SUF_NONE},
    {"Határozatok tára", SUF_NONE},
    {"A Nemzeti Választási Bizottság határozatai", SUF_NONE},
    {"A fővárosi és megyei kormányhivatal vezetőjének", SUF_NONE},
    /* the same part after the 2023 rename of the counties ("vármegye"; 2023-175) */
    {"A fővárosi és vármegyei kormányhivatal vezetőjének", SUF_NONE},
};

static bool is_part(const char *s, size_t n) {
    size_t k = romans(s, n, 0);
    if (k == 0 || !starts(s + k, n - k, ". "))
        return false;
    const char *t = s + k + 2;
    size_t tn = n - k - 2;
    for (size_t i = 0; i < sizeof PARTS / sizeof PARTS[0]; i++) {
        size_t sl = strlen(PARTS[i].stem);
        if (tn < sl || memcmp(t, PARTS[i].stem, sl))
            continue;
        for (const char *const *x = PARTS[i].suffixes; *x; x++)
            if (equals(t + sl, tn - sl, *x))
                return true;
    }
    return false;
}

static bool is_signature(const char *s, size_t n) {
    return contains(s, n, "s. k.") || contains(s, n, "s.k.") ||
           contains(s, n, "köztársasági elnök") || contains(s, n, "az Országgyűlés elnöke") ||
           contains(s, n, "az Országgyűlés alelnöke");
}

/* Numbering restarting: 1. § | 1.§ | 1. cikk | Első rész | ELSŐ RÉSZ | I. FEJEZET |
 * ELSŐ FEJEZET | "1. X" (not "1. melléklet"). */
static bool is_numbering_start(const char *s, size_t n) {
    if (starts(s, n, "1. §") || starts(s, n, "1.§") || starts(s, n, "1. cikk") ||
        starts(s, n, "Első rész") || starts(s, n, "ELSŐ RÉSZ") || starts(s, n, "I. FEJEZET") ||
        starts(s, n, "ELSŐ FEJEZET"))
        return true;
    return starts(s, n, "1. ") && n > 3 && s[3] != ' ' && !starts(s, n, "1. melléklet");
}

static bool is_editorial(const char *s, size_t n) {
    return starts(s, n, "A Magyar Közlönyt") || starts(s, n, "AMagyar Közlönyt") ||
           starts(s, n, "Szerkeszti") || starts(s, n, "A szerkesztésért felelős") ||
           starts(s, n, "Felelős kiadó");
}

/* A line of the imprint box: its opening (is_editorial) or one of its fixed lines. */
static bool is_imprint_line(const char *s, size_t n) {
    return is_editorial(s, n) || starts(s, n, "a szerkesztésért felelős") ||
           starts(s, n, "A szerkesztőség címe") || starts(s, n, "A Szerkesztőbizottság elnöke") ||
           starts(s, n, "A Magyar Közlöny hiteles tartalma") ||
           starts(s, n, "A Magyar Közlöny oldalhű") ||
           starts(s, n, "A Határozatok Tára hivatalos") || starts(s, n, "honlapon érhető el") ||
           ends(s, n, "szerkeszti.");
}

/* " NNN" at the end: the printed page, or 0. */
static uint32_t page_end(const char *s, size_t n) {
    size_t k = 0;
    while (k < n && k < 7 && is_digit(s[n - 1 - k]))
        k++;
    if (k == 0 || k > 6 || k == n || s[n - 1 - k] != ' ')
        return 0;
    uint32_t v = 0;
    for (size_t i = n - k; i < n; i++)
        v = v * 10 + (uint32_t)(s[i] - '0');
    return v;
}

/* A decree or resolution heading starting at line i: the line, or it joined with the next
 * one or two (an issuer printed over several lines). */
static bool decree_at(const ing_t *g, size_t i, char *scratch, char *out, desig_t *dd,
                      size_t *last) {
    if (i >= g->nl)
        return false;
    const char *s = NS(g, i);
    size_t n = g->L[i].nlen;
    if (!(starts(s, n, "A ") || starts(s, n, "Az ")))
        return false;
    size_t sw = 0;
    size_t maxk = (g->rules_off & ING_RULE_MULTILINE_ISSUER) ? 1 : 3;
    for (size_t k = 0; k < maxk && i + k < g->nl; k++) {
        if (g->L[i + k].furn)
            break;
        size_t ln = g->L[i + k].nlen;
        if (ln) {
            if (sw)
                scratch[sw++] = ' ';
            memcpy(scratch + sw, NS(g, i + k), ln);
            sw += ln;
        }
        if (body_decree(scratch, sw, g->rules_off, out, dd)) {
            /* the heading starts on the latest line that still gives it: a caption or
             * the end of the previous instrument is not part of an issuer. Every later
             * line is tried, not only the next: two closing lines of the previous
             * instrument ("…kétszínű (bo-" / "színűek.”") were read as an issuer's first
             * two lines when the second could not start a heading (R/2011/KIM/42) */
            for (size_t m = 1; m <= k; m++) {
                char o2[ING_KEY_MAX];
                desig_t d2;
                size_t l2;
                char *tail = scratch + sw + 1; /* scratch beyond the joined text is free */
                if (decree_at(g, i + m, tail, o2, &d2, &l2) && !strcmp(o2, out))
                    return false;
            }
            *last = i + k;
            return true;
        }
    }
    return false;
}

/* An act heading on line i: the whole line, and the next line not a list item. */
static bool act_at(const ing_t *g, size_t i, char *out, int *year_out) {
    const char *s = NS(g, i);
    size_t n = g->L[i].nlen, p = 0, r0, r1;
    int year;
    if (starts(s, n, "A ") && !(g->rules_off & ING_RULE_ACT_ARTICLE))
        p = 2;
    size_t q = parse_act(s, n, p, false, &year, &r0, &r1);
    if (!q)
        return false;
    while (q < n && s[q] == '*')
        q++;
    if (q < n && is_digit(s[q]))
        q++;
    if (q != n)
        return false;
    size_t j = i + 1, lim = i + 4;
    while (j < g->nl && j < lim && (g->L[j].furn || !g->L[j].nlen))
        j++;
    if (j >= g->nl || j >= lim)
        return false;
    const char *t = NS(g, j);
    size_t tn = g->L[j].nlen;
    if ((tn && t[0] == '(') || (tn > 2 && t[0] >= 'a' && t[0] <= 'z' && t[1] == ')' && t[2] == ' '))
        return false;
    size_t dk = digits(t, tn, 0);
    if (dk && dk + 1 < tn && t[dk] == '.' && t[dk + 1] == ' ')
        return false;
    *year_out = year;
    return format_act(out, year, s, r0, r1);
}

static bool heading_like(const ing_t *g, size_t i, char *scratch) {
    char d[ING_KEY_MAX];
    desig_t dd;
    size_t last;
    int y;
    return is_part(NS(g, i), g->L[i].nlen) || act_at(g, i, d, &y) ||
           decree_at(g, i, scratch, d, &dd, &last);
}

/* ---- keys through the scanner ----------------------------------------------------------- */

/* The address key of a designation ("87/2014. (III. 20.) Korm. rendelet" ->
 * "R/2014/KORM/87"), or "D:" and the designation. */
static cik_status key_of(const ing_t *g, const char *desig, char *out) {
    cik_scan_options so = CIK_SCAN_OPTIONS_INIT;
    cik_result *r = NULL;
    cik_status st = cik_scan(g->ctx, desig, strlen(desig), &so, &r);
    if (st != CIK_OK)
        return st;
    const cik_citation *c = cik_result_count(r) ? cik_result_get(r, 0) : NULL;
    if (c && c->status == CIK_RESOLVED && c->start == 0 && c->target_count >= 1 &&
        c->targets[0].from && strlen(c->targets[0].from) < ING_KEY_MAX) {
        /* the instrument part of the address: up to the first space */
        const char *f = c->targets[0].from;
        size_t k = 0;
        while (f[k] && f[k] != ' ')
            k++;
        memcpy(out, f, k);
        out[k] = 0;
    } else {
        size_t dl = strlen(desig);
        if (dl + 3 > ING_KEY_MAX)
            dl = ING_KEY_MAX - 3;
        out[0] = 'D';
        out[1] = ':';
        memcpy(out + 2, desig, dl);
        out[2 + dl] = 0;
    }
    cik_result_free(r);
    return CIK_OK;
}

/* An annex caption on line i, "[N. ][számú ](melléklet|függelék) a(z) DESIG(-hez)", naming an
 * instrument by an address key: *named is set and key holds it; a caption whose designation
 * the scanner does not resolve, or no caption, leaves *named false. */
static cik_status annex_caption(const ing_t *g, size_t i, char *key, bool *named) {
    *named = false;
    const char *s = NS(g, i);
    size_t n = g->L[i].nlen, q = 0;
    size_t dk = digits(s, n, 0);
    if (dk && dk + 1 < n && s[dk] == '.' && s[dk + 1] == ' ')
        q = dk + 2;
    if (starts(s + q, n - q, "számú "))
        q += strlen("számú ");
    if (starts(s + q, n - q, "melléklet "))
        q += strlen("melléklet ");
    else if (starts(s + q, n - q, "függelék "))
        q += strlen("függelék ");
    else
        return CIK_OK;
    if (starts(s + q, n - q, "az "))
        q += 3;
    else if (starts(s + q, n - q, "a "))
        q += 2;
    else
        return CIK_OK;
    if (!(ends(s, n, "rendelethez") || ends(s, n, "határozathoz") || ends(s, n, "törvényhez")))
        return CIK_OK;
    size_t dl = n - q - 3; /* without "hez" */
    char d[ING_KEY_MAX];
    if (dl == 0 || dl >= ING_KEY_MAX)
        return CIK_OK;
    memcpy(d, s + q, dl);
    d[dl] = 0;
    cik_status st = key_of(g, d, key);
    if (st != CIK_OK)
        return st;
    *named = strncmp(key, "D:", 2) != 0;
    return CIK_OK;
}

/* ---- contents entries and headings ---------------------------------------------------------- */

typedef struct {
    size_t first, last; /* lines */
    uint32_t page;      /* 0 for an orphan */
    bool orphan, has_desig, used, unlocated, located;
    char desig[ING_KEY_MAX];
    char key[ING_KEY_MAX];
} entry_t;

enum { H_PART = 1, H_EDITORIAL, H_ACT, H_DEC, H_OTHER, H_GAP };

enum { S_NONE = 0, S_ESTABLISHED, S_AMBIGUOUS, S_UNSUPPORTED, S_NO_ENTRY, S_OTHER, S_IGNORED };

typedef struct {
    int kind;
    size_t line, last;
    int status;
    bool sig, num, title, pageok, in_contents;
    int dyear, dmonth, dday; /* the designation's date (decrees); dyear for acts */
    char desig[ING_KEY_MAX];
    char key[ING_KEY_MAX];
} head_t;

/* Whether a heading starts a region: part headings, the imprint, located items and every
 * act or decree heading that reconciliation did not set aside as a citation. */
static bool head_bounds(const head_t *h) {
    if (h->kind == H_PART || h->kind == H_EDITORIAL || h->kind == H_OTHER)
        return true;
    return h->status == S_ESTABLISHED || h->status == S_AMBIGUOUS || h->status == S_UNSUPPORTED ||
           h->status == S_NO_ENTRY;
}

/* Line i is the caption of an annex of the instrument whose region it would fall in: the
 * caption names an instrument by key, and the nearest heading before it that starts a region
 * is that instrument's, established, with nothing between. A caption naming any other
 * instrument, one of another issue, or an instrument not established, is not its own. */
static cik_status own_annex_caption(const ing_t *g, const head_t *H, size_t nh, size_t i,
                                    bool *own) {
    *own = false;
    char key[ING_KEY_MAX];
    bool named;
    cik_status st = annex_caption(g, i, key, &named);
    if (st != CIK_OK || !named)
        return st;
    size_t at = SIZE_MAX; /* the line of the nearest region start before i */
    for (size_t t = 0; t < nh; t++) {
        if (!head_bounds(&H[t]))
            continue;
        if (H[t].line <= i && i <= H[t].last)
            return CIK_OK; /* inside a heading */
        if (H[t].line < i && (at == SIZE_MAX || H[t].line > at))
            at = H[t].line;
    }
    if (at == SIZE_MAX)
        return CIK_OK;
    /* every region start on that line must be the named instrument's */
    for (size_t t = 0; t < nh; t++) {
        if (!head_bounds(&H[t]) || H[t].line != at)
            continue;
        if (!((H[t].kind == H_ACT || H[t].kind == H_DEC) && H[t].status == S_ESTABLISHED &&
              !strcmp(H[t].key, key)))
            return CIK_OK;
    }
    *own = true;
    return CIK_OK;
}

/* ---- the verifier ------------------------------------------------------------------------ */

static uint32_t page_of_line(const ing_t *g, size_t i) {
    size_t p = g->L[i].page;
    if (g->pageno[p])
        return g->pageno[p];
    for (size_t d = 1; d < 4; d++) {
        if (p >= d && g->pageno[p - d])
            return g->pageno[p - d] + (uint32_t)d;
        if (p + d < g->npages && g->pageno[p + d] && g->pageno[p + d] > d)
            return g->pageno[p + d] - (uint32_t)d;
    }
    return 0;
}

static size_t line_at(const ing_t *g, size_t off) {
    size_t lo = 0, hi = g->nl;
    while (hi - lo > 1) {
        size_t mid = lo + (hi - lo) / 2;
        if (g->L[mid].start <= off)
            lo = mid;
        else
            hi = mid;
    }
    return lo;
}

static const char *const MONTHS[12] = {"január",     "február", "március",  "április",
                                       "május",      "június",  "július",   "augusztus",
                                       "szeptember", "október", "november", "december"};

static void issue_date(ing_t *g) {
    for (size_t i = 0; i < g->nl && i < 40; i++) {
        const char *s = NS(g, i);
        size_t n = g->L[i].nlen;
        if (digits(s, n, 0) != 4 || !starts(s + 4, n - 4, ". "))
            continue;
        size_t q = 6;
        for (int m = 0; m < 12; m++) {
            size_t ml = strlen(MONTHS[m]);
            if (!starts(s + q, n - q, MONTHS[m]) || q + ml >= n || s[q + ml] != ' ')
                continue;
            size_t r = q + ml + 1, k = digits(s, n, r);
            if (k == 0 || k > 2 || r + k >= n || s[r + k] != '.')
                continue;
            g->year = (s[0] - '0') * 1000 + (s[1] - '0') * 100 + (s[2] - '0') * 10 + (s[3] - '0');
            g->month = m + 1;
            g->day = k == 1 ? s[r] - '0' : (s[r] - '0') * 10 + (s[r + 1] - '0');
            return;
        }
    }
}

/* A contents line that starts a new entry: an act of the issue's year (alone, or
 * followed by a capitalised title), or a designation dated the issue's date. */
static bool entry_start(const ing_t *g, const char *s, size_t n) {
    if (!g->year)
        return false;
    int year;
    size_t r0, r1;
    size_t q = parse_act(s, n, 0, false, &year, &r0, &r1);
    if (q) {
        if (year != g->year)
            return false;
        while (q < n && s[q] == ' ')
            q++;
        if (q == n)
            return true;
        unsigned char c = (unsigned char)s[q], d = q + 1 < n ? (unsigned char)s[q + 1] : 0;
        /* a capital: ASCII, Latin-1 capitals (Á É Í Ó Ö Ú Ü), Ő, Ű */
        return (c >= 'A' && c <= 'Z') || (c == 0xC3 && d >= 0x80 && d <= 0x9E) ||
               (c == 0xC5 && (d == 0x90 || d == 0xB0));
    }
    desig_t d;
    if (!parse_desig(s, n, 0, 0, &d))
        return false;
    return d.year == g->year && d.month == g->month && d.day == g->day;
}

static void set_key(char *dst, const char *src) {
    size_t k = strlen(src);
    if (k >= ING_KEY_MAX)
        k = ING_KEY_MAX - 1;
    memcpy(dst, src, k);
    dst[k] = 0;
}

typedef struct {
    size_t line, seq;
    uint32_t cls;
    const char *key;
    uint32_t evidence, why;
} bound_t;

static int cmp_bound(const void *x, const void *y) {
    const bound_t *a = x, *b = y;
    if (a->line != b->line)
        return a->line < b->line ? -1 : 1;
    return a->seq < b->seq ? -1 : a->seq > b->seq;
}

static void digest_hex(const void *data, size_t len, char out[72]) {
    cik_sha256 s;
    uint8_t d[32];
    cik_sha256_init(&s);
    cik_sha256_update(&s, data, len);
    cik_sha256_final(&s, d);
    memcpy(out, "sha256:", 7);
    cik_sha256_hex(d, out + 7);
}

static void put_size(cik_sha256 *s, size_t v) {
    char b[24];
    size_t n = 0;
    do {
        b[sizeof b - 1 - n++] = (char)('0' + v % 10);
        v /= 10;
    } while (v);
    cik_sha256_update(s, b + sizeof b - n, n);
}

/* The imprint box's last line, from its opening at line i: its fixed lines, and a line that
 * ends one of them wrapped (the previous line ends without a period; a short line ending in
 * one). The box was taken as twelve lines or up to "Felelős kiadó", which the imprint has
 * not printed since 2020: the last instrument's text after a box pdftotext emitted early
 * was then read as imprint (2025-004, R/2025/KKM/3 § 9-10). */
static size_t imprint_end(const ing_t *g, size_t i) {
    size_t j = i;
    for (size_t k = i + 1; k < g->nl && k <= i + 16; k++) {
        if (g->L[k].furn || !g->L[k].nlen)
            continue;
        const char *s = NS(g, k), *p = NS(g, j);
        size_t n = g->L[k].nlen, pn = g->L[j].nlen;
        bool wrapped = pn && p[pn - 1] != '.' && n < 80 && s[n - 1] == '.';
        if (!is_imprint_line(s, n) && !wrapped)
            break;
        j = k;
        if (starts(s, n, "Felelős kiadó"))
            break;
    }
    return j;
}

cik_status cik_ing_partition_build(const cik_context *context, const char *text, size_t length,
                                   uint32_t rules_off, cik_ing_partition **out) {
    if (!out)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_ing_verify: out is NULL");
    *out = NULL;
    if (!context || (!text && length))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_ing_verify: NULL context or text");
    if (length > CIK_MAX_TEXT_BYTES)
        return cik_fail(CIK_ERROR_LIMIT, "cik_ing_verify: text longer than CIK_MAX_TEXT_BYTES");
    if (!text)
        text = ""; /* length 0: no offset is ever applied to a null pointer */
    for (size_t i = 0; i < length;) {
        size_t k = cik_utf8_valid((const unsigned char *)text + i, length - i);
        if (!k)
            return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_ing_verify: invalid UTF-8 at byte %zu",
                            i);
        i += k;
    }
    const cik_alloc *a = cik_context_alloc(context);
    ing_t g;
    memset(&g, 0, sizeof g);
    g.ctx = context;
    g.a = a;
    g.text = text;
    g.len = length;
    g.rules_off = rules_off;
    cik_status st = CIK_ERROR_OUT_OF_MEMORY;
    entry_t *E = NULL;
    head_t *H = NULL;
    bound_t *B = NULL;
    ing_region *R = NULL;
    char *scratch = NULL;
    uint32_t *bare = NULL; /* bare page numbers at a page's edge */
    size_t ne = 0, cape = 0, nh = 0, caph = 0, nb = 0, capb = 0, nr = 0, capr = 0;
    cik_ing_partition *P = NULL;

    /* 1. lines, pages, normalized text */
    g.arena = cik_malloc(a, length + 1);
    /* joined lines, with room for the nested joins of decree_at (three levels at most) */
    size_t scratch_size;
    if (cik_mul_overflow(length + 64, 4, &scratch_size))
        goto fail;
    scratch = cik_malloc(a, scratch_size);
    if (!g.arena || !scratch)
        goto fail;
    size_t w = 0, page = 0;
    for (size_t s = 0; s < length || (s == length && g.nl == 0);) {
        size_t e = s;
        /* a line ends at LF, CR or CRLF: pdftotext writes a lone CR inside table cells, and
         * the splitter reads text with universal newlines, so a CR must break a line here
         * too, or a caption before a heading joins the heading's line (2017-024 read raw) */
        while (e < length && text[e] != '\n' && text[e] != '\r')
            e++;
        size_t end = e;
        if (e < length)
            end = text[e] == '\r' && e + 1 < length && text[e + 1] == '\n' ? e + 2 : e + 1;
        for (size_t k = s; k < e; k++)
            if (text[k] == '\f')
                page++;
        GROW(a, g.L, g.nl, g.capl, line_t, fail);
        line_t *ln = &g.L[g.nl++];
        ln->start = s;
        ln->end = end;
        ln->page = page;
        ln->norm = w;
        ln->nlen = normalize(text, s, e, g.arena + w);
        ln->furn = false;
        w += ln->nlen;
        if (end == s)
            break;
        s = end;
    }
    g.npages = page + 1;
    g.pageno = cik_calloc(a, g.npages, sizeof *g.pageno);
    bare = cik_calloc(a, g.npages, sizeof *bare);
    if (!g.pageno || !bare)
        goto fail;

    /* the running header is furniture wherever pdftotext put it */
    for (size_t k = 0; k < g.nl; k++) {
        const char *s = NS(&g, k);
        size_t n = g.L[k].nlen, m = 0;
        char tight[512];
        if (n > 160)
            continue;
        for (size_t q = 0; q < n && m < sizeof tight; q++)
            if (s[q] != ' ')
                tight[m++] = s[q];
        if (contains(tight, m, "MAGYARKÖZLÖNY•") && (is_digit(tight[0]) || is_digit(tight[m - 1])))
            g.L[k].furn = true;
    }
    /* page furniture and printed page numbers: the first and last three non-empty lines */
    {
        size_t i = 0;
        while (i < g.nl) {
            size_t p = g.L[i].page, j = i;
            while (j < g.nl && g.L[j].page == p)
                j++;
            size_t idx[6], ni = 0, cnt = 0;
            for (size_t k = i; k < j; k++)
                if (g.L[k].nlen)
                    cnt++;
            size_t seen = 0;
            for (size_t k = i; k < j; k++) {
                if (!g.L[k].nlen)
                    continue;
                if (seen < 3 || seen + 3 >= cnt)
                    if (ni < 6)
                        idx[ni++] = k;
                seen++;
            }
            for (size_t t = 0; t < ni; t++) {
                size_t k = idx[t];
                const char *s = NS(&g, k);
                size_t n = g.L[k].nlen, m = 0;
                char tight[512];
                for (size_t q = 0; q < n && m < sizeof tight; q++)
                    if (s[q] != ' ')
                        tight[m++] = s[q];
                if (contains(tight, m, "KÖZLÖNY•")) {
                    g.L[k].furn = true;
                    size_t d0 = digits(s, n, 0);
                    uint32_t v = 0;
                    if (d0 && d0 <= 6 && d0 < n && s[d0] == ' ') {
                        for (size_t q = 0; q < d0; q++)
                            v = v * 10 + (uint32_t)(s[q] - '0');
                    } else {
                        v = page_end(s, n);
                    }
                    if (v)
                        g.pageno[p] = v;
                } else if (starts(s, n, "MAGYAR KÖZLÖNY ") && ends(s, n, ". szám") &&
                           digits(s, n, strlen("MAGYAR KÖZLÖNY ")) > 0) {
                    g.L[k].furn = true;
                } else if (digits(s, n, 0) == n && n <= 6) {
                    g.L[k].furn = true;
                    if (!bare[p]) {
                        uint32_t v = 0;
                        for (size_t q = 0; q < n; q++)
                            v = v * 10 + (uint32_t)(s[q] - '0');
                        bare[p] = v;
                    }
                }
            }
            i = j;
        }
        /* a bare number gives the page only where no running header does, and only when
         * it fits the headers' numbering (an annex may number its own pages) */
        bool any_header = false;
        for (size_t p = 0; p < g.npages; p++)
            if (g.pageno[p])
                any_header = true;
        for (size_t p = 0; p < g.npages; p++) {
            if (g.pageno[p] || !bare[p])
                continue;
            if (!any_header) {
                g.pageno[p] = bare[p];
                continue;
            }
            for (size_t d = 1; d < 8; d++) {
                uint32_t ref = 0, want = 0;
                if (p >= d && g.pageno[p - d]) {
                    ref = g.pageno[p - d];
                    want = ref + (uint32_t)d;
                } else if (p + d < g.npages && g.pageno[p + d] && g.pageno[p + d] > d) {
                    ref = g.pageno[p + d];
                    want = ref - (uint32_t)d;
                }
                if (ref) {
                    if (bare[p] == want)
                        g.pageno[p] = bare[p];
                    break;
                }
            }
        }
        cik_free(a, bare);
        bare = NULL;
        for (size_t p = 0; p < g.npages; p++) {
            if (!g.pageno[p])
                continue;
            if (!g.pmin || g.pageno[p] < g.pmin)
                g.pmin = g.pageno[p];
            if (g.pageno[p] > g.pmax)
                g.pmax = g.pageno[p];
        }
    }

    /* 2. the issue date and the contents */
    issue_date(&g);
    size_t toc = g.nl, body = g.nl;
    for (size_t i = 0; i < g.nl; i++)
        if (equals(NS(&g, i), g.L[i].nlen, "Tartalomjegyzék")) {
            toc = i;
            break;
        }
    if (toc < g.nl)
        for (size_t i = toc + 1; i < g.nl; i++) {
            if (g.L[i].furn || !g.L[i].nlen)
                continue;
            if (is_part(NS(&g, i), g.L[i].nlen) && !page_end(NS(&g, i), g.L[i].nlen)) {
                body = i;
                break;
            }
        }

    size_t entries_keyed = 0;
    /* entries run to the first part heading; where the issue has none, or the first
     * instrument precedes it, the body starts on the first page numbered at or after the
     * first entry's page (the contents list the instruments in page order) */
    size_t limit = body;
    if (toc < g.nl) {
        size_t cur0 = SIZE_MAX, sw = 0;
        for (size_t i = toc + 1; i < limit; i++) {
            const char *s = NS(&g, i);
            size_t n = g.L[i].nlen;
            if (g.L[i].furn || !n || equals(s, n, "Tartalomjegyzék"))
                continue;
            if (cur0 != SIZE_MAX && entry_start(&g, s, n)) {
                GROW(a, E, ne, cape, entry_t, fail);
                memset(&E[ne], 0, sizeof E[ne]);
                E[ne].first = cur0;
                E[ne].last = i - 1;
                E[ne].orphan = true;
                ne++;
                cur0 = SIZE_MAX;
            }
            if (cur0 == SIZE_MAX) {
                cur0 = i;
                sw = 0;
            }
            if (sw)
                scratch[sw++] = ' ';
            memcpy(scratch + sw, s, n);
            sw += n;
            uint32_t pg = page_end(s, n);
            if (pg && g.pmin && !(pg + 2 >= g.pmin && pg <= g.pmax + 2))
                pg = 0;
            if (pg) {
                GROW(a, E, ne, cape, entry_t, fail);
                entry_t *e = &E[ne++];
                memset(e, 0, sizeof *e);
                e->first = cur0;
                e->last = i;
                e->page = pg;
                desig_t dd;
                bool is_act = false;
                int ay = 0;
                e->has_desig = entry_designation(scratch, sw, e->desig, &dd, &is_act, &ay);
                cur0 = SIZE_MAX;
                sw = 0;
            }
        }
        size_t first_page = 0;
        for (size_t k = 0; k < ne && !first_page; k++)
            if (!E[k].orphan)
                first_page = E[k].page;
        if (first_page) {
            for (size_t i = toc + 1; i < limit; i++) {
                uint32_t pn = g.pageno[g.L[i].page];
                if (pn && pn >= first_page && g.L[i].page > g.L[toc].page && !g.L[i].furn &&
                    g.L[i].nlen) {
                    body = i;
                    break;
                }
            }
            if (body < g.nl) {
                size_t keep = 0;
                for (size_t k = 0; k < ne; k++)
                    if (E[k].last < body)
                        E[keep++] = E[k];
                ne = keep;
            }
        }
        if (body >= g.nl)
            ne = 0;
        for (size_t k = 0; k < ne; k++) {
            if (!E[k].has_desig)
                continue;
            st = key_of(&g, E[k].desig, E[k].key);
            if (st != CIK_OK)
                goto fail;
            entries_keyed++;
        }
    }

    /* 3. body headings */
    size_t last_page = 0; /* the last page with text */
    for (size_t i = g.nl; i > 0; i--)
        if (g.L[i - 1].nlen && !g.L[i - 1].furn) {
            last_page = g.L[i - 1].page;
            break;
        }
    if (body < g.nl) {
        size_t i = body;
        while (i < g.nl) {
            const char *s = NS(&g, i);
            size_t n = g.L[i].nlen;
            if (g.L[i].furn || !n) {
                i++;
                continue;
            }
            if (is_part(s, n)) {
                GROW(a, H, nh, caph, head_t, fail);
                memset(&H[nh], 0, sizeof H[nh]);
                H[nh].kind = H_PART;
                H[nh].line = H[nh].last = i;
                nh++;
                i++;
                continue;
            }
            if (is_editorial(s, n) && g.L[i].page == last_page) {
                /* on the last page, pdftotext may emit the imprint box before the page's
                 * remaining text: when no heading follows, the imprint is furniture of the
                 * last instrument's page */
                bool heading_after = false;
                for (size_t j = i + 1; j < g.nl && !heading_after; j++)
                    if (!g.L[j].furn && g.L[j].nlen && heading_like(&g, j, scratch))
                        heading_after = true;
                size_t j = imprint_end(&g, i);
                bool trailing = false;
                for (size_t t = j + 1; t < g.nl; t++)
                    if (!g.L[t].furn && g.L[t].nlen)
                        trailing = true;
                if (trailing && !heading_after) {
                    for (size_t t = i; t <= j; t++)
                        g.L[t].furn = true;
                    i = j + 1;
                    continue;
                }
            }
            if (is_editorial(s, n)) {
                /* the imprint: at the end of the issue, or before an appendix; its lines run
                 * to "Felelős kiadó: …" */
                GROW(a, H, nh, caph, head_t, fail);
                memset(&H[nh], 0, sizeof H[nh]);
                H[nh].kind = H_EDITORIAL;
                H[nh].line = i;
                H[nh].last = imprint_end(&g, i);
                size_t j = H[nh].last;
                nh++;
                i = j + 1;
                continue;
            }
            /* an act */
            {
                char d[ING_KEY_MAX];
                int year;
                if (act_at(&g, i, d, &year)) {
                    GROW(a, H, nh, caph, head_t, fail);
                    head_t *h = &H[nh++];
                    memset(h, 0, sizeof *h);
                    h->kind = H_ACT;
                    h->line = h->last = i;
                    h->dyear = year;
                    set_key(h->desig, d);
                    i++;
                    continue;
                }
            }
            /* a decree or resolution: the line, or two or three lines joined */
            {
                desig_t dd;
                char d[ING_KEY_MAX];
                size_t last;
                if (decree_at(&g, i, scratch, d, &dd, &last)) {
                    GROW(a, H, nh, caph, head_t, fail);
                    head_t *h = &H[nh++];
                    memset(h, 0, sizeof *h);
                    h->kind = H_DEC;
                    h->line = i;
                    h->last = last;
                    h->dyear = dd.year;
                    h->dmonth = dd.month;
                    h->dday = dd.day;
                    set_key(h->desig, d);
                    i = last + 1;
                    continue;
                }
            }
            i++;
        }
    }

    /* structural evidence and keys */
    for (size_t k = 0; k < nh; k++) {
        head_t *h = &H[k];
        if (h->kind != H_ACT && h->kind != H_DEC)
            continue;
        size_t prev[3], np = 0;
        for (size_t j = h->line; j > 0 && j + 8 > h->line;) {
            j--;
            if (g.L[j].furn || !g.L[j].nlen)
                continue;
            if (np < 3)
                prev[np++] = j;
        }
        for (size_t t = 0; t < np; t++)
            if (is_signature(NS(&g, prev[t]), g.L[prev[t]].nlen))
                h->sig = true;
        if (np && is_part(NS(&g, prev[0]), g.L[prev[0]].nlen))
            h->sig = true;
        /* a title ending "-ról/-ről" (with a footnote mark) within four lines */
        size_t tl = 0;
        for (size_t j = h->last + 1; j < g.nl && j < h->last + 8 && tl < 4; j++) {
            if (g.L[j].furn || !g.L[j].nlen)
                continue;
            tl++;
            const char *t = NS(&g, j);
            size_t tn = g.L[j].nlen;
            while (tn && (t[tn - 1] == '*' || is_digit(t[tn - 1]) || t[tn - 1] == ' '))
                tn--;
            if (ends(t, tn, "ról") || ends(t, tn, "ről")) {
                h->title = true;
                break;
            }
        }
        size_t seen = 0;
        for (size_t j = h->last + 1; j < g.nl && j < h->last + 40 && seen < 14; j++) {
            if (g.L[j].furn || !g.L[j].nlen)
                continue;
            seen++;
            if (is_signature(NS(&g, j), g.L[j].nlen))
                break; /* the end of an instrument: numbering after it is another's */
            if (is_numbering_start(NS(&g, j), g.L[j].nlen)) {
                h->num = true;
                break;
            }
        }
        st = key_of(&g, h->desig, h->key);
        if (st != CIK_OK)
            goto fail;
    }

    /* 4. reconciliation */
    for (size_t k = 0; k < nh; k++) {
        head_t *h = &H[k];
        if (h->kind != H_ACT && h->kind != H_DEC)
            continue;
        uint32_t pn = g.pageno[g.L[h->line].page];
        for (size_t j = 0; j < ne; j++)
            if (E[j].has_desig && !strcmp(E[j].key, h->key)) {
                h->in_contents = true;
                h->pageok = pn && E[j].page == pn;
                break;
            }
    }
    for (size_t k = 0; k < nh; k++) {
        head_t *h = &H[k];
        if ((h->kind != H_ACT && h->kind != H_DEC) || h->status != S_NONE)
            continue;
        if (!h->in_contents) {
            if (h->kind == H_DEC || (h->dyear == g.year && (h->sig || h->num || h->title)))
                h->status = S_NO_ENTRY;
            continue;
        }
        /* every candidate for this key: prefer the page, then the page with structure,
         * then any evidence */
        size_t ev = 0, evp = 0, evps = 0;
        for (size_t j = k; j < nh; j++)
            if ((H[j].kind == H_ACT || H[j].kind == H_DEC) && !strcmp(H[j].key, h->key) &&
                H[j].status == S_NONE) {
                if (H[j].pageok)
                    evp++;
                if (H[j].pageok && (H[j].sig || H[j].num))
                    evps++;
                if (H[j].pageok || H[j].sig || H[j].num)
                    ev++;
            }
        bool narrow = evp > 1 && evps == 1; /* one of several page matches has structure */
        if (narrow)
            evp = 1;
        size_t chosen = 0;
        for (size_t j = k; j < nh; j++) {
            head_t *c = &H[j];
            if ((c->kind != H_ACT && c->kind != H_DEC) || strcmp(c->key, h->key) ||
                c->status != S_NONE)
                continue;
            bool pick = narrow ? (c->pageok && (c->sig || c->num))
                        : evp  ? c->pageok
                               : (c->pageok || c->sig || c->num);
            if (ev == 0) {
                c->status = chosen++ ? S_IGNORED : S_UNSUPPORTED; /* the first only */
                continue;
            }
            if (!pick) {
                c->status = S_IGNORED; /* not evidence: a citation of the heading */
                continue;
            }
            c->status = (evp ? evp : ev) == 1 ? S_ESTABLISHED : S_AMBIGUOUS;
        }
        for (size_t j = 0; j < ne; j++)
            if (E[j].has_desig && !strcmp(E[j].key, h->key))
                E[j].used = true;
    }

    /* contents items without a key: located by their designation on their page */
    for (size_t j = 0; j < ne; j++) {
        entry_t *e = &E[j];
        if (e->orphan || (e->has_desig && (e->used || strncmp(e->key, "D:", 2))))
            continue;
        /* rebuild the entry's text */
        size_t sw = 0;
        for (size_t i = e->first; i <= e->last; i++) {
            if (g.L[i].furn || !g.L[i].nlen || equals(NS(&g, i), g.L[i].nlen, "Tartalomjegyzék"))
                continue;
            if (sw)
                scratch[sw++] = ' ';
            memcpy(scratch + sw, NS(&g, i), g.L[i].nlen);
            sw += g.L[i].nlen;
        }
        /* without the page number at the end */
        if (e->page)
            while (sw && scratch[sw - 1] != ' ')
                sw--;
        while (sw && scratch[sw - 1] == ' ')
            sw--;
        /* the token: an identifier first ("435/2024.", "Köf.5045/2013/6.", "Köf. 5003/2012/9.":
         * up to the end of the first word with a digit, when that is at least six
         * characters); else the text up to " [számú ](határozat|végzés|közlemény|nyilatkozat|
         * jogegységi)" or " (egységes"; spaces removed, at most 40 characters */
        size_t idend = 0;
        {
            size_t q = 0, wstart = 0;
            bool digit = false;
            for (; q <= sw; q++) {
                if (q == sw || scratch[q] == ' ') {
                    if (digit) {
                        idend = q;
                        break;
                    }
                    if (q - wstart > 8)
                        break; /* a word of text first: not an identifier */
                    wstart = q + 1;
                    continue;
                }
                if (is_digit(scratch[q]))
                    digit = true;
            }
            size_t nsp = 0;
            for (size_t t = 0; t < idend; t++)
                if (scratch[t] != ' ')
                    nsp++;
            if (nsp < 6)
                idend = 0;
        }
        static const char *const CUT[] = {" határozat",   " végzés",     " közlemény",
                                          " nyilatkozat", " jogegységi", " (egységes"};
        size_t cut = idend ? idend : sw;
        for (size_t q = 0; q < sw && !idend; q++) {
            for (size_t c = 0; c < sizeof CUT / sizeof CUT[0]; c++)
                if (starts(scratch + q, sw - q, CUT[c]) && q < cut)
                    cut = q;
            if (cut < sw)
                break;
        }
        if (!idend && cut >= strlen(" számú") && cut <= sw && cut > 6 &&
            !memcmp(scratch + cut - strlen(" számú"), " számú", strlen(" számú")))
            cut -= strlen(" számú");
        char tok[256];
        size_t tl = 0, chars = 0;
        for (size_t q = 0; q < cut && chars < 40 && tl + 4 < sizeof tok;) {
            unsigned char c = (unsigned char)scratch[q];
            size_t cl = c < 0x80 ? 1 : cik_utf8_valid((const unsigned char *)scratch + q, cut - q);
            if (!cl)
                cl = 1;
            if (c != ' ') {
                memcpy(tok + tl, scratch + q, cl);
                tl += cl;
                chars++;
            }
            q += cl;
        }
        size_t hit = SIZE_MAX;
        if (chars >= 4) {
            for (size_t i = body; i < g.nl && hit == SIZE_MAX; i++) {
                if (g.L[i].furn || !g.L[i].nlen || is_part(NS(&g, i), g.L[i].nlen))
                    continue;
                uint32_t pn = g.pageno[g.L[i].page];
                if (e->page && pn && pn != e->page)
                    continue;
                bool taken = false;
                for (size_t t = 0; t < nh; t++)
                    if (H[t].line <= i && i <= H[t].last &&
                        (H[t].kind == H_OTHER || H[t].status == S_ESTABLISHED))
                        taken = true;
                if (taken)
                    continue;
                const char *s = NS(&g, i);
                size_t n = g.L[i].nlen, m = 0;
                char tight[1024];
                for (size_t q = 0; q < n && m < sizeof tight; q++)
                    if (s[q] != ' ')
                        tight[m++] = s[q];
                bool match = false;
                for (size_t q = 0; q + tl <= m && !match; q++)
                    if (!memcmp(tight + q, tok, tl))
                        match = true;
                if (!match)
                    continue;
                /* the caption of the preceding instrument's own annex is that instrument's
                 * text, not a heading: "1/2020." matched "1. melléklet az 1/2020. (X. 8.)
                 * PTNM rendelethez" (2020-221), and the annex became an other region */
                bool own;
                st = own_annex_caption(&g, H, nh, i, &own);
                if (st != CIK_OK)
                    goto fail;
                if (!own)
                    hit = i;
            }
        }
        if (hit == SIZE_MAX) {
            e->unlocated = true;
            continue;
        }
        GROW(a, H, nh, caph, head_t, fail);
        head_t *h = &H[nh++];
        memset(h, 0, sizeof *h);
        h->kind = H_OTHER;
        h->line = h->last = hit;
        h->status = S_OTHER;
        e->located = true;
        if (e->has_desig) {
            set_key(h->key, e->key);
            e->used = true;
        }
    }

    /* 5. regions */
    size_t missing = 0;
    for (size_t j = 0; j < ne; j++)
        if (!E[j].orphan && ((E[j].has_desig && !E[j].used) || E[j].unlocated))
            missing++;

    for (size_t k = 0; k < nh; k++) {
        head_t *h = &H[k];
        bound_t b = {h->line, k, 0, NULL, 0, 0};
        switch (h->kind) {
        case H_PART:
            b.cls = ING_PART;
            break;
        case H_EDITORIAL:
            b.cls = ING_EDITORIAL;
            break;
        case H_OTHER:
            b.cls = ING_OTHER;
            b.key = h->key;
            break;
        default:
            if (h->status == S_ESTABLISHED) {
                b.cls = ING_INSTRUMENT;
                b.evidence = ING_EV_CONTENTS | ING_EV_HEADING | (h->pageok ? ING_EV_PAGE : 0) |
                             (h->sig ? ING_EV_SIGNATURE : 0) | (h->num ? ING_EV_NUMBERING : 0);
            } else if (h->status == S_AMBIGUOUS) {
                b.cls = ING_UNRESOLVED;
                b.why = ING_WHY_AMBIGUOUS;
            } else if (h->status == S_UNSUPPORTED) {
                b.cls = ING_UNRESOLVED;
                b.why = ING_WHY_NO_STRUCTURE;
            } else if (h->status == S_NO_ENTRY) {
                b.cls = ING_UNRESOLVED;
                b.why = ING_WHY_NO_ENTRY;
            } else {
                continue; /* not a heading */
            }
            b.key = h->key;
        }
        GROW(a, B, nb, capb, bound_t, fail);
        B[nb++] = b;
    }
    if (nb) /* qsort's base must not be null, even for no elements */
        qsort(B, nb, sizeof *B, cmp_bound);

#define ADD_REGION(s_, e_, c_, k_, ev_, why_)                                                      \
    do {                                                                                           \
        GROW(a, R, nr, capr, ing_region, fail);                                                    \
        ing_region *r_ = &R[nr++];                                                                 \
        memset(r_, 0, sizeof *r_);                                                                 \
        r_->start = (s_);                                                                          \
        r_->end = (e_);                                                                            \
        r_->cls = (c_);                                                                            \
        if (k_)                                                                                    \
            set_key(r_->key, (k_));                                                                \
        r_->evidence = (ev_);                                                                      \
        r_->why = (why_);                                                                          \
    } while (0)

    if (toc >= g.nl || body >= g.nl) {
        /* no contents, or no part heading after it: nothing can be established */
        size_t s0 = 0;
        if (toc < g.nl && toc > 0) {
            ADD_REGION(0, g.L[toc].start, ING_FURNITURE, NULL, 0, 0);
            s0 = g.L[toc].start;
        }
        if (s0 < length || nr == 0)
            ADD_REGION(s0, length, ING_UNRESOLVED, NULL, 0, ING_WHY_NO_CONTENTS);
    } else {
        if (toc > 0)
            ADD_REGION(0, g.L[toc].start, ING_FURNITURE, NULL, 0, 0);
        ADD_REGION(g.L[toc].start, g.L[body].start, ING_CONTENTS, NULL, 0, 0);
        size_t first = nb ? B[0].line : g.nl;
        if (first != body) {
            bool content = false;
            for (size_t i = body; i < first; i++)
                if (!g.L[i].furn && g.L[i].nlen)
                    content = true;
            ADD_REGION(g.L[body].start, first < g.nl ? g.L[first].start : length,
                       content ? ING_UNRESOLVED : ING_FURNITURE, NULL, 0,
                       content ? ING_WHY_UNCLASSIFIED : 0);
        }
        for (size_t k = 0; k < nb; k++) {
            size_t next = k + 1 < nb ? B[k + 1].line : g.nl;
            size_t e = next < g.nl ? g.L[next].start : length;
            uint32_t cls = B[k].cls, why = B[k].why;
            if (cls == ING_EDITORIAL) {
                /* the imprint and nothing else: content after its last line is unaccounted for */
                size_t last = B[k].line;
                for (size_t t = 0; t < nh; t++)
                    if (H[t].kind == H_EDITORIAL && H[t].line == B[k].line)
                        last = H[t].last;
                for (size_t i = last + 1; i < next; i++)
                    if (!g.L[i].furn && g.L[i].nlen) {
                        cls = ING_UNRESOLVED;
                        why = ING_WHY_UNCLASSIFIED;
                        break;
                    }
            }
            if (cls == ING_PART) {
                size_t content = 0;
                for (size_t i = B[k].line; i < next; i++)
                    if (!g.L[i].furn && g.L[i].nlen)
                        content++;
                if (content > 3) {
                    cls = ING_UNRESOLVED;
                    why = ING_WHY_UNCLASSIFIED;
                }
            }
            ADD_REGION(g.L[B[k].line].start, e, cls, B[k].key, B[k].evidence, why);
        }
        /* entries without a heading: every instrument, other or part region on their page */
        for (size_t j = 0; j < ne; j++) {
            entry_t *en = &E[j];
            if (en->orphan || !((en->has_desig && !en->used) || en->unlocated))
                continue;
            for (size_t r = 0; r < nr; r++) {
                ing_region *rg = &R[r];
                if (rg->cls != ING_INSTRUMENT && rg->cls != ING_OTHER && rg->cls != ING_PART)
                    continue;
                uint32_t a0 = 0, a1 = 0;
                size_t l0 = line_at(&g, rg->start);
                size_t l1 = line_at(&g, rg->end > rg->start ? rg->end - 1 : rg->start);
                for (size_t pg = g.L[l0].page; pg <= g.L[l1].page; pg++) {
                    uint32_t v = g.pageno[pg];
                    if (!v)
                        continue;
                    if (!a0 || v < a0)
                        a0 = v;
                    if (v > a1)
                        a1 = v;
                }
                /* the ends' estimated pages widen the range where a page lacks its number */
                uint32_t e0 = page_of_line(&g, l0), e1 = page_of_line(&g, l1);
                if (e0 && (!a0 || e0 < a0))
                    a0 = e0;
                if (e1 && e1 > a1)
                    a1 = e1;
                bool unknown = !en->page || !a0 || !a1;
                if (unknown || (a0 <= en->page && en->page <= a1)) {
                    if (rg->cls != ING_PART || !en->page) {
                        rg->cls = ING_UNRESOLVED;
                        rg->why |= ING_WHY_NO_HEADING;
                    }
                }
            }
        }
        /* and by contents order: the missing instrument lies after the heading of the
         * entry before it and before the heading of the entry after it */
        for (size_t j = 0; j < ne; j++) {
            entry_t *en = &E[j];
            if (en->orphan || !((en->has_desig && !en->used) || en->unlocated))
                continue;
            size_t lo = 0, hi = length;
            for (size_t k = j; k > 0; k--) {
                entry_t *pe = &E[k - 1];
                if (pe->orphan || !pe->used || !pe->has_desig)
                    continue;
                for (size_t r = 0; r < nr; r++)
                    if (!strcmp(R[r].key, pe->key)) {
                        lo = R[r].start;
                        break;
                    }
                break;
            }
            for (size_t k = j + 1; k < ne; k++) {
                entry_t *nx = &E[k];
                if (nx->orphan || !nx->used || !nx->has_desig)
                    continue;
                for (size_t r = 0; r < nr; r++)
                    if (!strcmp(R[r].key, nx->key)) {
                        hi = R[r].start;
                        break;
                    }
                break;
            }
            for (size_t r = 0; r < nr; r++) {
                ing_region *rg = &R[r];
                if ((rg->cls == ING_INSTRUMENT || rg->cls == ING_OTHER) && rg->start >= lo &&
                    rg->start < hi) {
                    rg->cls = ING_UNRESOLVED;
                    rg->why |= ING_WHY_NO_HEADING;
                }
            }
        }
        /* annex captions naming another instrument of this issue */
        for (size_t r = 0; r < nr; r++) {
            ing_region *rg = &R[r];
            if (rg->cls != ING_INSTRUMENT)
                continue;
            for (size_t i = line_at(&g, rg->start); i < g.nl && g.L[i].start < rg->end; i++) {
                char k2[ING_KEY_MAX];
                bool named;
                st = annex_caption(&g, i, k2, &named);
                if (st != CIK_OK)
                    goto fail;
                if (!named || !strcmp(k2, rg->key))
                    continue;
                for (size_t r2 = 0; r2 < nr; r2++)
                    if (r2 != r && !strcmp(R[r2].key, k2)) {
                        rg->cls = ING_UNRESOLVED;
                        rg->why |= ING_WHY_ANNEX;
                        break;
                    }
                if (rg->cls != ING_INSTRUMENT)
                    break;
            }
        }
    }
#undef ADD_REGION

    /* 6. conservation */
    {
        size_t pos = 0;
        for (size_t r = 0; r < nr; r++) {
            if (R[r].start != pos || R[r].end < R[r].start) {
                st = cik_fail(CIK_ERROR_INTERNAL, "cik_ing_verify: regions do not tile the text");
                goto fail;
            }
            pos = R[r].end;
            R[r].page = nr && g.nl ? page_of_line(&g, line_at(&g, R[r].start)) : 0;
        }
        if (pos != length) {
            st = cik_fail(CIK_ERROR_INTERNAL, "cik_ing_verify: regions do not cover the text");
            goto fail;
        }
    }

    P = cik_calloc(a, 1, sizeof *P);
    if (P)
        P->alloc = *a;
    if (!P)
        goto fail;
    P->regions = R;
    P->count = nr;
    R = NULL;
    P->entries = 0;
    for (size_t j = 0; j < ne; j++)
        if (!E[j].orphan)
            P->entries++;
    P->keyed = entries_keyed;
    P->missing = missing;
    if (P->entries) {
        P->entry = cik_calloc(a, P->entries, sizeof *P->entry);
        if (!P->entry)
            goto fail;
        size_t m = 0;
        for (size_t j = 0; j < ne && m < P->entries; j++) {
            entry_t *en = &E[j];
            if (en->orphan)
                continue;
            cik_ing_entry *o = &P->entry[m++];
            o->start = g.L[en->first].start;
            o->end = g.L[en->last].end;
            o->page = en->page;
            o->status = ((en->has_desig && !en->used) || en->unlocated) ? ING_ENTRY_MISSING
                        : en->located                                   ? ING_ENTRY_LOCATED
                                                                        : ING_ENTRY_MATCHED;
            if (en->has_desig) {
                set_key(o->key, en->key);
            } else {
                char *k = o->key;
                size_t w2 = 2, i0 = en->first;
                k[0] = 'T';
                k[1] = ':';
                const char *t = NS(&g, i0);
                size_t tn = g.L[i0].nlen;
                while (tn) {
                    size_t cl = cik_utf8_valid((const unsigned char *)t, tn);
                    if (!cl || w2 + cl >= 60)
                        break;
                    memcpy(k + w2, t, cl);
                    w2 += cl;
                    t += cl;
                    tn -= cl;
                }
                k[w2] = 0;
            }
        }
    }
    for (size_t r = 0; r < P->count; r++)
        if (P->regions[r].cls == ING_INSTRUMENT)
            P->established++;
    if (g.year) {
        char *d = P->date;
        d[0] = (char)('0' + g.year / 1000);
        d[1] = (char)('0' + g.year / 100 % 10);
        d[2] = (char)('0' + g.year / 10 % 10);
        d[3] = (char)('0' + g.year % 10);
        d[4] = '-';
        d[5] = (char)('0' + g.month / 10);
        d[6] = (char)('0' + g.month % 10);
        d[7] = '-';
        d[8] = (char)('0' + g.day / 10);
        d[9] = (char)('0' + g.day % 10);
        d[10] = 0;
    }
    digest_hex(text, length, P->text_digest);
    {
        cik_sha256 s;
        uint8_t d[32];
        cik_sha256_init(&s);
        cik_sha256_update(&s, CIK_ING_VERSION "\n", strlen(CIK_ING_VERSION) + 1);
        cik_sha256_update(&s, P->text_digest, strlen(P->text_digest));
        cik_sha256_update(&s, "\n", 1);
        for (size_t r = 0; r < P->count; r++) {
            const ing_region *rg = &P->regions[r];
            put_size(&s, rg->start);
            cik_sha256_update(&s, " ", 1);
            put_size(&s, rg->end);
            cik_sha256_update(&s, " ", 1);
            put_size(&s, rg->cls);
            cik_sha256_update(&s, " ", 1);
            cik_sha256_update(&s, rg->key[0] ? rg->key : "-", rg->key[0] ? strlen(rg->key) : 1);
            cik_sha256_update(&s, " ", 1);
            put_size(&s, rg->evidence);
            cik_sha256_update(&s, " ", 1);
            put_size(&s, rg->why);
            cik_sha256_update(&s, "\n", 1);
        }
        cik_sha256_final(&s, d);
        memcpy(P->digest, "sha256:", 7);
        cik_sha256_hex(d, P->digest + 7);
    }
    /* the regions in the public layout */
    P->pub = cik_calloc(a, P->count ? P->count : 1, sizeof *P->pub);
    if (!P->pub)
        goto fail;
    for (size_t r = 0; r < P->count; r++) {
        const ing_region *rg = &P->regions[r];
        P->pub[r] = (cik_ing_region){sizeof(cik_ing_region), rg->start, rg->end,  rg->cls,
                                     rg->evidence,           rg->why,   rg->page, rg->key};
    }
    *out = P;
    P = NULL;
    st = CIK_OK;
fail:
    if (st == CIK_ERROR_OUT_OF_MEMORY)
        st = cik_fail(CIK_ERROR_OUT_OF_MEMORY, "cik_ing_verify: out of memory");
    cik_free(a, g.L);
    cik_free(a, g.arena);
    cik_free(a, g.pageno);
    cik_free(a, scratch);
    cik_free(a, bare);
    cik_free(a, E);
    cik_free(a, H);
    cik_free(a, B);
    cik_free(a, R);
    if (P) {
        cik_free(a, P->regions);
        cik_free(a, P->entry);
        cik_free(a, P->pub);
        cik_free(a, P);
    }
    return st;
}

/* ---- the public surface (include/cik.h, API version 2) ------------------------------------ */

/* the internal and public values agree (compared as integers: distinct enumerations) */
_Static_assert((int)ING_INSTRUMENT == (int)CIK_REGION_INSTRUMENT &&
                   (int)ING_UNRESOLVED == (int)CIK_REGION_UNRESOLVED &&
                   (int)ING_OTHER == (int)CIK_REGION_OTHER &&
                   (int)ING_EDITORIAL == (int)CIK_REGION_EDITORIAL,
               "region classes");
_Static_assert((int)ING_EV_NUMBERING == (int)CIK_EVIDENCE_NUMBERING &&
                   (int)ING_WHY_NO_CONTENTS == (int)CIK_UNRESOLVED_NO_CONTENTS &&
                   (int)ING_WHY_UNCLASSIFIED == (int)CIK_UNRESOLVED_UNCLASSIFIED,
               "evidence and unresolved bits");

cik_status cik_ing_verify(const cik_context *context, const char *text, size_t length,
                          cik_ing_partition **out) {
    return cik_ing_partition_build(context, text, length, 0, out);
}

void cik_ing_free(cik_ing_partition *partition) {
    if (!partition)
        return;
    cik_alloc a = partition->alloc;
    cik_free(&a, partition->regions);
    cik_free(&a, partition->entry);
    cik_free(&a, partition->pub);
    cik_free(&a, partition);
}

size_t cik_ing_region_count(const cik_ing_partition *partition) {
    return partition ? partition->count : 0;
}

const cik_ing_region *cik_ing_region_get(const cik_ing_partition *partition, size_t i) {
    return partition && i < partition->count ? &partition->pub[i] : NULL;
}

const char *cik_ing_digest(const cik_ing_partition *partition) {
    return partition ? partition->digest : "";
}

const char *cik_ing_text_digest(const cik_ing_partition *partition) {
    return partition ? partition->text_digest : "";
}

const char *cik_ing_date(const cik_ing_partition *partition) {
    return partition ? partition->date : "";
}

const char *cik_ing_class_string(cik_region_class cls) {
    switch (cls) {
    case ING_INSTRUMENT:
        return "instrument";
    case ING_CONTENTS:
        return "contents";
    case ING_PART:
        return "part";
    case ING_FURNITURE:
        return "furniture";
    case ING_EDITORIAL:
        return "editorial";
    case ING_OTHER:
        return "other";
    case ING_UNRESOLVED:
        return "unresolved";
    default:
        return "?";
    }
}
