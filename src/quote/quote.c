/*
 * Quotation analysis (quote.h). A port of the measured prototype of
 * 2026-12-14: on the 147 instructions the corpus differential found swallowed
 * by unbalanced quotations, none stays silently inside a quotation; on 3,000
 * sampled instruments, 15 structural recoveries (all read: real instructions)
 * and 9 gaps (docs/validation/a2-quotations-2026-12-15.md).
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "quote.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define OPEN_Q "\xE2\x80\x9E"   /* „ */
#define CLOSE_Q "\xE2\x80\x9D"  /* ” */
#define CLOSE_Q2 "\xE2\x80\x9C" /* “ */

typedef struct {
    const unsigned char *t;
    size_t n;
} qt_text;

static bool at(qt_text x, size_t i, const char *s) {
    size_t k = strlen(s);
    return i <= x.n && x.n - i >= k && memcmp(x.t + i, s, k) == 0;
}

static bool sp(unsigned char c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\f' || c == '\v';
}

static bool digit(unsigned char c) {
    return c >= '0' && c <= '9';
}

/* a lowercase letter at i: ASCII, or á…ű ("\xC3\xA0".."\xC3\xBF", ő, ű) */
static bool lower_at(qt_text x, size_t i) {
    if (i >= x.n)
        return false;
    unsigned char c = x.t[i];
    if (c >= 'a' && c <= 'z')
        return true;
    if (i + 1 < x.n && c == 0xC3 && x.t[i + 1] >= 0xA0)
        return true;
    return i + 1 < x.n && c == 0xC5 && (x.t[i + 1] == 0x91 || x.t[i + 1] == 0xB1);
}

/* a capital at i: ASCII, Á…Ű */
static bool upper_at(qt_text x, size_t i) {
    if (i >= x.n)
        return false;
    unsigned char c = x.t[i];
    if (c >= 'A' && c <= 'Z')
        return true;
    if (i + 1 < x.n && c == 0xC3 && x.t[i + 1] >= 0x81 && x.t[i + 1] <= 0x9D)
        return true;
    return i + 1 < x.n && c == 0xC5 && (x.t[i + 1] == 0x90 || x.t[i + 1] == 0xB0);
}

/* an ASCII word byte (a regex's \w on bytes) */
static bool wordb(unsigned char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || digit(c) || c == '_';
}

/* a byte of an abbreviation: an ASCII word byte or part of á…ű */
static bool abbrevb(unsigned char c) {
    return wordb(c) || (c >= 0x80 && c <= 0xBF) || c == 0xC3 || c == 0xC5;
}

static size_t skip_hs(qt_text x, size_t i) {
    while (i < x.n && (x.t[i] == ' ' || x.t[i] == '\t'))
        i++;
    return i;
}

static size_t skip_sp(qt_text x, size_t i) {
    while (i < x.n && sp(x.t[i]))
        i++;
    return i;
}

/* ---- labels: the instrument's own numbering -------------------------------- */

typedef enum { LB_NONE, LB_SEC, LB_PAR, LB_NUM } lb_kind;

/* The label at the line start i: "12/A. §" (section), "(3a)" (paragraph), "5."
 * before a capital or a digit (numbered item). A label opens a provision only
 * if no dash, comma or lowercase word follows it ("(3a)–(4b) bekezdését",
 * "14. §-ban", "2011. évi": a reference or a date broken over a line), a
 * point label "a)" excepted. */
static lb_kind label_of(qt_text x, size_t i, unsigned *value, size_t *end) {
    size_t k = skip_hs(x, i);
    lb_kind kind = LB_NONE;
    unsigned v = 0;
    size_t e = k;
    if (k < x.n && x.t[k] == '(') {
        size_t d = k + 1;
        while (d < x.n && digit(x.t[d]) && d - k < 6)
            v = v * 10 + (unsigned)(x.t[d++] - '0');
        if (d == k + 1)
            return LB_NONE;
        if (d < x.n && x.t[d] >= 'a' && x.t[d] <= 'z')
            d++;
        if (d >= x.n || x.t[d] != ')')
            return LB_NONE;
        kind = LB_PAR;
        e = d + 1;
    } else if (k < x.n && digit(x.t[k])) {
        size_t d = k;
        while (d < x.n && digit(x.t[d]) && d - k < 6)
            v = v * 10 + (unsigned)(x.t[d++] - '0');
        size_t s = d;
        if (s + 1 < x.n && x.t[s] == '/' && x.t[s + 1] >= 'A' && x.t[s + 1] <= 'Z')
            s += 2;
        if (s >= x.n || x.t[s] != '.')
            return LB_NONE;
        size_t a = skip_sp(x, s + 1);
        if (at(x, a, "\xC2\xA7")) {
            kind = LB_SEC;
            e = a + 2;
        } else if (s == d) {
            size_t h = skip_hs(x, s + 1);
            if (h == s + 1 || h >= x.n ||
                !(upper_at(x, h) || digit(x.t[h]) || x.t[h] == 0xC3 || x.t[h] == 0xC5))
                return LB_NONE;
            kind = LB_NUM;
            e = s + 1;
        } else
            return LB_NONE;
    } else
        return LB_NONE;
    if (e < x.n && (x.t[e] == '-' || x.t[e] == ',' || at(x, e, "\xE2\x80\x93")))
        return LB_NONE;
    size_t j = skip_hs(x, e);
    if (lower_at(x, j)) {
        size_t l = j;
        while (l < x.n && x.t[l] >= 'a' && x.t[l] <= 'z' && l - j < 2)
            l++;
        if (!(l > j && l < x.n && x.t[l] == ')'))
            return LB_NONE;
    }
    *value = v;
    *end = e;
    return kind;
}

