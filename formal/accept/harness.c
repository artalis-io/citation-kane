/* CBMC: the acceptance validator (src/accept/accept.c). Run by
 * tools/formal.py with --function per check (formal/accept/checks.json).
 *
 * check_accept_total: on every input (every byte of every field
 * nondeterministic: operation, markers, lengths, spans, unterminated
 * strings, a target count of any size), cik_accept reads only inside the
 * input and returns; its class is supported exactly when no refusal bit is
 * set, and the refusal is the union of the four groups.
 *
 * check_accept_sound: whenever cik_accept supports an edit, the design's
 * invariants hold, restated here independently of the C: one to eight
 * targets of one instrument, none the amending instrument, each with a known
 * evidence kind and a span inside its own carrier, parent's opening words or
 * new text; the texts its operation requires, inside the carrier; and a time
 * that is a target's commencement for a pre-commencement change, or a date
 * of shape YYYY-MM-DD with its clause, not before promulgation unless a
 * court annuls. */
#include "../common.h"
#include "../../src/accept/accept.c"

/* Cover goals, for non-vacuity: only in cover runs
 * (cbmc … -D CIK_CBMC_COVER --cover cover); in property runs CBMC has no body
 * for __CPROVER_cover. */
#ifdef CIK_CBMC_COVER
#define COVER(c) __CPROVER_cover(c)
#else
#define COVER(c) ((void)0)
#endif

/* undefined: CBMC gives a fully nondeterministic struct, every byte free */
ac_input nondet_ac_input(void);

static ac_input any_input(void) {
    return nondet_ac_input();
}

void check_accept_total(void) {
    ac_input in = any_input();
    ac_verdict v = cik_accept(&in);
    __CPROVER_assert((v.cls == AC_SUPPORTED) == (v.refusal == 0), "supported iff no refusal");
    __CPROVER_assert(v.refusal ==
                         (cik_accept_targets(&in) | cik_accept_texts(&in) | cik_accept_time(&in) |
                          cik_accept_markers(&in) | cik_accept_verified(&in)),
                     "the union of the groups");
    __CPROVER_assert(v.cls >= AC_SUPPORTED && v.cls <= AC_REFUSED, "a class");
    /* non-vacuity (cbmc --cover cover): every class, and every refusal bit,
     * is reachable; one goal each */
    COVER(v.cls == AC_SUPPORTED);
    COVER(v.cls == AC_UNSUPPORTED_TARGET);
    COVER(v.cls == AC_UNRESOLVED_TEMPORAL);
    COVER(v.cls == AC_AMBIGUOUS_CLASS);
    COVER(v.cls == AC_UNRECOGNIZED_CLASS);
    COVER(v.cls == AC_REFUSED);
    COVER((v.refusal & AC_NO_TARGET) != 0);
    COVER((v.refusal & AC_TARGET_SELF) != 0);
    COVER((v.refusal & AC_TARGET_EVIDENCE) != 0);
    COVER((v.refusal & AC_TARGET_OUTSIDE) != 0);
    COVER((v.refusal & AC_TARGET_MIXED) != 0);
    COVER((v.refusal & AC_WHOLE_OPERATION) != 0);
    COVER((v.refusal & AC_TITLE_TARGET) != 0);
    COVER((v.refusal & AC_TOO_MANY_TARGETS) != 0);
    COVER((v.refusal & AC_NO_OLD_TEXT) != 0);
    COVER((v.refusal & AC_NO_NEW_TEXT) != 0);
    COVER((v.refusal & AC_TEXT_NOT_ALLOWED) != 0);
    COVER((v.refusal & AC_TEXT_OUTSIDE) != 0);
    COVER((v.refusal & AC_TEXT_IN_CONTEXT) != 0);
    COVER((v.refusal & AC_LABEL_MISMATCH) != 0);
    COVER((v.refusal & AC_ADDRESS_FAILED) != 0);
    COVER((v.refusal & AC_SCOPE) != 0);
    COVER((v.refusal & AC_TIME_UNRESOLVED_BIT) != 0);
    COVER((v.refusal & AC_TIME_KIND) != 0);
    COVER((v.refusal & AC_TIME_EVIDENCE) != 0);
    COVER((v.refusal & AC_TIME_BEFORE) != 0);
    COVER((v.refusal & AC_TIME_HOUR) != 0);
    COVER((v.refusal & AC_UNADDRESSABLE) != 0);
    COVER((v.refusal & AC_UNRECOGNIZED) != 0);
    COVER((v.refusal & AC_AMBIGUOUS) != 0);
    COVER((v.refusal & AC_BAD_INPUT) != 0);
}

