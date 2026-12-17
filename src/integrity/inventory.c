/*
 * The independent inventory (integrity.h, design § 5 C2, C3).
 *
 * An instruction is read as a sequence of designations (the independent verifier's chains),
 * quotations (depth 1, the reading's own marks) and the words between them. Its obligations:
 *
 *   „A” szövegrész helyébe a „B” szöveg      one INV_REPLACE_TEXT per pair and per location
 *   „A” szövegrész hatályát veszti           one INV_REPEAL_TEXT per phrase and per location
 *   „A” és „B” szövegrész …                  the phrases share the verb
 *   X helyébe a következő rendelkezés lép:   one INV_REENACT per location
 *   X a következő N. ponttal egészül ki:     one INV_INSERT per unit the payload opens
 *   … alcímmel …                             and one INV_SUBTITLE
 *   hatályát veszti X, Y                     one INV_REPEAL per designated unit, or the instrument
 *   számozása … változik, számozást kap      one INV_RENUMBER per location
 *
 * A list item's location and verb may stand in its parent's opening words, which are read
 * first. Anything else is UNRESOLVED: the instruction is refused, never guessed.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "integrity.h"

#include <string.h>

static bool space(unsigned char c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\f';
}

/* the words of t[b, e) hold w (at a word start) */
static bool has(const unsigned char *t, size_t b, size_t e, const char *w) {
    for (size_t i = b; i < e; i++)
        if (cik_sem_word(t, i, b, e, w))
            return true;
    return false;
}

/* the first word of t[b, e), after spaces and punctuation, starts with w */
static bool starts(const unsigned char *t, size_t b, size_t e, const char *w) {
    while (b < e && (space(t[b]) || t[b] == ',' || t[b] == ')'))
        b++;
    return b < e && cik_sem_word(t, b, b, e, w);
}

/* t[b, e) is only a conjunction between two quotations: "és", "valamint", ",", "és a" */
static bool conjunction(const unsigned char *t, size_t b, size_t e) {
    static const char *const words[] = {"\xc3\xa9s", "valamint", "illetve", "vagy", "az", "a"};
    size_t i = b;
    while (i < e) {
        if (space(t[i]) || t[i] == ',') {
            i++;
            continue;
        }
        bool hit = false;
        for (size_t k = 0; k < sizeof words / sizeof words[0] && !hit; k++) {
            size_t m = strlen(words[k]);
            if (cik_sem_word(t, i, b, e, words[k]) && (i + m == e || space(t[i + m]))) {
                i += m;
                hit = true;
            }
        }
        if (!hit)
            return false;
    }
    return true;
}

#define SZR "sz\xc3\xb6vegr\xc3\xa9s" /* szövegrész, szövegrésze, szövegrészek, szövegrésszel */

static bool repeal_verb(const unsigned char *t, size_t b, size_t e) {
    return has(t, b, e, "hat\xc3\xa1ly\xc3\xa1t veszt") ||
           has(t, b, e, "hat\xc3\xa1lyukat veszt") ||
           has(t, b, e, "hat\xc3\xa1ly\xc3\xa1t vesz\xc3\xad");
}

static bool delete_verb(const unsigned char *t, size_t b, size_t e) {
    return has(t, b, e, "elhagy\xc3\xa1sra ker\xc3\xbcl") ||
           has(t, b, e, "t\xc3\xb6rl\xc3\xa9sre ker\xc3\xbcl") || has(t, b, e, "elmarad") ||
           has(t, b, e, "nem l\xc3\xa9p");
}

static bool insert_verb(const unsigned char *t, size_t b, size_t e) {
    return has(t, b, e, "eg\xc3\xa9sz\xc3\xbcl ki") ||
           has(t, b, e, "eg\xc3\xa9sz\xc3\xbclnek ki") || has(t, b, e, "kieg\xc3\xa9sz\xc3\xbcl");
}

static bool replace_verb(const unsigned char *t, size_t b, size_t e) {
    return has(t, b, e,
               "hely\xc3\xa9"
               "be");
}