/* "\n3. §\t": the instrument's own section heading, as the gazette sets it */
static bool tabbed_heading(qt_text x, size_t i) {
    if (i >= x.n || x.t[i] != '\n')
        return false;
    size_t k = i + 1;
    while (k < x.n && digit(x.t[k]))
        k++;
    if (k == i + 1)
        return false;
    if (k + 1 < x.n && x.t[k] == '/' && x.t[k + 1] >= 'A' && x.t[k + 1] <= 'Z')
        k += 2;
    return at(x, k, ". \xC2\xA7\t");
}

/* "2. melléklet a …/2013. (… . …) NGM rendelethez" at the line start i: an
 * annex heading of this instrument (its own number, or the gazette's
 * placeholder), never of the instrument it amends. */
/* "8. melléklet a 2014. évi … törvényhez", "… a 2014. évi LXXVI. törvényhez":
 * an annex heading of this act (its own year, its own number or the
 * placeholder). */
static bool own_act_annex(qt_text x, size_t i, const char *key) {
    if (strncmp(key, "TV/", 3) != 0)
        return false;
    size_t k = skip_hs(x, i), d = k;
    while (d < x.n && digit(x.t[d]))
        d++;
    if (d == k || !at(x, d, ". mell\xC3\xA9klet a"))
        return false;
    k = d + strlen(". mell\xC3\xA9klet a");
    if (at(x, k, "z"))
        k++;
    k = skip_hs(x, k);
    if (memcmp(key + 3, x.t + k, 4) != 0 || k + 4 > x.n || !at(x, k + 4, ". \xC3\xA9vi "))
        return false;
    k += 4 + strlen(". \xC3\xA9vi ");
    size_t r = k;
    while (r < x.n && strchr("IVXLCDM", x.t[r]))
        r++;
    if (r > k) {
        /* the act's own number, in Roman numerals */
        unsigned v = 0, prev = 0;
        for (size_t q = r; q > k; q--) {
            unsigned c = x.t[q - 1] == 'I'   ? 1
                         : x.t[q - 1] == 'V' ? 5
                         : x.t[q - 1] == 'X' ? 10
                         : x.t[q - 1] == 'L' ? 50
                         : x.t[q - 1] == 'C' ? 100
                         : x.t[q - 1] == 'D' ? 500
                                             : 1000;
            v = c < prev ? v - c : v + c;
            prev = c > prev ? c : prev;
        }
        if (v != (unsigned)strtoul(key + 8, NULL, 10))
            return false;
    } else if (!at(x, k, "\xE2\x80\xA6"))
        return false; /* neither a number nor the placeholder */
    return true;
}

static bool own_annex(qt_text x, size_t i, const char *key) {
    if (!key)
        return false;
    if (own_act_annex(x, i, key))
        return true;
    size_t k = skip_hs(x, i), d = k;
    while (d < x.n && digit(x.t[d]))
        d++;
    if (d == k || !at(x, d, ". mell\xC3\xA9klet a"))
        return false;
    k = d + strlen(". mell\xC3\xA9klet a");
    if (at(x, k, "z"))
        k++;
    if (!at(x, k, " "))
        return false;
    k++;
    size_t ns = k;
    while (k < x.n && k - ns < 40 && x.t[k] != '/' && !sp(x.t[k]))
        k++;
    if (k >= x.n || x.t[k] != '/' || k + 5 >= x.n)
        return false;
    /* the key's year and number: "R/2013/NGM/77" */
    const char *y = strchr(key, '/'), *num = strrchr(key, '/');
    if (!y || !num || num == y)
        return false;
    if (memcmp(x.t + k + 1, y + 1, 4) != 0 || x.t[k + 5] != '.')
        return false;
    /* the number: digits of the own number, or only "…" and "." */
    size_t own = strlen(num + 1), nd = 0;
    bool placeholder = true;
    for (size_t q = ns; q < k; q++) {
        if (digit(x.t[q])) {
            placeholder = false;
            nd++;
        } else if (!(x.t[q] == '.' || at(x, q, "\xE2\x80\xA6") || (q > ns && x.t[q - 1] == 0xE2) ||
                     (q > ns + 1 && x.t[q - 2] == 0xE2)))
            return false;
    }
    if (placeholder)
        return true;
    return nd == own && memcmp(x.t + ns, num + 1, own) == 0;
}