static int inside(ac_span s, ac_span w, uint64_t len) {
    return s.begin < s.end && s.end <= len && w.begin < w.end && w.end <= len &&
           w.begin <= s.begin && s.end <= w.end;
}

static int same(const char *a, const char *b, size_t cap) {
    for (size_t i = 0; i < cap; i++) {
        if (a[i] != b[i])
            return 0;
        if (a[i] == '\0')
            return 1;
    }
    return 0;
}

void check_accept_sound(void) {
    ac_input in = any_input();
    ac_verdict v = cik_accept(&in);
    if (v.cls != AC_SUPPORTED)
        return;
    uint8_t op = in.operation;
    /* non-vacuity (cbmc --cover cover): the premise "supported" is met for
     * every operation, scope, evidence kind and accepted time kind; one goal each */
    COVER(op == AC_OP_REPLACE_TEXT);
    COVER(op == AC_OP_REENACT);
    COVER(op == AC_OP_INSERT);
    COVER(op == AC_OP_REPLACE_TITLE);
    COVER(op == AC_OP_REPEAL);
    COVER(op == AC_OP_REPEAL_TEXT);
    COVER(op == AC_OP_PRE_COMMENCEMENT_CHANGE);
    COVER(op == AC_OP_CANCEL_COMMENCEMENT);
    COVER(op == AC_OP_CHANGE_COMMENCEMENT);
    COVER(op == AC_OP_ANNUL);
    COVER(in.target_count >= 1 && in.targets[0].scope == AC_SCOPE_UNIT);
    COVER(in.target_count >= 1 && in.targets[0].scope == AC_SCOPE_OPENING);
    COVER(in.target_count >= 1 && in.targets[0].scope == AC_SCOPE_CLOSING);
    COVER(in.target_count >= 1 && in.targets[0].scope == AC_SCOPE_TITLE);
    COVER(in.target_count >= 1 && in.targets[0].evidence == AC_EV_CITED);
    COVER(in.target_count >= 1 && in.targets[0].evidence == AC_EV_CONTEXT);
    COVER(in.target_count >= 1 && in.targets[0].evidence == AC_EV_PARENT);
    COVER(in.target_count >= 1 && in.targets[0].evidence == AC_EV_LABEL);
    COVER(in.target_count >= 1 && in.targets[0].evidence == AC_EV_INSTRUMENT);
    COVER(in.commences.kind == AC_TIME_ABSOLUTE);
    COVER(in.commences.kind == AC_TIME_RELATIVE);
    COVER(in.commences.kind == AC_TIME_TARGET_COMMENCEMENT);
    COVER(in.commences.kind == AC_TIME_STATUTORY_DEFAULT);
    COVER(in.target_count == AC_TARGETS_MAX);
    COVER(in.commences.hour <= 23);
    __CPROVER_assert(op >= AC_OP_REPLACE_TEXT && op < AC_OP_UNRESOLVED, "a known operation");
    /* A2c: every check the kernel requires was confirmed by the independent verifier */
    __CPROVER_assert((in.confirmed & AC_VC_REQUIRED) == AC_VC_REQUIRED, "verifier confirmations");
    __CPROVER_assert(
        !((in.commences.kind == AC_TIME_ABSOLUTE || in.commences.kind == AC_TIME_RELATIVE) &&
          op != AC_OP_ANNUL && op != AC_OP_PRE_COMMENCEMENT_CHANGE) ||
            (in.confirmed & AC_VC_TIME),
        "a clause's calendar time confirmed by the verifier");
    __CPROVER_assert(
        !(in.markers & (AC_MARK_UNADDRESSABLE | AC_MARK_UNRECOGNIZED | AC_MARK_AMBIGUOUS |
                        AC_MARK_TIME_CONDITIONAL | AC_MARK_TIME_UNREAD | AC_MARK_ADDRESS)),
        "no recognition marker");
    __CPROVER_assert(in.target_count >= 1 && in.target_count <= AC_TARGETS_MAX, "1-8 targets");
    for (uint32_t k = 0; k < in.target_count && k < AC_TARGETS_MAX; k++) {
        const ac_target *t = &in.targets[k];
        __CPROVER_assert(t->instrument[0] != '\0', "an instrument");
        __CPROVER_assert(!same(t->instrument, in.self, AC_KEY_MAX), "not the amending instrument");
        __CPROVER_assert(same(t->instrument, in.targets[0].instrument, AC_KEY_MAX),
                         "one instrument");
        ac_span where = t->evidence == AC_EV_PARENT  ? in.opening_words
                        : t->evidence == AC_EV_LABEL ? in.new_text.hull
                                                     : in.carrier;
        __CPROVER_assert(t->evidence >= AC_EV_CITED && t->evidence <= AC_EV_INSTRUMENT, "evidence");
        __CPROVER_assert(inside(t->ev, where, in.text_len), "local evidence: no inheritance");
        __CPROVER_assert(t->evidence != AC_EV_LABEL || in.new_text.present, "a label in new text");
        __CPROVER_assert((t->unit == AC_UNIT_INSTRUMENT) == (t->evidence == AC_EV_INSTRUMENT),
                         "whole instruments evidenced as such");
        /* a scope the unit has, for an operation that acts in it, evidenced in the carrier */
        int enumerated =
            t->unit == AC_UNIT_SECTION || t->unit == AC_UNIT_PARAGRAPH || t->unit == AC_UNIT_POINT;
        int text_op = op == AC_OP_REPLACE_TEXT || op == AC_OP_REPEAL_TEXT;
        __CPROVER_assert(t->scope == AC_SCOPE_UNIT ||
                             ((t->scope == AC_SCOPE_OPENING || t->scope == AC_SCOPE_CLOSING) &&
                              enumerated &&
                              (text_op || op == AC_OP_REENACT || op == AC_OP_REPEAL) &&
                              (inside(t->scope_ev, in.carrier, in.text_len) ||
                               inside(t->scope_ev, in.opening_words, in.text_len))) ||
                             (t->scope == AC_SCOPE_TITLE && text_op &&
                              (inside(t->scope_ev, in.carrier, in.text_len) ||
                               inside(t->scope_ev, in.opening_words, in.text_len))),
                         "a valid scope");
    }
    int needs_new = op == AC_OP_REPLACE_TEXT || op == AC_OP_REENACT || op == AC_OP_INSERT ||
                    op == AC_OP_REPLACE_TITLE || op == AC_OP_PRE_COMMENCEMENT_CHANGE;
    int needs_old = op == AC_OP_REPLACE_TEXT || op == AC_OP_REPEAL_TEXT ||
                    (op == AC_OP_PRE_COMMENCEMENT_CHANGE && in.helyett);
    __CPROVER_assert(!needs_new || in.new_text.present, "new text");
    __CPROVER_assert(!needs_old || in.old_text.present, "old text");
    __CPROVER_assert(!in.new_text.present || inside(in.new_text.hull, in.carrier, in.text_len),
                     "new text in the carrier");
    __CPROVER_assert(!in.old_text.present || inside(in.old_text.hull, in.carrier, in.text_len),
                     "old text in the carrier");
    const ac_time *t = &in.commences;
    __CPROVER_assert(t->hour <= 23 || t->hour == 255, "an hour");
    if (op == AC_OP_PRE_COMMENCEMENT_CHANGE) {
        __CPROVER_assert(t->kind == AC_TIME_TARGET_COMMENCEMENT, "a target's commencement");
        return;
    }
    __CPROVER_assert(t->kind == AC_TIME_ABSOLUTE || t->kind == AC_TIME_RELATIVE ||
                         (t->kind == AC_TIME_STATUTORY_DEFAULT && op == AC_OP_ANNUL),
                     "a calendar time");
    for (int i = 0; i < 10; i++)
        __CPROVER_assert(i == 4 || i == 7 ? t->date[i] == '-'
                                          : t->date[i] >= '0' && t->date[i] <= '9',
                         "a date's shape");
    __CPROVER_assert(t->date[10] == '\0', "terminated");
    if (t->kind != AC_TIME_STATUTORY_DEFAULT)
        __CPROVER_assert(t->clause.begin < t->clause.end && t->clause.end <= in.text_len,
                         "its clause");
    int shaped = 1;
    for (int i = 0; i < 10; i++)
        shaped &= i == 4 || i == 7 ? in.promulgated[i] == '-'
                                   : in.promulgated[i] >= '0' && in.promulgated[i] <= '9';
    shaped &= in.promulgated[10] == '\0';
    if (op != AC_OP_ANNUL && shaped) {
        int cmp = 0; /* the dates compared as numbers, digit by digit */
        for (int i = 0; i < 10 && cmp == 0; i++)
            cmp = (t->date[i] > in.promulgated[i]) - (t->date[i] < in.promulgated[i]);
        __CPROVER_assert(cmp >= 0, "not before promulgation");
    }
}
