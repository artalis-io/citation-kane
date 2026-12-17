/*
 * The independent operation reading (integrity.h).
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "integrity.h"

#include <string.h>

/* ---- bytes -------------------------------------------------------------------------------- */

static bool space(unsigned char c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\f';
}

static bool digit(unsigned char c) {
    return c >= '0' && c <= '9';
}

static bool upper(unsigned char c) {
    return c >= 'A' && c <= 'Z';
}

static bool lower(unsigned char c) {
    return c >= 'a' && c <= 'z';
}

/* a letter byte: ASCII, or any byte of a multi-byte letter (Hungarian accents: C3, C5 leads
 * and their continuations); not the punctuation block E2 */
static bool letter(const unsigned char *t, size_t i, size_t b) {
    unsigned char c = t[i];
    if (upper(c) || lower(c))
        return true;
    if (c == 0xC3 || c == 0xC5)
        return true;
    return c >= 0x80 && c < 0xC0 && i > b && (t[i - 1] == 0xC3 || t[i - 1] == 0xC5);
}

static bool at(const unsigned char *t, size_t i, size_t e, const char *s) {
    size_t m = strlen(s);
    return e >= i && e - i >= m && !memcmp(t + i, s, m);
}

#define SECTION_SIGN "\xc2\xa7"
#define OPEN_Q "\xe2\x80\x9e"  /* „ */
#define CLOSE_Q "\xe2\x80\x9d" /* ” */
#define OPEN_G "\xc2\xbb"      /* » */
#define CLOSE_G "\xc2\xab"     /* « */

/* ---- the payload's leading label ---------------------------------------------------------- */

static size_t skip_space(const unsigned char *t, size_t i, size_t e) {
    while (i < e && space(t[i]))
        i++;
    return i;
}

/* copies t[b, b + m) into out with the suffix, if it fits */
static bool put_label(char *out, const unsigned char *t, size_t b, size_t m, const char *pre,
                      const char *suf) {
    size_t p = strlen(pre), s = strlen(suf);
    if (p + m + s + 1 > CA_LABEL_MAX)
        return false;
    memcpy(out, pre, p);
    memcpy(out + p, t + b, m);
    memcpy(out + p + m, suf, s);
    out[p + m + s] = '\0';
    return true;
}

static bool roman(unsigned char c) {
    return c == 'I' || c == 'V' || c == 'X' || c == 'L' || c == 'C' || c == 'D' || c == 'M';
}

/* the label at t[i, e): see integrity.h */
void cik_sem_label_at(const unsigned char *t, size_t i, size_t e, sem_label *out) {
    out->kind = CA_NONE;
    out->label[0] = '\0';
    if (i >= e)
        return;
    /* "(1a)" */
    if (t[i] == '(') {
        size_t k = i + 1;
        while (k < e && digit(t[k]))
            k++;
        if (k > i + 1 && k < e && lower(t[k]))
            k++;
        if (k > i + 1 && k < e && t[k] == ')' && put_label(out->label, t, i, k + 1 - i, "", ""))
            out->kind = CA_PARAGRAPH;
        return;
    }
    /* "c)", "ba)" */
    if (lower(t[i])) {
        size_t k = i;
        while (k < e && k < i + 3 && lower(t[k]))
            k++;
        if (k < e && t[k] == ')' && put_label(out->label, t, i, k + 1 - i, "", ""))
            out->kind = CA_POINT;
        return;
    }
    /* "IX/A. FEJEZET", "II. Fejezet" */
    if (roman(t[i])) {
        size_t k = i;
        while (k < e && roman(t[k]))
            k++;
        size_t le = k;
        if (k + 1 < e && t[k] == '/' && upper(t[k + 1])) {
            k += 2;
            le = k;
        }
        if (k < e && t[k] == '.') {
            size_t w = skip_space(t, k + 1, e);
            if ((at(t, w, e, "FEJEZET") || at(t, w, e, "Fejezet")) &&
                put_label(out->label, t, i, le - i, "", ""))
                out->kind = CA_CHAPTER;
            else if (at(t, w, e, "cikk") && put_label(out->label, t, i, le - i, "", ""))
                out->kind = CA_ARTICLE;
        }
        return;
    }
    if (!digit(t[i]))
        return;
    /* "63/A. §", "7a.", "3.7.", "2. melléklet", "12. FEJEZET", "1. cikk" */
    size_t k = i;
    while (k < e && digit(t[k]))
        k++;
    size_t num_end = k;
    if (k + 1 < e && t[k] == '/' && upper(t[k + 1])) {
        k += 2;
        while (k < e && upper(t[k]))
            k++;
        if (k < e && t[k] == '.') {
            size_t w = skip_space(t, k + 1, e);
            if (at(t, w, e, SECTION_SIGN) && put_label(out->label, t, i, k - i, "", ""))
                out->kind = CA_SECTION;
        }
        return;
    }
    /* a dotted point "3.7." */
    while (k + 1 < e && t[k] == '.' && digit(t[k + 1])) {
        k++;
        while (k < e && digit(t[k]))
            k++;
    }
    if (k < e && lower(t[k]) && k + 1 < e && t[k + 1] == '.')
        k++; /* "7a." */
    if (k >= e || t[k] != '.')
        return;
    size_t w = skip_space(t, k + 1, e);
    if (at(t, w, e, SECTION_SIGN)) {
        if (k == num_end && put_label(out->label, t, i, k - i, "", ""))
            out->kind = CA_SECTION;
        else if (put_label(out->label, t, i, k - i, "", ""))
            out->kind = CA_SECTION; /* "6a. §" */
    } else if (at(t, w, e, "mell\xc3\xa9klet")) {
        if (put_label(out->label, t, i, k - i, "", ""))
            out->kind = CA_ANNEX;
    } else if (at(t, w, e, "FEJEZET") || at(t, w, e, "Fejezet")) {
        if (put_label(out->label, t, i, k - i, "", ""))
            out->kind = CA_CHAPTER;
    } else if (at(t, w, e, "cikk")) {
        if (put_label(out->label, t, i, k - i, "", ""))
            out->kind = CA_ARTICLE;
    } else if (put_label(out->label, t, i, k + 1 - i, "", ""))
        out->kind = CA_POINT;
}