/* ---- the instruction test: a strict frame and a named act ------------------ */

/* Is the word ending at the period k an abbreviation ("Ksktv.", "KöViM.",
 * "Számlaképtv.", "R2.", "Szja tv.")? A capitalised word of at most six
 * bytes, or one with a digit, a capital after its first letter, or the
 * ending "tv"; or a lowercase word of at most three letters. None of them
 * ends a clause; "a Kormány." does. */
static bool abbreviation_before(qt_text x, size_t k) {
    size_t w = k;
    while (w > 0 && (wordb(x.t[w - 1]) || x.t[w - 1] >= 0x80 || x.t[w - 1] == '-'))
        w--;
    size_t len = k - w;
    if (!len)
        return false;
    for (size_t q = w + 1; q < k; q++)
        if ((x.t[q] >= 'A' && x.t[q] <= 'Z') || digit(x.t[q]))
            return true;
    if (upper_at(x, w))
        return len <= 6 || (len >= 2 && x.t[k - 2] == 't' && x.t[k - 1] == 'v');
    size_t letters = 0;
    for (size_t q = w; q < k; q++)
        letters += !(x.t[q] & 0x80) || (x.t[q] & 0xC0) == 0xC0;
    return letters <= 3;
}

#define CLAUSE_MAX 600u

/* The line's own clause from i into buf (quoted contents masked with spaces):
 * to a colon before a line end or quotation, a sentence end before a line
 * end, the next line opening with a label or a lone closing mark, or 600
 * bytes. Returns its length. */
static size_t clause(qt_text x, size_t i, size_t end, unsigned char *buf) {
    size_t e = end < i + CLAUSE_MAX ? end : i + CLAUSE_MAX, stop = e;
    if (e > x.n)
        stop = e = x.n;
    for (size_t k = i; k < e; k++) {
        unsigned char c = x.t[k];
        if (c == ':') {
            size_t s = skip_sp(x, k + 1);
            /* the colon and the whitespace after it to the line end or mark */
            size_t h = skip_hs(x, k + 1);
            if ((h < x.n && x.t[h] == '\n') || at(x, s, OPEN_Q)) {
                stop = (h < x.n && x.t[h] == '\n') ? h + 1 : s;
                break;
            }
        }
        if (c == '.' && k > i) {
            size_t h = skip_hs(x, k + 1);
            unsigned char p1 = x.t[k - 1], p2 = k >= 2 ? x.t[k - 2] : 0;
            bool before = (p1 >= 'a' && p1 <= 'z') || p1 == ')' || (p2 == 0xC3 && p1 >= 0xA0) ||
                          (p2 == 0xC5 && (p1 == 0x91 || p1 == 0xB1)) ||
                          (k >= 3 && at(x, k - 3, CLOSE_Q));
            if (before && h < x.n && x.t[h] == '\n' && !abbreviation_before(x, k)) {
                stop = h + 1;
                break;
            }
        }
        if (c == '\n' && k > i) {
            size_t h = skip_hs(x, k + 1);
            if (at(x, h, CLOSE_Q)) {
                size_t z = skip_hs(x, h + 3);
                if (z >= x.n || x.t[z] == '\n') {
                    stop = k + 1;
                    break;
                }
            }
            /* the next line opens with a label of a provision (the label
             * reader rejects "2. számú", "18. és", "(3a)–(4b)": references) */
            unsigned v;
            size_t le;
            if (label_of(x, k + 1, &v, &le) != LB_NONE) {
                stop = k + 1;
                break;
            }
        }
    }
    if (stop > e)
        stop = e; /* a stop rule may skip whitespace past the window */
    size_t n = stop - i;
    memcpy(buf, x.t + i, n);
    /* mask „…” whose contents hold no other multi-byte punctuation */
    for (size_t k = 0; k + 3 <= n; k++) {
        if (memcmp(buf + k, OPEN_Q, 3) != 0)
            continue;
        for (size_t m = k + 3; m + 3 <= n; m++) {
            if (buf[m] != 0xE2)
                continue;
            if (buf[m + 1] == 0x80 && (buf[m + 2] == 0x9D || buf[m + 2] == 0x9C)) {
                memset(buf + k, ' ', m + 3 - k);
                k = m + 2;
            }
            break;
        }
    }
    return n;
}