static bool renumber_words(const unsigned char *t, size_t b, size_t e) {
    return has(t, b, e, "sz\xc3\xa1mozása") || has(t, b, e, "sz\xc3\xa1mozást kap") ||
           has(t, b, e, "sz\xc3\xa1moz\xc3\xa1s\xc3\xa1t");
}

/* ---- the reading ---------------------------------------------------------------------------- */

#define LOC_MAX 32u
#define OLDS_MAX 32u
#define ELEMS_MAX INV_ELEMENTS_MAX

enum { EL_WORDS = 1, EL_CHAIN, EL_QUOTE };

typedef inv_element element;
typedef inv_scratch reader;

static void add(reader *r, element x) {
    if (x.kind == EL_WORDS && x.e <= x.b)
        return;
    if (r->nel == ELEMS_MAX) {
        r->overflow = true;
        return;
    }
    r->el[r->nel++] = x;
}

/* the chains and words of the run t[b, e) */
static void run(reader *r, size_t b, size_t e) {
    size_t pos = b;
    while (pos < e) {
        vf_chain *ch = &r->chain;
        if (!cik_vf_chain(r->t, r->n, pos, e, ch) || ch->overflow || ch->begin < pos ||
            ch->begin >= e || ch->end <= ch->begin)
            break;
        add(r, (element){EL_WORDS, pos, ch->begin, 0, 0});
        size_t keep = ch->n < LOC_MAX ? ch->n : LOC_MAX;
        if (ch->n > LOC_MAX || r->nstore + keep > INV_PATHS_MAX) {
            r->overflow = true;
            return;
        }
        memcpy(&r->store[r->nstore], ch->p, keep * sizeof(vf_path));
        size_t end = ch->end < e ? ch->end : e;
        add(r, (element){EL_CHAIN, ch->begin, end, r->nstore, keep});
        r->nstore += keep;
        pos = end;
    }
    add(r, (element){EL_WORDS, pos, e, 0, 0});
}

/* the elements of t[b, e): its runs and quotations in order */
static bool elements(reader *r, size_t b, size_t e) {
    sem_run runs[SEM_RUNS_MAX], qs[SEM_RUNS_MAX];
    size_t nr = 0, nq = 0;
    if (!cik_sem_runs(r->t, b, e, runs, SEM_RUNS_MAX, &nr) ||
        !cik_sem_quotes(r->t, b, e, qs, SEM_RUNS_MAX, &nq))
        return false;
    size_t i = 0, k = 0;
    while (i < nr || k < nq) {
        if (k >= nq || (i < nr && runs[i].b < qs[k].b))
            run(r, runs[i].b, runs[i].e), i++;
        else
            add(r, (element){EL_QUOTE, qs[k].b, qs[k].e, 0, 0}), k++;
    }
    return true;
}

typedef struct {
    inv_reading *out;
    const vf_path *loc;
    size_t nloc;
} emit_ctx;

static void obligation(inv_reading *out, uint8_t op, const vf_path *path, bool instrument,
                       const sem_label *unit, size_t ob, size_t oe, size_t nb, size_t ne) {
    if (out->n == INV_OBLIGATIONS_MAX) {
        out->why |= INV_WHY_BOUND;
        return;
    }
    inv_obligation *o = &out->o[out->n++];
    memset(o, 0, sizeof *o);
    o->op = op;
    o->instrument = instrument;
    if (path)
        o->path = *path;
    if (unit)
        o->unit = *unit;
    o->old_b = ob;
    o->old_e = oe;
    o->new_b = nb;
    o->new_e = ne;
}

/* one obligation per location */
static void per_location(emit_ctx *c, uint8_t op, size_t ob, size_t oe, size_t nb, size_t ne) {
    if (!c->nloc) {
        c->out->why |= INV_WHY_LOCATION;
        return;
    }
    for (size_t k = 0; k < c->nloc; k++)
        obligation(c->out, op, &c->loc[k], false, NULL, ob, oe, nb, ne);
}

/* the units a payload opens: its leading label, and every later line opening with a label of
 * the same kind at the payload's own level */
