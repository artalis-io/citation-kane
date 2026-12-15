/*
 * Commencement clauses, discovered and read by the verifier (A2c, C1;
 * docs/design/a2c-evidence.md § 3), and its own civil calendar (assurance
 * item D).
 *
 * Discovery is the verifier's own: every "lép(nek) hatályba" of the
 * instrument outside its own quotations is a commencement sentence, whatever
 * the parser proposed. A sentence is read into a clause (selectors, time,
 * exceptions), set aside as foreign when it plainly speaks of another
 * instrument's provisions, or counted unreadable. An unreadable sentence
 * leaves every date of the instrument unconfirmed: a missed exception or a
 * missed competing clause can never let a date through.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "verify.h"

#include <stdlib.h>

#include <stdio.h>
#include <string.h>

/* ---- bytes ------------------------------------------------------------------------------------
 */

static bool is_ws(unsigned char c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\f';
}

static bool is_digit(unsigned char c) {
    return c >= '0' && c <= '9';
}

static bool is_upper_at(const unsigned char *t, size_t len, size_t i) {
    if (i >= len)
        return false;
    unsigned char c = t[i];
    if (c >= 'A' && c <= 'Z')
        return true;
    if (c == 0xC3 && i + 1 < len && t[i + 1] >= 0x80 && t[i + 1] <= 0x9F)
        return true;
    return c == 0xC5 && i + 1 < len && (t[i + 1] == 0x90 || t[i + 1] == 0xB0);
}

static bool is_letter(unsigned char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c >= 0x80;
}

static size_t match(const unsigned char *t, size_t len, size_t i, const char *s) {
    size_t n = strlen(s);
    return i + n <= len && memcmp(t + i, s, n) == 0 ? i + n : 0;
}

/* the first occurrence of s in [from, to), or SIZE_MAX */
static size_t find(const unsigned char *t, size_t from, size_t to, const char *s) {
    size_t n = strlen(s);
    for (size_t i = from; i + n <= to; i++)
        if (memcmp(t + i, s, n) == 0)
            return i;
    return SIZE_MAX;
}

static size_t find_word(const unsigned char *t, size_t from, size_t to, const char *s) {
    size_t n = strlen(s);
    for (size_t i = from; i + n <= to; i++)
        if (memcmp(t + i, s, n) == 0 && (i == from || !is_letter(t[i - 1])) &&
            (i + n == to || !is_letter(t[i + n])))
            return i;
    return SIZE_MAX;
}

/* ---- the civil calendar: src/verify/civil.c (item D) ----------------------------------------- */

static unsigned month_days(int y, unsigned m) {
    return cik_vf_month_days(y, m);
}

static void put_date(vf_time *t, long days) {
    int y;
    unsigned m, d;
    cik_vf_civil(days, &y, &m, &d);
    snprintf(t->date, sizeof t->date, "%04d-%02u-%02u", y, m, d);
}

static bool iso(const char *s, int *y, unsigned *m, unsigned *d) {
    if (!s || strlen(s) != 10 || s[4] != '-' || s[7] != '-')
        return false;
    for (int k = 0; k < 10; k++)
        if (k != 4 && k != 7 && !is_digit((unsigned char)s[k]))
            return false;
    *y = (s[0] - '0') * 1000 + (s[1] - '0') * 100 + (s[2] - '0') * 10 + (s[3] - '0');
    *m = (unsigned)((s[5] - '0') * 10 + (s[6] - '0'));
    *d = (unsigned)((s[8] - '0') * 10 + (s[9] - '0'));
    return *y >= 1600 && *y <= 2400 && *m >= 1 && *m <= 12 && *d >= 1 && *d <= month_days(*y, *m);
}

/* ---- times --------------------------------------------------------------------------------------
 */

static const char *const month_names[12] = {
    "janu\xC3\xA1r", "febru\xC3\xA1r",       "m\xC3\xA1rcius", "\xC3\xA1prilis",
    "m\xC3\xA1jus",  "j\xC3\xBAnius",        "j\xC3\xBAlius",  "augusztus",
    "szeptember",    "okt\xC3\xB3\x62\x65r", "november",       "december"};

static size_t number(const unsigned char *t, size_t len, size_t i, unsigned *v) {
    size_t k = i;
    unsigned n = 0;
    while (k < len && is_digit(t[k]) && k - i < 5)
        n = n * 10 + (unsigned)(t[k++] - '0');
    *v = n;
    return k > i ? k : 0;
}

/* "2017. április 1-jén", "2020. január 1. napján", "2015. január 1-jével": the
 * position after it, and the date; 0 when none starts at i. */
static size_t absolute_at(const unsigned char *t, size_t len, size_t i, int *y, unsigned *m,
                          unsigned *d) {
    unsigned yy, dd;
    size_t k = number(t, len, i, &yy);
    if (!k || k - i != 4 || k + 2 >= len || t[k] != '.' || t[k + 1] != ' ')
        return 0;
    k += 2;
    for (unsigned mo = 0; mo < 12; mo++) {
        size_t e = match(t, len, k, month_names[mo]);
        if (!e || e >= len || t[e] != ' ')
            continue;
        size_t e2 = number(t, len, e + 1, &dd);
        if (!e2 || dd < 1 || dd > 31)
            return 0;
        if (e2 < len && t[e2] == '-') {
            size_t w = e2 + 1;
            while (w < len && is_letter(t[w]))
                w++;
            /* "1-jén", "30-án", "15-én", "1-től": a time; "23-i" (an adjective) names a
             * date, not a commencement */
            if (w - e2 - 1 < 2 || match(t, len, e2 + 1, "i ") || (w - e2 == 2 && t[e2 + 1] == 'i'))
                return 0;
            *y = (int)yy;
            *m = mo + 1;
            *d = dd;
            return w;
        }
        if (match(t, len, e2, ". napj")) {
            size_t w = e2 + 2;
            while (w < len && is_letter(t[w]))
                w++;
            *y = (int)yy;
            *m = mo + 1;
            *d = dd;
            return w;
        }
        return 0;
    }
    return 0;
}

/* Hungarian ordinals 1-99 ("második", "tizenötödik", "harmincadik"). */
static size_t ordinal_at(const unsigned char *t, size_t len, size_t i, unsigned *v) {
    static const struct {
        const char *w;
        unsigned n;
    } whole[] = {{"els\xC5\x91", 1},       {"m\xC3\xA1sodik", 2}, {"tizedik", 10},
                 {"huszadik", 20},         {"harmincadik", 30},   {"negyvenedik", 40},
                 {"\xC3\xB6tvenedik", 50}, {"hatvanadik", 60},    {"hetvenedik", 70},
                 {"nyolcvanadik", 80},     {"kilencvenedik", 90}};

    static const struct {
        const char *w;
        unsigned n;
    } tens[] = {{"tizen", 10},   {"huszon", 20},       {"harminc", 30},
                {"negyven", 40}, {"\xC3\xB6tven", 50}, {"hatvan", 60},
                {"hetven", 70},  {"nyolcvan", 80},     {"kilencven", 90}};

    static const struct {
        const char *w;
        unsigned n;
    } units[] = {{"egyedik", 1},
                 {"kettedik", 2},
                 {"harmadik", 3},
                 {"negyedik", 4},
                 {"\xC3\xB6t\xC3\xB6"
                  "dik",
                  5},
                 {"hatodik", 6},
                 {"hetedik", 7},
                 {"nyolcadik", 8},
                 {"kilencedik", 9}};

    for (size_t k = 0; k < sizeof whole / sizeof whole[0]; k++) {
        size_t e = match(t, len, i, whole[k].w);
        if (e && (e >= len || !is_letter(t[e]))) {
            *v = whole[k].n;
            return e;
        }
    }
    size_t base = i;
    unsigned tv = 0;
    for (size_t k = 0; k < sizeof tens / sizeof tens[0]; k++) {
        size_t e = match(t, len, i, tens[k].w);
        if (e) {
            base = e;
            tv = tens[k].n;
            break;
        }
    }
    for (size_t k = 0; k < sizeof units / sizeof units[0]; k++) {
        size_t e = match(t, len, base, units[k].w);
        if (e && (e >= len || !is_letter(t[e]))) {
            if (tv == 0 && k == 0)
                return 0; /* "egyedik" alone is not used */
            *v = tv + units[k].n;
            return e;
        }
    }
    return 0;
}