typedef struct {
    const unsigned char *t;
    size_t n;
} qt_buf;

static bool bat(qt_buf b, size_t i, const char *s) {
    size_t k = strlen(s);
    return i <= b.n && b.n - i >= k && memcmp(b.t + i, s, k) == 0;
}

static size_t bskip(qt_buf b, size_t i) {
    while (i < b.n && sp(b.t[i]))
        i++;
    return i;
}

/* An article at i: "A ", "Az ", "a ", "az " (preceded by the start, a space
 * or "("); returns the position after its whitespace, or 0. */
static size_t article(qt_buf b, size_t i) {
    if (i > 0 && !(sp(b.t[i - 1]) || b.t[i - 1] == '('))
        return 0;
    if (i >= b.n || (b.t[i] != 'A' && b.t[i] != 'a'))
        return 0;
    size_t k = i + 1;
    if (k < b.n && b.t[k] == 'z')
        k++;
    if (k >= b.n || !sp(b.t[k]))
        return 0;
    return bskip(b, k);
}

/* Is an act named in b[0, n)? A citation ("43/1999. (", "2012. évi I.
 * törvény"), an article before a capitalised abbreviation ending in a period
 * ("Az R2.", "A Metvhr.", "A KöViM R1."), "A Rendelet", "A Korm. határozat",
 * "Az NFM rendelet", or a short name the instrument declares. */
static bool act_named(qt_buf b, const char *const *names, size_t nnames) {
    for (size_t i = 0; i < b.n; i++) {
        unsigned char c = b.t[i];
        if (digit(c) && (i == 0 || !digit(b.t[i - 1]))) {
            size_t d = i;
            while (d < b.n && digit(b.t[d]))
                d++;
            if (d < b.n && b.t[d] == '/' && d + 5 < b.n && digit(b.t[d + 1]) && digit(b.t[d + 2]) &&
                digit(b.t[d + 3]) && digit(b.t[d + 4]) && b.t[d + 5] == '.') {
                size_t k = bskip(b, d + 6);
                if (k < b.n && b.t[k] == '(')
                    return true;
            }
            if (d - i == 4 && d < b.n && b.t[d] == '.') {
                size_t k = bskip(b, d + 1);
                if (bat(b, k, "\xC3\xA9vi")) {
                    k = bskip(b, k + 4);
                    size_t r = k;
                    while (r < b.n && strchr("IVXLCDM", b.t[r]))
                        r++;
                    if (r > k && r < b.n && b.t[r] == '.' &&
                        bat(b, bskip(b, r + 1), "t\xC3\xB6rv\xC3\xA9ny"))
                        return true;
                }
            }
        }
        size_t k = article(b, i);
        if (!k)
            continue;
        qt_text tx = {b.t, b.n};
        if (upper_at(tx, k)) {
            size_t w = k + (b.t[k] >= 0x80 ? 2 : 1), w0 = w;
            while (w < b.n && abbrevb(b.t[w]) && w - w0 < 12)
                w++;
            if (w < b.n && b.t[w] == '.')
                return true;
            if (w < b.n && sp(b.t[w])) {
                size_t r = bskip(b, w);
                if (r < b.n && b.t[r] == 'R') {
                    r++;
                    while (r < b.n && digit(b.t[r]))
                        r++;
                    if (r < b.n && b.t[r] == '.')
                        return true;
                }
                /* "Az NFM rendelet" */
                size_t caps = 0;
                for (size_t q = k; q < w; q++)
                    caps += b.t[q] >= 'A' && b.t[q] <= 'Z';
                if (caps == w - k && caps >= 2 && caps <= 6 && bat(b, r, "rendelet") &&
                    (r + 8 >= b.n || !wordb(b.t[r + 8])))
                    return true;
            }
        }
        size_t r = k;
        if (bat(b, r, "Korm."))
            r = bskip(b, r + 5);
        static const char *const kinds[] = {"Rendelet", "rendelet", "hat\xC3\xA1rozat",
                                            "t\xC3\xB6rv\xC3\xA9ny"};
        for (size_t q = 0; q < 4; q++) {
            size_t l = strlen(kinds[q]);
            if (bat(b, r, kinds[q]) && (r + l >= b.n || !wordb(b.t[r + l])))
                return true;
        }
    }
    for (size_t q = 0; q < nnames; q++) {
        size_t l = strlen(names[q]);
        for (size_t i = 0; l && i + l <= b.n; i++)
            if (memcmp(b.t + i, names[q], l) == 0)
                return true;
    }
    return false;
}