#define HEADING_WINDOW 600u

void cik_sem_label(const unsigned char *t, size_t b, size_t e, sem_label *out) {
    memset(out, 0, sizeof *out);
    size_t i = skip_space(t, b, e);
    while (i < e && (at(t, i, e, OPEN_Q) || at(t, i, e, OPEN_G)))
        i = skip_space(t, i + 2 + (t[i] == 0xE2), e);
    cik_sem_label_at(t, i, e, out);
    if (out->kind != CA_NONE)
        return;
    /* a heading line: a later line opening with a section label, no section sign before it */
    size_t lim = e - i > HEADING_WINDOW ? i + HEADING_WINDOW : e;
    for (size_t k = i; k < lim; k++) {
        if (at(t, k, lim, SECTION_SIGN))
            return;
        if (t[k] != '\n')
            continue;
        sem_label x;
        cik_sem_label_at(t, skip_space(t, k + 1, e), e, &x);
        if (x.kind == CA_SECTION) {
            out->heading = true;
            return;
        }
    }
}

/* ---- the clause naming the target --------------------------------------------------------- */

/* the depth-0 runs (want_quotes false) or the depth-1 quotations' insides (true) */
static bool scan(const unsigned char *t, size_t b, size_t e, sem_run *out, size_t max, size_t *n,
                 bool want_quotes) {
    size_t depth = 0, start = b;
    *n = 0;
    bool ok = true;
    for (size_t i = b; i < e;) {
        size_t m = 0;
        bool open = false;
        if (at(t, i, e, OPEN_Q) || at(t, i, e, CLOSE_Q)) {
            m = 3;
            open = t[i + 2] == 0x9E;
        } else if (at(t, i, e, OPEN_G) || at(t, i, e, CLOSE_G)) {
            m = 2;
            open = t[i + 1] == 0xBB;
        }
        if (!m) {
            i++;
            continue;
        }
        if (open) {
            if (!depth) {
                if (!want_quotes && i > start) {
                    if (*n < max)
                        out[(*n)++] = (sem_run){start, i};
                    else
                        ok = false;
                }
                start = i + m;
            }
            depth++;
        } else if (!depth)
            ok = false; /* a stray closing mark */
        else if (!--depth) {
            if (want_quotes) {
                if (*n < max)
                    out[(*n)++] = (sem_run){start, i};
                else
                    ok = false;
            }
            start = i + m;
        }
        i += m;
    }
    if (depth)
        ok = false;
    else if (!want_quotes && e > start) {
        if (*n < max)
            out[(*n)++] = (sem_run){start, e};
        else
            ok = false;
    }
    return ok;
}

