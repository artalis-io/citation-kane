/*
 * Canonical hierarchical addresses (A2c): see addr.h.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "addr.h"

#include <string.h>

static bool is_digit(char c) {
    return c >= '0' && c <= '9';
}

static bool is_lower(char c) {
    return c >= 'a' && c <= 'z';
}

static bool is_upper(char c) {
    return c >= 'A' && c <= 'Z';
}

static bool is_roman(char c) {
    return c == 'I' || c == 'V' || c == 'X' || c == 'L' || c == 'C' || c == 'D' || c == 'M';
}

/* ---- label shapes -------------------------------------------------------------------- */

/* A number without leading zeros: the end of its digits, or 0 */
static size_t digits(const char *s, size_t i, size_t n) {
    size_t k = i;
    while (k < n && is_digit(s[k]))
        k++;
    return k > i && s[i] != '0' ? k : 0;
}

/* A number without leading zeros, or a Roman numeral. */
static size_t number_or_roman(const char *s, size_t i, size_t n) {
    size_t k = digits(s, i, n);
    if (k)
        return k;
    k = i;
    while (k < n && is_roman(s[k]))
        k++;
    return k > i ? k : 0;
}

/* "/A", "/c": a suffix of letters after a slash */
static size_t slash_suffix(const char *s, size_t i, size_t n) {
    if (i >= n || s[i] != '/')
        return i;
    size_t k = i + 1;
    while (k < n && (is_upper(s[k]) || is_lower(s[k])))
        k++;
    return k > i + 1 ? k : 0;
}

static bool label_ok(uint8_t kind, const char *l) {
    size_t n = strlen(l), k;
    if (n == 0 || n >= CA_LABEL_MAX)
        return false;
    switch (kind) {
    case CA_BOOK:
    case CA_PART:
        return digits(l, 0, n) == n;
    case CA_CHAPTER:
    case CA_SUBTITLE:
        k = number_or_roman(l, 0, n);
        return k && slash_suffix(l, k, n) == n;
    case CA_SECTION:
        k = digits(l, 0, n);
        if (k && k < n && l[k] == ':')
            k = digits(l, k + 1, n);
        return k && slash_suffix(l, k, n) == n;
    case CA_ARTICLE:
        for (k = 0; k < n; k++)
            if (!is_digit(l[k]) && !is_upper(l[k]))
                return false;
        return true;
    case CA_ANNEX:
        k = number_or_roman(l, 0, n);
        return k && slash_suffix(l, k, n) == n;
    case CA_PARAGRAPH:
        if (n < 3 || l[0] != '(' || l[n - 1] != ')')
            return false;
        k = digits(l, 1, n - 1);
        while (k && k < n - 1 && is_lower(l[k]))
            k++;
        return k == n - 1;
    case CA_POINT:
        if (l[n - 1] == ')') {
            for (k = 0; k + 1 < n; k++)
                if (!is_lower(l[k]))
                    return false;
            return n >= 2;
        }
        /* "3.", "3.7.", "II.2.5." is not a point label (it is outside the grammar) */
        k = 0;
        for (;;) {
            size_t e = digits(l, k, n);
            if (!e || e >= n || l[e] != '.')
                return false;
            k = e + 1;
            if (k == n)
                return true;
        }
    default:
        return false;
    }
}

static bool key_ok(const char *k) {
    size_t n = strlen(k);
    if (n == 0 || n >= CA_KEY_MAX)
        return false;
    for (size_t i = 0; i < n; i++)
        if (k[i] == ' ' || (unsigned char)k[i] < 0x21 || (unsigned char)k[i] > 0x7e)
            return false;
    if (!strcmp(k, "ALAPTV") || !strcmp(k, "?"))
        return true;
    return !strncmp(k, "TV/", 3) || !strncmp(k, "R/", 2) || !strncmp(k, "H/", 2) ||
           !strncmp(k, "EU/", 3);
}

/* ---- the grammar's order ------------------------------------------------------------- */