/* Is the publication named before position k this instrument's own? The word
 * before it (an article skipped) is the instrument itself ("e rendelet", "Ez a
 * törvény"), or the end of the subject's designator ("a 9. § … az e rendelet",
 * "a 2. melléklet a"); any other noun names another document. */
static bool own_publication(const unsigned char *t, size_t b, size_t k) {
    size_t w = k;
    while (w > b && is_ws(t[w - 1]))
        w--;
    /* an article */
    if (w >= b + 2 && t[w - 1] == 'a' && (w - 2 < b || is_ws(t[w - 2]) || t[w - 2] == 0xE2))
        w -= 1;
    else if (w >= b + 3 && t[w - 1] == 'z' && t[w - 2] == 'a' && (w - 3 < b || is_ws(t[w - 3])))
        w -= 2;
    while (w > b && is_ws(t[w - 1]))
        w--;
    if (w == b)
        return true;
    size_t s = w;
    while (s > b &&
           (is_letter(t[s - 1]) || t[s - 1] == '-' || t[s - 1] == 0xA7 || t[s - 1] == 0xC2))
        s--;
    /* the instrument itself: the whole word ("rendelet", never "kormányhatározat") */
    static const char *const self_nouns[] = {"rendelet", "t\xC3\xB6rv\xC3\xA9ny",
                                             "hat\xC3\xA1rozat", "utas\xC3\xADt\xC3\xA1s"};
    for (size_t q = 0; q < sizeof self_nouns / sizeof self_nouns[0]; q++) {
        size_t n = strlen(self_nouns[q]);
        if (w - s == n && memcmp(t + s, self_nouns[q], n) == 0)
            return true;
    }
    /* the end of the subject's designator */
    static const char *const own[] = {"kiv\xC3\xA9tellel",
                                      "kiv\xC3\xA9telekkel",
                                      "kiv\xC3\xA9tel\xC3\xA9vel",
                                      "elt\xC3\xA9r\xC3\xA9sekkel",
                                      "\xC2\xA7",
                                      "-a",
                                      "-ai",
                                      "-e",
                                      "-ei",
                                      "pontja",
                                      "pontjai",
                                      "bekezd\xC3\xA9se",
                                      "bekezd\xC3\xA9sei",
                                      "mell\xC3\xA9klet",
                                      "mell\xC3\xA9klete",
                                      "mell\xC3\xA9kletei",
                                      "alc\xC3\xADm",
                                      "alc\xC3\xADme",
                                      "alpontja",
                                      "fejezet",
                                      "fejezete",
                                      "r\xC3\xA9sz",
                                      "r\xC3\xA9sze"};
    for (size_t q = 0; q < sizeof own / sizeof own[0]; q++) {
        size_t n = strlen(own[q]);
        if (w - s >= n && memcmp(t + w - n, own[q], n) == 0)
            return true;
    }
    /* a sentence's time with no subject before it ("(2) A … kihirdetését …"): a comma, a
     * dash */
    return t[w - 1] == ',' || t[w - 1] == 0x93;
}

/* The time a clause's words [b, e) state, before its verb. */
static vf_time read_time(const unsigned char *t, size_t b, size_t e, const char *promulgated) {
    vf_time out;
    memset(&out, 0, sizeof out);
    out.hour = 255;
    out.kind = VT_UNREAD;
    int py;
    unsigned pm, pd;
    bool prom = iso(promulgated, &py, &pm, &pd);
    /* a condition or a second event: never a date ("de legkorábban", "-val egyidejűleg") */
    if (find(t, b, e, "legkor\xC3\xA1\x62\x62\x61n") != SIZE_MAX ||
        find(t, b, e, "egyidej\xC5\xB1leg") != SIZE_MAX ||
        find(t, b, e, "hat\xC3\xA1lyba l\xC3\xA9p\xC3\xA9s\xC3\xA9vel") != SIZE_MAX ||
        find(t, b, e, "hat\xC3\xA1lybal\xC3\xA9p\xC3\xA9s\xC3\xA9vel") != SIZE_MAX) {
        out.kind = VT_EVENT;
        return out;
    }
    /* an hour: "… 0 órakor", "… 18.00 órakor" */
    size_t ho = find(t, b, e, "\xC3\xB3rakor");
    if (ho != SIZE_MAX) {
        size_t k = ho;
        while (k > b && t[k - 1] == ' ')
            k--;
        size_t s = k;
        while (s > b && (is_digit(t[s - 1]) || t[s - 1] == '.'))
            s--;
        unsigned h;
        size_t he = number(t, e, s, &h);
        if (!he || h > 23 ||
            (he < k && !(k - he == 3 && t[he] == '.' && t[he + 1] == '0' && t[he + 2] == '0')))
            return out; /* an hour it cannot read: unread */
        out.hour = (uint8_t)h;
    }
    size_t found = SIZE_MAX;
    int y = 0;
    unsigned m = 0, d = 0;
    for (size_t i = b; i < e; i++) {
        if (i > b && is_digit(t[i - 1]))
            continue;
        int yy;
        unsigned mm, dd;
        if (absolute_at(t, e, i, &yy, &mm, &dd)) {
            if (found != SIZE_MAX)
                return out; /* two dates in one clause: unread */
            found = i;
            y = yy;
            m = mm;
            d = dd;
        }
    }
    if (found != SIZE_MAX) {
        if (y < 1600 || y > 2400 || d > month_days(y, m))
            return out;
        out.kind = VT_DATE;
        snprintf(out.date, sizeof out.date, "%04d-%02u-%02u", y, m, d);
        return out;
    }
    /* relative to promulgation or publication */
    static const char *const rel[] = {
        "kihirdet\xC3\xA9s\xC3\xA9t k\xC3\xB6vet\xC5\x91",
        "kihirdet\xC3\xA9st k\xC3\xB6vet\xC5\x91",
        "k\xC3\xB6zz\xC3\xA9t\xC3\xA9tel\xC3\xA9t k\xC3\xB6vet\xC5\x91"};
    for (size_t r = 0; r < sizeof rel / sizeof rel[0]; r++) {
        size_t k = find(t, b, e, rel[r]);
        if (k == SIZE_MAX)
            continue;
        if (!prom || !own_publication(t, b, k)) {
            out.kind =
                VT_EVENT; /* another document's publication ("… kormányhatározat közzétételét") */
            return out;
        }
        size_t i = k + strlen(rel[r]);
        while (i < e && is_ws(t[i]))
            i++;
        unsigned n = 1;
        size_t w;
        if ((w = number(t, e, i, &n)) && w < e && t[w] == '.')
            i = w + 1;
        else if ((w = ordinal_at(t, e, i, &n)))
            i = w;
        else
            n = 1;
        while (i < e && is_ws(t[i]))
            i++;
        long base = cik_vf_days(py, pm, pd);
        if (match(t, e, i, "napon")) {
            out.kind = VT_DATE;
            put_date(&out, base + (long)n);
            return out;
        }
        if (match(t, e, i, "h\xC3\xB3nap els\xC5\x91 napj\xC3\xA1n") ||
            match(t, e, i, "h\xC3\xB3nap 1. napj\xC3\xA1n")) {
            unsigned months = pm - 1 + n;
            int yy = py + (int)(months / 12);
            unsigned mm = months % 12 + 1;
            out.kind = VT_DATE;
            if (yy < 1 || yy > 9999)
                return out; /* outside the civil calendar's range: not read */
            snprintf(out.date, sizeof out.date, "%04d-%02u-01", yy, mm % 100u);
            return out;
        }
        return out; /* "követő" something it does not read */
    }
    if (find(t, b, e, "kihirdet\xC3\xA9se napj\xC3\xA1n") != SIZE_MAX ||
        find(t, b, e, "k\xC3\xB6zz\xC3\xA9t\xC3\xA9tele napj\xC3\xA1n") != SIZE_MAX) {
        if (!prom)
            return out;
        out.kind = VT_DATE;
        memcpy(out.date, promulgated, 10);
        out.date[10] = '\0';
        return out;
    }
    /* "… követő napon", "… napján" with any other event */
    if (find(t, b, e, "k\xC3\xB6vet\xC5\x91") != SIZE_MAX ||
        find(t, b, e, "napj\xC3\xA1n") != SIZE_MAX || find(t, b, e, "napon") != SIZE_MAX ||
        find(t, b, e, "kor ") != SIZE_MAX || find(t, b, e, "esetén") != SIZE_MAX)
        out.kind = VT_EVENT;
    return out;
}

