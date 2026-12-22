/*
 * Addresses, labels and the structural splitter of the reconstruction engine (apply.h).
 *
 * The splitter reads a unit's text (its own label first) into its own text and its children
 * at the next levels, recursively, and accounts for every byte: the pieces' own texts, closing
 * texts, titles and the named non-normative matter tile the input exactly. It finds a child's
 * label where a unit may start (at a line start in a multi-line text; after white space in a
 * single-line payload; never inside „…” quotes), in sequence ((1) (2) (2a) (3); a) b) c) or
 * a) b) c) cs) d); aa) ab); 1. 2. 3.), and not where the label is a reference ("a (2)
 * bekezdés", "a) és b) pontja"). It refuses rather than guesses: a second place where a
 * child of the same kind could start inside a child is AP_SPLIT_AMBIGUOUS.
 *
 * Ownership of a list's end (notes of 2026-12-18): words after the first line of a list's last
 * descendant (one-line texts: after its first word) may be its own words or closing words
 * ("záró szövegrész") of a unit above it. Every such chain gets an established owner or the
 * set of its possible owners (own_pass, ap_frag); the engine keeps every possible owner's own
 * text undetermined (cik_ap_state_own, the payload's own).
 *
 * A payload's top-level unit starts are found by cik_ap_payload_bounds: a label of the targets'
 * kind is a unit start only on the evidence (position, not a reference by the words before and
 * after it, the next expected label), and two readings are refused, never chosen (apply.h).
 * Each unit so found is then split by cik_ap_split, so its list ends get the ownership above.
 *
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <string.h>

#include "apply.h"

/* ---- addresses and labels ---------------------------------------------------------------- */

static bool is_digit(char c) {
    return c >= '0' && c <= '9';
}

static bool is_lower(char c) {
    return c >= 'a' && c <= 'z';
}

static bool is_upper_ascii(char c) {
    return c >= 'A' && c <= 'Z';
}

static bool set_label(ap_step *s, uint8_t kind, const char *p, size_t n) {
    if (n == 0 || n >= AP_LABEL_MAX)
        return false;
    memset(s, 0, sizeof *s);
    s->kind = kind;
    memcpy(s->label, p, n);
    return true;
}

static bool starts(const char *s, size_t n, const char *w) {
    size_t k = strlen(w);
    return n >= k && memcmp(s, w, k) == 0;
}

bool cik_ap_addr_parse(const char *s, size_t n, ap_addr *out) {
    memset(out, 0, sizeof *out);
    if (!s)
        return n == 0;
    size_t i = 0;
    while (i < n) {
        while (i < n && s[i] == ' ')
            i++;
        if (i >= n)
            break;
        if (out->n >= AP_DEPTH_MAX)
            goto bad;
        size_t t = i;
        while (t < n && s[t] != ' ')
            t++;
        const char *w = s + i;
        size_t wn = t - i;
        ap_step *st = &out->s[out->n];

        static const struct {
            const char *p;
            uint8_t k;
        } cont[] = {{"alcím:", AP_K_SUBTITLE},
                    {"alcim:", AP_K_SUBTITLE},
                    {"fejezet:", AP_K_CHAPTER},
                    {"rész:", AP_K_PART},
                    {"resz:", AP_K_PART}};

        bool done = false;
        for (size_t c = 0; c < sizeof cont / sizeof cont[0] && !done; c++) {
            size_t pl = strlen(cont[c].p);
            if (starts(w, wn, cont[c].p)) {
                if (out->n != 0 || !set_label(st, cont[c].k, w + pl, wn - pl))
                    goto bad;
                done = true;
            }
        }
        if (!done) {
            if (out->n && out->s[0].kind != AP_K_SECTION)
                goto bad;
            if (wn == 2 && (unsigned char)w[0] == 0xC2 && (unsigned char)w[1] == 0xA7) { /* § */
                if (out->n != 0)
                    goto bad;
                i = t;
                while (i < n && s[i] == ' ')
                    i++;
                t = i;
                while (t < n && s[t] != ' ')
                    t++;
                if (!set_label(st, AP_K_SECTION, s + i, t - i))
                    goto bad;
            } else if (wn >= 3 && w[0] == '(' && w[wn - 1] == ')') {
                if (out->n != 1 || out->s[0].kind != AP_K_SECTION)
                    goto bad;
                if (!set_label(st, AP_K_PARAGRAPH, w + 1, wn - 2))
                    goto bad;
            } else if (wn >= 2 && (w[wn - 1] == ')' || w[wn - 1] == '.')) {
                if (out->n == 0)
                    goto bad;
                uint8_t prev = out->s[out->n - 1].kind;
                uint8_t k = prev == AP_K_POINT ? AP_K_SUBPOINT : AP_K_POINT;
                if (prev == AP_K_SUBPOINT)
                    goto bad;
                if (!set_label(st, k, w, wn - 1))
                    goto bad;
            } else
                goto bad;
        }
        out->n++;
        i = t;
    }
    return true;
bad:
    memset(out, 0, sizeof *out);
    return false;
}

static bool all_digits(const char *s) {
    if (!*s)
        return false;
    for (; *s; s++)
        if (!is_digit(*s))
            return false;
    return true;
}

size_t cik_ap_addr_format(const ap_addr *a, char *buf, size_t cap) {
    if (!buf || cap == 0)
        return 0;
    size_t len = 0;
    buf[0] = '\0';
    for (uint8_t j = 0; j < a->n; j++) {
        const ap_step *s = &a->s[j];
        const char *pre = "", *post = "";
        switch (s->kind) {
        case AP_K_PART:
            pre = "rész:";
            break;
        case AP_K_CHAPTER:
            pre = "fejezet:";
            break;
        case AP_K_SUBTITLE:
            pre = "alcím:";
            break;
        case AP_K_SECTION:
            pre = "\xC2\xA7 ";
            break;
        case AP_K_PARAGRAPH:
            pre = "(";
            post = ")";
            break;
        default:
            post = all_digits(s->label) ? "." : ")";
            break;
        }
        size_t need = (j ? 1 : 0) + strlen(pre) + strlen(s->label) + strlen(post);
        if (len + need + 1 > cap) {
            buf[0] = '\0';
            return 0;
        }
        if (j)
            buf[len++] = ' ';
        memcpy(buf + len, pre, strlen(pre));
        len += strlen(pre);
        memcpy(buf + len, s->label, strlen(s->label));
        len += strlen(s->label);
        memcpy(buf + len, post, strlen(post));
        len += strlen(post);
    }
    buf[len] = '\0';
    return len;
}

bool cik_ap_addr_eq(const ap_addr *a, const ap_addr *b) {
    if (a->n != b->n)
        return false;
    for (uint8_t j = 0; j < a->n; j++)
        if (a->s[j].kind != b->s[j].kind || strcmp(a->s[j].label, b->s[j].label) != 0)
            return false;
    return true;
}

bool cik_ap_prefix(const ap_addr *p, const ap_addr *a) {
    if (p->n > a->n)
        return false;
    for (uint8_t j = 0; j < p->n; j++)
        if (p->s[j].kind != a->s[j].kind || strcmp(p->s[j].label, a->s[j].label) != 0)
            return false;
    return true;
}

int cik_ap_label_cmp(const char *a, const char *b) {
    bool da = is_digit(a[0]), db = is_digit(b[0]);
    if (da != db)
        return da ? -1 : 1;
    if (da) {
        unsigned long va = 0, vb = 0;
        while (is_digit(*a) && va < 100000000ul)
            va = va * 10 + (unsigned long)(*a++ - '0');
        while (is_digit(*b) && vb < 100000000ul)
            vb = vb * 10 + (unsigned long)(*b++ - '0');
        if (va != vb)
            return va < vb ? -1 : 1;
    }
    int c = strcmp(a, b);
    return c < 0 ? -1 : c > 0 ? 1 : 0;
}

/* ---- reading labels ---------------------------------------------------------------------- */

static bool is_ws(char c) {
    return c == ' ' || c == '\n' || c == '\t' || c == '\r' || c == '\f';
}

/* Upper-case first letter (ASCII, or Á É Í Ó Ö Ő Ú Ü Ű in UTF-8). */
static bool upper_at(const char *t, size_t n, size_t p) {
    if (p >= n)
        return false;
    if (is_upper_ascii(t[p]))
        return true;
    if (p + 1 < n) {
        unsigned char c0 = (unsigned char)t[p], c1 = (unsigned char)t[p + 1];
        if (c0 == 0xC3 && (c1 == 0x81 || c1 == 0x89 || c1 == 0x8D || c1 == 0x93 || c1 == 0x96 ||
                           c1 == 0x9A || c1 == 0x9C))
            return true;
        if (c0 == 0xC5 && (c1 == 0x90 || c1 == 0xB0))
            return true;
    }
    return false;
}