static void payload_units(emit_ctx *c, const unsigned char *t, size_t b, size_t e) {
    sem_label first;
    cik_sem_label(t, b, e, &first);
    const vf_path *where = c->nloc ? &c->loc[0] : NULL;
    if (!where) {
        c->out->why |= INV_WHY_LOCATION;
        return;
    }
    obligation(c->out, INV_INSERT, where, false, &first, 0, 0, b, e);
    if (first.kind == CA_NONE)
        return;
    sem_run inner[SEM_RUNS_MAX];
    size_t ni = 0;
    if (!cik_sem_runs(t, b, e, inner, SEM_RUNS_MAX, &ni))
        return;
    for (size_t k = 0; k < ni; k++)
        for (size_t i = inner[k].b; i < inner[k].e; i++) {
            if (t[i] != '\n')
                continue;
            size_t j = i + 1;
            while (j < inner[k].e && (t[j] == ' ' || t[j] == '\t'))
                j++;
            sem_label x;
            cik_sem_label_at(t, j, inner[k].e, &x);
            if (x.kind == first.kind && x.kind != CA_PARAGRAPH && strcmp(x.label, first.label))
                obligation(c->out, INV_INSERT, where, false, &x, 0, 0, b, e);
        }
}

/* past a provision's own leading label ("33. §", "(3)", "f)"): it designates the provision
 * itself, never a location of the instruction */
static size_t past_label(const unsigned char *t, size_t b, size_t e) {
    size_t from = b;
    while (from < e && space(t[from]))
        from++;
    sem_label own;
    cik_sem_label_at(t, from, e, &own);
    if (own.kind == CA_NONE)
        return b;
    while (from < e && !space(t[from]))
        from++;
    if (own.kind == CA_SECTION) { /* "33. §" is two tokens */
        while (from < e && space(t[from]))
            from++;
        while (from < e && !space(t[from]))
            from++;
    }
    return from;
}