/* ---- the subject -------------------------------------------------------------------------------
 */

static const char *const SELF[] = {"Ez a rendelet",
                                   "Ez a t\xC3\xB6rv\xC3\xA9ny",
                                   "E rendelet",
                                   "E t\xC3\xB6rv\xC3\xA9ny",
                                   "Ez a hat\xC3\xA1rozat",
                                   "E hat\xC3\xA1rozat",
                                   "A rendelet",
                                   "A t\xC3\xB6rv\xC3\xA9ny",
                                   "e rendelet",
                                   "e t\xC3\xB6rv\xC3\xA9ny",
                                   "Ez az utas\xC3\xADt\xC3\xA1s",
                                   "Ez a hat\xC3\xA1rozat"};

/* an instrument other than this one, designated in [b, e) */
static bool foreign_designation(const unsigned char *t, size_t b, size_t e) {
    if (find_word(t, b, e, "sz\xC3\xB3l\xC3\xB3") != SIZE_MAX ||
        find(t, b, e, "\xC3\xA9vi ") != SIZE_MAX)
        return true;
    /* an abbreviation: a capitalised word ending in a dot, not a sentence's end ("Mód.r.", "Kr.")
     */
    for (size_t i = b; i + 1 < e; i++) {
        if (t[i] != '.' || i == b || !(is_letter(t[i - 1]) || is_digit(t[i - 1])) ||
            !(i + 1 < e && t[i + 1] == ' '))
            continue;
        size_t w = i;
        while (w > b && (is_letter(t[w - 1]) || is_digit(t[w - 1]) || t[w - 1] == '.'))
            w--;
        /* "R7.", "Ptk.": a capital first, and a letter right after it (never a number "12.") */
        if (is_upper_at(t, e, w) && i - w <= 12 && w + 1 < i && !is_digit(t[w]))
            return true;
    }
    return false;
}

static bool path_to_sel(const vf_path *p, vf_sel *s) {
    memset(s, 0, sizeof *s);
    if (p->title || p->n == 0 || p->n > VF_STEPS_MAX)
        return false;
    if (p->s[0].kind == CA_SUBTITLE || p->s[0].kind == CA_CHAPTER) {
        if (p->n != 1)
            return false;
        s->type = VS_CONTAINER;
        s->n = 1;
        s->s[0] = p->s[0];
        return true;
    }
    s->type = VS_UNITS;
    s->n = p->n;
    for (unsigned k = 0; k < p->n; k++)
        s->s[k] = p->s[k];
    return true;
}

static size_t designator_word_only(const unsigned char *t, size_t b, size_t e);

/* A designator word ("§", "bekezdés", "pont", "melléklet", "alcím", "fejezet")
 * in [b, e), or a number, or a point's label ("c–", "f)"): a unit named there
 * that no chain read ("a 26 és 27. §", "a 41. § c–f) pontja"). */
static size_t designator_word(const unsigned char *t, size_t b, size_t e) {
    for (size_t i = b; i < e; i++) {
        if (is_digit(t[i]))
            return i;
        if (t[i] >= 'a' && t[i] <= 'z' && (i == b || !is_letter(t[i - 1]))) {
            size_t k = i;
            while (k < e && t[k] >= 'a' && t[k] <= 'z' && k - i < 3)
                k++;
            if (k < e && (t[k] == ')' || match(t, e, k, "\xE2\x80\x93") || t[k] == '-'))
                return i;
        }
    }
    return designator_word_only(t, b, e);
}

static size_t designator_word_only(const unsigned char *t, size_t b, size_t e) {
    static const char *const w[] = {"\xC2\xA7",         "bekezd\xC3\xA9s", "pont",
                                    "mell\xC3\xA9klet", "alc\xC3\xADm",    "fejezet"};
    for (size_t i = b; i < e; i++)
        for (size_t k = 0; k < sizeof w / sizeof w[0]; k++)
            if (match(t, e, i, w[k]))
                return i;
    return SIZE_MAX;
}

/* Where the time expression begins in [b, e): a date, or the words that open a
 * relative or event time; e when none. */
static size_t time_start(const unsigned char *t, size_t b, size_t e) {
    size_t best = e;
    for (size_t i = b; i < e && i < best; i++) {
        int y;
        unsigned m, d;
        if ((i == b || !is_digit(t[i - 1])) && absolute_at(t, e, i, &y, &m, &d))
            best = i;
    }
    static const char *const w[] = {"kihirdet",
                                    "k\xC3\xB6zz\xC3\xA9t\xC3\xA9tel",
                                    "hat\xC3\xA1lybal\xC3\xA9p\xC3\xA9s",
                                    "hat\xC3\xA1lyba l\xC3\xA9p\xC3\xA9s",
                                    "napj\xC3\xA1n",
                                    "napon",
                                    "k\xC3\xB6vet\xC5\x91",
                                    "egyidej\xC5\xB1leg",
                                    "jogerő",
                                    "megsz\xC5\xB1n"};
    for (size_t k = 0; k < sizeof w / sizeof w[0]; k++) {
        size_t f = find(t, b, best, w[k]);
        if (f < best)
            best = f;
    }
    return best;
}

/* The selectors the chains read in [b, e) name; false when a path cannot be
 * one, or when a designator word in [b, e) lies outside every chain read (a
 * unit the grammar did not read: never dropped silently). */
/* A gap between the subject's chains: 0 when it holds only articles,
 * connectives, punctuation and item labels at a line's start; 1 when it holds a
 * number, a point's label or a designator word no chain read (an unread unit);
 * 2 when another word comes first (the subject has ended, at *stop). */
static int gap_kind(const unsigned char *t, size_t b, size_t e, size_t *stop) {
    static const char *const glue[] = {
        "a", "az", "A", "Az", "\xC3\xA9s", "valamint", "tov\xC3\xA1\x62\x62\xC3\xA1", "illetve"};
    for (size_t i = b; i < e;) {
        unsigned char ch = t[i];
        if (is_ws(ch) || ch == ',' || ch == ';' || ch == ':') {
            i++;
            continue;
        }
        size_t w = i;
        while (w < e && !is_ws(t[w]) && t[w] != ',' && t[w] != ';')
            w++;
        /* an item's label at a line's start ("\na) ", "\n3. ") */
        size_t ls = i;
        while (ls > 0 && (t[ls - 1] == ' ' || t[ls - 1] == '\t'))
            ls--;
        bool line_start = ls == 0 || t[ls - 1] == '\n';
        bool label = w > i && (t[w - 1] == ')' || (t[w - 1] == '.' && is_digit(t[i])));
        if (line_start && label) {
            i = w;
            continue;
        }
        bool is_glue = false;
        for (size_t k = 0; k < sizeof glue / sizeof glue[0]; k++)
            is_glue |= w - i == strlen(glue[k]) && memcmp(t + i, glue[k], w - i) == 0;
        if (is_glue) {
            i = w;
            continue;
        }
        if (designator_word(t, i, w) != SIZE_MAX)
            return 1;
        *stop = i;
        return 2;
    }
    return 0;
}

