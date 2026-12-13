/*
 * The segmenter (version 2, A1): an instrument's units from its text.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 * The text is one instrument as tools/mk_instruments.py writes it from
 * Magyar Közlöny (pdftotext -raw, page furniture removed): unit labels start
 * lines. A label is taken only when it continues its level's numbering
 * (Jszr. § 109: 3, 3a, 4; 12, 12/A, 13), so a wrapped line that happens to
 * start "(2) bekezdés" or "b) pontja" is text. Lines inside quotation marks
 * („…”: new wording in an amending act) hold no labels of this instrument.
 * The signatures ("… s. k.,") end the body; annexes follow them.
 */
#include <stdio.h>
#include <string.h>

#include "segment.h"

/* Nesting levels; a unit closes every open unit at its level or below. */
enum {
    L_ANNEX = 0,
    L_BOOK,
    L_PART,
    L_CHAPTER,
    L_SUBTITLE,
    L_SECTION,
    L_PARAGRAPH,
    L_POINT,
    L_SUBPOINT,
    L_ITEM,
    L_COUNT
};

typedef struct {
    const unsigned char *t;
    size_t n;
} span;

/* ---- small readers --------------------------------------------------------------- */

static int is_digit_(unsigned char c) {
    return c >= '0' && c <= '9';
}

static int is_lower_ascii(unsigned char c) {
    return c >= 'a' && c <= 'z';
}

static int starts(span s, size_t at, const char *p) {
    size_t k = strlen(p);
    return at + k <= s.n && memcmp(s.t + at, p, k) == 0;
}

/* A number at s[*i], at most 6 digits. */
static int number(span s, size_t *i, unsigned *v) {
    size_t j = *i;
    unsigned x = 0;
    while (j < s.n && is_digit_(s.t[j]) && j - *i < 6)
        x = x * 10 + (unsigned)(s.t[j++] - '0');
    if (j == *i || (j < s.n && is_digit_(s.t[j])))
        return 0;
    *i = j;
    *v = x;
    return 1;
}

static size_t skip_blank(span s, size_t i) {
    while (i < s.n && (s.t[i] == ' ' || s.t[i] == '\t'))
        i++;
    return i;
}

/* A lower-case word start: ASCII, or a two-byte Hungarian lower-case vowel. */
static int lower_start(span s, size_t i) {
    if (i >= s.n)
        return 0;
    if (is_lower_ascii(s.t[i]))
        return 1;
    if (i + 1 < s.n && s.t[i] == 0xC3)
        return s.t[i + 1] >= 0xA0;
    return i + 1 < s.n && s.t[i] == 0xC5 && (s.t[i + 1] == 0x91 || s.t[i + 1] == 0xB1);
}

static const char *const ordinals[] = {
    "ELSŐ",         "MÁSODIK",       "HARMADIK",       "NEGYEDIK",        "ÖTÖDIK",
    "HATODIK",      "HETEDIK",       "NYOLCADIK",      "KILENCEDIK",      "TIZEDIK",
    "TIZENEGYEDIK", "TIZENKETTEDIK", "TIZENHARMADIK",  "TIZENNEGYEDIK",   "TIZENÖTÖDIK",
    "TIZENHATODIK", "TIZENHETEDIK",  "TIZENNYOLCADIK", "TIZENKILENCEDIK", "HUSZADIK"};

/* "ELSŐ RÉSZ" / "HATODIK KÖNYV": the ordinal's value, or 0. */
static unsigned ordinal_heading(span line, const char *word) {
    for (unsigned k = 0; k < sizeof ordinals / sizeof ordinals[0]; k++) {
        size_t n = strlen(ordinals[k]);
        if (starts(line, 0, ordinals[k]) && n < line.n && line.t[n] == ' ') {
            size_t w = skip_blank(line, n);
            size_t m = strlen(word);
            if (starts(line, w, word) && skip_blank(line, w + m) == line.n)
                return k + 1;
        }
    }
    return 0;
}

/* "II. FEJEZET" (or "Fejezet"): the Roman label's length, or 0. */
static size_t chapter_heading(span line) {
    size_t i = 0;
    while (i < line.n && strchr("IVXLC", line.t[i]))
        i++;
    if (i == 0 || i >= 6 || i + 1 >= line.n || line.t[i] != '.')
        return 0;
    size_t w = skip_blank(line, i + 1);
    if ((starts(line, w, "FEJEZET") || starts(line, w, "Fejezet")) &&
        skip_blank(line, w + 7) == line.n)
        return i;
    return 0;
}