bool cik_addr_valid(const cik_addr *a) {
    if (!a || a->n > CA_DEPTH_MAX || memchr(a->instrument, '\0', CA_KEY_MAX) == NULL ||
        !key_ok(a->instrument))
        return false;
    size_t i = 0;
    uint8_t last_container = CA_NONE;
    for (; i < a->n && ca_is_container(a->e[i].kind); i++) {
        if (a->e[i].kind < last_container)
            return false;
        last_container = a->e[i].kind;
    }
    uint8_t head = CA_NONE;
    unsigned points = 0;
    bool para = false;
    for (size_t j = i; j < a->n; j++) {
        uint8_t k = a->e[j].kind;
        if (memchr(a->e[j].label, '\0', CA_LABEL_MAX) == NULL || !label_ok(k, a->e[j].label))
            return false;
        if (j == i) {
            if (k != CA_SECTION && k != CA_ARTICLE && k != CA_ANNEX && k != CA_POINT)
                return false;
            head = k;
            if (k == CA_POINT)
                points = 1;
            continue;
        }
        if (k == CA_PARAGRAPH) {
            if (para || points || (head != CA_SECTION && head != CA_ARTICLE))
                return false;
            para = true;
        } else if (k == CA_POINT) {
            if (++points > 2)
                return false;
        } else
            return false;
    }
    for (size_t j = 0; j < i; j++)
        if (memchr(a->e[j].label, '\0', CA_LABEL_MAX) == NULL ||
            !label_ok(a->e[j].kind, a->e[j].label))
            return false;
    return true;
}

/* ---- parse and format ---------------------------------------------------------------- */

static const struct {
    const char *prefix;
    uint8_t kind;
} prefixes[] = {{"konyv:", CA_BOOK},     {"resz:", CA_PART},    {"fejezet:", CA_CHAPTER},
                {"alcim:", CA_SUBTITLE}, {"cikk:", CA_ARTICLE}, {"melleklet:", CA_ANNEX}};

bool cik_addr_parse(const char *s, size_t n, cik_addr *out) {
    memset(out, 0, sizeof *out);
    if (!s)
        return false;
    size_t i = 0;
    while (i < n && s[i] != ' ')
        i++;
    if (i == 0 || i >= CA_KEY_MAX)
        return false;
    memcpy(out->instrument, s, i);
    while (i < n) {
        if (s[i] != ' ' || i + 1 >= n || out->n >= CA_DEPTH_MAX)
            goto bad;
        i++;
        ca_elem *e = &out->e[out->n];
        size_t b = i;
        if (s[i] == '\xC2' && i + 2 < n && s[i + 1] == '\xA7' && s[i + 2] == ' ') { /* "§ " */
            e->kind = CA_SECTION;
            b = i + 3;
        } else if (s[i] == '(') {
            e->kind = CA_PARAGRAPH;
        } else {
            for (size_t p = 0; p < sizeof prefixes / sizeof prefixes[0]; p++) {
                size_t pl = strlen(prefixes[p].prefix);
                if (n - i > pl && !memcmp(s + i, prefixes[p].prefix, pl)) {
                    e->kind = prefixes[p].kind;
                    b = i + pl;
                    break;
                }
            }
            if (e->kind == CA_NONE)
                e->kind = CA_POINT;
        }
        size_t t = b;
        while (t < n && s[t] != ' ')
            t++;
        if (t == b || t - b >= CA_LABEL_MAX)
            goto bad;
        memcpy(e->label, s + b, t - b);
        out->n++;
        i = t;
    }
    if (!cik_addr_valid(out))
        goto bad;
    return true;
bad:
    memset(out, 0, sizeof *out);
    return false;
}

size_t cik_addr_format(const cik_addr *a, char *buf, size_t cap) {
    if (!buf || cap == 0)
        return 0;
    buf[0] = '\0';
    if (!cik_addr_valid(a))
        return 0;
    size_t len = strlen(a->instrument);
    if (len + 1 > cap)
        return 0;
    memcpy(buf, a->instrument, len);
    for (size_t j = 0; j < a->n; j++) {
        const char *pre = "";
        uint8_t k = a->e[j].kind;
        if (k == CA_SECTION)
            pre = "\xC2\xA7 ";
        for (size_t p = 0; p < sizeof prefixes / sizeof prefixes[0]; p++)
            if (prefixes[p].kind == k)
                pre = prefixes[p].prefix;
        size_t pl = strlen(pre), ll = strlen(a->e[j].label);
        if (len + 1 + pl + ll + 1 > cap) {
            buf[0] = '\0';
            return 0;
        }
        buf[len++] = ' ';
        memcpy(buf + len, pre, pl);
        len += pl;
        memcpy(buf + len, a->e[j].label, ll);
        len += ll;
    }
    buf[len] = '\0';
    return len;
}

/* ---- label order --------------------------------------------------------------------- */

static unsigned roman_value(const char *s, size_t n, bool *ok) {
    unsigned v = 0, prev = 0;
    *ok = n > 0;
    for (size_t i = n; i-- > 0;) {
        unsigned d;
        switch (s[i]) {
        case 'I':
            d = 1;
            break;
        case 'V':
            d = 5;
            break;
        case 'X':
            d = 10;
            break;
        case 'L':
            d = 50;
            break;
        case 'C':
            d = 100;
            break;
        case 'D':
            d = 500;
            break;
        case 'M':
            d = 1000;
            break;
        default:
            *ok = false;
            return 0;
        }
        if (d < prev)
            v -= d;
        else {
            v += d;
            prev = d;
        }
    }
    return v;
}