/* After the subject's end at b, designators up to the time's start at e are
 * allowed only as part of another document's description ("az … szóló 2024.
 * évi LXXX. törvény 127. §-a", "az (EU) 2018/1240 rendelet …"); this
 * instrument's own ("e rendelet 4. §-a") or a bare one is a unit unread. */
static bool describes_other(const unsigned char *t, size_t b, size_t e) {
    if (find_word(t, b, e, "e") != SIZE_MAX || find_word(t, b, e, "E") != SIZE_MAX ||
        find_word(t, b, e, "jelen") != SIZE_MAX)
        return false;
    if (foreign_designation(t, b, e))
        return true;
    static const char *const nouns[] = {"rendelet",
                                        "ir\xC3\xA1nyelv",
                                        "hat\xC3\xA1rozat",
                                        "meg\xC3\xA1llapod\xC3\xA1s",
                                        "egyezm\xC3\xA9ny",
                                        "szerz\xC5\x91\x64\xC3\xA9s",
                                        "t\xC3\xB6rv\xC3\xA9ny"};
    for (size_t k = 0; k < sizeof nouns / sizeof nouns[0]; k++)
        if (find(t, b, e, nouns[k]) != SIZE_MAX)
            return true;
    return false;
}

/* The selectors the chains read in [b, e) name: chains joined only by articles,
 * connectives and item labels. False when a path cannot be one, or when a
 * number, a point's label or a designator word lies between them unread (a
 * unit the grammar did not read: never dropped silently). Another word ends
 * the subject; what follows it is the time's own description. */
static bool chain_sels(const vf_context *c, size_t b, size_t e, vf_sel *out, size_t cap,
                       size_t *n) {
    *n = 0;
    vf_chain *ch = &c->scratch[0];
    e = time_start(c->t, b, e); /* the subject ends where its time begins */
    size_t covered = b;
    for (size_t i = b; i < e;) {
        if (!cik_vf_chain(c->t, c->len, i, e, ch) || ch->begin >= e) {
            size_t stop;
            return gap_kind(c->t, covered, e, &stop) != 1;
        }
        if (ch->overflow)
            return false; /* never a truncated list: a unit it lost could take another date */
        size_t stop;
        int g = gap_kind(c->t, covered, ch->begin, &stop);
        if (g == 1)
            return false;
        if (g == 2 && *n > 0)
            return describes_other(c->t, stop, e); /* the subject ended before this chain */
        for (size_t k = 0; k < ch->n; k++) {
            if (*n >= cap || !path_to_sel(&ch->p[k], &out[*n]))
                return false;
            (*n)++;
        }
        covered = ch->end;
        i = ch->end > i ? ch->end : i + 1;
    }
    size_t stop;
    return gap_kind(c->t, covered, e, &stop) != 1;
}

/* ---- sentences ------------------------------------------------------------------------------- */

/* The unit-opening line holding position i (its index), or SIZE_MAX. */
static size_t line_of(const vf_context *c, size_t i) {
    size_t lo = 0, hi = c->nlines;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        if (c->lines[mid].at <= i)
            lo = mid + 1;
        else
            hi = mid;
    }
    return lo ? lo - 1 : SIZE_MAX;
}

/* The sentence's start: after the unit's label, or after the previous sentence. */
static size_t sentence_start(const vf_context *c, size_t verb) {
    size_t li = line_of(c, verb), b = li == SIZE_MAX ? 0 : c->lines[li].at;
    /* skip the label(s) ("12. § (1) ") */
    size_t k = b;
    for (int round = 0; round < 3; round++) {
        size_t j = k;
        while (j < verb && (is_digit(c->t[j]) || c->t[j] == '/' ||
                            (c->t[j] >= 'A' && c->t[j] <= 'Z' && j > k && c->t[j - 1] == '/')))
            j++;
        if (j > k && j < verb && c->t[j] == '.') {
            /* "2013. szeptember 1-jén": a date, not a label */
            size_t w = j + 1;
            while (w < verb && is_ws(c->t[w]))
                w++;
            bool month = false;
            for (unsigned mo = 0; mo < 12; mo++)
                month |= match(c->t, verb, w, month_names[mo]) != 0;
            if (month)
                break;
            j++;
            while (j < verb && is_ws(c->t[j]))
                j++;
            if (match(c->t, verb, j, "\xC2\xA7"))
                j += 2; /* else "2. Ez a határozat …": a numbered point's label */
        } else if (j == k && k < verb && c->t[k] == '(') {
            while (j < verb && c->t[j] != ')')
                j++;
            if (j < verb)
                j++;
        } else if (j == k && k + 1 < verb && c->t[k] >= 'a' && c->t[k] <= 'z' && c->t[k + 1] == ')')
            j = k + 2;
        else
            break;
        while (j < verb && is_ws(c->t[j]))
            j++;
        k = j;
    }
    b = k;
    /* the last sentence end before the verb: ". X" after a letter or a closing bracket */
    for (size_t i = verb; i > b + 1; i--)
        if (c->t[i - 1] == ' ' && (c->t[i - 2] == '.' || c->t[i - 2] == ';') && i - 2 > b &&
            (is_letter(c->t[i - 3]) || c->t[i - 3] == ')') && is_upper_at(c->t, c->len, i) &&
            !cik_vf_quoted(c, i - 2)) {
            /* not an abbreviation ("Korm. rendelet"): the word before is longer than 4 letters */
            size_t w = i - 2;
            while (w > b && is_letter(c->t[w - 1]))
                w--;
            if (i - 2 - w > 4)
                return i;
        }
    return b;
}

static size_t sentence_end(const vf_context *c, size_t from) {
    for (size_t i = from; i < c->len; i++) {
        if (c->t[i] == '.' && (i + 1 >= c->len || is_ws(c->t[i + 1])) && !cik_vf_quoted(c, i)) {
            /* not a date's or a label's dot */
            if (i > 0 && is_digit(c->t[i - 1]))
                continue;
            return i;
        }
        size_t li = line_of(c, i);
        if (li != SIZE_MAX && c->lines[li].at == i && i > from &&
            (c->lines[li].kind == CA_SECTION || c->lines[li].kind == CA_PARAGRAPH))
            return i;
    }
    return c->len;
}

/* "– a (2) bekezdésben foglalt kivétellel –", "– a 3. § kivételével –": the exception's
 * chain [*xb, *xe) within the subject, and whether it names clauses ("foglalt",
 * "meghatározott") or units. Returns false when there is none. */
static bool exception_in(const unsigned char *t, size_t b, size_t e, size_t *xb, size_t *xe,
                         bool *of_clauses, size_t *wb, size_t *we) {
    size_t k = find(t, b, e, "kiv\xC3\xA9tel");
    if (k == SIZE_MAX)
        k = find(t, b, e,
                 "elt\xC3\xA9r\xC3\xA9s"); /* "– a (2) bekezdésben meghatározott eltérésekkel –" */
    if (k == SIZE_MAX)
        return false;
    /* its start: the dash or comma before it */
    /* a spaced dash (" – "), never a range's ("(2)–(4)") */
    size_t s = k;
    while (s > b && !(t[s - 1] == ',' || (s >= b + 4 && t[s - 4] == ' ' && t[s] == ' ' &&
                                          (memcmp(t + s - 3, "\xE2\x80\x93", 3) == 0 ||
                                           memcmp(t + s - 3, "\xE2\x88\x92", 3) == 0))))
        s--;
    size_t ke = k;
    while (ke < e && is_letter(t[ke]))
        ke++;
    *xb = s;
    *xe = k;
    *of_clauses = find(t, s, k, "foglalt") != SIZE_MAX ||
                  find(t, s, k, "meghat\xC3\xA1rozott") != SIZE_MAX ||
                  find(t, s, k, "szerinti") != SIZE_MAX || find(t, s, k, "ban ") != SIZE_MAX ||
                  find(t, s, k, "ben ") != SIZE_MAX;
    *wb = s;
    *we = ke;
    return true;
}