/* ---- labels and their order --------------------------------------------------------- */

/* A section label "12", "12/A", "6:519", "6:519/A" at s[*i] followed by ". §". */
typedef struct {
    unsigned book, num;
    char suffix; /* 0 or 'A'..'Z' */
} sec_label;

/* A strong heading cannot be wrapped text: the line ends after "§", or a
 * capital letter, "(1)" or a bracketed title follows. */
static int strong_after(span line, size_t i);
static int letter_label(span line, char *l1, char *l2, size_t *after);

static int section_heading(span line, sec_label *out, size_t *after) {
    size_t i = 0;
    unsigned a, b = 0;
    if (!number(line, &i, &a))
        return 0;
    out->book = 0;
    if (i < line.n && line.t[i] == ':') {
        i++;
        if (!number(line, &i, &b))
            return 0;
        out->book = a;
        a = b;
    }
    out->num = a;
    out->suffix = 0;
    if (i + 1 < line.n && line.t[i] == '/' && line.t[i + 1] >= 'A' && line.t[i + 1] <= 'Z') {
        out->suffix = (char)line.t[i + 1];
        i += 2;
    }
    if (!starts(line, i, ". \xC2\xA7"))
        return 0;
    i += 4;
    /* a heading ends the line, or goes on with a space ("1. § (1) …", "6:519. § [Cím]");
       "150. §-a" is a citation */
    if (i < line.n && line.t[i] != ' ' && line.t[i] != '\t')
        return 0;
    i = skip_blank(line, i);
    /* "150. § (1) bekezdése" at a line start is wrapped text */
    if (starts(line, i, "(")) {
        size_t j = i + 1;
        unsigned p;
        if (number(line, &j, &p)) {
            while (j < line.n && is_lower_ascii(line.t[j]))
                j++;
            if (starts(line, j, ")") && lower_start(line, skip_blank(line, j + 1)))
                return 0;
        }
    }
    /* a section's text starts with a capital, "(1)", "[", a quotation mark or
       nothing: "1. § c) pontjában" in a preamble is a citation */
    char l1, l2;
    size_t la;
    span rest = {line.t + i, line.n - i};
    if (lower_start(line, i) || (rest.n && letter_label(rest, &l1, &l2, &la)))
        return 0;
    *after = i;
    return 1;
}

static int section_follows(const sec_label *prev, int have, const sec_label *x) {
    if (!have)
        return (x->num == 1 && !x->suffix) || (x->book && x->num == 1);
    if (x->book != prev->book) /* a new book starts its numbering again */
        return x->book == prev->book + 1 && x->num == 1 && !x->suffix;
    if (x->num == prev->num + 1 && !x->suffix)
        return 1;
    if (x->num == prev->num + 1 && x->suffix == 'A') /* 12, 13/A: 13 repealed earlier */
        return 0;
    return x->num == prev->num && x->suffix == (prev->suffix ? prev->suffix + 1 : 'A');
}

static int upper_start(span s, size_t i) {
    if (i >= s.n)
        return 0;
    if (s.t[i] >= 'A' && s.t[i] <= 'Z')
        return 1;
    if (i + 1 < s.n && s.t[i] == 0xC3)
        return s.t[i + 1] >= 0x80 && s.t[i + 1] < 0xA0;
    return i + 1 < s.n && s.t[i] == 0xC5 && (s.t[i + 1] == 0x90 || s.t[i + 1] == 0xB0);
}

static int strong_after(span line, size_t i) {
    return i >= line.n || line.t[i] == '[' || upper_start(line, i) || starts(line, i, "(1) ");
}

/* "(3)" or "(3a)" at the line start: its number and letter, and where the text starts. */
static int paragraph_label(span line, size_t at, unsigned *num, char *letter, size_t *after) {
    size_t i = at;
    if (i >= line.n || line.t[i] != '(')
        return 0;
    i++;
    if (!number(line, &i, num))
        return 0;
    *letter = 0;
    if (i < line.n && is_lower_ascii(line.t[i]))
        *letter = (char)line.t[i++];
    if (!starts(line, i, ")"))
        return 0;
    /* "(2)–(3) bekezdés": a range in a citation; a label is followed by a space */
    if (i + 1 < line.n && line.t[i + 1] != ' ' && line.t[i + 1] != '\t')
        return 0;
    i = skip_blank(line, i + 1);
    if (lower_start(line, i)) /* "(2) bekezdése": a citation, not a label */
        return 0;
    *after = i;
    return 1;
}