/* A label as a key: up to 6 numbers, then a letter suffix. */
typedef struct {
    unsigned num[6];
    size_t nn;
    char suffix[CA_LABEL_MAX];
    int form; /* 1 numbered, 2 lettered */
} label_key;

static bool key_of(uint8_t kind, const char *l, label_key *k) {
    memset(k, 0, sizeof *k);
    size_t n = strlen(l), i = 0;
    if (n == 0 || !label_ok(kind, l))
        return false;
    if (kind == CA_PARAGRAPH) {
        i = 1;
        n--;
    }
    if (kind == CA_POINT && l[n - 1] == ')') {
        k->form = 2;
        memcpy(k->suffix, l, n - 1);
        return true;
    }
    k->form = 1;
    while (i < n && k->nn < 6) {
        if (is_digit(l[i])) {
            unsigned v = 0;
            while (i < n && is_digit(l[i]) && v < 100000000u)
                v = v * 10 + (unsigned)(l[i++] - '0');
            k->num[k->nn++] = v;
        } else if (is_roman(l[i]) && (kind == CA_CHAPTER || kind == CA_SUBTITLE ||
                                      kind == CA_ANNEX || kind == CA_ARTICLE)) {
            size_t b = i;
            while (i < n && is_roman(l[i]))
                i++;
            bool ok;
            unsigned v = roman_value(l + b, i - b, &ok);
            if (!ok)
                return false;
            k->num[k->nn++] = v;
        } else
            break;
        if (i < n && (l[i] == ':' || l[i] == '.'))
            i++;
        else
            break;
    }
    if (i < n && l[i] == '/')
        i++;
    size_t sl = 0;
    while (i < n && sl + 1 < CA_LABEL_MAX)
        k->suffix[sl++] = l[i++];
    return k->nn > 0 || kind == CA_ARTICLE;
}

int cik_label_cmp(uint8_t kind, const char *a, const char *b) {
    label_key x, y;
    if (!key_of(kind, a, &x) || !key_of(kind, b, &y) || x.form != y.form)
        return 2;
    for (size_t i = 0; i < x.nn || i < y.nn; i++) {
        if (i >= x.nn)
            return -1; /* "3." before "3.7." */
        if (i >= y.nn)
            return 1;
        if (x.num[i] != y.num[i])
            return x.num[i] < y.num[i] ? -1 : 1;
    }
    int c = strcmp(x.suffix, y.suffix);
    return c < 0 ? -1 : c > 0 ? 1 : 0;
}

/* ---- containment --------------------------------------------------------------------- */

size_t cik_addr_first_unit(const cik_addr *a) {
    size_t i = 0;
    while (i < a->n && ca_is_container(a->e[i].kind))
        i++;
    return i;
}

static bool same_elem(const ca_elem *x, const ca_elem *y) {
    return x->kind == y->kind && cik_label_cmp(x->kind, x->label, y->label) == 0;
}

/* Every container of a is among b's, and a's units are a prefix of b's. */
static bool contains_or_equal(const cik_addr *a, const cik_addr *b) {
    if (strncmp(a->instrument, b->instrument, CA_KEY_MAX) != 0)
        return false;
    size_t ua = cik_addr_first_unit(a), ub = cik_addr_first_unit(b);
    for (size_t i = 0; i < ua; i++) {
        bool found = false;
        for (size_t j = 0; j < ub && !found; j++)
            found = same_elem(&a->e[i], &b->e[j]);
        if (!found)
            return false;
    }
    if (a->n - ua > b->n - ub)
        return false;
    for (size_t i = 0; i < a->n - ua; i++)
        if (!same_elem(&a->e[ua + i], &b->e[ub + i]))
            return false;
    return true;
}

ca_relation cik_addr_relation(const cik_addr *a, const cik_addr *b) {
    if (!cik_addr_valid(a) || !cik_addr_valid(b))
        return CA_DISJOINT;
    bool ab = contains_or_equal(a, b), ba = contains_or_equal(b, a);
    if (ab && ba)
        return CA_EQUAL;
    if (ab)
        return CA_CONTAINS;
    if (ba)
        return CA_INSIDE;
    return CA_DISJOINT;
}

bool cik_addr_within(const cik_addr *inner, const cik_addr *outer) {
    ca_relation r = cik_addr_relation(inner, outer);
    return r == CA_EQUAL || r == CA_INSIDE;
}