void cik_inv_read(const unsigned char *t, size_t n, size_t cb, size_t ce, size_t ob, size_t oe,
                  inv_scratch *scratch, inv_reading *out) {
    memset(out, 0, sizeof *out);
    out->t = t;
    reader *rp = scratch;
    rp->t = t;
    rp->n = n;
    rp->nel = rp->nstore = 0;
    rp->overflow = false;
#define r (*rp)
    if (ce > n || cb >= ce) {
        out->why = INV_WHY_NOTHING;
        return;
    }
    size_t parent = 0;
    if (oe > ob && oe <= n && (oe <= cb || ob >= ce)) {
        if (!elements(&r, past_label(t, ob, oe), oe)) {
            out->why = INV_WHY_QUOTES;
            return;
        }
        parent = r.nel;
    }
    cb = past_label(t, cb, ce);
    if (!elements(&r, cb, ce)) {
        out->why = INV_WHY_QUOTES;
        return;
    }
    if (r.overflow) {
        out->why = INV_WHY_BOUND;
        return;
    }
    emit_ctx c = {out, NULL, 0};
    size_t olds[OLDS_MAX][2];
    size_t nolds = 0;
    bool pair = false, repeal = false, bare_chain = false, any_chain = false, quoted_since = false;
    /* the verbs anywhere in the skeleton (a repeal's verb may precede its designations) */
    for (size_t k = 0; k < r.nel; k++)
        if (r.el[k].kind == EL_WORDS && repeal_verb(t, r.el[k].b, r.el[k].e))
            repeal = true;
    for (size_t k = 0; k < r.nel; k++) {
        const element *x = &r.el[k];
        const element *before = k && r.el[k - 1].kind == EL_WORDS ? &r.el[k - 1] : NULL;
        const element *after = k + 1 < r.nel && r.el[k + 1].kind == EL_WORDS ? &r.el[k + 1] : NULL;
        size_t ab = after ? after->b : x->e, ae = after ? after->e : x->e;
        if (x->kind == EL_CHAIN) {
            if (nolds && !pair)
                out->why |= INV_WHY_PAIR; /* phrases left without their verb */
            /* designations with no quotation between them are one location list
             * ("2. § (3) bekezdésében, 4. § (1) bekezdés nyitó szövegrészében, 5. §-ában"):
             * they are stored in order, so the list is one stretch of the store */
            if (c.nloc && !quoted_since && c.loc + c.nloc == &r.store[x->paths])
                c.nloc += x->npaths;
            else {
                c.loc = &r.store[x->paths];
                c.nloc = x->npaths;
            }
            quoted_since = false;
            any_chain = true;
            /* a designation followed by no quotation before the next one is a bare unit */
            size_t j = k + 1;
            while (j < r.nel && r.el[j].kind == EL_WORDS)
                j++;
            bool quoted = j < r.nel && r.el[j].kind == EL_QUOTE;
            if (!quoted) {
                bare_chain = true;
                if (repeal)
                    per_location(&c, INV_REPEAL, 0, 0, 0, 0);
            }
            if (renumber_words(t, ab, ae))
                per_location(&c, INV_RENUMBER, 0, 0, 0, 0);
            continue;
        }
        if (x->kind != EL_QUOTE)
            continue;
        quoted_since = true;
        if (pair) { /* the new words of the pending phrases */
            for (size_t m = 0; m < nolds; m++)
                per_location(&c, INV_REPLACE_TEXT, olds[m][0], olds[m][1], x->b, x->e);
            nolds = 0;
            pair = false;
            continue;
        }
        if (starts(t, ab, ae, SZR)) {
            if (nolds == OLDS_MAX) {
                out->why |= INV_WHY_BOUND;
                break;
            }
            olds[nolds][0] = x->b;
            olds[nolds][1] = x->e;
            nolds++;
            if (replace_verb(t, ab, ae) && !delete_verb(t, ab, ae))
                pair = true;
            else if (repeal || repeal_verb(t, ab, ae) || delete_verb(t, ab, ae)) {
                for (size_t m = 0; m < nolds; m++)
                    per_location(&c, INV_REPEAL_TEXT, olds[m][0], olds[m][1], 0, 0);
                nolds = 0;
            }
            continue;
        }
        if (after && k + 2 < r.nel && r.el[k + 2].kind == EL_QUOTE && conjunction(t, ab, ae)) {
            if (nolds == OLDS_MAX) {
                out->why |= INV_WHY_BOUND;
                break;
            }
            olds[nolds][0] = x->b; /* "„A” és „B” szövegrész": the verb comes after B */
            olds[nolds][1] = x->e;
            nolds++;
            continue;
        }
        if (before &&
            (insert_verb(t, before->b, before->e) || replace_verb(t, before->b, before->e) ||
             has(t, before->b, before->e, "a k\xc3\xb6vetkez\xc5\x91"))) {
            if (nolds) {
                out->why |= INV_WHY_PAIR;
                nolds = 0;
            }
            bool sub = has(t, before->b, before->e, "alc\xc3\xadm");
            if (insert_verb(t, before->b, before->e) ||
                (!replace_verb(t, before->b, before->e) && insert_verb(t, ab, ae)))
                payload_units(&c, t, x->b, x->e);
            else if (replace_verb(t, before->b, before->e) || has(t, ab, ae, "l\xc3\xa9p"))
                per_location(&c, INV_REENACT, 0, 0, x->b, x->e);
            else {
                out->why |= INV_WHY_QUOTE;
                continue;
            }
            if (sub && c.nloc)
                obligation(out, INV_SUBTITLE, &c.loc[0], false, NULL, 0, 0, x->b, x->e);
            continue;
        }
        out->why |= INV_WHY_QUOTE;
    }
    if (nolds || pair)
        out->why |= INV_WHY_PAIR;
    /* the whole instrument: a repeal naming no unit and quoting nothing */
    if (repeal && !any_chain && !out->n) {
        bool quotes = false;
        for (size_t k = 0; k < r.nel; k++)
            quotes |= r.el[k].kind == EL_QUOTE;
        if (!quotes)
            obligation(out, INV_REPEAL, NULL, true, NULL, 0, 0, 0, 0);
    }
    (void)bare_chain;
    (void)parent;
    if (!out->n && !out->why)
        out->why = INV_WHY_NOTHING;
    out->resolved = out->why == 0;
#undef r
}

/* ---- matching -------------------------------------------------------------------------------- */