static int paragraph_follows(unsigned pn, char pl, int have, unsigned n, char l) {
    if (!have)
        return n == 1 && !l;
    if (n == pn + 1 && !l)
        return 1;
    return n == pn && l == (pl ? pl + 1 : 'a');
}

/* "b)" (one letter) or "ba)" (two) at the line start, not "b) pontja". */
static int letter_label(span line, char *l1, char *l2, size_t *after) {
    size_t i = 0;
    if (i >= line.n || !is_lower_ascii(line.t[i]))
        return 0;
    *l1 = (char)line.t[i++];
    *l2 = 0;
    if (i < line.n && is_lower_ascii(line.t[i]))
        *l2 = (char)line.t[i++];
    if (!starts(line, i, ")"))
        return 0;
    if (i + 1 < line.n && line.t[i + 1] != ' ' && line.t[i + 1] != '\t') /* "a)–c)" */
        return 0;
    i = skip_blank(line, i + 1);
    if (starts(line, i, "pont") || starts(line, i, "alpont"))
        return 0;
    *after = i;
    return 1;
}

/* "1." starting a numbered point or a subtitle: the number and where the rest starts. */
static int numbered_label(span line, unsigned *num, size_t *after) {
    size_t i = 0;
    if (!number(line, &i, num) || !starts(line, i, ". "))
        return 0;
    i = skip_blank(line, i + 2);
    if (i >= line.n || starts(line, i, "\xC2\xA7") || starts(line, i, "mell"))
        return 0;
    *after = i;
    return 1;
}

/* Where the text before a section heading at `at` stops belonging to the
 * previous unit: up to three title lines just above the heading (short, a
 * capital first, no closing punctuation: the Btk.'s unnumbered section
 * titles) belong to no provision. */
static size_t title_cut(span text, size_t at) {
    size_t cut = at;
    for (int k = 0; k < 3 && cut > 0; k++) {
        size_t e = cut - 1; /* the newline ending the previous line */
        size_t b = e;
        while (b > 0 && text.t[b - 1] != '\n')
            b--;
        span line = {text.t + b, e - b};
        size_t s0 = skip_blank(line, 0), n = line.n;
        while (n > s0 && (line.t[n - 1] == ' ' || line.t[n - 1] == '\t'))
            n--;
        if (n <= s0 || n - s0 > 160 || !upper_start(line, s0) || strchr(".:;,", line.t[n - 1]))
            break;
        span l2 = {line.t + s0, n - s0};
        unsigned pn, v;
        char pl;
        size_t pa;
        if (paragraph_label(l2, 0, &pn, &pl, &pa) || numbered_label(l2, &v, &pa) ||
            chapter_heading(l2))
            break;
        cut = b;
    }
    return cut;
}

/* ---- the unit list ------------------------------------------------------------------------- */

typedef struct {
    const cik_alloc *a;
    seg_units *out;
    const char *key;
    size_t open[L_COUNT]; /* index of the open unit at each level, or SIZE_MAX */
    uint32_t *seen;       /* section labels taken: an open-addressing set, 0 empty */
    size_t nseen, cap_seen;
} builder;

static uint32_t sec_code(const sec_label *x) {
    return ((x->book & 0xFFu) << 23 | (x->num & 0x3FFFFu) << 5 |
            (uint32_t)(x->suffix ? x->suffix - '@' : 0)) +
           1;
}

static int seen_has(const builder *b, uint32_t c) {
    if (!b->cap_seen)
        return 0;
    for (size_t k = (c * 2654435761u) & (b->cap_seen - 1);; k = (k + 1) & (b->cap_seen - 1)) {
        if (b->seen[k] == c)
            return 1;
        if (!b->seen[k])
            return 0;
    }
}