/* "N. §" or "N/A. §" at p: the label's bytes [p, *le) and the token's end *te (after "§"). */
static bool section_at(const char *t, size_t n, size_t p, size_t *le, size_t *te) {
    size_t q = p;
    while (q < n && is_digit(t[q]))
        q++;
    if (q == p || q - p > 5)
        return false;
    if (q + 1 < n && t[q] == '/' && is_upper_ascii(t[q + 1])) {
        q += 2;
        if (q < n && is_upper_ascii(t[q]))
            q++;
    }
    *le = q;
    if (q + 4 > n || t[q] != '.' || t[q + 1] != ' ' || (unsigned char)t[q + 2] != 0xC2 ||
        (unsigned char)t[q + 3] != 0xA7)
        return false;
    q += 4;
    if (q < n && !is_ws(t[q]))
        return false; /* "5. §-a" */
    *te = q;
    return true;
}

/* "(N)" or "(Na)" */
static bool paragraph_at(const char *t, size_t n, size_t p, size_t *lb, size_t *le, size_t *te) {
    if (p >= n || t[p] != '(')
        return false;
    size_t q = p + 1;
    while (q < n && is_digit(t[q]))
        q++;
    if (q == p + 1 || q - p > 5)
        return false;
    size_t s = q;
    while (q < n && is_lower(t[q]) && q - s < 2)
        q++;
    if (q >= n || t[q] != ')')
        return false;
    *lb = p + 1;
    *le = q;
    *te = q + 1;
    return *te >= n || is_ws(t[*te]);
}

/* "a)" .. "zs)" (letters) or "N." (a numbered point) */
static bool point_at(const char *t, size_t n, size_t p, bool numbered, size_t *lb, size_t *le,
                     size_t *te) {
    size_t q = p;
    if (numbered) {
        while (q < n && is_digit(t[q]))
            q++;
        if (q == p || q - p > 3 || q >= n || t[q] != '.')
            return false;
        *lb = p;
        *le = q;
        *te = q + 1;
        if (*te < n && !is_ws(t[*te]))
            return false;
        /* "3. §" is a section; "2012. évi" a year */
        size_t r = *te;
        while (r < n && t[r] == ' ')
            r++;
        if (r + 1 < n && (unsigned char)t[r] == 0xC2 && (unsigned char)t[r + 1] == 0xA7)
            return false;
        return true;
    }
    if (p > 0 && (is_lower(t[p - 1]) || is_upper_ascii(t[p - 1]) || is_digit(t[p - 1])))
        return false;
    while (q < n && is_lower(t[q]) && q - p < 4)
        q++;
    if (q == p || q >= n || t[q] != ')')
        return false;
    *lb = p;
    *le = q;
    *te = q + 1;
    return *te >= n || is_ws(t[*te]);
}

static const char *const ref_words[] = {"pont",        "alpont",  "bekezd", "\xC2\xA7",
                                        "fejezet",     "cikk",    "mell",   "alc",
                                        "r\xC3\xA9sz", "szakasz", "francia"};

/* Split correction (A3 Phase 2.2, enumeration): a reference word that is only the first member
 * of a compound is not a reference. "részmunkaidő" (part-time work) begins with "rész" (a Part
 * of an act), but a list item "b) részmunkaidő." refers to nothing: a Part is never designated
 * by a point label. Only this compound is excluded; every other continuation of "rész" stays a
 * reference. */
static bool compound_after(const char *t, size_t n, size_t q, const char *w) {
    return !strcmp(w, "r\xC3\xA9sz") && starts(t + q, n - q, "r\xC3\xA9szmunk");
}

static const char *const joiners[] = {"\xC3\xA9s ", "vagy ",        "illetve ", "valamint ",
                                      ", ",         "\xE2\x80\x93", "-",        "\xE2\x80\x94"};

/* After a label token ending at q: does the text go on as a reference ("(2) bekezdés",
 * "a) és b) pontja", "a)–c) pontjában")? */
static bool reference_after(const char *t, size_t n, size_t q, uint8_t kind, bool numbered) {
    bool joined = false; /* a label continues a reference only after a joiner */
    for (int guard = 0; guard < 16; guard++) {
        while (q < n && is_ws(t[q]))
            q++;
        if (q >= n)
            return false;
        bool moved = false;
        for (size_t j = 0; j < sizeof joiners / sizeof joiners[0]; j++)
            if (starts(t + q, n - q, joiners[j])) {
                q += strlen(joiners[j]);
                moved = true;
                break;
            }
        if (moved) {
            joined = true;
            continue;
        }
        size_t lb, le, te;
        if (joined && ((kind == AP_K_PARAGRAPH && paragraph_at(t, n, q, &lb, &le, &te)) ||
                       ((kind == AP_K_POINT || kind == AP_K_SUBPOINT) &&
                        point_at(t, n, q, numbered, &lb, &le, &te)))) {
            q = te;
            joined = false;
            continue;
        }
        for (size_t j = 0; j < sizeof ref_words / sizeof ref_words[0]; j++)
            if (starts(t + q, n - q, ref_words[j]) && !compound_after(t, n, q, ref_words[j]))
                return true;
        return false;
    }
    return false;
}

/* The word before p, white space skipped: [*wb, *we), false when none. */
static bool word_before(const char *t, size_t p, size_t *wb, size_t *we) {
    size_t q = p;
    while (q > 0 && is_ws(t[q - 1]))
        q--;
    if (q == 0)
        return false;
    size_t b = q;
    while (b > 0 && !is_ws(t[b - 1]))
        b--;
    *wb = b;
    *we = q;
    return true;
}

static bool word_is(const char *t, size_t b, size_t e, const char *w) {
    size_t l = strlen(w);
    if (e - b != l)
        return false;
    /* the first letter in either case ("A (3) bekezdés" at a sentence start) */
    if (l && t[b] != w[0] && !(is_upper_ascii(t[b]) && t[b] - 'A' + 'a' == w[0]))
        return false;
    return l < 2 || memcmp(t + b + 1, w + 1, l - 1) == 0;
}

/* Before a label at p: does the preceding word make it a reference? An article ("a (4)
 * bekezdés", "az a) pont", "e (2) bekezdés"), a section sign ("61. § (2)"); for paragraphs
 * and sections also a conjunction, a dash or "szerinti" ("(2) és (4) bekezdése", "(2)–(4)"),
 * which a point may follow ("…, és d) …"); for points a paragraph reference ("(1) bekezdés
 * l) pontja"). */
static bool reference_before(const char *t, size_t p, uint8_t kind) {
    size_t b, e;
    if (!word_before(t, p, &b, &e))
        return false;
    static const char *const articles[] = {"a", "az", "e", "\xC2\xA7"};
    static const char *const joins[] = {"\xC3\xA9s", "vagy",         "illetve",
                                        "valamint",  "szerinti",     "\xE2\x80\x93",
                                        "-",         "\xE2\x80\x94", "ill."};
    for (size_t j = 0; j < sizeof articles / sizeof articles[0]; j++)
        if (word_is(t, b, e, articles[j]))
            return true;
    if (kind == AP_K_PARAGRAPH || kind == AP_K_SECTION) {
        for (size_t j = 0; j < sizeof joins / sizeof joins[0]; j++)
            if (word_is(t, b, e, joins[j]))
                return true;
    } else if (e - b >= 6 && !memcmp(t + b, "bekezd", 6))
        return true;
    return false;
}

/* Lower-case first letter (ASCII, or á é í ó ö ő ú ü ű in UTF-8). */
static bool lower_at(const char *t, size_t n, size_t p) {
    if (p >= n)
        return false;
    if (is_lower(t[p]))
        return true;
    if (p + 1 < n) {
        unsigned char c0 = (unsigned char)t[p], c1 = (unsigned char)t[p + 1];
        if (c0 == 0xC3 && (c1 == 0xA1 || c1 == 0xA9 || c1 == 0xAD || c1 == 0xB3 || c1 == 0xB6 ||
                           c1 == 0xBA || c1 == 0xBC))
            return true;
        if (c0 == 0xC5 && (c1 == 0x91 || c1 == 0xB1))
            return true;
    }
    return false;
}

/* After a paragraph's or section's label token ending at q: do the words go on in lower case
 * ("(4) bekezdésben", "53. § szerinti", "148. § (1) bekezdés a) pont")? A paragraph's and a
 * section's own words start in upper case (a section's after its first paragraph's label);
 * points start in lower case, so this test is not theirs. */
static bool lower_after(const char *t, size_t n, size_t q, uint8_t kind) {
    if (kind != AP_K_PARAGRAPH && kind != AP_K_SECTION)
        return false;
    for (int guard = 0; guard < 16; guard++) {
        while (q < n && is_ws(t[q]))
            q++;
        bool moved = false;
        if (kind == AP_K_SECTION && q < n && t[q] == '(') {
            /* "196. § (1) …", "69. § (1)–(2) bekezdés": the paragraph's words decide */
            size_t r = q + 1;
            while (r < n && r - q < 6 && (is_digit(t[r]) || is_lower(t[r])))
                r++;
            if (r > q + 1 && r < n && is_digit(t[q + 1]) && t[r] == ')') {
                q = r + 1;
                moved = true;
            }
        }
        if (!moved)
            for (size_t j = 0; j < sizeof joiners / sizeof joiners[0]; j++)
                if (kind == AP_K_SECTION && starts(t + q, n - q, joiners[j])) {
                    q += strlen(joiners[j]);
                    moved = true;
                    break;
                }
        if (!moved)
            return lower_at(t, n, q);
    }
    return false;
}