static uint8_t inv_op_of(uint8_t op) {
    switch (op) {
    case AM_REPLACE_TEXT:
        return INV_REPLACE_TEXT;
    case AM_REPEAL_TEXT:
        return INV_REPEAL_TEXT;
    case AM_REENACT:
        return INV_REENACT;
    case AM_INSERT:
        return INV_INSERT;
    case AM_REPEAL:
        return INV_REPEAL;
    default:
        return 0;
    }
}

/* the text field is the quotation's words, whole: it starts where they start and ends where
 * they end, whitespace at either end aside (a truncated or widened payload never agrees) */
static bool whole(const unsigned char *t, const am_text_ref *f, uint64_t qb, uint64_t qe) {
    if (!f->count || qe <= qb)
        return false;
    while (qb < qe && space(t[qb]))
        qb++;
    while (qe > qb && space(t[qe - 1]))
        qe--;
    uint64_t b = f->spans[0].begin, e = f->spans[f->count - 1].end;
    while (b < e && space(t[b]))
        b++;
    while (e > b && space(t[e - 1]))
        e--;
    return b == qb && e == qe;
}

static bool range_path(const vf_path *p) {
    for (unsigned k = 0; k < p->n; k++)
        if (p->s[k].hi[0])
            return true;
    return false;
}

/* does the obligation agree with target k of record e? */
static bool agree(const unsigned char *t, const inv_obligation *o, const am_edit *e, uint32_t k) {
    if (inv_op_of((uint8_t)e->operation) != o->op)
        return false;
    cik_addr a;
    const am_target *tg = &e->targets[k];
    if (!cik_addr_parse(tg->from, strlen(tg->from), &a))
        return false;
    if (o->instrument)
        return a.n == 0 && !tg->to[0];
    if (!a.n)
        return false;
    if (o->op == INV_INSERT && o->unit.kind != CA_NONE) {
        const ca_elem *d = &a.e[a.n - 1];
        if (d->kind == o->unit.kind && !strcmp(d->label, o->unit.label))
            return true;
        if (!tg->to[0])
            return false;
        cik_addr z; /* a range record covering the inserted unit */
        if (!cik_addr_parse(tg->to, strlen(tg->to), &z) || !z.n)
            return false;
        const ca_elem *y = &z.e[z.n - 1];
        int lo = cik_label_cmp(d->kind, d->label, o->unit.label),
            hi = cik_label_cmp(y->kind, o->unit.label, y->label);
        return d->kind == o->unit.kind && (lo == -1 || lo == 0) && (hi == -1 || hi == 0);
    }
    vf_levels lv;
    bool unit = cik_vf_levels(&a, &lv) && cik_vf_names(&o->path, &lv);
    if (!unit && tg->to[0]) {
        cik_addr z;
        vf_levels lz;
        unit = cik_addr_parse(tg->to, strlen(tg->to), &z) && cik_vf_levels(&z, &lz) &&
               cik_vf_names(&o->path, &lz);
    }
    if (!unit)
        return false;
    if (o->op == INV_REPLACE_TEXT)
        return whole(t, &e->old_text, o->old_b, o->old_e) &&
               whole(t, &e->new_text, o->new_b, o->new_e);
    if (o->op == INV_REPEAL_TEXT)
        return whole(t, &e->old_text, o->old_b, o->old_e);
    return true;
}

#define ITEMS_MAX INV_ITEMS_MAX
#define RANGE_MAX 64u

/* the deepest step of a path */
static const vf_step *deepest(const vf_path *p) {
    return p->n ? &p->s[p->n - 1] : NULL;
}

/* parses "12", "12/C": number and letter (0 without) */
static bool num_letter(const char *l, unsigned *num, char *letter) {
    unsigned v = 0;
    size_t i = 0;
    while (l[i] >= '0' && l[i] <= '9' && v < 100000)
        v = v * 10u + (unsigned)(l[i++] - '0');
    if (!i)
        return false;
    *num = v;
    *letter = 0;
    if (!l[i])
        return true;
    if (l[i] == '/' && l[i + 1] >= 'A' && l[i + 1] <= 'Z' && !l[i + 2]) {
        *letter = l[i + 1];
        return true;
    }
    return false;
}