/* the clauses whose sentence lies in an own unit an exception names */
typedef struct {
    size_t sentence_b; /* the sentence of the clause */
    size_t para_line;  /* index of the unit-opening line it lies in */
} clause_where;

/* Sets aside a foreign sentence. Only one set aside on weak evidence (no other
 * instrument designated before its first designator) is kept for the
 * foreign-names guard; one whose other instrument is designated is not this
 * instrument's clause, whatever unit numbers it repeats. */
static int push_foreign(const cik_alloc *a, vf_clauses *cl, size_t *cap, size_t b, size_t e,
                        bool designated) {
    cl->foreign++;
    if (designated)
        return 0;
    if (cl->nfspan == *cap) {
        size_t nc = *cap ? *cap * 2 : 16, bytes;
        if (cik_mul_overflow(nc, 2 * sizeof *cl->fspan, &bytes))
            return 1;
        size_t *p = cik_realloc(a, cl->fspan, bytes);
        if (!p)
            return 1;
        cl->fspan = p;
        *cap = nc;
    }
    cl->fspan[2 * cl->nfspan] = b;
    cl->fspan[2 * cl->nfspan + 1] = e;
    cl->nfspan++;
    return 0;
}

static cik_status push_clause(const cik_alloc *a, vf_clauses *cl, size_t *cap, const vf_clause *c) {
    if (cl->n == *cap) {
        size_t nc = *cap ? *cap * 2 : 8, bytes;
        if (cik_mul_overflow(nc, sizeof *cl->c, &bytes))
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "verify: out of memory");
        vf_clause *p = cik_realloc(a, cl->c, bytes);
        if (!p)
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "verify: out of memory");
        cl->c = p;
        *cap = nc;
    }
    cl->c[cl->n++] = *c;
    return CIK_OK;
}

/* The section and paragraph labels of the unit holding position i: the
 * nearest section line and the nearest paragraph line after it. */
static void own_unit(const vf_context *c, size_t i, const vf_line **sec, const vf_line **para) {
    *sec = *para = NULL;
    size_t li = line_of(c, i);
    for (size_t k = li; k != SIZE_MAX; k--) {
        const vf_line *l = &c->lines[k];
        if (l->kind == CA_PARAGRAPH && !*para)
            *para = l;
        if (l->kind == CA_SECTION || l->kind == CA_ANNEX) {
            *sec = l->kind == CA_SECTION ? l : NULL;
            break;
        }
        if (k == 0)
            break;
    }
}

#define SELS_CAP 512u

/* A line, outside quotations and past the first, that is an instrument's own heading. */
static bool second_heading(const vf_context *c) {
    const unsigned char *t = c->t;
    for (size_t i = 1; i < c->len; i++) {
        if (t[i - 1] != '\n' || cik_vf_quoted(c, i) || i < 200)
            continue;
        size_t e = i;
        while (e < c->len && t[e] != '\n')
            e++;
        size_t z = e;
        while (z > i && is_ws(t[z - 1]))
            z--;
        if (z - i > 200)
            continue;
        /* a new instrument begins after the previous one's signature ("Áder János s. k.")
         * within the few lines before it; a cited title wrapped onto a line of its own
         * ("… szóló\n2011. évi CXII. törvény") has none */
        size_t back = i > 400 ? i - 400 : 0;
        if (find(t, back, i, "s. k.") == SIZE_MAX)
            continue;
        /* "2015. évi CXXIX. törvény" alone */
        if (z - i >= 18 && is_digit(t[i]) && is_digit(t[i + 3]) &&
            match(t, z, i + 4, ". \xC3\xA9vi ") && z >= i + 9 &&
            memcmp(t + z - 9, "t\xC3\xB6rv\xC3\xA9ny", 9) == 0) {
            bool roman_only = true;
            for (size_t k = i + 10; k + 9 < z && roman_only; k++)
                roman_only = t[k] == '.' || t[k] == ' ' || (t[k] >= 'C' && t[k] <= 'X');
            if (roman_only)
                return true;
        }
        /* "A Kormány 12/2020. (I. 31.) Korm. rendelete", "Az … miniszter 3/2021. (II. 5.) …
         * rendelete" */
        if ((match(t, z, i, "A ") || match(t, z, i, "Az ")) && find(t, i, z, ". (") != SIZE_MAX &&
            find(t, i, z, "/") != SIZE_MAX &&
            ((z >= i + 10 && memcmp(t + z - 10, "rendelete", 9) == 0 && t[z - 1] == 'e') ||
             (z >= i + 9 && memcmp(t + z - 9, "rendelete", 9) == 0) ||
             (z >= i + 11 && memcmp(t + z - 11, "hat\xC3\xA1rozata", 11) == 0)))
            return true;
    }
    return false;
}

/* Item I: does the instrument's own heading (its first line, a designation) agree with
 * the promulgation date the index gives? A decree or resolution prints its
 * date; an act only its year. No heading read: no disagreement found. */
static bool own_date_agrees(const vf_context *c, const char *promulgated) {
    int y;
    unsigned m, d;
    if (!iso(promulgated, &y, &m, &d))
        return true;
    /* the heading is the first line, ending with the designation ("2024. évi LXXIX.
     * törvény", "A Kormány 633/2022. (XII. 28.) Korm. rendelete"); a first line citing
     * another instrument ("Az Országgyűlés a … 2012. évi I. törvény (a továbbiakban: …)
     * módosítására …") is no heading */
    size_t eol = 0;
    while (eol < c->len && c->t[eol] != '\n')
        eol++;
    for (size_t i = 0; i < eol; i++) {
        vf_inst h;
        if (cik_vf_quoted(c, i) || !cik_vf_designation(c->t, c->len, i, &h))
            continue;
        size_t z = h.end;
        while (z < eol && (c->t[z] == ' ' || c->t[z] == '\t' || c->t[z] == '\r' || c->t[z] == '*'))
            z++;
        if (z != eol)
            return true; /* not a heading line: nothing to compare */
        const char *slash = strchr(h.key, '/');
        int hy = slash ? atoi(slash + 1) : 0;
        if (hy != y)
            return false;
        return h.month == 0 || (h.month == m && h.day == d);
    }
    return true;
}