/* Structural evidence before a label at p: the text before it ends a sentence or a clause
 * (":" or ";", or "." not after a number or a short capitalised word, an abbreviation:
 * "[Btk.", "Kszvmtv.", "2013."), or there is none. */
static bool unit_end_before(const char *t, size_t p) {
    size_t q = p;
    while (q > 0 && is_ws(t[q - 1]))
        q--;
    if (q == 0 || t[q - 1] == ':' || t[q - 1] == ';')
        return true;
    if (t[q - 1] != '.')
        return false;
    size_t b, e;
    if (!word_before(t, q, &b, &e) || e - b < 2)
        return true;
    while (b < e && (t[b] == '[' || t[b] == '('))
        b++;
    if (b < e && is_digit(t[b]))
        return false; /* a number or an ordinal */
    return !(upper_at(t, e, b) && e - b <= 12);
}

size_t cik_ap_leading_label(uint8_t kind, const char *t, size_t n, char *label, size_t *used) {
    size_t p = 0, lb = 0, le = 0, te = 0;
    while (p < n && is_ws(t[p]))
        p++;
    bool ok = false;
    switch (kind) {
    case AP_K_SECTION:
        ok = section_at(t, n, p, &le, &te);
        lb = p;
        break;
    case AP_K_PARAGRAPH:
        ok = paragraph_at(t, n, p, &lb, &le, &te);
        break;
    case AP_K_POINT:
    case AP_K_SUBPOINT:
        ok = point_at(t, n, p, false, &lb, &le, &te) || point_at(t, n, p, true, &lb, &le, &te);
        break;
    case AP_K_SUBTITLE: {
        size_t q = p;
        while (q < n && is_digit(t[q]))
            q++;
        if (q > p && q + 1 < n && t[q] == '/' && is_upper_ascii(t[q + 1]))
            q += 2;
        ok = q > p && q < n && t[q] == '.';
        lb = p;
        le = q;
        te = q + 1;
        break;
    }
    case AP_K_CHAPTER: {
        size_t q = p;
        while (q < n && (t[q] == 'I' || t[q] == 'V' || t[q] == 'X' || t[q] == 'L' || t[q] == 'C'))
            q++;
        if (q > p && q + 1 < n && t[q] == '/' && is_upper_ascii(t[q + 1]))
            q += 2;
        ok = q > p && q < n && t[q] == '.';
        lb = p;
        le = q;
        te = q + 1;
        break;
    }
    default:
        break;
    }
    if (!ok || le - lb == 0 || le - lb >= AP_LABEL_MAX)
        return 0;
    memcpy(label, t + lb, le - lb);
    label[le - lb] = '\0';
    while (te < n && (t[te] == ' ' || t[te] == '\t'))
        te++;
    if (used)
        *used = te;
    return le - lb;
}

/* ---- date context (A3 Phase 2.3, formal/structure) --------------------------------------- */

static const char *const months[] = {"janu\xC3\xA1r",  "febru\xC3\xA1r", "m\xC3\xA1rcius",
                                     "\xC3\xA1prilis", "m\xC3\xA1jus",   "j\xC3\xBAnius",
                                     "j\xC3\xBAlius",  "augusztus",      "szeptember",
                                     "okt\303\263ber", "november",       "december"};

/* The word [b, e) is a month name, its first letter in either case ("július", "Július",
 * "április", "Április"). */
static bool month_word(const char *t, size_t b, size_t e) {
    for (size_t k = 0; k < sizeof months / sizeof months[0]; k++) {
        const char *m = months[k];
        size_t l = strlen(m);
        if (e - b != l)
            continue;
        if (!memcmp(t + b, m, l))
            return true;
        if (is_lower(m[0]) && t[b] == m[0] - 'a' + 'A' && !memcmp(t + b + 1, m + 1, l - 1))
            return true;
        /* Á (C3 81) for á (C3 A1) */
        if (l >= 2 && (unsigned char)m[0] == 0xC3 && (unsigned char)m[1] == 0xA1 &&
            (unsigned char)t[b] == 0xC3 && (unsigned char)t[b + 1] == 0x81 &&
            !memcmp(t + b + 2, m + 2, l - 2))
            return true;
    }
    return false;
}

/* A numbered point's label at p in date context: the word before it is a month name, so the
 * numeral may be an ordinal day ("július 1. napján", "november 1. és", "május 1.,"). Returns
 * AP_DATE_NONE (no month before), AP_DATE_DAY (the label does not start a line: a day, never a
 * label) or AP_DATE_AMBIGUOUS (it starts a line after a month that ends the line before: a day
 * or a numbered point; the split abstains). In the corpus's gazette views a month name followed
 * on the same line by "N." occurs 54,511 times, every case read a date; after a line break
 * 1,481 times, real numbered points among them. */
int cik_ap_date_context(const char *t, size_t p, bool line_start) {
    size_t b, e;
    if (!t || !word_before(t, p, &b, &e) || !month_word(t, b, e))
        return AP_DATE_NONE;
    return line_start ? AP_DATE_AMBIGUOUS : AP_DATE_DAY;
}

/* ---- sequences --------------------------------------------------------------------------- */

static const char *const hu_next[][3] = {
    /* Hungarian digraphs may follow their first letter: c cs d, d dz dzs e, g gy h, ... */
    {"c", "cs", "d"}, {"cs", "d", ""},  {"d", "dz", "e"}, {"dz", "dzs", "e"}, {"dzs", "e", ""},
    {"g", "gy", "h"}, {"gy", "h", ""},  {"l", "ly", "m"}, {"ly", "m", ""},    {"n", "ny", "o"},
    {"ny", "o", ""},  {"s", "sz", "t"}, {"sz", "t", ""},  {"t", "ty", "u"},   {"ty", "u", ""},
    {"z", "zs", ""},  {"zs", "", ""}};

/* The label-sequence gap (A3 Phase 2.3, formal/structure): a list of lettered points may omit
 * q or w, the two letters a recognised drafting convention skips (in the corpus's gazette views
 * a line "p)" is followed by "r)" in 2.1% of lists and "v)" by "x)" in 5.3%, against at most
 * 0.7% for any other letter, nearly all lists whose items run on without a missing one). Only
 * "p" -> "r" and "v" -> "x", only for the letter after a point's prefix, and only where the
 * labels are read at line starts (cik_ap_seq_gap); never in single-line text. */
bool cik_ap_seq_gap(const char *a, const char *b) {
    return a && b && a[0] && !a[1] && b[0] && !b[1] &&
           ((a[0] == 'p' && b[0] == 'r') || (a[0] == 'v' && b[0] == 'x'));
}

/* Is b a successor of a among labels of one sequence? Letters: the next letter (or digraph);
 * numbers: n+1, or n with a later suffix. A subpoint's labels carry the point's letter. With
 * `gap` (labels read at line starts) also the label-sequence gap (cik_ap_seq_gap). */
static bool successor_gap(const char *a, const char *b, size_t keep, bool gap);

static bool successor(const char *a, const char *b, size_t keep) {
    return successor_gap(a, b, keep, false);
}

bool cik_ap_successor(const char *a, const char *b, size_t keep, bool gap) {
    return a && b && successor_gap(a, b, keep, gap);
}

static bool successor_gap(const char *a, const char *b, size_t keep, bool gap) {
    size_t la = strlen(a), lb = strlen(b);
    if (is_digit(a[0])) {
        if (!is_digit(b[0]))
            return false;
        unsigned long va = 0, vb = 0;
        size_t i = 0, j = 0;
        while (is_digit(a[i]))
            va = va * 10 + (unsigned long)(a[i++] - '0');
        while (is_digit(b[j]))
            vb = vb * 10 + (unsigned long)(b[j++] - '0');
        if (vb == va + 1 && b[j] == '\0')
            return true;
        return vb == va && b[j] != '\0' && strcmp(a + i, b + j) < 0;
    }
    if (la < keep || lb < keep || memcmp(a, b, keep) != 0)
        return false;
    a += keep;
    b += keep;
    la -= keep;
    lb -= keep;
    for (size_t k = 0; k < sizeof hu_next / sizeof hu_next[0]; k++)
        if (!strcmp(a, hu_next[k][0]))
            return (hu_next[k][1][0] && !strcmp(b, hu_next[k][1])) ||
                   (hu_next[k][2][0] && !strcmp(b, hu_next[k][2]));
    if (gap && cik_ap_seq_gap(a, b))
        return true;
    return la == 1 && lb == 1 && b[0] == a[0] + 1 && is_lower(b[0]);
}

/* ---- the split --------------------------------------------------------------------------- */

typedef struct {
    const cik_alloc *a;
    const char *t;
    size_t n;
    uint8_t *quoted;   /* inside „…” */
    bool lines;        /* labels start lines (the text's own line breaks, or `ls`) */
    const uint8_t *ls; /* the line starts the caller gives (A3 Phase 2.3: a flat payload's
                          gazette layout), or NULL: the text's own line breaks */
    bool own_lines;    /* the text has line breaks of its own: the ownership evidence reads
                          them; `ls` never changes it (A3 Phase 2.3) */
    ap_split *out;
} sp_ctx;