static cik_status seen_add(builder *b, uint32_t c) {
    if ((b->nseen + 1) * 2 > b->cap_seen) {
        size_t cap = b->cap_seen ? b->cap_seen * 2 : 512;
        uint32_t *t = cik_calloc(b->a, cap, sizeof *t);
        if (!t)
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "out of memory segmenting");
        for (size_t i = 0; i < b->cap_seen; i++)
            if (b->seen[i])
                for (size_t k = (b->seen[i] * 2654435761u) & (cap - 1);; k = (k + 1) & (cap - 1))
                    if (!t[k]) {
                        t[k] = b->seen[i];
                        break;
                    }
        cik_free(b->a, b->seen);
        b->seen = t;
        b->cap_seen = cap;
    }
    for (size_t k = (c * 2654435761u) & (b->cap_seen - 1);; k = (k + 1) & (b->cap_seen - 1))
        if (!b->seen[k]) {
            b->seen[k] = c;
            b->nseen++;
            return CIK_OK;
        }
}

static void close_from(builder *b, int level, size_t at) {
    for (int l = level; l < L_COUNT; l++)
        if (b->open[l] != SIZE_MAX) {
            b->out->u[b->open[l]].end = at;
            b->open[l] = SIZE_MAX;
        }
}

static const seg_unit *open_unit(const builder *b, int level) {
    return b->open[level] == SIZE_MAX ? NULL : &b->out->u[b->open[level]];
}

static cik_status push(builder *b, int level, seg_kind kind, size_t at, const char *label) {
    close_from(b, level, at);
    seg_units *o = b->out;
    if (o->n == o->cap) {
        size_t cap = o->cap ? o->cap * 2 : 256, bytes;
        if (cik_mul_overflow(cap, sizeof *o->u, &bytes))
            return cik_fail(CIK_ERROR_LIMIT, "too many units");
        seg_unit *u = cik_realloc(b->a, o->u, bytes);
        if (!u)
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "out of memory segmenting");
        o->u = u;
        o->cap = cap;
    }
    seg_unit *u = &o->u[o->n];
    memset(u, 0, sizeof *u);
    u->kind = kind;
    u->start = at;
    u->end = SIZE_MAX;
    u->parent = SIZE_MAX;
    for (int l = level - 1; l >= 0; l--)
        if (b->open[l] != SIZE_MAX) {
            u->parent = b->open[l];
            break;
        }
    snprintf(u->label, sizeof u->label, "%s", label);
    /* the address: structure units by their own label; provisions by the path
       from their section */
    const seg_unit *sec = open_unit(b, L_SECTION), *par = open_unit(b, L_PARAGRAPH),
                   *pt = open_unit(b, L_POINT);
    switch (kind) {
    case SEG_BOOK:
        snprintf(u->address, sizeof u->address, "%s konyv:%s", b->key, label);
        break;
    case SEG_PART:
    case SEG_CHAPTER: {
        /* parts and chapters restart in each book (the Ptk.): inside a book
           the address names it, or "resz:1" would be ambiguous */
        const seg_unit *book = open_unit(b, L_BOOK);
        const char *tag = kind == SEG_PART ? "resz" : "fejezet";
        if (book)
            snprintf(u->address, sizeof u->address, "%s %s:%s", book->address, tag, label);
        else
            snprintf(u->address, sizeof u->address, "%s %s:%s", b->key, tag, label);
        break;
    }
    case SEG_SUBTITLE:
        snprintf(u->address, sizeof u->address, "%s alcim:%s", b->key, label);
        break;
    case SEG_ANNEX:
        snprintf(u->address, sizeof u->address, "%s melleklet:%s", b->key, label);
        break;
    case SEG_SECTION:
        snprintf(u->address, sizeof u->address, "%s \xC2\xA7 %s", b->key, label);
        break;
    case SEG_PARAGRAPH:
        snprintf(u->address, sizeof u->address, "%s (%s)", sec ? sec->address : b->key, label);
        break;
    case SEG_POINT: {
        const seg_unit *up = par ? par : sec;
        int numeric = is_digit_((unsigned char)label[0]);
        snprintf(u->address, sizeof u->address, numeric ? "%s %s." : "%s %s)",
                 up ? up->address : b->key, label);
        break;
    }
    case SEG_SUBPOINT:
        snprintf(u->address, sizeof u->address, "%s %s)", pt ? pt->address : b->key, label);
        break;
    case SEG_ITEM: {
        const seg_unit *sp = open_unit(b, L_SUBPOINT);
        snprintf(u->address, sizeof u->address, "%s %s)", sp ? sp->address : b->key, label);
        break;
    }
    }
    b->open[level] = o->n++;
    return CIK_OK;
}