cik_status cik_vf_clauses(const cik_alloc *a, const vf_context *c, const char *promulgated,
                          vf_clauses *out) {
    memset(out, 0, sizeof *out);
    out->own_date_mismatch = !own_date_agrees(c, promulgated);
    size_t cap = 0;
    /* working space, large: kept off the stack */
    vf_clause *work = cik_calloc(a, 3, sizeof *work);
    vf_sel *sels = cik_calloc(a, 2 * SELS_CAP, sizeof *sels);
    if (!work || !sels) {
        cik_free(a, work);
        cik_free(a, sels);
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "verify: out of memory");
    }
    vf_sel *xs = sels + SELS_CAP;
    cik_status result = CIK_OK;
    size_t fcap = 0;
    /* An extraction anomaly (item E): a second instrument's heading in the text ("2015.
     * évi CXXIX. törvény", "A Kormány 12/2020. (I. 31.) Korm. rendelete" on a line of
     * its own, outside quotations). Its clauses would date this instrument's units:
     * every date is unconfirmed. */
    if (second_heading(c)) {
        if (out->unreadable < 8) {
            out->unread_at[out->unreadable][0] = 0;
            out->unread_at[out->unreadable][1] = 0;
        }
        out->unreadable++;
    }
    /* Every "hatályba" outside quotations is accounted for: a verb ("lép(nek)
     * hatályba", "hatályba lép(nek)", across any white space), a noun ("hatályba
     * lépés", "hatályba léptető"), or it is unreadable. */
    for (size_t i = 0; i + 9 <= c->len; i++) {
        size_t hw = match(c->t, c->len, i, "hat\xC3\xA1lyba");
        if (!hw)
            hw = match(c->t, c->len, i, "Hat\xC3\xA1lyba");
        if (!hw || (i > 0 && is_letter(c->t[i - 1])) || cik_vf_quoted(c, i))
            continue;
        size_t v = SIZE_MAX, vl = 0;
        /* "lép(nek) hatályba": the verb before */
        size_t kb = i;
        while (kb > 0 && is_ws(c->t[kb - 1]))
            kb--;
        if (kb < i) {
            static const char *const before[] = {"l\xC3\xA9pnek", "l\xC3\xA9p"};
            for (size_t q = 0; q < 2 && v == SIZE_MAX; q++) {
                size_t n = strlen(before[q]);
                if (kb >= n && memcmp(c->t + kb - n, before[q], n) == 0 &&
                    (kb == n || !is_letter(c->t[kb - n - 1]))) {
                    v = kb - n;
                    vl = hw - v;
                }
            }
        }
        if (hw < c->len && is_letter(c->t[hw]))
            continue; /* "hatálybalépés": one word, a noun */
        /* "lépett hatályba", "léptek hatályba", "hatályba kell lépnie": a narrative or a
         * duty, never a commencement clause */
        {
            size_t kp = i;
            while (kp > 0 && is_ws(c->t[kp - 1]))
                kp--;
            static const char *const past[] = {"l\xC3\xA9pett", "l\xC3\xA9ptek", "l\xC3\xA9pjen",
                                               "l\xC3\xA9pjenek"};
            bool narrative = false;
            for (size_t q = 0; q < sizeof past / sizeof past[0]; q++) {
                size_t n = strlen(past[q]);
                narrative |= kp >= n && memcmp(c->t + kp - n, past[q], n) == 0;
            }
            size_t w2 = hw;
            while (w2 < c->len && is_ws(c->t[w2]))
                w2++;
            narrative |= match(c->t, c->len, w2, "kell") != 0 ||
                         match(c->t, c->len, w2, "l\xC3\xA9pett") != 0;
            if (narrative)
                continue;
        }
        if (v == SIZE_MAX) {
            size_t w = hw;
            while (w < c->len && is_ws(c->t[w]))
                w++;
            size_t le = match(c->t, c->len, w, "l\xC3\xA9p");
            if (le) {
                size_t z = le;
                while (z < c->len && is_letter(c->t[z]))
                    z++;
                if (z == le || (z - le == 3 && memcmp(c->t + le, "nek", 3) == 0)) {
                    v = i; /* "hatályba lép(nek)" */
                    vl = z - i;
                } else
                    continue; /* "hatályba lépés", "hatályba léptető", "hatályba lépő" */
            } else if (match(c->t, c->len, w, "l\xC3\xA9ptet"))
                continue; /* "hatályba léptetni": another's act */
            else if (match(c->t, c->len, w, "nem l\xC3\xA9p") && w + 7 < c->len &&
                     is_letter(c->t[w + 7]))
                continue; /* "hatályba nem lépéséről": a noun */
        }
        if (v == SIZE_MAX) {
            /* a "hatályba" it cannot place: unreadable */
            if (out->unreadable < 8) {
                out->unread_at[out->unreadable][0] = i;
                out->unread_at[out->unreadable][1] = hw;
            }
            out->unreadable++;
            continue;
        }
        if (cik_vf_quoted(c, v))
            continue;
        /* "nem lép hatályba": a cancelled commencement of another instrument's
         * provisions (an amendment), never this instrument's own clause */
        if (v >= 4 && (match(c->t, c->len, v - 4, "nem ") || match(c->t, c->len, v - 4, "Nem ")))
            continue;
        size_t b = sentence_start(c, v);
        size_t e = sentence_end(c, v + vl);
        /* "… a „X” szövegrész helyett a „Y” szöveggel lép hatályba", "… kiegészülve lép
         * hatályba": a pre-commencement change of another instrument's provision */
        if (find(c->t, b, v, "helyett") != SIZE_MAX ||
            find(c->t, b, v, "kieg\xC3\xA9sz\xC3\xBClve") != SIZE_MAX ||
            find(c->t, b, v, "sz\xC3\xB6veggel") != SIZE_MAX) {
            size_t first = v;
            vf_chain *fc0 = &c->scratch[1];
            if (cik_vf_chain(c->t, c->len, b, v, fc0) && fc0->begin < v)
                first = fc0->begin;
            if (push_foreign(a, out, &fcap, b, e, foreign_designation(c->t, b, first))) {
                result = cik_fail(CIK_ERROR_OUT_OF_MEMORY, "verify: out of memory");
                cik_vf_clauses_free(a, out);
                goto done;
            }
            i = v + vl;
            continue;
        }
        vf_clause *clp = &work[0];
#define cl (*clp)
        memset(&cl, 0, sizeof cl);
        cl.begin = b;
        cl.end = e;
        /* the time: from the subject's end to the verb */
        cl.time = read_time(c->t, b, v, out->own_date_mismatch ? "" : promulgated);
        /* the subject: the self designation, or the own units it names */
        size_t sb = b, se = v;
        size_t xb = 0, xe = 0, wb = 0, we = 0;
        bool of_clauses = false,
             has_exc = exception_in(c->t, b, v, &xb, &xe, &of_clauses, &wb, &we);
        bool partial_phrase = find(c->t, b, v, "meg\xC3\xA1llap\xC3\xADt\xC3\xB3") != SIZE_MAX ||
                              find(c->t, b, v, "meg\xC3\xA1llap\xC3\xADtott") != SIZE_MAX;
        bool self = false;
        size_t self_end = sb;
        bool self_seen = false;
        for (size_t k = 0; k < sizeof SELF / sizeof SELF[0]; k++)
            self_seen |= match(c->t, c->len, sb, SELF[k]) != 0;
        /* "… a (4) bekezdésben meghatározott kivétellel a 22. alcím …": an exception scoped
         * to one item of a specific clause's list, which the clause model cannot hold */
        if (has_exc && !self_seen && !partial_phrase) {
            if (out->unreadable < 8) {
                out->unread_at[out->unreadable][0] = b;
                out->unread_at[out->unreadable][1] = e;
            }
            out->unreadable++;
            i = v + vl;
            continue;
        }
        for (size_t k = 0; k < sizeof SELF / sizeof SELF[0]; k++)
            if (match(c->t, c->len, sb, SELF[k])) {
                self = true;
                self_end = sb + strlen(SELF[k]);
                break;
            }
        /* after the verb: a list of the units ("… lép hatályba: a) a 3. §, …") */
        size_t after_b = v + vl, after_e = e;
        bool list_after = false;
        for (size_t k = after_b; k < after_e && k < after_b + 4; k++)
            if (c->t[k] == ':' || c->t[k] == '\n')
                list_after = true;
        size_t ns = 0;
        bool ok = true;
        /* a partial dating names its own unit first; the rest is the amended act's */
        size_t partial_at = SIZE_MAX;
        bool partial_whole = false;
        if (partial_phrase) {
            size_t p1 = find(c->t, b, v, "meg\xC3\xA1llap\xC3\xADt\xC3\xB3"),
                   p2 = find(c->t, b, v, "meg\xC3\xA1llap\xC3\xADtott");
            partial_at = p1 < p2 ? p1 : p2;
            /* after the phrase only the amended act's designation may follow: a further
             * chain is the list going on ("… megállapított Eht. 149/A. § (2)–(11)
             * bekezdése, a 35–38. §, …"), which this reading cannot separate: unread */
            size_t ts = time_start(c->t, partial_at, v), nchains = 0, nsec = 0;
            char sec0[CA_LABEL_MAX] = "";
            vf_chain *qc = &c->scratch[1];
            for (size_t q = partial_at; q < ts && nchains < 3;) {
                if (!cik_vf_chain(c->t, c->len, q, ts, qc) || qc->begin >= ts)
                    break;
                nchains++;
                for (size_t z = 0; z < qc->n; z++) /* distinct section-level units */
                    if (qc->p[z].n && qc->p[z].s[0].level == 0 && strcmp(qc->p[z].s[0].lo, sec0)) {
                        memcpy(sec0, qc->p[z].s[0].lo, CA_LABEL_MAX);
                        nsec++;
                    }
                q = qc->end > q ? qc->end : q + 1;
            }
            if (nchains > 1 || nsec > 1) {
                if (out->unreadable < 8) {
                    out->unread_at[out->unreadable][0] = b;
                    out->unread_at[out->unreadable][1] = e;
                }
                out->unreadable++;
                i = v + vl;
                continue;
            }
            /* the units named before it; the last of them is dated only in part */
            if (!chain_sels(c, self ? self_end : sb, partial_at, sels, SELS_CAP, &ns) || ns == 0) {
                memset(&sels[0], 0, sizeof sels[0]);
                sels[0].type = VS_WHOLE; /* which own unit, unread: every carrier refuses */
                ns = 1;
                partial_whole = true;
            }
        } else if (self) {
            /* "A rendelet 1–12. §-a" (res-0141): the self designation, then units */
            size_t n2 = 0;
            size_t lim = has_exc ? wb : se;
            ok = chain_sels(c, self_end, lim, sels, SELS_CAP, &n2);
            if (ok && n2 == 0) {
                memset(&sels[0], 0, sizeof sels[0]);
                sels[0].type = VS_WHOLE;
                ns = 1;
            } else
                ns = n2;
        } else {
            size_t lim = has_exc ? wb : se;
            /* another instrument designated before the first designator ("A Ptk. 5. §-a",
             * "a … szóló törvény 3. §-a"); words after it (the time's own event) do not count */
            size_t first = lim;
            vf_chain *fc = &c->scratch[1];
            if (cik_vf_chain(c->t, c->len, sb, lim, fc) && fc->begin < lim)
                first = fc->begin;
            if (foreign_designation(c->t, sb, first)) {
                if (push_foreign(a, out, &fcap, b, e, true)) {
                    result = cik_fail(CIK_ERROR_OUT_OF_MEMORY, "verify: out of memory");
                    cik_vf_clauses_free(a, out);
                    goto done;
                }
                continue;
            }
            ok = chain_sels(c, sb, lim, sels, SELS_CAP, &ns);
            if (ok && ns == 0 && list_after)
                ok = chain_sels(c, after_b, after_e, sels, SELS_CAP, &ns);
            if (ok && ns == 0) {
                /* no designator and no self designation: a contract, a scheme ("a szerződés
                 * … lép hatályba") is foreign; anything else is unread */
                bool lower = sb < c->len && c->t[sb] >= 'a' && c->t[sb] <= 'z';
                if (find_word(c->t, sb, lim, "rendelkez\xC3\xA9sei") != SIZE_MAX || lower) {
                    ok = false;
                } else {
                    if (push_foreign(a, out, &fcap, b, e, false)) {
                        result = cik_fail(CIK_ERROR_OUT_OF_MEMORY, "verify: out of memory");
                        cik_vf_clauses_free(a, out);
                        goto done;
                    }
                    continue;
                }
            }
        }
        if (!ok) {
            if (out->unreadable < 8) {
                out->unread_at[out->unreadable][0] = b;
                out->unread_at[out->unreadable][1] = e;
            }
            out->unreadable++;
            continue;
        }
        if (ns > VF_SELS_MAX)
            ns = VF_SELS_MAX, out->unreadable++;
        cl.nsel = ns;
        memcpy(cl.sel, sels, ns * sizeof sels[0]);
        /* "A 19. §-nak az … megállapító rendelkezése", "az Nkt.-nak a 2. §-sal
         * megállapított 46/A. § (3) bekezdése": a part of an own unit's content. The
         * clause names that own unit only (the first chain); the rest is the amended
         * act's */
        if (partial_phrase && partial_whole)
            cl.partial = true;
        if (has_exc) {
            /* the exception's chain, relative to this clause's own section */
            size_t nx = 0;
            if (!chain_sels(c, xb, xe, xs, SELS_CAP, &nx) || nx == 0)
                cl.except_unread = true;
            else if (!of_clauses) {
                /* "– a 3. § kivételével –": units excepted by name */
                if (nx > VF_EXCEPTS_MAX)
                    cl.except_unread = true;
                else {
                    cl.nexs = nx;
                    memcpy(cl.exs, xs, nx * sizeof xs[0]);
                }
            } else {
                /* "– a (2) bekezdésben foglalt kivétellel –": the clauses those own units hold.
                 * Resolved after every clause is read (marked by the selectors here). */
                if (nx > VF_EXCEPTS_MAX)
                    cl.except_unread = true;
                else {
                    const vf_line *sec, *para;
                    own_unit(c, v, &sec, &para);
                    for (size_t k = 0; k < nx; k++) {
                        vf_sel *x = &xs[k];
                        /* a bare paragraph: of this section */
                        if (x->type == VS_UNITS && x->s[0].level == 1 && sec) {
                            if (x->n + 1u > (unsigned)VF_STEPS_MAX) {
                                cl.except_unread = true;
                                break;
                            }
                            memmove(&x->s[1], &x->s[0], x->n * sizeof x->s[0]);
                            memset(&x->s[0], 0, sizeof x->s[0]);
                            x->s[0].kind = CA_SECTION;
                            x->s[0].level = 0;
                            memcpy(x->s[0].lo, sec->label, CA_LABEL_MAX);
                            x->n++;
                        }
                        cl.exs[k] = *x;
                    }
                    cl.nexs = nx;
                    cl.nexc = 1; /* marker: resolve the units into clauses below */
                    cl.exc[0] = 0xFFFF;
                }
            }
        }
        cik_status st = CIK_OK;
        if (partial_phrase && !partial_whole) {
            /* "a 34. §-sal megállapított …": the last unit named before the phrase is dated
             * only in part; the others take the clause's time */
            vf_clause *pc = &work[2];
            *pc = cl;
            pc->nsel = 1;
            pc->sel[0] = cl.sel[cl.nsel - 1];
            pc->partial = true;
            pc->nexc = pc->nexs = 0;
            pc->except_unread = false;
            cl.nsel--;
            if (cl.nsel)
                st = push_clause(a, out, &cap, &cl);
            if (st == CIK_OK)
                st = push_clause(a, out, &cap, pc);
        } else
            st = push_clause(a, out, &cap, &cl);
#undef cl
        if (st != CIK_OK) {
            cik_vf_clauses_free(a, out);
            result = st;
            goto done;
        }
        i = v + vl;
    }
    /* exceptions of clauses: the clauses lying in the excepted own units */
    for (size_t k = 0; k < out->n; k++) {
        vf_clause *cl = &out->c[k];
        if (cl->nexc != 1 || cl->exc[0] != 0xFFFF)
            continue;
        cl->nexc = 0;
        bool hit[VF_EXCEPTS_MAX] = {false};
        for (size_t j = 0; j < out->n; j++) {
            if (j == k)
                continue;
            /* where clause j lies: its section and paragraph */
            const vf_line *sec, *para;
            own_unit(c, out->c[j].begin, &sec, &para);
            vf_loc where;
            memset(&where, 0, sizeof where);
            if (sec) {
                where.units.s[0].kind = CA_SECTION;
                memcpy(where.units.s[0].lo, sec->label, CA_LABEL_MAX);
                where.units.n = 1;
                if (para) {
                    where.units.s[1].kind = CA_PARAGRAPH;
                    where.units.s[1].level = 1;
                    memcpy(where.units.s[1].lo, para->label, CA_LABEL_MAX);
                    where.units.n = 2;
                }
            }
            bool in = false;
            for (size_t q = 0; q < cl->nexs; q++) {
                vf_clause *probe = &work[1];
                memset(probe, 0, sizeof *probe);
                probe->nsel = 1;
                probe->sel[0] = cl->exs[q];
                probe->time.kind = VT_DATE;
                vf_resolved r = cik_vf_resolve(probe, 1, &where);
                if (r.status == VR_TIME) {
                    in = true;
                    hit[q] = true;
                }
            }
            if (in) {
                if (cl->nexc >= VF_EXCEPTS_MAX) {
                    cl->except_unread = true;
                    break;
                }
                cl->exc[cl->nexc++] = (uint16_t)j;
            }
        }
        /* every unit the exception names holds a clause the verifier read; one that holds
         * none ("(3) …" with no commencement in it) is an exception it cannot read */
        for (size_t q = 0; q < cl->nexs && q < VF_EXCEPTS_MAX; q++)
            if (!hit[q])
                cl->except_unread = true;
        if (cl->nexc == 0)
            cl->except_unread = true;
        cl->nexs = 0; /* the units named the clauses, not the carriers */
    }