static bool push_piece(sp_ctx *x, const ap_piece *p, uint32_t *at) {
    ap_split *s = x->out;
    if (s->n == s->cap) {
        size_t c = s->cap ? s->cap * 2 : 64, bytes;
        if (c > AP_NODES_MAX || cik_mul_overflow(c, sizeof *s->p, &bytes))
            return false;
        ap_piece *q = cik_realloc(x->a, s->p, bytes);
        if (!q)
            return false;
        s->p = q;
        s->cap = c;
    }
    s->p[s->n] = *p;
    s->p[s->n].own_top = UINT32_MAX;
    s->p[s->n].own_n = 0;
    if (at)
        *at = (uint32_t)s->n;
    s->n++;
    return true;
}

static bool push_named(sp_ctx *x, const char *name, size_t b, size_t e) {
    if (e <= b)
        return true;
    ap_split *s = x->out;
    if (s->nnamed == s->capnamed) {
        size_t c = s->capnamed ? s->capnamed * 2 : 8, bytes;
        if (c > AP_NODES_MAX || cik_mul_overflow(c, sizeof *s->named, &bytes))
            return false;
        ap_named *q = cik_realloc(x->a, s->named, bytes);
        if (!q)
            return false;
        s->named = q;
        s->capnamed = c;
    }
    ap_named *m = &s->named[s->nnamed++];
    memset(m, 0, sizeof *m);
    size_t l = strlen(name);
    memcpy(m->name, name, l < sizeof m->name ? l : sizeof m->name - 1);
    m->span.b = b;
    m->span.e = e;
    return true;
}

static void refuse(sp_ctx *x, ap_split_status st, size_t at, const char *why) {
    if (x->out->status != AP_SPLIT_OK)
        return;
    x->out->status = st;
    x->out->at = at;
    size_t l = strlen(why);
    if (l >= sizeof x->out->why)
        l = sizeof x->out->why - 1;
    memcpy(x->out->why, why, l);
    x->out->why[l] = '\0';
}

/* May a unit start at p? At a line start (multi-line texts), after white space (single-line
 * payloads), or at `first` (right after the parent's label); never inside quotes. */
static bool boundary(const sp_ctx *x, size_t p, size_t first) {
    if (x->quoted[p])
        return false;
    if (p == first)
        return true;
    if (p == 0)
        return true;
    if (x->ls)
        return x->ls[p] != 0;
    if (x->lines) {
        size_t q = p;
        while (q > 0 && (x->t[q - 1] == ' ' || x->t[q - 1] == '\t'))
            q--;
        return q == 0 || x->t[q - 1] == '\n';
    }
    return is_ws(x->t[p - 1]);
}

/* A child label of the kind at p: [lb, le) the label, te the token's end. */
static bool child_at(const sp_ctx *x, uint8_t kind, bool numbered, size_t p, size_t first,
                     size_t *lb, size_t *le, size_t *te) {
    if (!boundary(x, p, first))
        return false;
    bool ok = false;
    switch (kind) {
    case AP_K_PARAGRAPH:
        ok = paragraph_at(x->t, x->n, p, lb, le, te);
        break;
    case AP_K_POINT:
    case AP_K_SUBPOINT:
        ok = point_at(x->t, x->n, p, numbered, lb, le, te);
        break;
    case AP_K_SECTION:
        *lb = p;
        ok = section_at(x->t, x->n, p, le, te);
        break;
    default:
        return false;
    }
    if (!ok || *le - *lb >= AP_LABEL_MAX)
        return false;
    return !reference_after(x->t, x->n, *te, kind, numbered);
}

static void label_of(const sp_ctx *x, size_t lb, size_t le, char *out) {
    memcpy(out, x->t + lb, le - lb);
    out[le - lb] = '\0';
}

static bool split_unit(sp_ctx *x, uint8_t kind, const char *label, size_t b, size_t e,
                       size_t own_end, uint32_t depth, uint32_t parent);

/* The children of a unit at [from, e): a sequence of `kind` labels starting with `first`
 * (or, when expect is given, exactly the labels expect[0..k)). Returns the number found
 * (0: none), their starts in at[] (at most cap), refusing an ambiguity. */
static size_t find_children(sp_ctx *x, uint8_t kind, bool numbered, size_t from, size_t e,
                            const char *first, size_t keep, const char *const *expect, size_t k,
                            size_t *at, char (*labels)[AP_LABEL_MAX], size_t cap) {
    size_t m = 0;
    char prev[AP_LABEL_MAX] = "";
    for (size_t p = from; p < e && m < cap; p++) {
        size_t lb, le, te;
        if (!child_at(x, kind, numbered, p, from, &lb, &le, &te) || te > e)
            continue;
        if (numbered && p != from) {
            int dc = cik_ap_date_context(x->t, p, x->lines);
            if (dc == AP_DATE_DAY)
                continue; /* an ordinal day after a month name, never a label */
            if (dc == AP_DATE_AMBIGUOUS) {
                refuse(x, AP_SPLIT_AMBIGUOUS, p, "a numbered label at a line start after a month");
                return 0;
            }
        }
        char lab[AP_LABEL_MAX];
        label_of(x, lb, le, lab);
        bool take;
        if (expect)
            take = m < k && !strcmp(lab, expect[m]);
        else if (m == 0)
            take = !strcmp(lab, first);
        else
            take = successor_gap(prev, lab, keep, x->lines);
        if (take) {
            at[m] = p;
            memcpy(labels[m], lab, sizeof labels[m]);
            memcpy(prev, lab, sizeof prev);
            m++;
            p = te - 1;
        } else if (m > 0 && !is_digit(lab[0]) && strlen(lab) > strlen(prev) &&
                   !strncmp(lab, prev, strlen(prev))) {
            continue; /* a subpoint of the current point ("csa)" in "cs)") */
        } else if (m > 0 || p > from) {
            /* a unit of this kind could start here, out of sequence: refuse, unless it is
             * before the first child (the parent's own words) and not a sequence start */
            if (m > 0) {
                refuse(x, AP_SPLIT_AMBIGUOUS, p, "a label out of sequence inside a unit");
                return 0;
            }
        }
    }
    if (expect && m != k)
        return 0;
    return m;
}

static bool split_children(sp_ctx *x, uint8_t ckind, bool numbered, uint32_t self, size_t from,
                           size_t e, const char *first, size_t keep, uint32_t depth) {
    enum { MAXC = 4096 };

    size_t *at = cik_calloc(x->a, MAXC, sizeof *at);
    char (*labels)[AP_LABEL_MAX] = cik_calloc(x->a, MAXC, sizeof *labels);
    if (!at || !labels) {
        cik_free(x->a, at);
        cik_free(x->a, labels);
        return false;
    }
    size_t m = find_children(x, ckind, numbered, from, e, first, keep, NULL, 0, at, labels, MAXC);
    bool ok = true;
    if (m > 0) {
        x->out->p[self].text.e = at[0];
        for (size_t j = 0; j < m && ok; j++) {
            size_t ce = j + 1 < m ? at[j + 1] : e;
            ok = split_unit(x, ckind, labels[j], at[j], ce, 0, depth + 1, self);
        }
    }
    cik_free(x->a, at);
    cik_free(x->a, labels);
    return ok;
}

/* Splits one unit [b, e) whose label token ends at own_end (0: find it). */
static bool split_unit(sp_ctx *x, uint8_t kind, const char *label, size_t b, size_t e,
                       size_t own_end, uint32_t depth, uint32_t parent) {
    ap_piece pc;
    memset(&pc, 0, sizeof pc);
    pc.kind = kind;
    pc.depth = depth;
    pc.parent = parent;
    size_t l = strlen(label);
    memcpy(pc.label, label, l < AP_LABEL_MAX ? l : AP_LABEL_MAX - 1);
    pc.text.b = b;
    pc.text.e = e;
    pc.close.b = pc.close.e = e;
    uint32_t self;
    if (!push_piece(x, &pc, &self))
        return false;
    if (own_end == 0) {
        char lab[AP_LABEL_MAX];
        size_t used = 0;
        if (kind == AP_K_SECTION || kind == AP_K_PARAGRAPH || kind == AP_K_POINT ||
            kind == AP_K_SUBPOINT) {
            if (!cik_ap_leading_label(kind, x->t + b, e - b, lab, &used))
                used = 0;
            own_end = b + used;
        } else
            own_end = b;
    }
    switch (kind) {
    case AP_K_SECTION: {
        size_t before = x->out->n;
        if (!split_children(x, AP_K_PARAGRAPH, false, self, own_end, e, "1", 0, depth))
            return false;
        if (x->out->n == before) {
            if (!split_children(x, AP_K_POINT, false, self, own_end, e, "a", 0, depth))
                return false;
            if (x->out->n == before &&
                !split_children(x, AP_K_POINT, true, self, own_end, e, "1", 0, depth))
                return false;
        }
        break;
    }
    case AP_K_PARAGRAPH: {
        size_t before = x->out->n;
        if (!split_children(x, AP_K_POINT, false, self, own_end, e, "a", 0, depth))
            return false;
        if (x->out->n == before &&
            !split_children(x, AP_K_POINT, true, self, own_end, e, "1", 0, depth))
            return false;
        break;
    }
    case AP_K_POINT: {
        if (is_digit(label[0])) {
            if (!split_children(x, AP_K_SUBPOINT, false, self, own_end, e, "a", 0, depth))
                return false;
        } else {
            char first[AP_LABEL_MAX];
            size_t ll = strlen(label);
            if (ll + 2 > AP_LABEL_MAX)
                break;
            memcpy(first, label, ll);
            first[ll] = 'a';
            first[ll + 1] = '\0';
            if (!split_children(x, AP_K_SUBPOINT, false, self, own_end, e, first, ll, depth))
                return false;
        }
        break;
    }
    default:
        break;
    }
    return true;
}