/* The labels of the range lo..hi of one kind, in the canonical form of src/addr, when the
 * range is enumerable: numbers ("5"-"8", "(2)"-"(4)", "3."-"6."), one number's letters
 * ("3/A"-"3/E"), single letters ("a)"-"e)"). false: not enumerable (the obligation then stays
 * unmet unless one range record states the same range). */
static bool enumerate(uint8_t kind, const char *lo, const char *hi, char out[][CA_LABEL_MAX],
                      size_t *n) {
    *n = 0;
    char pre[2] = {0}, suf[3] = {0};
    const char *a = lo, *b = hi;
    size_t la = strlen(lo), lb = strlen(hi);
    if (kind == CA_PARAGRAPH && la > 2 && lb > 2 && lo[0] == '(' && hi[0] == '(') {
        pre[0] = '(';
        suf[0] = ')';
        a = lo + 1;
        b = hi + 1;
        la -= 2;
        lb -= 2;
    } else if (kind == CA_POINT && la == 2 && lb == 2 && lo[1] == ')' && hi[1] == ')' &&
               lo[0] >= 'a' && hi[0] <= 'z' && lo[0] <= hi[0]) {
        for (char c = lo[0]; c <= hi[0] && *n < RANGE_MAX; c++) {
            out[*n][0] = c;
            out[*n][1] = ')';
            out[*n][2] = '\0';
            (*n)++;
        }
        return true;
    } else if (kind == CA_POINT && la > 1 && lb > 1 && lo[la - 1] == '.' && hi[lb - 1] == '.') {
        suf[0] = '.';
        la -= 1;
        lb -= 1;
    } else if (kind != CA_SECTION)
        return false;
    char x[CA_LABEL_MAX], y[CA_LABEL_MAX];
    if (la >= CA_LABEL_MAX || lb >= CA_LABEL_MAX)
        return false;
    memcpy(x, a, la);
    x[la] = '\0';
    memcpy(y, b, lb);
    y[lb] = '\0';
    unsigned nx, ny;
    char cx, cy;
    if (!num_letter(x, &nx, &cx) || !num_letter(y, &ny, &cy))
        return false;
    if (cx || cy) { /* "3/A"-"3/E": one number's letters (sections only) */
        if (kind != CA_SECTION || nx != ny || !cx || !cy || cx > cy)
            return false;
        for (char c = cx; c <= cy && *n < RANGE_MAX; c++) {
            int w = 0;
            unsigned v = nx;
            char digits[12];
            do
                digits[w++] = (char)('0' + v % 10);
            while ((v /= 10) && w < 11);
            size_t q = 0;
            while (w)
                out[*n][q++] = digits[--w];
            out[*n][q++] = '/';
            out[*n][q++] = c;
            out[*n][q] = '\0';
            (*n)++;
        }
        return true;
    }
    if (nx > ny || ny - nx >= RANGE_MAX)
        return false;
    for (unsigned v = nx; v <= ny; v++) {
        char digits[12];
        int w = 0;
        unsigned u = v;
        do
            digits[w++] = (char)('0' + u % 10);
        while ((u /= 10) && w < 11);
        size_t q = 0;
        if (pre[0])
            out[*n][q++] = pre[0];
        while (w)
            out[*n][q++] = digits[--w];
        if (suf[0])
            out[*n][q++] = suf[0];
        out[*n][q] = '\0';
        (*n)++;
    }
    return true;
}

/* the deepest element of an address string */
static bool last_elem(const char *s, ca_elem *out) {
    cik_addr a;
    if (!cik_addr_parse(s, strlen(s), &a) || !a.n)
        return false;
    *out = a.e[a.n - 1];
    return true;
}

typedef struct {
    const am_edit *e;
    uint32_t k;
    bool used;
} item;

/* a range obligation: one range record with its endpoints, or a single record for every unit
 * of the (enumerable) range; returns the units left unmet */