done:
    cik_free(a, work);
    cik_free(a, sels);
    return result;
}

void cik_vf_clauses_free(const cik_alloc *a, vf_clauses *cl) {
    if (cl->c)
        cik_free(a, cl->c);
    if (cl->fspan)
        cik_free(a, cl->fspan);
    memset(cl, 0, sizeof *cl);
}

/* ---- the carrier's location ------------------------------------------------------------------ */

/* A subtitle's heading: a numbered line ("3.") opening with a capital, followed by a
 * section's line. */
static bool subtitle_heading(const vf_context *c, size_t k) {
    if (k + 1 >= c->nlines)
        return false;
    const vf_line *l = &c->lines[k], *next = &c->lines[k + 1];
    size_t n = strlen(l->label);
    if (l->kind != CA_POINT || n < 2 || l->label[n - 1] != '.' || next->kind != CA_SECTION)
        return false;
    size_t p = l->at + n;
    while (p < c->len && (c->t[p] == ' ' || c->t[p] == '\t'))
        p++;
    return is_upper_at(c->t, c->len, p);
}

/* "36." → 36; 0 for "36/A." or a dotted label */
static unsigned heading_number(const char *l) {
    unsigned v = 0;
    size_t i = 0;
    for (; is_digit((unsigned char)l[i]); i++)
        v = v * 10 + (unsigned)(l[i] - '0');
    return l[i] == '.' && l[i + 1] == '\0' ? v : 0;
}