bool cik_sem_runs(const unsigned char *t, size_t b, size_t e, sem_run *out, size_t max, size_t *n) {
    return scan(t, b, e, out, max, n, false);
}

bool cik_sem_quotes(const unsigned char *t, size_t b, size_t e, sem_run *out, size_t max,
                    size_t *n) {
    return scan(t, b, e, out, max, n, true);
}

#define SEM_SEGS_MAX SEM_RUNS_MAX
typedef sem_run seg;

static bool outside(const unsigned char *t, size_t b, size_t e, seg *out, size_t *n) {
    return cik_sem_runs(t, b, e, out, SEM_SEGS_MAX, n);
}

/* a word at t[i] (case-folded ASCII) that starts a word */
bool cik_sem_word(const unsigned char *t, size_t i, size_t b, size_t e, const char *w) {
    size_t m = strlen(w);
    if (e - i < m)
        return false;
    for (size_t k = 0; k < m; k++) {
        unsigned char c = t[i + k];
        if (upper(c))
            c = (unsigned char)(c - 'A' + 'a');
        if (c != (unsigned char)w[k])
            return false;
    }
    return i == b || !letter(t, i - 1, b);
}

static uint32_t verbs_in(const unsigned char *t, size_t b, size_t e) {
    uint32_t v = 0;
    for (size_t i = b; i < e; i++) {
        if (cik_sem_word(t, i, b, e, "hat\xc3\xa1ly\xc3\xa1t veszt") ||
            cik_sem_word(t, i, b, e, "hat\xc3\xa1lyukat veszt") ||
            cik_sem_word(t, i, b, e, "hat\xc3\xa1ly\xc3\xa1t vesz\xc3\xad"))
            v |= SEM_V_REPEAL;
        if (cik_sem_word(t, i, b, e, "elhagy\xc3\xa1sra ker\xc3\xbcl") ||
            cik_sem_word(t, i, b, e, "t\xc3\xb6rl\xc3\xa9sre ker\xc3\xbcl") ||
            cik_sem_word(t, i, b, e, "elmarad") ||
            cik_sem_word(t, i, b, e,
                         "hely\xc3\xa9"
                         "be nem l\xc3\xa9p"))
            v |= SEM_V_DELETE;
        if (cik_sem_word(t, i, b, e, "eg\xc3\xa9sz\xc3\xbcl ki") ||
            cik_sem_word(t, i, b, e, "eg\xc3\xa9sz\xc3\xbclnek ki") ||
            cik_sem_word(t, i, b, e, "kieg\xc3\xa9sz\xc3\xbcl"))
            v |= SEM_V_INSERT;
        if (cik_sem_word(t, i, b, e,
                         "hely\xc3\xa9"
                         "be") ||
            cik_sem_word(t, i, b, e, "l\xc3\xa9p") || cik_sem_word(t, i, b, e, "l\xc3\xa9pnek"))
            v |= SEM_V_REPLACE;
    }
    return v;
}

static uint32_t scope_words_in(const unsigned char *t, size_t b, size_t e) {
    uint32_t w = 0;
    for (size_t i = b; i < e; i++) {
        if (cik_sem_word(t, i, b, e, "mondat"))
            w |= SEM_W_SENTENCE;
        if (cik_sem_word(t, i, b, e, "nyit\xc3\xb3 sz\xc3\xb6vegr\xc3\xa9sz") ||
            cik_sem_word(t, i, b, e, "bevezet\xc5\x91 sz\xc3\xb6vegr\xc3\xa9sz"))
            w |= SEM_W_OPENING;
        else if (cik_sem_word(t, i, b, e, "z\xc3\xa1r\xc3\xb3 sz\xc3\xb6vegr\xc3\xa9sz"))
            w |= SEM_W_CLOSING;
        else if (cik_sem_word(t, i, b, e, "sz\xc3\xb6vegr\xc3\xa9s"))
            w |= SEM_W_PHRASE; /* "szövegrész", "szövegrésze", "szövegrésszel" */
        if (cik_sem_word(t, i, b, e, "sz\xc3\xb6veggel"))
            w |= SEM_W_WITH_TEXT;
        if (cik_sem_word(t, i, b, e,
                         "t\xc3\xa1"
                         "bl\xc3\xa1zat") ||
            cik_sem_word(t, i, b, e, "oszlop") || cik_sem_word(t, i, b, e, "sor\xc3\xa1") ||
            cik_sem_word(t, i, b, e, "sorai") ||
            (cik_sem_word(t, i, b, e, "sora") &&
             (i + 4 >= e || !((t[i + 4] >= 'a' && t[i + 4] <= 'z') || t[i + 4] >= 0x80))))
            w |= SEM_W_TABLE;
    }
    /* the opening and closing words are phrases of their own kind */
    if (w & (SEM_W_OPENING | SEM_W_CLOSING)) {
        uint32_t plain = 0;
        for (size_t i = b; i < e; i++)
            if (cik_sem_word(t, i, b, e, "sz\xc3\xb6vegr\xc3\xa9s") &&
                !(i >= 5 && (cik_sem_word(t, i - 5, b, e, "nyit\xc3\xb3 ") ||
                             cik_sem_word(t, i - 5, b, e, "z\xc3\xa1r\xc3\xb3 "))) &&
                !(i >= 10 && cik_sem_word(t, i - 10, b, e, "bevezet\xc5\x91 ")))
                plain = SEM_W_PHRASE;
        w = (w & ~(uint32_t)SEM_W_PHRASE) | plain;
    }
    return w;
}