/* ---- an act (AP_K_ROOT) ------------------------------------------------------------------ */

static size_t line_end(const char *t, size_t n, size_t p) {
    while (p < n && t[p] != '\n')
        p++;
    return p < n ? p + 1 : n;
}

static bool line_is_upper(const char *t, size_t b, size_t e) {
    bool any = false;
    for (size_t q = b; q < e; q++) {
        unsigned char c = (unsigned char)t[q];
        if (is_lower((char)c))
            return false;
        if (c == 0xC3 && q + 1 < e) {
            unsigned char d = (unsigned char)t[q + 1];
            if (d >= 0xA0) /* lower-case accented */
                return false;
            any = true;
            q++;
            continue;
        }
        if (c == 0xC5 && q + 1 < e) {
            unsigned char d = (unsigned char)t[q + 1];
            if (d == 0x91 || d == 0xB1)
                return false;
            any = true;
            q++;
            continue;
        }
        if (is_upper_ascii((char)c))
            any = true;
    }
    return any;
}

static const char *const ordinals[] = {
    "ELS\xC5\x90",  "M\xC3\x81SODIK", "HARMADIK",  "NEGYEDIK",   "\xC3\x96T\xC3\x96\x44IK",
    "HATODIK",      "HETEDIK",        "NYOLCADIK", "KILENCEDIK", "TIZEDIK",
    "TIZENEGYEDIK", "TIZENKETTEDIK"};

/* "ELSŐ RÉSZ": its number, 0 when the line is not a part heading. */
static unsigned part_line(const char *t, size_t b, size_t e) {
    while (e > b && is_ws(t[e - 1]))
        e--;
    static const char suffix[] = " R\xC3\x89SZ";
    size_t sl = sizeof suffix - 1;
    if (e - b <= sl || memcmp(t + e - sl, suffix, sl) != 0)
        return 0;
    for (unsigned k = 0; k < sizeof ordinals / sizeof ordinals[0]; k++)
        if (e - b - sl == strlen(ordinals[k]) && !memcmp(t + b, ordinals[k], strlen(ordinals[k])))
            return k + 1;
    return 0;
}

/* "XII. FEJEZET": the label's end, 0 when not a chapter heading. */
static size_t chapter_line(const char *t, size_t b, size_t e, size_t *lend) {
    while (e > b && is_ws(t[e - 1]))
        e--;
    size_t q = b;
    while (q < e && (t[q] == 'I' || t[q] == 'V' || t[q] == 'X' || t[q] == 'L' || t[q] == 'C'))
        q++;
    if (q == b)
        return 0;
    if (q + 1 < e && t[q] == '/' && is_upper_ascii(t[q + 1]))
        q += 2;
    *lend = q;
    if (e - q == 9 && !memcmp(t + q, ". FEJEZET", 9))
        return e;
    if (e - q == 9 && !memcmp(t + q, ". Fejezet", 9))
        return e;
    return 0;
}

/* "12. Title" (a numbered subtitle): the label's end, 0 when not. */
static size_t subtitle_line(const char *t, size_t b, size_t e) {
    size_t q = b;
    while (q < e && is_digit(t[q]))
        q++;
    if (q == b || q - b > 4)
        return 0;
    size_t le = q;
    if (q + 1 < e && t[q] == '/' && is_upper_ascii(t[q + 1]))
        le = q += 2;
    if (q + 2 >= e || t[q] != '.' || t[q + 1] != ' ' || !upper_at(t, e, q + 2))
        return 0;
    return le;
}

static void heading_label(char *out, const char *t, size_t b, size_t e) {
    size_t l = e - b < AP_LABEL_MAX ? e - b : AP_LABEL_MAX - 1;
    memcpy(out, t + b, l);
    out[l] = '\0';
}

static bool add_container(sp_ctx *x, uint8_t kind, const char *label, size_t b, size_t tb,
                          size_t te) {
    ap_piece pc;
    memset(&pc, 0, sizeof pc);
    pc.kind = kind;
    pc.depth = 1;
    pc.parent = 0;
    memcpy(pc.label, label, strlen(label) + 1);
    pc.text.b = b;
    pc.text.e = tb;
    pc.close.b = pc.close.e = te;
    pc.title.b = tb;
    pc.title.e = te;
    pc.has_title = true;
    return push_piece(x, &pc, NULL);
}

/* Footnote markers ("*" at a line's end, superscript digits) inside [b, e) become named spans;
 * the rest is `name`. */
static bool named_with_markers(sp_ctx *x, const char *name, size_t b, size_t e) {
    size_t from = b;
    for (size_t q = b; q < e; q++) {
        size_t ml = 0;
        if (x->t[q] == '*' && (q + 1 >= e || x->t[q + 1] == '\n' || x->t[q + 1] == ' '))
            ml = 1;
        else if (q + 1 < e && (unsigned char)x->t[q] == 0xC2 &&
                 ((unsigned char)x->t[q + 1] == 0xB9 || (unsigned char)x->t[q + 1] == 0xB2 ||
                  (unsigned char)x->t[q + 1] == 0xB3))
            ml = 2;
        else if (q + 2 < e && (unsigned char)x->t[q] == 0xE2 &&
                 (unsigned char)x->t[q + 1] == 0x81 && (unsigned char)x->t[q + 2] >= 0xB0 &&
                 (unsigned char)x->t[q + 2] <= 0xB9)
            ml = 3;
        if (ml) {
            if (!push_named(x, name, from, q) || !push_named(x, "footnote_marker", q, q + ml))
                return false;
            from = q + ml;
            q += ml - 1;
        }
    }
    return push_named(x, name, from, e);
}