static uint32_t range_met(const unsigned char *t, const inv_obligation *o, item *items, size_t ni) {
    const vf_step *d = deepest(&o->path);
    for (size_t i = 0; i < ni; i++) {
        const am_target *tg = &items[i].e->targets[items[i].k];
        ca_elem f, z;
        if (items[i].used || !tg->to[0] || !last_elem(tg->from, &f) || !last_elem(tg->to, &z))
            continue;
        if (f.kind == d->kind && !strcmp(f.label, d->lo) && !strcmp(z.label, d->hi) &&
            agree(t, o, items[i].e, items[i].k)) {
            items[i].used = true;
            return 0;
        }
    }
    char labels[RANGE_MAX][CA_LABEL_MAX];
    size_t nl = 0;
    if (!enumerate(d->kind, d->lo, d->hi, labels, &nl))
        return 1;
    uint32_t unmet = 0;
    for (size_t l = 0; l < nl; l++) {
        bool hit = false;
        for (size_t i = 0; i < ni && !hit; i++) {
            const am_target *tg = &items[i].e->targets[items[i].k];
            ca_elem f;
            if (items[i].used || tg->to[0] || !last_elem(tg->from, &f) || f.kind != d->kind ||
                strcmp(f.label, labels[l]) || !agree(t, o, items[i].e, items[i].k))
                continue;
            items[i].used = hit = true;
        }
        unmet += !hit;
    }
    return unmet;
}

static bool single(const item *x) {
    return !x->e->targets[x->k].to[0];
}

/* Kuhn's augmenting path from obligation o; its depth is bounded by the obligations */
static bool augment(size_t ni, bool (*rel)(void *, size_t, size_t), void *ctx, int16_t o,
                    int16_t *owner, bool *seen, unsigned depth) {
    if (depth > INV_OBLIGATIONS_MAX)
        return false;
    for (size_t i = 0; i < ni; i++) {
        if (seen[i] || !rel(ctx, (size_t)o, i))
            continue;
        seen[i] = true;
        if (owner[i] < 0 || augment(ni, rel, ctx, owner[i], owner, seen, depth + 1)) {
            owner[i] = o;
            return true;
        }
    }
    return false;
}

size_t cik_inv_bijection(size_t no, size_t ni, bool (*rel)(void *, size_t, size_t), void *ctx,
                         bool *met, int16_t *owner) {
    size_t size = 0;
    for (size_t i = 0; i < ni; i++)
        owner[i] = -1;
    for (size_t o = 0; o < no; o++) {
        bool seen[INV_ITEMS_MAX] = {false};
        met[o] = augment(ni, rel, ctx, (int16_t)o, owner, seen, 0);
        size += met[o];
    }
    return size;
}

typedef struct {
    const inv_reading *r;
    const item *items;
} single_ctx;

/* single units on both sides: the relation phase 1 matches */
static bool single_rel(void *ctx, size_t o, size_t i) {
    const single_ctx *c = ctx;
    return !range_path(&c->r->o[o].path) && single(&c->items[i]) &&
           agree(c->r->t, &c->r->o[o], c->items[i].e, c->items[i].k);
}

void cik_inv_match(const inv_reading *r, const am_edit *const *recs, size_t nrec, inv_match *out) {
    memset(out, 0, sizeof *out);
    if (!r->resolved) {
        out->result = INV_UNRESOLVED;
        return;
    }
    item items[ITEMS_MAX];
    size_t ni = 0;
    for (size_t i = 0; i < nrec; i++) {
        if (!inv_op_of((uint8_t)recs[i]->operation)) {
            out->result = INV_UNRESOLVED; /* an operation the grammar does not read */
            return;
        }
        for (uint32_t k = 0; k < recs[i]->target_count && k < AM_TARGETS_MAX; k++) {
            if (ni == ITEMS_MAX) {
                out->result = INV_UNRESOLVED;
                return;
            }
            items[ni].e = recs[i];
            items[ni].k = k;
            items[ni].used = false;
            ni++;
        }
    }
    bool met[INV_OBLIGATIONS_MAX] = {false};
    /* 1. single units on both sides, one to one: a maximum matching (augmenting paths), so a
     * bijection is found whenever one exists, whatever the agreement relation */
    int16_t owner[ITEMS_MAX];
    single_ctx sc = {r, items};
    cik_inv_bijection(r->n, ni, single_rel, &sc, met, owner);
    for (size_t i = 0; i < ni; i++)
        if (owner[i] >= 0)
            items[i].used = true;
    /* 2. a range obligation: its range record, or every unit of it */
    for (uint32_t o = 0; o < r->n; o++)
        if (range_path(&r->o[o].path)) {
            uint32_t unmet = range_met(r->t, &r->o[o], items, ni);
            met[o] = unmet == 0;
            out->missing += unmet ? unmet - 1 : 0; /* the obligation itself is counted below */
        }
    /* 3. a range record covers every remaining single obligation inside it */
    for (size_t i = 0; i < ni; i++) {
        if (items[i].used || !items[i].e->targets[items[i].k].to[0])
            continue;
        for (uint32_t o = 0; o < r->n; o++)
            if (!met[o] && !range_path(&r->o[o].path) &&
                agree(r->t, &r->o[o], items[i].e, items[i].k))
                met[o] = items[i].used = true;
    }
    for (uint32_t o = 0; o < r->n; o++)
        out->missing += !met[o];
    for (size_t i = 0; i < ni; i++)
        out->surplus += !items[i].used;
    out->result = (out->missing ? INV_MISSING : 0) | (out->surplus ? INV_SURPLUS : 0);
}