/* does a path of the chain name the target? */
static bool names(const vf_chain *ch, const vf_levels *lv) {
    for (size_t q = 0; q < ch->n; q++)
        if (!ch->p[q].title && cik_vf_names(&ch->p[q], lv))
            return true;
    return false;
}

/* the clause of the target: [*cb, *ce) from the end of the previous designation (or the
 * instruction's start) to the start of the next one that does not name the target, and *we,
 * the end of the designation naming it; false when none names it */
static bool clause(const unsigned char *t, size_t n, const seg *s, size_t ns, const vf_levels *lv,
                   vf_chain *ch, size_t *cb, size_t *we, size_t *ce) {
    bool found = false;
    size_t prev_end = ns ? s[0].b : 0;
    for (size_t k = 0; k < ns; k++) {
        size_t pos = s[k].b;
        while (pos < s[k].e) {
            if (!cik_vf_chain(t, n, pos, s[k].e, ch) || ch->overflow || ch->end <= pos ||
                ch->begin < pos)
                break;
            bool hit = names(ch, lv);
            if (found && !hit) {
                *ce = ch->begin;
                return true;
            }
            if (hit && !found) {
                found = true;
                *cb = prev_end;
                *we = ch->begin; /* the designation itself may name the part ("bekezdés nyitó
                                    szövegrészében") */
            }
            prev_end = ch->end;
            pos = ch->end;
        }
    }
    if (found)
        *ce = s[ns - 1].e;
    return found;
}

/* the words of the outside runs of [b, e) */
static void read_words(const unsigned char *t, const seg *s, size_t ns, size_t b, size_t e,
                       uint32_t *verbs, uint32_t *scope) {
    for (size_t k = 0; k < ns; k++) {
        size_t x = s[k].b > b ? s[k].b : b, y = s[k].e < e ? s[k].e : e;
        if (x >= y)
            continue;
        if (verbs)
            *verbs |= verbs_in(t, x, y);
        if (scope)
            *scope |= scope_words_in(t, x, y);
    }
}

/* ---- the comparison ----------------------------------------------------------------------- */

static bool unit_level(uint8_t op) {
    return op == AM_REENACT || op == AM_REPEAL || op == AM_INSERT;
}

/* S2 (and S5): the payload's leading unit against the target's deepest unit */
static uint32_t granularity(const sem_facts *f) {
    if (f->op != AM_INSERT && f->op != AM_REENACT)
        return 0;
    if (f->sentences || !f->has_new || f->scope)
        return 0; /* a sentence (S3's), or opening or closing words: not a unit's payload */
    switch (f->target_kind) {
    case CA_SECTION:
    case CA_PARAGRAPH:
    case CA_POINT:
    case CA_CHAPTER:
    case CA_ANNEX:
    case CA_ARTICLE:
        if (f->lead_kind == f->target_kind && f->label_equal)
            return 0;
        return f->heading ? SEM_HEADING : SEM_GRANULARITY;
    case CA_SUBTITLE: /* a numbered subtitle opens with its number, an unnumbered one with its
                         title */
        return (f->lead_kind == CA_NONE && !f->heading) || f->label_equal ? 0 : SEM_GRANULARITY;
    default:
        return 0; /* a book or a part: not read */
    }
}