static bool split_act(sp_ctx *x) {
    const char *t = x->t;
    size_t n = x->n;
    ap_piece root;
    memset(&root, 0, sizeof root);
    root.kind = AP_K_ROOT;
    root.parent = UINT32_MAX;
    if (!push_piece(x, &root, NULL))
        return false;

    /* section starts, in sequence from 1 */
    enum { MAXS = 20000 };

    size_t *sec = cik_calloc(x->a, MAXS, sizeof *sec);
    char (*slab)[AP_LABEL_MAX] = cik_calloc(x->a, MAXS, sizeof *slab);
    bool ok = sec && slab;
    size_t ns = 0;
    if (ok)
        ns = find_children(x, AP_K_SECTION, false, 0, n, "1", 0, NULL, 0, sec, slab, MAXS);
    if (ok && ns == 0 && x->out->status == AP_SPLIT_OK)
        refuse(x, AP_SPLIT_NO_LABEL, 0, "no section 1");
    if (!ok || x->out->status != AP_SPLIT_OK)
        goto done;
    /* the signature block: from the first line with "s. k." after the last section's start */
    size_t sig = n;
    for (size_t p = sec[ns - 1]; p < n; p = line_end(t, n, p)) {
        size_t le = line_end(t, n, p);
        for (size_t q = p; q + 5 <= le; q++)
            if (!memcmp(t + q, "s. k.", 5) && !x->quoted[q]) {
                sig = p;
                break;
            }
        if (sig != n)
            break;
    }
    /* headings before each section: [hb[i], sec[i]) */
    unsigned want_part = 1, want_sub = 1;
    char want_chap_prev[AP_LABEL_MAX] = "";
    size_t front_end = sec[0];
    for (size_t i = 0; i < ns && ok; i++) {
        size_t gap_b = i ? line_end(t, n, sec[i - 1]) : 0;
        size_t hb = sec[i];
        size_t part_b = SIZE_MAX, chap_b = SIZE_MAX, sub_b = SIZE_MAX;
        char chap_lab[AP_LABEL_MAX] = "", sub_lab[AP_LABEL_MAX] = "";
        size_t chap_le = 0, sub_le = 0;
        for (size_t p = gap_b; p < sec[i]; p = line_end(t, n, p)) {
            size_t le = line_end(t, n, p);
            if (x->quoted[p])
                continue;
            size_t lend;
            if (part_line(t, p, le) == want_part && part_b == SIZE_MAX && chap_b == SIZE_MAX &&
                sub_b == SIZE_MAX)
                part_b = p;
            else if (chapter_line(t, p, le, &lend) && chap_b == SIZE_MAX && sub_b == SIZE_MAX &&
                     line_is_upper(t, p, le)) {
                chap_b = p;
                chap_le = lend;
                heading_label(chap_lab, t, p, lend);
            } else if ((sub_le = subtitle_line(t, p, le)) != 0) {
                char lab[AP_LABEL_MAX];
                heading_label(lab, t, p, sub_le);
                char want[AP_LABEL_MAX];
                int wl = 0;
                for (unsigned v = want_sub; v; v /= 10)
                    wl++;
                for (int d = wl - 1, v = (int)want_sub; d >= 0; d--, v /= 10)
                    want[d] = (char)('0' + v % 10);
                want[wl] = '\0';
                if (!strcmp(lab, want) && sub_b == SIZE_MAX) {
                    sub_b = p;
                    memcpy(sub_lab, lab, sizeof sub_lab);
                    /* a numbered point before it, one less, makes it ambiguous */
                    char prevn[AP_LABEL_MAX];
                    for (size_t r = gap_b; r < p; r = line_end(t, n, r)) {
                        size_t lb2, le2, te2;
                        if (point_at(t, n, r, true, &lb2, &le2, &te2)) {
                            label_of(x, lb2, le2, prevn);
                            if (successor(prevn, lab, 0))
                                refuse(x, AP_SPLIT_AMBIGUOUS, p,
                                       "a subtitle number continues a numbered point list");
                        }
                    }
                } else
                    sub_le = 0;
            }
        }
        if (!ok || x->out->status != AP_SPLIT_OK)
            break;
        size_t first = sec[i];
        if (sub_b < first)
            first = sub_b;
        if (chap_b < first)
            first = chap_b;
        if (part_b < first)
            first = part_b;
        hb = first;
        if (i == 0)
            front_end = hb;
        else if (hb < sec[i]) {
            /* the previous section ends where the headings begin */
        }
        /* containers, in order */
        if (part_b != SIZE_MAX) {
            size_t te = chap_b != SIZE_MAX ? chap_b : sub_b != SIZE_MAX ? sub_b : sec[i];
            char lab[AP_LABEL_MAX];
            unsigned v = want_part, d = 0;
            char tmp[8];
            do {
                tmp[d++] = (char)('0' + v % 10);
                v /= 10;
            } while (v && d < sizeof tmp);
            for (unsigned k = 0; k < d; k++)
                lab[k] = tmp[d - 1 - k];
            lab[d] = '\0';
            ok = add_container(x, AP_K_PART, lab, part_b, line_end(t, n, part_b), te);
            want_part++;
        }
        if (ok && chap_b != SIZE_MAX) {
            (void)chap_le;
            size_t te = sub_b != SIZE_MAX ? sub_b : sec[i];
            ok = add_container(x, AP_K_CHAPTER, chap_lab, chap_b, line_end(t, n, chap_b), te);
            memcpy(want_chap_prev, chap_lab, sizeof want_chap_prev);
        }
        if (ok && sub_b != SIZE_MAX) {
            size_t lb = subtitle_line(t, sub_b, line_end(t, n, sub_b));
            ok = add_container(x, AP_K_SUBTITLE, sub_lab, sub_b, lb + 2, sec[i]);
            want_sub++;
        }
        /* the previous section */
        if (ok && i > 0) {
            ok = split_unit(x, AP_K_SECTION, slab[i - 1], sec[i - 1], hb, 0, 1, 0);
            sec[i - 1] = SIZE_MAX; /* split */
        }
    }
    (void)want_chap_prev;
    if (ok && x->out->status == AP_SPLIT_OK)
        ok = split_unit(x, AP_K_SECTION, slab[ns - 1], sec[ns - 1], sig, 0, 1, 0);
    if (ok && x->out->status == AP_SPLIT_OK)
        ok = named_with_markers(x, "front", 0, front_end) &&
             named_with_markers(x, "signature", sig, n);
    x->out->p[0].text.b = x->out->p[0].text.e = 0;
    x->out->p[0].close.b = x->out->p[0].close.e = 0;
done:
    cik_free(x->a, sec);
    cik_free(x->a, slab);
    return ok;
}

/* ---- ownership of a list's end ----------------------------------------------------------- */

/* A line this short, with the next line's first word, would not have wrapped: the next line
 * starts a new block (code points; the base view's full lines are 100-131). */
#define AP_BLOCK_WIDTH 80u

static size_t code_points(const char *t, size_t b, size_t e) {
    size_t c = 0;
    for (size_t p = b; p < e; p++)
        c += ((unsigned char)t[p] & 0xC0) != 0x80;
    return c;
}

/* The piece has words of its own after its label (opening words). */
static bool opening_words(const sp_ctx *x, const ap_piece *p) {
    char lab[AP_LABEL_MAX];
    size_t used = 0;
    if (p->text.e <= p->text.b ||
        !cik_ap_leading_label(p->kind, x->t + p->text.b, p->text.e - p->text.b, lab, &used))
        used = 0;
    for (size_t q = p->text.b + used; q < p->text.e; q++)
        if (!is_ws(x->t[q]))
            return true;
    return false;
}

static bool push_frag(sp_ctx *x, const ap_frag *f) {
    ap_split *s = x->out;
    if (s->nfrag == s->capfrag) {
        size_t c = s->capfrag ? s->capfrag * 2 : 16, bytes;
        if (c > AP_NODES_MAX || cik_mul_overflow(c, sizeof *s->frag, &bytes))
            return false;
        ap_frag *q = cik_realloc(x->a, s->frag, bytes);
        if (!q)
            return false;
        s->frag = q;
        s->capfrag = c;
    }
    s->frag[s->nfrag++] = *f;
    return true;
}

/* Where the words in question start in the leaf [b, e): after its first line (multi-line
 * texts), or after its first word (one-line texts); e when there are none. */
static size_t frag_start(const sp_ctx *x, const ap_piece *L, size_t *brk) {
    size_t b = L->text.b, e = L->text.e;
    *brk = e;
    if (x->own_lines) {
        for (size_t q = b; q < e; q++)
            if (x->t[q] == '\n') {
                for (size_t r = q + 1; r < e; r++)
                    if (!is_ws(x->t[r])) {
                        *brk = q;
                        return q + 1;
                    }
                return e;
            }
        return e;
    }
    char lab[AP_LABEL_MAX];
    size_t used = 0;
    if (!cik_ap_leading_label(L->kind, x->t + b, e - b, lab, &used))
        used = 0;
    size_t q = b + used;
    while (q < e && is_ws(x->t[q]))
        q++;
    while (q < e && !is_ws(x->t[q]))
        q++;
    while (q < e && is_ws(x->t[q]))
        q++;
    return q < e ? q : e;
}