/* ---- instrument completeness ------------------------------------------------------------------
 */

static bool formula(const unsigned char *t, size_t i, size_t b, size_t e) {
    return cik_sem_word(t, i, b, e,
                        "hely\xc3\xa9"
                        "be") ||
           cik_sem_word(t, i, b, e, "hat\xc3\xa1ly\xc3\xa1t veszt") ||
           cik_sem_word(t, i, b, e, "hat\xc3\xa1lyukat veszt") ||
           cik_sem_word(t, i, b, e, "eg\xc3\xa9sz\xc3\xbcl ki") ||
           cik_sem_word(t, i, b, e, "eg\xc3\xa9sz\xc3\xbclnek ki") ||
           cik_sem_word(t, i, b, e, "elhagy\xc3\xa1sra ker\xc3\xbcl") ||
           cik_sem_word(t, i, b, e, "sz\xc3\xa1mozása");
}

/* the provision holding t[i] (back to the line its label opens, at most 400 bytes) names the
 * instrument itself as its subject: "Ez a rendelet … hatályát veszti" */
static bool own(const unsigned char *t, size_t b, size_t i) {
    size_t s = i > 400 && i - 400 > b ? i - 400 : b;
    for (size_t k = i; k > s; k--)
        if (t[k - 1] == '\n' && k < i) {
            sem_label l;
            cik_sem_label_at(t, k, i, &l);
            if (l.kind != CA_NONE) {
                s = k;
                break;
            }
        }
    static const char *const subj[] = {
        "ez a rendelet",           "ez a t\xc3\xb6rv\xc3\xa9ny", "e rendelet",
        "e t\xc3\xb6rv\xc3\xa9ny", "ez a hat\xc3\xa1rozat",      "ez az utas\xc3\xadt\xc3\xa1s"};
    for (size_t k = s; k < i; k++)
        for (size_t m = 0; m < sizeof subj / sizeof subj[0]; m++)
            if (cik_sem_word(t, k, s, i, subj[m]))
                return true;
    return false;
}

void cik_inv_instrument(const unsigned char *t, size_t n, bool (*covered)(void *, size_t),
                        void *ctx, inv_instrument *out) {
    memset(out, 0, sizeof *out);
    /* depth 0 over the whole text, in bounded windows of runs */
    size_t depth = 0;
    for (size_t i = 0; i < n; i++) {
        if (i + 2 < n && t[i] == 0xE2 && t[i + 1] == 0x80 &&
            (t[i + 2] == 0x9E || t[i + 2] == 0x9D)) {
            if (t[i + 2] == 0x9E)
                depth++;
            else if (depth)
                depth--;
            i += 2;
            continue;
        }
        if (depth || !formula(t, i, 0, n))
            continue;
        out->formulas++;
        if (covered(ctx, i))
            out->covered++;
        else if (own(t, 0, i))
            out->own++;
        else {
            if (!out->uncovered)
                out->first_uncovered = i;
            out->uncovered++;
        }
    }
}