/* S1: the clause's verbs against the operation */
static uint32_t operation(const sem_facts *f) {
    uint32_t verbs = f->verbs, words = f->words;
    if (!verbs)
        return 0;
    switch (f->op) {
    case AM_REPEAL:
        return verbs & SEM_V_REPEAL ? 0 : SEM_OPERATION;
    case AM_REPEAL_TEXT:
        return verbs & (SEM_V_REPEAL | SEM_V_DELETE | SEM_V_REPLACE) ? 0 : SEM_OPERATION;
    case AM_INSERT:
        return verbs & (SEM_V_INSERT | SEM_V_REPLACE) ? 0 : SEM_OPERATION;
    case AM_REENACT:
    case AM_REPLACE_TEXT:
    case AM_REPLACE_TITLE:
        if (verbs & SEM_V_REPLACE)
            return 0;
        /* "a „x” szöveggel egészül ki": an insertion of words, recorded as a text change */
        return (verbs & SEM_V_INSERT) && (words & (SEM_W_PHRASE | SEM_W_WITH_TEXT)) &&
                       f->op == AM_REPLACE_TEXT
                   ? 0
                   : SEM_OPERATION;
    default:
        return 0;
    }
}

static bool commencement(uint8_t op) {
    return op == AM_CANCEL_COMMENCEMENT || op == AM_CHANGE_COMMENCEMENT ||
           op == AM_PRE_COMMENCEMENT_CHANGE;
}

#define SEM_W_PARTS (SEM_W_SENTENCE | SEM_W_PHRASE | SEM_W_OPENING | SEM_W_CLOSING | SEM_W_TABLE)

/* S3: a part of a unit, recorded as the whole unit */
static uint32_t scope(const sem_facts *f) {
    uint8_t op = f->op;
    uint32_t words = f->words;
    /* a commencement clause over words ("Nem lép hatályba … a „…” szövegrész") acts on the words:
     * a record without them acts on the whole unit */
    if (commencement(op))
        return (words & (SEM_W_PHRASE | SEM_W_SENTENCE)) && !f->has_old && !f->sentences ? SEM_SCOPE
                                                                                         : 0;
    /* a phrase changed only in a part of its location (the opening or closing words, a table's
     * row or column): the record must hold that part, never the whole unit */
    if (op == AM_REPLACE_TEXT || op == AM_REPEAL_TEXT) {
        if ((words & SEM_W_OPENING) && f->scope != AC_SCOPE_OPENING)
            return SEM_SCOPE;
        if ((words & SEM_W_CLOSING) && f->scope != AC_SCOPE_CLOSING)
            return SEM_SCOPE;
        return words & SEM_W_TABLE ? SEM_SCOPE : 0;
    }
    if (!unit_level(op))
        return 0;
    /* a whole instrument: no unit designated and no part named anywhere in the instruction */
    if (f->whole_instrument)
        return f->unit_named || (words & SEM_W_PARTS) ? SEM_SCOPE : 0;
    uint8_t sc = f->scope;
    if ((words & SEM_W_SENTENCE) && !f->sentences)
        return SEM_SCOPE;
    if ((words & SEM_W_OPENING) && sc != AC_SCOPE_OPENING)
        return SEM_SCOPE;
    if ((words & SEM_W_CLOSING) && sc != AC_SCOPE_CLOSING)
        return SEM_SCOPE;
    if ((words & (SEM_W_PHRASE | SEM_W_TABLE)) && !sc && !f->sentences)
        return SEM_SCOPE;
    /* "a „x” szöveggel egészül ki": words inserted into a unit, never a new unit */
    if ((words & SEM_W_WITH_TEXT) && op == AM_INSERT && !sc && !f->sentences)
        return SEM_SCOPE;
    return 0;
}

uint32_t cik_sem_decide(const sem_facts *f) {
    return granularity(f) | operation(f) | scope(f);
}

/* the facts of record e that the decision needs, beside the reading's own */
static void facts_of(const am_edit *e, const sem_label *lead, sem_facts *f) {
    memset(f, 0, sizeof *f);
    f->op = (uint8_t)e->operation;
    f->sentences = e->sentences != 0;
    f->scope = e->target_count ? e->targets[0].scope : 0;
    f->has_old = e->old_text.count != 0;
    f->has_new = e->new_text.count != 0;
    f->lead_kind = lead->kind;
    f->heading = lead->heading;
    cik_addr a;
    if (!e->target_count || !cik_addr_parse(e->targets[0].from, strlen(e->targets[0].from), &a))
        return;
    if (!a.n) {
        f->whole_instrument = true;
        return;
    }
    const ca_elem *d = &a.e[a.n - 1];
    f->target_kind = d->kind;
    if (d->kind == CA_SUBTITLE) {
        size_t m = strlen(d->label);
        f->label_equal = lead->kind == CA_POINT && strlen(lead->label) == m + 1 &&
                         !memcmp(lead->label, d->label, m) && lead->label[m] == '.';
    } else
        f->label_equal = !strcmp(lead->label, d->label);
}