/* Every list's end: its chain, the words in question, their owner or possible owners. */
static bool own_pass(sp_ctx *x) {
    ap_split *s = x->out;
    size_t n = s->n;
    if (n == 0)
        return true;
    uint32_t *last = cik_calloc(x->a, n, sizeof *last);
    uint8_t *kids = cik_calloc(x->a, n, 1);
    if (!last || !kids) {
        cik_free(x->a, last);
        cik_free(x->a, kids);
        return false;
    }
    for (size_t i = 0; i < n; i++)
        last[i] = UINT32_MAX;
    for (size_t i = 0; i < n; i++)
        if (s->p[i].parent != UINT32_MAX && s->p[i].parent < n) {
            last[s->p[i].parent] = (uint32_t)i;
            kids[s->p[i].parent] = 1;
        }
    bool ok = true;
    for (size_t leaf = 0; leaf < n && ok; leaf++) {
        if (kids[leaf])
            continue;
        /* the chain: the leaf, then each unit whose last child it lies in (not the act) */
        uint32_t path[AP_DEPTH_MAX + 2];
        size_t np = 0;
        uint32_t cur = (uint32_t)leaf;
        path[np++] = cur;
        while (np < AP_DEPTH_MAX + 2) {
            uint32_t P = s->p[cur].parent;
            if (P == UINT32_MAX || P >= n || s->p[P].kind == AP_K_ROOT || last[P] != cur)
                break;
            path[np++] = P;
            cur = P;
        }
        if (np < 2)
            continue;
        /* the possible closers: up to the outermost unit with opening words */
        size_t ti = 0;
        for (size_t k = np - 1; k >= 1 && ti == 0; k--)
            if (opening_words(x, &s->p[path[k]]))
                ti = k;
        ap_piece *L = &s->p[leaf];
        ap_frag f;
        memset(&f, 0, sizeof f);
        f.leaf = f.owner = (uint32_t)leaf;
        f.top = ti ? path[ti] : (uint32_t)leaf;
        f.n = 1;
        size_t le = L->text.e, brk;
        size_t fb = frag_start(x, L, &brk);
        f.span.b = f.span.e = le;
        if (fb >= le) {
            f.evidence = x->own_lines ? AP_OWN_ONE_LINE : AP_OWN_ONE_WORD;
            ok = push_frag(x, &f);
            continue;
        }
        f.span.b = fb;
        if (ti == 0) {
            f.evidence = AP_OWN_NO_OPENING;
            ok = push_frag(x, &f);
            continue;
        }
        bool block = false;
        if (x->own_lines) {
            size_t ls = brk;
            while (ls > 0 && x->t[ls - 1] != '\n')
                ls--;
            size_t wb = fb;
            while (wb < le && (x->t[wb] == ' ' || x->t[wb] == '\t'))
                wb++;
            size_t we = wb;
            while (we < le && !is_ws(x->t[we]))
                we++;
            /* a line that starts like a label ("c) rész...", which the splitter read as a
             * reference) is a unit it did not recognise, not closing words */
            size_t lb2, le2, te2;
            bool label = point_at(x->t, x->n, wb, false, &lb2, &le2, &te2) ||
                         point_at(x->t, x->n, wb, true, &lb2, &le2, &te2) ||
                         paragraph_at(x->t, x->n, wb, &lb2, &le2, &te2);
            block = !label && lower_at(x->t, x->n, wb) &&
                    code_points(x->t, ls, brk) + 1 + code_points(x->t, wb, we) <= AP_BLOCK_WIDTH;
        }
        if (block) {
            /* a new block: closing words, not the leaf's; the innermost closer holds them */
            f.evidence = AP_OWN_BLOCK_BREAK;
            L->text.e = fb;
            s->p[path[1]].close.b = fb;
            s->p[path[1]].close.e = le;
            if (ti == 1)
                f.owner = path[1];
            else {
                f.owner = UINT32_MAX;
                f.n = (uint32_t)ti;
                for (size_t k = 1; k <= ti; k++) {
                    s->p[path[k]].own_top = path[ti];
                    s->p[path[k]].own_n = (uint32_t)ti;
                    s->p[path[k]].possible_close = true;
                }
            }
        } else {
            f.evidence = AP_OWN_UNDECIDED;
            f.owner = UINT32_MAX;
            f.n = (uint32_t)ti + 1;
            for (size_t k = 0; k <= ti; k++) {
                s->p[path[k]].own_top = path[ti];
                s->p[path[k]].own_n = (uint32_t)ti + 1;
                s->p[path[k]].possible_close = k > 0;
            }
        }
        ok = push_frag(x, &f);
    }
    cik_free(x->a, last);
    cik_free(x->a, kids);
    return ok;
}

/* ---- accounting -------------------------------------------------------------------------- */

typedef struct {
    size_t b, e;
} sp_iv;

static int iv_cmp(const sp_iv *a, const sp_iv *b) {
    return a->b < b->b ? -1 : a->b > b->b ? 1 : a->e < b->e ? -1 : a->e > b->e ? 1 : 0;
}

/* Heap sort (no recursion, no qsort callback state). */
static void iv_sort(sp_iv *v, size_t n) {
    for (size_t start = n / 2; start-- > 0;) {
        size_t r = start;
        while (2 * r + 1 < n) {
            size_t c = 2 * r + 1;
            if (c + 1 < n && iv_cmp(&v[c], &v[c + 1]) < 0)
                c++;
            if (iv_cmp(&v[r], &v[c]) >= 0)
                break;
            sp_iv t = v[r];
            v[r] = v[c];
            v[c] = t;
            r = c;
        }
    }
    for (size_t end = n; end-- > 1;) {
        sp_iv t = v[0];
        v[0] = v[end];
        v[end] = t;
        size_t r = 0;
        while (2 * r + 1 < end) {
            size_t c = 2 * r + 1;
            if (c + 1 < end && iv_cmp(&v[c], &v[c + 1]) < 0)
                c++;
            if (iv_cmp(&v[r], &v[c]) >= 0)
                break;
            sp_iv u = v[r];
            v[r] = v[c];
            v[c] = u;
            r = c;
        }
    }
}

static bool accounts_with(const ap_split *s, size_t n, size_t *bad, sp_iv *v) {
    size_t m = 0;
    for (size_t i = 0; i < s->n; i++) {
        const ap_piece *p = &s->p[i];
        if (p->text.e > p->text.b)
            v[m++] = (sp_iv){p->text.b, p->text.e};
        if (p->close.e > p->close.b)
            v[m++] = (sp_iv){p->close.b, p->close.e};
        if (p->has_title && p->title.e > p->title.b)
            v[m++] = (sp_iv){p->title.b, p->title.e};
    }
    for (size_t i = 0; i < s->nnamed; i++)
        if (s->named[i].span.e > s->named[i].span.b)
            v[m++] = (sp_iv){s->named[i].span.b, s->named[i].span.e};
    iv_sort(v, m);
    size_t at = 0;
    for (size_t i = 0; i < m; i++) {
        if (v[i].b != at || v[i].e > n) {
            *bad = v[i].b < at ? v[i].b : at; /* doubly assigned, or a gap */
            return false;
        }
        at = v[i].e;
    }
    if (at != n) {
        *bad = at;
        return false;
    }
    return true;
}

bool cik_ap_split_accounts(const ap_split *s, size_t n, size_t *bad) {
    size_t cnt = s->nnamed + 3 * s->n + 1, bytes;
    *bad = 0;
    if (cik_mul_overflow(cnt, sizeof(sp_iv), &bytes))
        return false;

    /* a stack-free scratch: the caller's allocator is not at hand, so the check uses a bounded
     * local area in chunks would complicate it; split results are small enough here */
    enum { LOCAL = 4096 };

    if (cnt <= LOCAL) {
        sp_iv v[LOCAL];
        return accounts_with(s, n, bad, v);
    }
    return false;
}

static bool accounts_alloc(const cik_alloc *a, const ap_split *s, size_t n, size_t *bad) {
    size_t cnt = s->nnamed + 3 * s->n + 1;
    sp_iv *v = cik_calloc(a, cnt, sizeof *v);
    if (!v)
        return false;
    bool ok = accounts_with(s, n, bad, v);
    cik_free(a, v);
    return ok;
}

/* ---- entry ------------------------------------------------------------------------------- */

static uint8_t *quote_mask(const cik_alloc *a, const char *t, size_t n) {
    uint8_t *m = cik_calloc(a, n + 1, 1);
    if (!m)
        return NULL;
    int depth = 0;
    for (size_t p = 0; p < n; p++) {
        if (p + 2 < n && (unsigned char)t[p] == 0xE2 && (unsigned char)t[p + 1] == 0x80) {
            if ((unsigned char)t[p + 2] == 0x9E)
                depth++;
            else if ((unsigned char)t[p + 2] == 0x9D && depth > 0) {
                m[p] = m[p + 1] = m[p + 2] = 1;
                depth--;
                p += 2;
                continue;
            }
        }
        m[p] = depth > 0;
    }
    return m;
}

cik_status cik_ap_split(const cik_alloc *a, uint8_t kind, const char *text, size_t n,
                        ap_split *out) {
    return cik_ap_split_lines(a, kind, text, n, NULL, out);
}

cik_status cik_ap_split_lines(const cik_alloc *a, uint8_t kind, const char *text, size_t n,
                              const uint8_t *ls, ap_split *out) {
    memset(out, 0, sizeof *out);
    if (!a || (!text && n))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "apply: split: no text");
    if (n > AP_TEXT_MAX)
        return cik_fail(CIK_ERROR_LIMIT, "apply: split: text longer than %u bytes", AP_TEXT_MAX);
    sp_ctx x;
    x.a = a;
    x.t = text ? text : "";
    x.n = n;
    x.out = out;
    x.own_lines = memchr(x.t, '\n', n) != NULL;
    x.ls = kind == AP_K_ROOT ? NULL : ls;
    x.lines = x.own_lines || x.ls != NULL;
    x.quoted = quote_mask(a, x.t, n);
    if (!x.quoted)
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "apply: split: out of memory");
    bool ok;
    if (kind == AP_K_ROOT)
        ok = split_act(&x);
    else {
        char lab[AP_LABEL_MAX] = "";
        size_t used = 0;
        if (kind != AP_K_SUBTITLE && kind != AP_K_CHAPTER && kind != AP_K_PART &&
            !cik_ap_leading_label(kind, x.t, n, lab, &used))
            refuse(&x, AP_SPLIT_NO_LABEL, 0, "the text does not start with the unit's label");
        else if (kind == AP_K_SUBTITLE || kind == AP_K_CHAPTER)
            cik_ap_leading_label(kind, x.t, n, lab, &used);
        if (out->status == AP_SPLIT_OK) {
            ok = split_unit(&x, kind, lab, 0, n, used, 0, UINT32_MAX);
            if (ok && (kind == AP_K_SUBTITLE || kind == AP_K_CHAPTER) && out->n) {
                /* a container's words after its label are its title */
                size_t te = used;
                while (te < n && x.t[te] == ' ')
                    te++;
                out->p[0].text.e = te;
                out->p[0].title.b = te;
                out->p[0].title.e = n;
                out->p[0].has_title = true;
            }
        } else
            ok = true;
    }
    if (ok && out->status == AP_SPLIT_OK)
        ok = own_pass(&x);
    cik_free(a, x.quoted);
    if (!ok) {
        cik_ap_split_free(a, out);
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "apply: split: out of memory");
    }
    if (out->status == AP_SPLIT_OK) {
        size_t bad = 0;
        if (!accounts_alloc(a, out, n, &bad))
            refuse(&x, AP_SPLIT_ACCOUNTING, bad, "a byte unassigned or assigned twice");
    }
    return CIK_OK;
}