/* The first strict amendment frame in b: its start and end, or false.
 * "helyébe a(z) … lép(nek)", "szövegrész(ek) helyébe/helyett", "a következő …-al/-el
 * egészül ki", "hatályát veszti", "szerint módosul", "nem lép hatályba",
 * "szöveggel lép hatályba". */
static bool frame(qt_buf b, size_t *fs, size_t *fe, bool *repeal) {
    for (size_t i = 0; i < b.n; i++) {
        if (bat(b, i, "hely\xC3\xA9")) {
            /* "helyébe a(z) … lép" */
            if (bat(b, i,
                    "hely\xC3\xA9"
                    "be")) {
                size_t k = i + strlen("hely\xC3\xA9"
                                      "be");
                if (k < b.n && sp(b.t[k])) {
                    k = bskip(b, k);
                    size_t a = 0;
                    if (bat(b, k, "a ") || bat(b, k, "a\n"))
                        a = k + 1;
                    else if (bat(b, k, "az ") || bat(b, k, "az\n"))
                        a = k + 2;
                    if (a)
                        for (size_t m = a;
                             m < b.n && m - a <= 120 && b.t[m] != ':' && b.t[m] != ';'; m++)
                            if (bat(b, m, "l\xC3\xA9p") &&
                                (m + 4 >= b.n || !wordb(b.t[m + 4]) || bat(b, m + 4, "nek"))) {
                                *fs = i;
                                *fe = m + 4;
                                *repeal = false;
                                return true;
                            }
                }
            }
        }
        if (bat(b, i, "sz\xC3\xB6vegr\xC3\xA9sz")) {
            size_t k = i + strlen("sz\xC3\xB6vegr\xC3\xA9sz");
            if (bat(b, k, "e"))
                k++;
            if (bat(b, k, "k"))
                k++;
            if (k < b.n && sp(b.t[k])) {
                k = bskip(b, k);
                if (bat(b, k,
                        "hely\xC3\xA9"
                        "be") ||
                    bat(b, k, "helyett")) {
                    *fs = i;
                    *fe = k + 7;
                    *repeal = false;
                    return true;
                }
            }
        }
        if ((b.t[i] == 'a') && (i == 0 || !wordb(b.t[i - 1]))) {
            size_t k = i + 1;
            if (bat(b, k, "z"))
                k++;
            if (k < b.n && sp(b.t[k]) && bat(b, bskip(b, k), "k\xC3\xB6vetkez\xC5\x91")) {
                size_t s = bskip(b, k);
                for (size_t m = s; m < b.n && m - s <= 170 && b.t[m] != ':' && b.t[m] != ';'; m++) {
                    if (!bat(b, m, "eg\xC3\xA9sz\xC3\xBCl"))
                        continue;
                    size_t ki = bskip(b, m + strlen("eg\xC3\xA9sz\xC3\xBCl"));
                    if (!bat(b, ki, "ki") || m < s + 4)
                        continue;
                    /* the word before ends in -al/-el (-val, -vel, -sal …) or -ál/-él */
                    size_t w = m;
                    while (w > s && sp(b.t[w - 1]))
                        w--;
                    if ((w >= 2 && (bat(b, w - 2, "al") || bat(b, w - 2, "el"))) ||
                        (w >= 3 && (bat(b, w - 3, "\xC3\xA1l") || bat(b, w - 3, "\xC3\xA9l")))) {
                        *fs = i;
                        *fe = ki + 2;
                        *repeal = false;
                        return true;
                    }
                }
            }
        }
        if ((b.t[i] == 'H' || b.t[i] == 'h') && bat(b, i + 1, "at\xC3\xA1ly\xC3\xA1t")) {
            size_t k = i + 1 + strlen("at\xC3\xA1ly\xC3\xA1t");
            if (k < b.n && sp(b.t[k]) && bat(b, bskip(b, k), "veszti")) {
                *fs = i;
                *fe = bskip(b, k) + 6;
                *repeal = true;
                return true;
            }
        }
        static const char *const pairs[][3] = {
            {"szerint",
             "m\xC3\xB3"
             "dosul",
             ""},
            {"nem", "l\xC3\xA9p", "hat\xC3\xA1lyba"},
            {"sz\xC3\xB6veggel", "l\xC3\xA9p", "hat\xC3\xA1lyba"}};
        for (size_t p = 0; p < 3; p++) {
            if (!bat(b, i, pairs[p][0]) || (i > 0 && wordb(b.t[i - 1]) && b.t[i - 1] < 0x80))
                continue;
            size_t k = i + strlen(pairs[p][0]);
            if (k >= b.n || !sp(b.t[k]))
                continue;
            k = bskip(b, k);
            if (!bat(b, k, pairs[p][1]))
                continue;
            k += strlen(pairs[p][1]);
            if (pairs[p][2][0]) {
                if (k >= b.n || !sp(b.t[k]))
                    continue;
                k = bskip(b, k);
                if (!bat(b, k, pairs[p][2]))
                    continue;
                k += strlen(pairs[p][2]);
            }
            *fs = i;
            *fe = k;
            *repeal = false;
            return true;
        }
    }
    return false;
}