/* Is chapter label b the successor of a ("IV" → "V", "IV" → "IV/A", "IV/A" → "IV/B" or
 * "V")? */
static bool chapter_follows(const char *a, const char *b) {
    static const char *const r[] = {
        "",     "I",     "II",   "III", "IV",   "V",     "VI",     "VII",   "VIII", "IX", "X",
        "XI",   "XII",   "XIII", "XIV", "XV",   "XVI",   "XVII",   "XVIII", "XIX",  "XX", "XXI",
        "XXII", "XXIII", "XXIV", "XXV", "XXVI", "XXVII", "XXVIII", "XXIX",  "XXX"};
    char ra[CA_LABEL_MAX] = "", rb[CA_LABEL_MAX] = "";
    char sa = 0, sb = 0;
    sscanf(a, "%15[IVXLC]/%c", ra, &sa);
    sscanf(b, "%15[IVXLC]/%c", rb, &sb);
    int va = -1, vb = -1;
    for (int k = 1; k <= 30; k++) {
        if (!strcmp(r[k], ra))
            va = k;
        if (!strcmp(r[k], rb))
            vb = k;
    }
    if (va < 0 || vb < 0)
        return false;
    if (vb == va)
        return sb && (sa ? sb == sa + 1 : sb == 'A');
    return vb == va + 1 && !sb;
}

bool cik_vf_loc(const vf_context *c, const char *carrier, size_t carrier_begin, vf_loc *out) {
    memset(out, 0, sizeof *out);
    cik_addr a;
    if (!cik_addr_parse(carrier, strlen(carrier), &a))
        return false;
    size_t u = cik_addr_first_unit(&a);
    unsigned points = 0;
    for (size_t j = u; j < a.n && out->units.n < VF_STEPS_MAX; j++) {
        vf_step *s = &out->units.s[out->units.n++];
        s->kind = a.e[j].kind;
        s->level = (uint8_t)(a.e[j].kind == CA_PARAGRAPH ? 1
                             : a.e[j].kind == CA_POINT   ? 2 + points++
                                                         : 0);
        memcpy(s->lo, a.e[j].label, CA_LABEL_MAX);
    }
    /* the subtitle around it: the nearest numbered heading line before its section
     * whose next unit-opening line is a section and whose text opens with a capital.
     * Headings are numbered in sequence: when the next heading after the carrier skips
     * a number, a heading is hidden (inside a quotation the verifier's tracking misread)
     * and the placement is unknown: no subtitle, so a subtitle selector refuses */
    size_t li = line_of(c, carrier_begin);
    for (size_t k = li; k != SIZE_MAX && k > 0; k--) {
        const vf_line *l = &c->lines[k - 1];
        if (subtitle_heading(c, k - 1)) {
            unsigned before = heading_number(l->label), after = 0;
            for (size_t q = li + 1; q < c->nlines && !after; q++) {
                if (c->lines[q].kind == CA_ANNEX)
                    break;
                if (subtitle_heading(c, q))
                    after = heading_number(c->lines[q].label);
            }
            if (before && (!after || after == before + 1 || after == before) &&
                out->ncont < VF_CONTAINERS_MAX) {
                vf_step *s = &out->cont[out->ncont++];
                s->kind = CA_SUBTITLE;
                memcpy(s->lo, l->label, strlen(l->label) - 1);
            }
            break;
        }
        if (l->kind == CA_ANNEX)
            break;
    }
    /* the chapter around it: the nearest chapter heading before it, no annex between */
    for (size_t k = li; k != SIZE_MAX; k--) {
        const vf_line *l = &c->lines[k];
        if (l->kind == CA_ANNEX)
            break;
        if (l->kind == CA_CHAPTER) {
            /* the same sequence check: the next chapter heading is this one's successor */
            bool seq = true;
            for (size_t q = li + 1; q < c->nlines; q++) {
                if (c->lines[q].kind == CA_ANNEX)
                    break;
                if (c->lines[q].kind == CA_CHAPTER) {
                    seq = chapter_follows(l->label, c->lines[q].label);
                    break;
                }
            }
            if (seq && out->ncont < VF_CONTAINERS_MAX) {
                vf_step *s = &out->cont[out->ncont++];
                s->kind = CA_CHAPTER;
                memcpy(s->lo, l->label, CA_LABEL_MAX);
            }
            break;
        }
        if (k == 0)
            break;
    }
    return true;
}

/* Does a sentence set aside as foreign name a unit that covers x? Then the
 * classification is not trusted for x. */
bool cik_vf_foreign_names(const vf_context *c, const vf_clauses *cl, const vf_loc *x) {
    vf_chain *ch = &c->scratch[1];
    for (size_t k = 0; k < cl->nfspan; k++) {
        size_t b = cl->fspan[2 * k], e = cl->fspan[2 * k + 1];
        for (size_t i = b; i < e;) {
            if (!cik_vf_chain(c->t, c->len, i, e, ch) || ch->begin >= e)
                break;
            if (ch->overflow)
                return true;
            for (size_t q = 0; q < ch->n; q++) {
                vf_sel s;
                if (!path_to_sel(&ch->p[q], &s))
                    continue;
                if (s.type == VS_UNITS) {
                    /* the path names x, or lies inside it, or contains it */
                    size_t n = s.n < x->units.n ? s.n : x->units.n;
                    bool same = n > 0;
                    for (size_t z = 0; z < n && same; z++)
                        same = s.s[z].kind == x->units.s[z].kind &&
                               (cik_label_cmp(s.s[z].kind, s.s[z].lo, x->units.s[z].lo) == 0 ||
                                (s.s[z].hi[0] &&
                                 cik_label_cmp(s.s[z].kind, s.s[z].lo, x->units.s[z].lo) <= 0 &&
                                 cik_label_cmp(s.s[z].kind, x->units.s[z].lo, s.s[z].hi) <= 0));
                    if (same)
                        return true;
                }
            }
            i = ch->end > i ? ch->end : i + 1;
        }
    }
    return false;
}