void cik_ap_split_free(const cik_alloc *a, ap_split *s) {
    if (!s)
        return;
    cik_free(a, s->p);
    cik_free(a, s->named);
    cik_free(a, s->frag);
    memset(s, 0, sizeof *s);
}

/* ---- payload boundaries ------------------------------------------------------------------ */

static void pb_refuse(ap_bounds *o, ap_pb_status st, size_t at, const char *why) {
    if (o->status != AP_PB_OK)
        return;
    o->status = st;
    o->where = at;
    size_t l = strlen(why);
    if (l >= sizeof o->why)
        l = sizeof o->why - 1;
    memcpy(o->why, why, l);
    o->why[l] = '\0';
}

static bool pb_push(ap_bounds *o, size_t at, const char *lab) {
    if (o->n >= AP_PAY_UNITS_MAX) {
        pb_refuse(o, AP_PB_LIMIT, at, "too many units in a payload");
        return false;
    }
    o->at[o->n] = at;
    memset(o->label[o->n], 0, AP_LABEL_MAX);
    memcpy(o->label[o->n], lab, strlen(lab));
    o->n++;
    return true;
}

/* A label of the kind at p: [*lb, *le) the label, *te the token's end. */
static bool pb_label_at(const char *t, size_t n, size_t p, uint8_t kind, bool numbered, size_t *lb,
                        size_t *le, size_t *te) {
    bool ok = false;
    switch (kind) {
    case AP_K_SECTION:
        *lb = p;
        ok = section_at(t, n, p, le, te);
        break;
    case AP_K_PARAGRAPH:
        ok = paragraph_at(t, n, p, lb, le, te);
        break;
    case AP_K_POINT:
    case AP_K_SUBPOINT:
        ok = point_at(t, n, p, numbered, lb, le, te);
        break;
    default:
        break;
    }
    return ok && *le > *lb && *le - *lb < AP_LABEL_MAX;
}

/* May a unit start at p? A line start (multi-line, or ls[p] when the caller gives the line
 * starts), after white space (single line). */
static bool pb_position(const char *t, bool lines, const uint8_t *ls, size_t p) {
    if (p == 0)
        return true;
    if (ls)
        return ls[p] != 0;
    if (!lines)
        return is_ws(t[p - 1]);
    size_t q = p;
    while (q > 0 && (t[q - 1] == ' ' || t[q - 1] == '\t'))
        q--;
    return q == 0 || t[q - 1] == '\n';
}

cik_status cik_ap_payload_bounds(const cik_alloc *a, uint8_t kind, const char *t, size_t n,
                                 ap_pb_mode mode, const char *const *expect, size_t k,
                                 const char *range_to, size_t from, ap_bounds *out) {
    return cik_ap_payload_bounds_lines(a, kind, t, n, NULL, mode, expect, k, range_to, from, out);
}

cik_status cik_ap_payload_bounds_lines(const cik_alloc *a, uint8_t kind, const char *t, size_t n,
                                       const uint8_t *ls, ap_pb_mode mode,
                                       const char *const *expect, size_t k, const char *range_to,
                                       size_t from, ap_bounds *out) {
    memset(out, 0, sizeof *out);
    if (!a || (!t && n) || (mode == AP_PB_LIST && (!expect || k == 0)) ||
        (mode == AP_PB_RANGE && !range_to))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "apply: payload bounds: bad arguments");
    if (n > AP_TEXT_MAX)
        return cik_fail(CIK_ERROR_LIMIT, "apply: payload longer than %u bytes", AP_TEXT_MAX);
    if (!t)
        t = "";
    uint8_t *quoted = quote_mask(a, t, n);
    if (!quoted)
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "apply: out of memory");
    bool lines = memchr(t, '\n', n) != NULL || ls != NULL;
    bool numbered = false;
    size_t keep = 0, p = from;
    if (mode != AP_PB_CHAIN) {
        size_t p0 = 0, used = 0;
        char lab[AP_LABEL_MAX];
        while (p0 < n && is_ws(t[p0]))
            p0++;
        if (!cik_ap_leading_label(kind, t + p0, n - p0, lab, &used)) {
            pb_refuse(out, AP_PB_NO_LABEL, p0, "the payload does not start with a unit's label");
            goto done;
        }
        if (!pb_push(out, p0, lab))
            goto done;
        numbered = is_digit(lab[0]);
        if (kind == AP_K_SUBPOINT && strlen(lab) > 1)
            keep = strlen(lab) - 1; /* "aa" "ab": the point's letter */
        p = p0 + used;
    }
    for (; p < n; p++) {
        size_t lb, le, te;
        if (quoted[p] || !pb_position(t, lines, ls, p) ||
            !pb_label_at(t, n, p, kind, numbered, &lb, &le, &te))
            continue;
        if (numbered) {
            int dc = cik_ap_date_context(t, p, lines);
            if (dc == AP_DATE_DAY)
                continue; /* an ordinal day after a month name, never a label */
            if (dc == AP_DATE_AMBIGUOUS) {
                pb_refuse(out, AP_PB_AMBIGUOUS, p,
                          "a numbered label at a line start after a month");
                goto done;
            }
        }
        char lab[AP_LABEL_MAX];
        memcpy(lab, t + lb, le - lb);
        lab[le - lb] = '\0';
        bool ref = reference_before(t, p, kind) || reference_after(t, n, te, kind, numbered) ||
                   lower_after(t, n, te, kind);
        if (ref && !unit_end_before(t, p))
            continue; /* a reference */
        const char *prev = out->n ? out->label[out->n - 1] : NULL;
        for (size_t j = 0; j < out->n; j++)
            if (!strcmp(out->label[j], lab)) {
                pb_refuse(out, AP_PB_AMBIGUOUS, p, "a label that could start a unit at two places");
                goto done;
            }
        if (ref) {
            pb_refuse(out, AP_PB_AMBIGUOUS, p,
                      "a label read both as a unit start and as a reference");
            goto done;
        }
        bool next;
        if (mode == AP_PB_LIST)
            next = out->n < k && !strcmp(lab, expect[out->n]);
        else if (mode == AP_PB_RANGE)
            next = successor_gap(prev, lab, keep, lines) && cik_ap_label_cmp(lab, range_to) <= 0;
        else
            next = !prev || successor_gap(prev, lab, 0, lines);
        if (next) {
            if (!pb_push(out, p, lab))
                goto done;
            p = te - 1;
            continue;
        }
        /* a subpoint of the current point ("ca)" in "c)") */
        if ((kind == AP_K_POINT || kind == AP_K_SUBPOINT) && prev && !is_digit(lab[0]) &&
            strlen(lab) > strlen(prev) && !strncmp(lab, prev, strlen(prev)))
            continue;
        pb_refuse(out, AP_PB_LABEL, p, "a unit start whose label is not the next expected");
        goto done;
    }
done:
    cik_free(a, quoted);
    return CIK_OK;
}

/* ---- the date-context probe (A3 Phase 2.3, docs/a3/mt-p23-cfg.md) ------------------------ */

cik_status cik_ap_date_context_effective(const cik_alloc *a, bool *out) {
    if (!a || !out)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "apply: date-context probe: bad arguments");
    *out = false;
    /* the splitter: an ordinal day after a month inside a line is no point (formal/structure
     * dateSplitTable, its first case) */
    static const char par[] = "(1) E t\xC3\xB6rv\xC3\xA9ny 2012. j\xC3\xBAlius 1. napj\xC3\xA1n "
                              "l\xC3\xA9p hat\xC3\xA1lyba.";
    ap_split sp;
    cik_status s = cik_ap_split(a, AP_K_PARAGRAPH, par, sizeof par - 1, &sp);
    if (s != CIK_OK)
        return s;
    bool split_ok = sp.status == AP_SPLIT_OK && sp.n == 1;
    cik_ap_split_free(a, &sp);
    /* the payload boundaries: the same day in a point payload is no second unit start */
    static const char pay[] = "1. A hat\xC3\xA1rid\xC5\x91 2012. j\xC3\xBAlius 1. napj\xC3\xA1n "
                              "j\xC3\xA1r le.";
    static const char *const ex[] = {"1"};
    ap_bounds *bd = cik_calloc(a, 1, sizeof *bd);
    if (!bd)
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "apply: date-context probe: out of memory");
    s = cik_ap_payload_bounds(a, AP_K_POINT, pay, sizeof pay - 1, AP_PB_LIST, ex, 1, NULL, 0, bd);
    bool pb_ok = s == CIK_OK && bd->status == AP_PB_OK && bd->n == 1;
    cik_free(a, bd);
    if (s != CIK_OK)
        return s;
    *out = split_ok && pb_ok;
    return CIK_OK;
}