/* ---- the pass over the lines --------------------------------------------------------------- */

typedef struct {
    sec_label sec;
    int have_sec;
    unsigned para_n;
    char para_l;
    int have_para;
    char point_l;      /* last letter point, or 0 */
    unsigned point_n;  /* last numbered point, or 0 */
    char sub_l;        /* last subpoint's second letter, or 0 */
    char item_l;       /* last item's second letter, under a lettered subpoint */
    unsigned subtitle; /* last subtitle number, 0 before the first */
    int restart;       /* a book, part or chapter began since the last subtitle */
    int per_chapter;   /* subtitles have restarted at 1 (the Ptk.) */
} numbering;

/* Whether a section heading comes within the next few lines, before any other text
   that starts a unit: what makes "3. Értelmezési alapelvek" a subtitle. */
static int section_soon(span text, size_t from) {
    size_t i = from;
    for (int lines = 0; lines < 4 && i < text.n; lines++) {
        size_t e = i;
        while (e < text.n && text.t[e] != '\n')
            e++;
        span line = {text.t + i, e - i};
        size_t s = skip_blank(line, 0);
        span l2 = {line.t + s, line.n - s};
        sec_label x;
        size_t after;
        if (l2.n && section_heading(l2, &x, &after))
            return 1;
        unsigned pn;
        char pl;
        size_t pa;
        if (l2.n && (paragraph_label(l2, 0, &pn, &pl, &pa) || chapter_heading(l2)))
            return 0;
        i = e + 1;
    }
    return 0;
}

/* Updates the quote depth over a line; *block tells whether the outermost
 * open quote began a line (new wording) rather than mid-line (an inline
 * quote: a text replacement's old or new text). */
static void quotes(span line, int *depth, int *block) {
    for (size_t i = 0; i + 2 < line.n; i++) {
        if (line.t[i] == 0xE2 && line.t[i + 1] == 0x80 && line.t[i + 2] == 0x9E) {
            /* a quoted block of several paragraphs opens each of them and
               closes once ("„Munkahelyi bölcsőde" / "„44. § …”"): a mark
               opening a line inside an open block continues it */
            if (i == 0 && *depth > 0 && *block)
                continue;
            /* "„ XII. FEJEZET": a stray mark; an opening quote never has a
               space after it */
            if (i + 3 < line.n && line.t[i + 3] == ' ')
                continue;
            if (*depth == 0)
                *block = i == 0;
            (*depth)++;
        } else if (line.t[i] == 0xE2 && line.t[i + 1] == 0x80 && line.t[i + 2] == 0x9D &&
                   *depth > 0)
            (*depth)--;
    }
}

static int signature(span line) {
    for (size_t i = 0; i + 4 < line.n; i++)
        if (memcmp(line.t + i, "s. k.", 5) == 0)
            return 1;
    return 0;
}

/* "1. melléklet a 2012. évi I. törvényhez": the annex number. */
static int annex_heading(span line, unsigned *num) {
    size_t i = 0;
    if (!number(line, &i, num) || !starts(line, i, ". mell\xC3\xA9klet"))
        return 0;
    return 1;
}

/* ---- annex contents
 * ------------------------------------------------------------------------------ */

/* Inside an annex, lists use their own label styles ("A)", "a)", "aa)", "1.",
 * "1.1.", "(1)"), nested in the order they first appear: a style already
 * open continues its sequence and closes the deeper ones, a new style opens a
 * deeper level only with its first label. Up to ANNEX_DEPTH levels. */
enum { S_UPPER = 1, S_LOWER, S_LOWER2, S_NUMBER, S_DECIMAL, S_PAREN };

#define ANNEX_DEPTH 4

typedef struct {
    int style[ANNEX_DEPTH];
    unsigned last[ANNEX_DEPTH];              /* the last label's value at each level */
    char prefix[ANNEX_DEPTH][SEG_LABEL_MAX]; /* decimal labels: all but the last part */
    int depth;
} annex_lists;

/* A list label at the line start: its style, value, written label, and for
 * decimal labels the prefix before the last part. */