typedef struct {
    char **names;
    size_t n;
} qt_names;

/* Does the line at i read as an amending instruction? In its own clause
 * (bounded by end), a strict frame with an act named before it ("Hatályát
 * veszti a …": anywhere in the clause). */
static bool instruction_line(qt_text x, size_t i, size_t end, const qt_names *nm) {
    unsigned char buf[CLAUSE_MAX];
    size_t n = clause(x, i, end, buf);
    qt_buf b = {buf, n};
    size_t fs, fe;
    bool repeal;
    if (!frame(b, &fs, &fe, &repeal))
        return false;
    qt_buf before = {buf, repeal ? n : fs};
    return act_named(before, (const char *const *)nm->names, nm->n);
}

/* Does the declaration opening at p follow an act's title or citation: the
 * word before it is (a form of) törvény, rendelet, határozat, Törvénykönyv,
 * szabályzat? Institutions ("Kincstár") are not acts. */
static bool names_an_act(qt_text x, size_t p) {
    size_t e = p;
    while (e > 0 && sp(x.t[e - 1]))
        e--;
    size_t w = e;
    while (w > 0 && (wordb(x.t[w - 1]) || x.t[w - 1] >= 0x80))
        w--;
    static const char *const stems[] = {"t\xC3\xB6rv\xC3\xA9ny", "rendelet", "hat\xC3\xA1rozat",
                                        "T\xC3\xB6rv\xC3\xA9nyk\xC3\xB6nyv", "szab\xC3\xA1lyzat"};
    for (size_t k = 0; k < sizeof stems / sizeof *stems; k++)
        if (at(x, w, stems[k]))
            return true;
    return false;
}

/* An unlabelled line that may open an instruction: an article before a
 * capital or a digit ("A távhőszolgáltatási támogatásról szóló 51/2011. …",
 * "Az R1. 2. számú mellékletében …"), a stray mark before it ignored: any
 * word, a title opening in lowercase. The strict instruction test (a frame,
 * an act named before it) decides. */
static bool subject_line(qt_text x, size_t i) {
    size_t k = skip_hs(x, i);
    if (at(x, k, OPEN_Q))
        k = skip_hs(x, k + 3);
    if (k >= x.n || x.t[k] != 'A')
        return false;
    size_t a = k + 1;
    if (a < x.n && x.t[a] == 'z')
        a++;
    if (a >= x.n || x.t[a] != ' ')
        return false;
    a = skip_hs(x, a);
    /* a title opens in lowercase: "A távhőszolgáltatási támogatásról szóló …" */
    return a < x.n && (upper_at(x, a) || lower_at(x, a) || digit(x.t[a]));
}

/* "(a továbbiakban: Mt.)", "[a továbbiakban: …]": the short names declared. */
static cik_status declared(const cik_alloc *a, qt_text x, qt_names *out) {
    static const char decl[] = "a tov\xC3\xA1"
                               "bbiakban:";
    size_t cap = 0;
    for (size_t i = 1; i + sizeof decl < x.n; i++) {
        if ((x.t[i - 1] != '(' && x.t[i - 1] != '[') || !at(x, i, decl))
            continue;
        size_t s = skip_sp(x, i + sizeof decl - 1), e = s;
        while (e < x.n && e - s <= 60 && x.t[e] != ')' && x.t[e] != ']' && x.t[e] != '\n')
            e++;
        if (e >= x.n || (x.t[e] != ')' && x.t[e] != ']'))
            continue;
        while (e > s && sp(x.t[e - 1]))
            e--;
        if (e - s < 2 || !names_an_act(x, i - 1))
            continue;
        if (out->n == cap) {
            size_t nc = cap ? cap * 2 : 16, bytes;
            if (cik_mul_overflow(nc, sizeof *out->names, &bytes))
                return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "quote: too many short names");
            char **p = cik_realloc(a, out->names, bytes);
            if (!p)
                return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "quote: out of memory");
            out->names = p;
            cap = nc;
        }
        char *s1 = cik_realloc(a, NULL, e - s + 1);
        if (!s1)
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "quote: out of memory");
        memcpy(s1, x.t + s, e - s);
        s1[e - s] = '\0';
        out->names[out->n++] = s1;
    }
    return CIK_OK;
}