void cik_sem_check(const unsigned char *t, size_t n, const am_edit *e, vf_chain *scratch,
                   sem_reading *out) {
    memset(out, 0, sizeof *out);
    if (e->new_text.count && e->new_text.spans[0].end <= n)
        cik_sem_label(t, (size_t)e->new_text.spans[0].begin, (size_t)e->new_text.spans[0].end,
                      &out->lead);
    sem_facts f;
    facts_of(e, &out->lead, &f);
    out->bits |= cik_sem_decide(&f); /* the payload's facts alone, until the clause is read */
    size_t cb = (size_t)e->carrier_span.begin, ce = (size_t)e->carrier_span.end;
    if (ce > n || cb >= ce || !e->target_count)
        return;
    seg s[SEM_SEGS_MAX];
    size_t ns = 0;
    if (!outside(t, cb, ce, s, &ns)) {
        out->bits |= SEM_UNREAD_QUOTE;
        return;
    }
    if (f.whole_instrument) {
        /* the instruction must designate no unit and no part of one; a designation or a part
         * named anywhere in it is a narrower act, never the instrument */
        out->clause_begin = cb;
        out->clause_end = ce;
        read_words(t, s, ns, cb, ce, &out->verbs, &out->scope_words);
        /* the carrier's own label ("50. §", "(2)", "d)") designates the carrier, not a target */
        size_t from = skip_space(t, cb, ce);
        sem_label own;
        cik_sem_label_at(t, from, ce, &own);
        if (own.kind != CA_NONE) {
            while (from < ce && !space(t[from]))
                from++;
            if (own.kind == CA_SECTION) { /* "50. §" is two tokens */
                from = skip_space(t, from, ce);
                while (from < ce && !space(t[from]))
                    from++;
            }
        }
        /* the provision goes on in its first child point ("1.", "a)") after the carrier's own
         * words ("Hatályát veszti az R. 1. … 2. …"): the items designate parts. A sibling item
         * ("b)" after "a)") is another instruction. */
        size_t after = skip_space(t, ce, n);
        sem_label next;
        cik_sem_label_at(t, after, n, &next);
        bool unit = next.kind == CA_POINT && own.kind != CA_POINT &&
                    (!strcmp(next.label, "1.") || !strcmp(next.label, "a)"));
        for (size_t k = 0; k < ns && !unit; k++) {
            size_t sb = s[k].b > from ? s[k].b : from;
            unit = sb < s[k].e && cik_vf_chain(t, n, sb, s[k].e, scratch) && !scratch->overflow &&
                   scratch->n > 0;
        }
        if (!out->verbs)
            out->bits |= SEM_UNREAD_VERB;
        f.verbs = out->verbs;
        f.words = out->scope_words;
        f.unit_named = unit;
        out->bits |= cik_sem_decide(&f);
        return;
    }
    cik_addr a;
    vf_levels lv;
    if (!cik_addr_parse(e->targets[0].from, strlen(e->targets[0].from), &a) ||
        !cik_vf_levels(&a, &lv)) {
        out->bits |= SEM_UNREAD_CLAUSE;
        return;
    }
    size_t c0 = 0, w0 = 0, c1 = 0;
    if (!ns || !clause(t, n, s, ns, &lv, scratch, &c0, &w0, &c1)) {
        out->bits |= SEM_UNREAD_CLAUSE;
        return;
    }
    out->clause_begin = c0;
    out->clause_end = c1;
    read_words(t, s, ns, c0, c1, &out->verbs, NULL);
    read_words(t, s, ns, w0, c1, NULL, &out->scope_words);
    /* a list item's verb is in its parent's opening words */
    size_t ob = (size_t)e->opening_words.begin, oe = (size_t)e->opening_words.end;
    if (oe > ob && oe <= n) {
        seg o[SEM_SEGS_MAX];
        size_t no = 0;
        if (outside(t, ob, oe, o, &no))
            read_words(t, o, no, ob, oe, &out->verbs, &out->scope_words);
    }
    if (!out->verbs)
        out->bits |= SEM_UNREAD_VERB;
    f.verbs = out->verbs;
    f.words = out->scope_words;
    out->bits |= cik_sem_decide(&f);
}