static int annex_label(span line, int *style, unsigned *value, char *label, char *prefix) {
    size_t i = 0;
    prefix[0] = '\0';
    if (line.n >= 3 && line.t[0] >= 'A' && line.t[0] <= 'Z' && line.t[1] == ')' &&
        line.t[2] == ' ') {
        *style = S_UPPER;
        *value = (unsigned)(line.t[0] - 'A' + 1);
        snprintf(label, SEG_LABEL_MAX, "%c)", line.t[0]);
        return 1;
    }
    char l1, l2;
    size_t after;
    if (letter_label(line, &l1, &l2, &after)) {
        *style = l2 ? S_LOWER2 : S_LOWER;
        *value = (unsigned)((l2 ? l2 : l1) - 'a' + 1);
        if (l2)
            snprintf(label, SEG_LABEL_MAX, "%c%c)", l1, l2);
        else
            snprintf(label, SEG_LABEL_MAX, "%c)", l1);
        return 1;
    }
    unsigned pn;
    char pl;
    if (paragraph_label(line, 0, &pn, &pl, &after) && !pl) {
        *style = S_PAREN;
        *value = pn;
        snprintf(label, SEG_LABEL_MAX, "(%u)", pn);
        return 1;
    }
    /* "1." or "1.2." or "1.2.3." followed by a space */
    unsigned v, parts = 0, last = 0;
    size_t lab_end = 0;
    while (number(line, &i, &v) && i < line.n && line.t[i] == '.') {
        i++;
        parts++;
        last = v;
        lab_end = i;
        if (i >= line.n || !is_digit_(line.t[i]))
            break;
    }
    if (!parts || lab_end >= line.n || line.t[lab_end] != ' ' || lab_end >= SEG_LABEL_MAX)
        return 0;
    /* a number heading a table row or a year is no label: text must follow */
    size_t t = skip_blank(line, lab_end);
    if (t >= line.n || is_digit_(line.t[t]) || starts(line, t, "\xC3\xA9vi"))
        return 0;
    *style = parts == 1 ? S_NUMBER : S_DECIMAL;
    *value = last;
    snprintf(label, SEG_LABEL_MAX, "%.*s", (int)lab_end, (const char *)line.t);
    if (parts > 1) { /* the prefix: up to the last part's start */
        size_t k = lab_end - 1;
        while (k > 0 && line.t[k - 1] != '.')
            k--;
        snprintf(prefix, SEG_LABEL_MAX, "%.*s", (int)k, (const char *)line.t);
    }
    return 1;
}

static cik_status annex_item(builder *b, annex_lists *al, span line, size_t at) {
    int style;
    unsigned value;
    char label[SEG_LABEL_MAX], prefix[SEG_LABEL_MAX];
    if (!annex_label(line, &style, &value, label, prefix))
        return CIK_OK;
    int k = 0;
    while (k < al->depth && al->style[k] != style)
        k++;
    if (k < al->depth) { /* a style already open: its sequence must continue */
        if (value != al->last[k] + 1 || (style == S_DECIMAL && strcmp(prefix, al->prefix[k]) != 0))
            return CIK_OK;
    } else { /* a new style: only its first label opens a deeper level */
        if (value != 1 || k >= ANNEX_DEPTH)
            return CIK_OK;
        if (style == S_DECIMAL && al->depth > 0) {
            /* "1.1." belongs under "1." */
            char want[SEG_LABEL_MAX];
            snprintf(want, sizeof want, "%u.", al->last[al->depth - 1]);
            if (al->style[al->depth - 1] != S_NUMBER || strcmp(prefix, want) != 0)
                return CIK_OK;
        }
    }
    const seg_unit *annex = open_unit(b, L_ANNEX);
    if (!annex)
        return CIK_OK;
    int level = L_SECTION + k; /* annex items reuse the levels below the annex */
    close_from(b, level, at);
    const seg_unit *up = k == 0 ? annex : open_unit(b, level - 1);
    char address[SEG_ADDRESS_MAX];
    snprintf(address, sizeof address, "%s %s", up ? up->address : b->key, label);
    cik_status st = push(b, level, SEG_POINT, at, label);
    if (st)
        return st;
    seg_unit *u = &b->out->u[b->open[level]];
    snprintf(u->address, sizeof u->address, "%s", address);
    al->style[k] = style;
    al->last[k] = value;
    snprintf(al->prefix[k], SEG_LABEL_MAX, "%s", prefix);
    al->depth = k + 1;
    return CIK_OK;
}