static void names_free(const cik_alloc *a, qt_names *nm) {
    for (size_t i = 0; i < nm->n; i++)
        cik_free(a, nm->names[i]);
    cik_free(a, nm->names);
}

/* ---- the analysis ------------------------------------------------------- */

static cik_status push_quote(const cik_alloc *a, qt_quotes *q, size_t open, size_t close,
                             bool block, qt_reason why) {
    if (q->n == q->cap) {
        size_t cap = q->cap ? q->cap * 2 : 64, bytes;
        if (cik_mul_overflow(cap, sizeof *q->q, &bytes))
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "quote: too many quotations");
        qt_quote *p = cik_realloc(a, q->q, bytes);
        if (!p)
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "quote: out of memory");
        q->q = p;
        q->cap = cap;
    }
    q->q[q->n++] = (qt_quote){open, close, (uint8_t)block, (uint8_t)why};
    return CIK_OK;
}

static cik_status push_gap(const cik_alloc *a, qt_quotes *q, const qt_quote *qq, size_t line) {
    if (q->ng == q->gcap) {
        size_t cap = q->gcap ? q->gcap * 2 : 8, bytes;
        if (cik_mul_overflow(cap, sizeof *q->g, &bytes))
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "quote: too many gaps");
        qt_gap *p = cik_realloc(a, q->g, bytes);
        if (!p)
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "quote: out of memory");
        q->g = p;
        q->gcap = cap;
    }
    q->g[q->ng++] = (qt_gap){qq->open, qq->close, line, qq->why};
    return CIK_OK;
}

/* " szöveg lép", " szövegrész helyébe", " szöveg,", " szövegrész a „": the
 * frame words that end an inline quotation the gazette left open. */
static bool frame_words(qt_text x, size_t i) {
    if (i >= x.n || !sp(x.t[i]))
        return false;
    size_t k = skip_sp(x, i);
    if (!at(x, k, "sz\xC3\xB6veg"))
        return false;
    k += strlen("sz\xC3\xB6veg");
    if (at(x, k, "r\xC3\xA9sz"))
        k += strlen("r\xC3\xA9sz");
    k = skip_sp(x, k);
    if (k < x.n && (x.t[k] == ',' || x.t[k] == ';'))
        return true;
    if (at(x, k, "l\xC3\xA9p") || at(x, k, "helyett") ||
        at(x, k,
           "hely\xC3\xA9"
           "be"))
        return true;
    /* "szövegrész a „…” szöveggel lép hatályba" */
    if (k < x.n && x.t[k] == 'a') {
        size_t z = k + 1;
        if (at(x, z, "z"))
            z++;
        if (z < x.n && sp(x.t[z]) && at(x, skip_sp(x, z), OPEN_Q))
            return true;
    }
    return false;
}