cik_status cik_seg_build(const cik_alloc *a, const unsigned char *text, size_t len, const char *key,
                         seg_units *out) {
    memset(out, 0, sizeof *out);
    builder b = {a, out, key, {0}, NULL, 0, 0};
    for (int l = 0; l < L_COUNT; l++)
        b.open[l] = SIZE_MAX;
    numbering nb;
    memset(&nb, 0, sizeof nb);
    span all = {text, len};
    int depth = 0, block = 0, after_signature = 0;
    annex_lists al;
    memset(&al, 0, sizeof al);
    char label[SEG_LABEL_MAX];
    cik_status st = CIK_OK;
    out->body_end = len;
    for (size_t i = 0; i < len && st == CIK_OK;) {
        size_t e = i;
        while (e < len && text[e] != '\n')
            e++;
        size_t s = i, le = e;
        while (s < e && (text[s] == ' ' || text[s] == '\t'))
            s++;
        while (le > s && (text[le - 1] == ' ' || text[le - 1] == '\t' || text[le - 1] == '\r'))
            le--;
        span line = {text + s, le - s};
        int quoted = depth > 0;
        if (quoted && !block && nb.have_sec && !after_signature) {
            /* the gazette sometimes drops an inline quote's closing mark: inside
               an inline quote, a strong heading that is exactly this
               instrument's next section ends it. New wording (a quote opening a
               line) can hold such a heading, so it is never cut short. */
            sec_label y;
            size_t ya;
            if (section_heading(line, &y, &ya) && strong_after(line, ya) &&
                !seen_has(&b, sec_code(&y)) && section_follows(&nb.sec, 1, &y) &&
                !(y.num == nb.sec.num && y.suffix)) {
                depth = 0;
                quoted = 0;
                out->resyncs++;
            }
        }
        quotes(line, &depth, &block);
        if (!line.n || quoted) {
            i = e + 1;
            continue;
        }
        unsigned v;
        size_t after, k;
        sec_label x;
        char l1, l2;
        char lt;
        if (after_signature) {
            if (annex_heading(line, &v)) {
                snprintf(label, sizeof label, "%u", v);
                st = push(&b, L_ANNEX, SEG_ANNEX, s, label);
                memset(&al, 0, sizeof al);
            } else if (b.open[L_ANNEX] != SIZE_MAX) {
                st = annex_item(&b, &al, line, s);
            }
        } else if (signature(line)) {
            close_from(&b, 0, s);
            out->body_end = s;
            after_signature = 1;
        } else if ((v = ordinal_heading(line, "K\xC3\x96NYV"))) {
            snprintf(label, sizeof label, "%u", v);
            st = push(&b, L_BOOK, SEG_BOOK, s, label);
            nb.restart = 1;
        } else if ((v = ordinal_heading(line, "R\xC3\x89SZ"))) {
            snprintf(label, sizeof label, "%u", v);
            st = push(&b, L_PART, SEG_PART, s, label);
            nb.restart = 1;
        } else if ((k = chapter_heading(line))) {
            snprintf(label, sizeof label, "%.*s", (int)k, (const char *)line.t);
            st = push(&b, L_CHAPTER, SEG_CHAPTER, s, label);
            nb.restart = 1;
        } else if (section_heading(line, &x, &after) && !seen_has(&b, sec_code(&x)) &&
                   (section_follows(&nb.sec, nb.have_sec, &x) || strong_after(line, after))) {
            /* in order, or a strong heading out of order: pdftotext -raw keeps
               some PDFs' content-stream order, which can move a section */
            if (x.book)
                snprintf(label, sizeof label, "%u:%u", x.book, x.num);
            else
                snprintf(label, sizeof label, "%u", x.num);
            if (x.suffix) {
                size_t n = strlen(label);
                snprintf(label + n, sizeof label - n, "/%c", x.suffix);
            }
            close_from(&b, L_SECTION, title_cut(all, i));
            st = push(&b, L_SECTION, SEG_SECTION, s, label);
            if (st == CIK_OK)
                st = seen_add(&b, sec_code(&x));
            nb.sec = x;
            nb.have_sec = 1;
            nb.have_para = 0;
            nb.point_l = 0;
            nb.point_n = 0;
            nb.sub_l = 0;
            /* "1. § (1) …" on one line: the first paragraph starts there */
            unsigned pn;
            char pl;
            size_t pa;
            if (st == CIK_OK && paragraph_label(line, after, &pn, &pl, &pa) &&
                paragraph_follows(0, 0, 0, pn, pl)) {
                st = push(&b, L_PARAGRAPH, SEG_PARAGRAPH, s + after, "1");
                nb.para_n = 1;
                nb.para_l = 0;
                nb.have_para = 1;
            }
        } else if (nb.have_sec && paragraph_label(line, 0, &v, &lt, &after) &&
                   paragraph_follows(nb.para_n, nb.para_l, nb.have_para, v, lt)) {
            snprintf(label, sizeof label, lt ? "%u%c" : "%u", v, lt);
            st = push(&b, L_PARAGRAPH, SEG_PARAGRAPH, s, label);
            nb.para_n = v;
            nb.para_l = lt;
            nb.have_para = 1;
            nb.point_l = 0;
            nb.point_n = 0;
            nb.sub_l = 0;
        } else if (nb.have_sec && letter_label(line, &l1, &l2, &after) && !l2 && nb.point_n &&
                   l1 == (nb.sub_l ? nb.sub_l + 1 : 'a')) {
            /* "10. háború: a) …, b) …": letters under a numbered point */
            snprintf(label, sizeof label, "%c", l1);
            st = push(&b, L_SUBPOINT, SEG_SUBPOINT, s, label);
            nb.sub_l = l1;
            nb.item_l = 0;
        } else if (nb.have_sec && letter_label(line, &l1, &l2, &after) && l2 && nb.point_n &&
                   nb.sub_l && l1 == nb.sub_l && l2 == (nb.item_l ? nb.item_l + 1 : 'a')) {
            /* "24. c) ca)": two letters under such a letter */
            snprintf(label, sizeof label, "%c%c", l1, l2);
            st = push(&b, L_ITEM, SEG_ITEM, s, label);
            nb.item_l = l2;
        } else if (nb.have_sec && letter_label(line, &l1, &l2, &after) && !l2 &&
                   l1 == (nb.point_l ? nb.point_l + 1 : 'a') && !nb.point_n) {
            snprintf(label, sizeof label, "%c", l1);
            st = push(&b, L_POINT, SEG_POINT, s, label);
            nb.point_l = l1;
            nb.sub_l = 0;
        } else if (nb.have_sec && letter_label(line, &l1, &l2, &after) && l2 && l1 == nb.point_l &&
                   l2 == (nb.sub_l ? nb.sub_l + 1 : 'a')) {
            snprintf(label, sizeof label, "%c%c", l1, l2);
            st = push(&b, L_SUBPOINT, SEG_SUBPOINT, s, label);
            nb.sub_l = l2;
        } else if (numbered_label(line, &v, &after)) {
            if ((v == nb.subtitle + 1 || (v == 1 && nb.restart && nb.subtitle)) &&
                section_soon(all, e + 1)) {
                /* numbering runs through the act, or restarts in each chapter
                   (the Ptk.): then the address names the chapter */
                if (v == 1 && nb.subtitle)
                    nb.per_chapter = 1;
                snprintf(label, sizeof label, "%u", v);
                st = push(&b, L_SUBTITLE, SEG_SUBTITLE, s, label);
                const seg_unit *ch = open_unit(&b, L_CHAPTER);
                if (st == CIK_OK && nb.per_chapter && ch) {
                    seg_unit *u = &out->u[b.open[L_SUBTITLE]];
                    snprintf(u->address, sizeof u->address, "%s alcim:%u", ch->address, v);
                }
                nb.subtitle = v;
                nb.restart = 0;
            } else if (nb.have_sec && !nb.point_l && v == nb.point_n + 1) {
                snprintf(label, sizeof label, "%u", v);
                st = push(&b, L_POINT, SEG_POINT, s, label);
                nb.point_n = v;
                nb.sub_l = 0;
            }
        }
        i = e + 1;
    }
    if (st == CIK_OK)
        close_from(&b, 0, after_signature ? len : out->body_end);
    else
        cik_seg_free(a, out);
    cik_free(a, b.seen);
    return st;
}

void cik_seg_free(const cik_alloc *a, seg_units *s) {
    cik_free(a, s->u);
    memset(s, 0, sizeof *s);
}