cik_status cik_quote_build(const cik_alloc *a, const unsigned char *text, size_t len,
                           const char *key, qt_quotes *out) {
    memset(out, 0, sizeof *out);
    qt_text x = {text, len};
    qt_names nm = {NULL, 0};
    cik_status st = declared(a, x, &nm);
    size_t depth = 0, start = 0;
    bool block = false;
    unsigned last[4] = {0, 0, 0, 0}; /* own labels seen outside quotations, by lb_kind */
    for (size_t i = 0; st == CIK_OK && i < len;) {
        if (i == 0 || text[i] == '\n') {
            size_t ls = text[i] == '\n' ? i + 1 : 0;
            if (depth && tabbed_heading(x, i)) {
                st = push_quote(a, out, start, i, block, QT_OWN_HEADING);
                depth = 0;
            }
            if (st == CIK_OK && own_annex(x, ls, key)) {
                if (depth) {
                    st = push_quote(a, out, start, i, block, QT_OWN_ANNEX);
                    depth = 0;
                }
                last[LB_NUM] = 0;
            }
            unsigned v = 0;
            size_t le = 0;
            lb_kind k = label_of(x, ls, &v, &le);
            /* an inline quotation never spans the instrument's own next section
             * heading followed by strong text: "5. § A …", "5. § (1) …", "5. § [" */
            if (st == CIK_OK && depth && !block && k == LB_SEC && last[LB_SEC] &&
                v == last[LB_SEC] + 1) {
                size_t p = skip_hs(x, le);
                if (p >= x.n || x.t[p] == '\n' || x.t[p] == '[' || upper_at(x, p) ||
                    at(x, p, "(1) ")) {
                    st = push_quote(a, out, start, i, false, QT_OWN_SECTION);
                    depth = 0;
                }
            }
            if (st == CIK_OK && depth && k != LB_NONE && v == last[k] + 1 &&
                instruction_line(x, ls, len, &nm)) {
                st = push_quote(a, out, start, i, block, QT_STRUCTURAL);
                depth = 0;
            }
            if (!depth && k != LB_NONE) {
                last[k] = v;
                if (k == LB_SEC) {
                    /* "22. § (1) …", "7. § (7) …": the section line opens with that paragraph */
                    size_t p = skip_hs(x, le);
                    unsigned pv = 0;
                    size_t pe = 0;
                    last[LB_PAR] = label_of(x, p, &pv, &pe) == LB_PAR ? pv : 0;
                }
            }
            if (st)
                break;
        }
        if (depth && !block && frame_words(x, i)) {
            st = push_quote(a, out, start, i, false, QT_FRAME);
            depth = 0;
            i++;
            continue;
        }
        if (at(x, i, OPEN_Q)) {
            size_t ls = i;
            while (ls > 0 && text[ls - 1] != '\n')
                ls--;
            bool at_ls = true;
            for (size_t k = ls; k < i; k++)
                if (!sp(text[k]))
                    at_ls = false;
            size_t le = i + 3;
            while (le < len && text[le] != '\n')
                le++;
            bool alone = at_ls;
            for (size_t k = i + 3; alone && k < le; k++)
                if (!sp(text[k]))
                    alone = false;
            if (depth && block && alone) {
                st = push_quote(a, out, start, i, true, QT_TABLE_MARK);
                depth = 0;
                i += 3;
                continue;
            }
            /* a mark followed by a space is a stray ("„ XII. FEJEZET"), unless
             * punctuation follows: „ , vagy …” opens with punctuation (rule M1) */
            bool stray = i + 4 < len && text[i + 3] == ' ' && text[i + 4] != ',' &&
                         text[i + 4] != '.' && text[i + 4] != ';' && text[i + 4] != ':';
            if (!stray && !(depth && block && at_ls)) {
                if (depth == 0) {
                    start = i;
                    block = at_ls;
                }
                depth++;
            }
            i += 3;
            continue;
        }
        size_t closer = 0;
        qt_reason why = QT_EXPLICIT;
        if (at(x, i, CLOSE_Q))
            closer = 3;
        else if (depth && !block && text[i] == '"') {
            closer = 1;
            why = QT_ALT_CLOSER;
        } else if (depth && !block && at(x, i, CLOSE_Q2)) {
            closer = 3;
            why = QT_ALT_CLOSER;
        }
        if (closer && depth) {
            if (--depth == 0)
                st = push_quote(a, out, start, i, block, why);
            i += closer;
            continue;
        }
        i++;
    }
    if (st == CIK_OK && depth)
        st = push_quote(a, out, start, len, block, QT_UNRESOLVED);
    /* gaps: a quotation holding an own-labelled line that reads as an
     * instruction. An explicit closing bounds the clause; a recovered or
     * unresolved one does not, so the instruction is read past it. */
    for (size_t q = 0; st == CIK_OK && q < out->n; q++) {
        const qt_quote *qq = &out->q[q];
        size_t bound = qq->why == QT_EXPLICIT ? qq->close : len;
        for (size_t i = qq->open; i < qq->close; i++) {
            if (text[i] != '\n')
                continue;
            unsigned v;
            size_t le;
            if ((label_of(x, i + 1, &v, &le) != LB_NONE || subject_line(x, i + 1)) &&
                instruction_line(x, i + 1, bound, &nm)) {
                st = push_gap(a, out, qq, i + 1);
                break;
            }
        }
    }
    names_free(a, &nm);
    if (st)
        cik_quote_free(a, out);
    return st;
}

void cik_quote_free(const cik_alloc *a, qt_quotes *q) {
    if (!q)
        return;
    cik_free(a, q->q);
    cik_free(a, q->g);
    memset(q, 0, sizeof *q);
}

const qt_quote *cik_quote_at(const qt_quotes *q, size_t i) {
    size_t lo = 0, hi = q->n;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        if (q->q[mid].close <= i)
            lo = mid + 1;
        else
            hi = mid;
    }
    if (lo < q->n && q->q[lo].open <= i && i < q->q[lo].close)
        return &q->q[lo];
    return NULL;
}

const char *cik_quote_reason(qt_reason r) {
    static const char *const names[QT_REASONS] = {"explicit",    "alt_closer",  "frame",
                                                  "table_mark",  "own_heading", "own_annex",
                                                  "own_section", "structural",  "unresolved"};
    return (unsigned)r < QT_REASONS ? names[r] : "?";
}
