/*
 * Behavioural tests of the acceptance validator (src/accept/accept.h): a valid
 * edit of every operation is accepted; each invariant, broken alone, sets its
 * own refusal bit and gives its support class; refusal is monotone.
 * tools/accept_mutants.py runs these against one-line mutants of accept.c.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <string.h>

#include "../src/accept/accept.h"

static int failures;

#define EXPECT(cond, ...)                                                                          \
    do {                                                                                           \
        if (!(cond)) {                                                                             \
            failures++;                                                                            \
            fprintf(stderr, "%s:%d: ", __FILE__, __LINE__);                                        \
            fprintf(stderr, __VA_ARGS__);                                                          \
            fputc('\n', stderr);                                                                   \
        }                                                                                          \
    } while (0)

/* A 1000-byte text: the carrier is [100, 600), the parent's opening words
 * [50, 100), a citation [110, 140), the quotation [200, 500). */
static ac_span sp(uint64_t b, uint64_t e) {
    ac_span s = {b, e};
    return s;
}

static ac_target cited(const char *inst, uint8_t unit, const char *label) {
    ac_target t;
    memset(&t, 0, sizeof t);
    snprintf(t.instrument, sizeof t.instrument, "%s", inst);
    snprintf(t.label, sizeof t.label, "%s", label);
    t.unit = unit;
    t.evidence = AC_EV_CITED;
    t.ev = sp(110, 140);
    return t;
}

static ac_input base(uint8_t op) {
    ac_input in;
    memset(&in, 0, sizeof in);
    in.operation = op;
    in.text_len = 1000;
    snprintf(in.self, sizeof in.self, "R/2026/IM/4");
    snprintf(in.promulgated, sizeof in.promulgated, "2026-03-17");
    in.carrier = sp(100, 600);
    in.target_count = 1;
    in.targets[0] = cited("R/2003/IM-BM-PM/11", AC_UNIT_SECTION, "72/A");
    in.commences.kind = AC_TIME_ABSOLUTE;
    snprintf(in.commences.date, sizeof in.commences.date, "2026-03-18");
    in.commences.hour = 255;
    in.commences.clause = sp(700, 760);
    in.confirmed = AC_VC_REQUIRED | AC_VC_TIME; /* A2c: the verifier confirmed every check */
    switch (op) {
    case AC_OP_REPLACE_TEXT:
        in.old_text.present = in.new_text.present = true;
        in.old_text.hull = sp(150, 160);
        in.new_text.hull = sp(200, 210);
        break;
    case AC_OP_REPEAL_TEXT:
        in.old_text.present = true;
        in.old_text.hull = sp(150, 160);
        break;
    case AC_OP_REENACT:
    case AC_OP_INSERT:
    case AC_OP_REPLACE_TITLE:
        in.new_text.present = true;
        in.new_text.hull = sp(200, 500);
        break;
    case AC_OP_PRE_COMMENCEMENT_CHANGE:
        in.new_text.present = true;
        in.new_text.hull = sp(200, 500);
        in.commences.kind = AC_TIME_TARGET_COMMENCEMENT;
        in.commences.date[0] = '\0';
        in.commences.clause = sp(0, 0);
        break;
    case AC_OP_ANNUL:
        in.old_text.present = true;
        in.old_text.hull = sp(150, 160);
        in.commences.kind = AC_TIME_STATUTORY_DEFAULT;
        in.commences.clause = sp(0, 0);
        break;
    default:
        break;
    }
    if (op == AC_OP_REPLACE_TITLE)
        in.targets[0] = cited("R/2009/HM/19", AC_UNIT_CHAPTER, "XIV");
    return in;
}

static void expect_verdict(const char *name, const ac_input *in, uint32_t want, uint8_t cls) {
    ac_verdict v = cik_accept(in);
    EXPECT(v.refusal == want && v.cls == cls, "%s: refusal %#x class %u, want %#x class %u", name,
           v.refusal, v.cls, want, cls);
}

static void test_valid(void) {
    for (uint8_t op = AC_OP_REPLACE_TEXT; op < AC_OP_UNRESOLVED; op++) {
        ac_input in = base(op);
        char name[32];
        snprintf(name, sizeof name, "valid op %u", op);
        expect_verdict(name, &in, 0, AC_SUPPORTED);
    }
    /* a whole instrument repealed, evidenced by its citation */
    ac_input in = base(AC_OP_REPEAL);
    in.targets[0] = cited("R/2022/GFM/19", AC_UNIT_INSTRUMENT, "");
    in.targets[0].evidence = AC_EV_INSTRUMENT;
    expect_verdict("whole repeal", &in, 0, AC_SUPPORTED);
    /* an inserted unit named by its own new label */
    in = base(AC_OP_INSERT);
    in.targets[0].evidence = AC_EV_LABEL;
    in.targets[0].ev = sp(203, 210);
    snprintf(in.new_label, sizeof in.new_label, "72/A");
    in.new_label_unit = AC_UNIT_SECTION;
    expect_verdict("label insert", &in, 0, AC_SUPPORTED);
    /* a list item's target in its parent's opening words */
    in = base(AC_OP_REPEAL);
    in.opening_words = sp(50, 100);
    in.targets[0].evidence = AC_EV_PARENT;
    in.targets[0].ev = sp(60, 80);
    expect_verdict("parent", &in, 0, AC_SUPPORTED);
    /* an hour */
    in = base(AC_OP_INSERT);
    in.commences.hour = 18;
    expect_verdict("hour", &in, 0, AC_SUPPORTED);
    /* a court's annulment may take effect before promulgation */
    in = base(AC_OP_ANNUL);
    snprintf(in.commences.date, sizeof in.commences.date, "2020-01-01");
    expect_verdict("annul past", &in, 0, AC_SUPPORTED);
}

static void test_targets(void) {
    ac_input in = base(AC_OP_REPEAL);
    in.target_count = 0;
    expect_verdict("no target", &in, AC_NO_TARGET, AC_REFUSED);

    in = base(AC_OP_REPEAL);
    in.target_count = AC_TARGETS_MAX + 1;
    expect_verdict("too many", &in, AC_TOO_MANY_TARGETS, AC_REFUSED);

    in = base(AC_OP_REPEAL);
    snprintf(in.targets[0].instrument, sizeof in.targets[0].instrument, "R/2026/IM/4");
    expect_verdict("self", &in, AC_TARGET_SELF, AC_REFUSED);

    in = base(AC_OP_REPEAL);
    in.targets[0].evidence = AC_EV_NONE;
    expect_verdict("no evidence", &in, AC_TARGET_EVIDENCE, AC_REFUSED);
    in = base(AC_OP_REPEAL);
    in.targets[0].ev = sp(990, 1001);
    expect_verdict("evidence past the text", &in, AC_TARGET_EVIDENCE, AC_REFUSED);
    in = base(AC_OP_REPEAL);
    in.targets[0].instrument[0] = '\0';
    expect_verdict("no instrument", &in, AC_TARGET_EVIDENCE, AC_REFUSED);
    in = base(AC_OP_REPEAL);
    in.targets[0].unit = AC_UNIT_NONE;
    expect_verdict("no unit", &in, AC_TARGET_EVIDENCE, AC_REFUSED);

    /* no inheritance: a target named outside its own carrier */
    in = base(AC_OP_REPEAL);
    in.targets[0].ev = sp(700, 720);
    expect_verdict("sibling's citation", &in, AC_TARGET_OUTSIDE, AC_REFUSED);
    in = base(AC_OP_REPEAL);
    in.targets[0].evidence = AC_EV_PARENT;
    in.targets[0].ev = sp(60, 80);
    expect_verdict("parent without opening words", &in, AC_TARGET_OUTSIDE, AC_REFUSED);
    in = base(AC_OP_INSERT);
    in.targets[0].evidence = AC_EV_LABEL;
    in.targets[0].ev = sp(110, 140);
    expect_verdict("label outside the new text", &in, AC_TARGET_OUTSIDE, AC_REFUSED);

    in = base(AC_OP_REPEAL);
    in.target_count = 2;
    in.targets[1] = cited("R/2004/KORM/1", AC_UNIT_SECTION, "3");
    expect_verdict("two acts", &in, AC_TARGET_MIXED, AC_REFUSED);

    in = base(AC_OP_REPLACE_TEXT);
    in.targets[0] = cited("R/2022/GFM/19", AC_UNIT_INSTRUMENT, "");
    in.targets[0].evidence = AC_EV_INSTRUMENT;
    expect_verdict("whole, wrong operation", &in, AC_WHOLE_OPERATION, AC_REFUSED);
    in = base(AC_OP_REPEAL);
    in.targets[0] = cited("R/2022/GFM/19", AC_UNIT_INSTRUMENT, "");
    expect_verdict("whole, cited as a unit", &in, AC_WHOLE_OPERATION, AC_REFUSED);
    in = base(AC_OP_REPEAL);
    in.targets[0].evidence = AC_EV_INSTRUMENT;
    expect_verdict("unit, evidenced as whole", &in, AC_WHOLE_OPERATION, AC_REFUSED);

    in = base(AC_OP_REPLACE_TITLE);
    in.targets[0].unit = AC_UNIT_SECTION;
    expect_verdict("title of a section", &in, 0, AC_SUPPORTED);
    in.targets[0].unit = AC_UNIT_PARAGRAPH;
    expect_verdict("title of a paragraph", &in, AC_TITLE_TARGET, AC_REFUSED);
    in.within_title = true;
    expect_verdict("title in within", &in, 0, AC_SUPPORTED);
}

static void test_scope(void) {
    /* the opening words of a paragraph, evidenced in the carrier */
    ac_input in = base(AC_OP_REPLACE_TEXT);
    in.targets[0].unit = AC_UNIT_PARAGRAPH;
    in.targets[0].scope = AC_SCOPE_OPENING;
    in.targets[0].scope_ev = sp(141, 161);
    expect_verdict("opening of a paragraph", &in, 0, AC_SUPPORTED);
    in.targets[0].scope = AC_SCOPE_CLOSING;
    expect_verdict("closing of a paragraph", &in, 0, AC_SUPPORTED);
    in.targets[0].scope_ev = sp(0, 0);
    expect_verdict("scope without its words", &in, AC_SCOPE, AC_REFUSED);
    in.targets[0].scope_ev = sp(700, 720);
    expect_verdict("scope words outside the carrier", &in, AC_SCOPE, AC_REFUSED);
    in.opening_words = sp(50, 100);
    in.targets[0].scope_ev = sp(60, 80);
    expect_verdict("scope words in the parent's opening words", &in, 0, AC_SUPPORTED);
    in = base(AC_OP_REPLACE_TEXT);
    in.targets[0].unit = AC_UNIT_ANNEX;
    in.targets[0].scope = AC_SCOPE_OPENING;
    in.targets[0].scope_ev = sp(141, 161);
    expect_verdict("opening words of an annex", &in, AC_SCOPE, AC_REFUSED);
    in = base(AC_OP_INSERT);
    in.targets[0].scope = AC_SCOPE_OPENING;
    in.targets[0].scope_ev = sp(141, 161);
    expect_verdict("an insertion into opening words", &in, AC_SCOPE, AC_REFUSED);
    /* a title: a title-bearing unit, a text change */
    in = base(AC_OP_REPLACE_TEXT);
    in.targets[0].unit = AC_UNIT_ANNEX;
    in.targets[0].scope = AC_SCOPE_TITLE;
    in.targets[0].scope_ev = sp(141, 161);
    expect_verdict("title of an annex", &in, 0, AC_SUPPORTED);
    in.targets[0].unit = AC_UNIT_POINT;
    expect_verdict("title of a point", &in, AC_SCOPE, AC_REFUSED);
    in.targets[0].scope = 7;
    expect_verdict("unknown scope", &in, AC_SCOPE, AC_REFUSED);
    /* an address that failed to build */
    in = base(AC_OP_REPEAL);
    in.markers = AC_MARK_ADDRESS;
    expect_verdict("failed address", &in, AC_ADDRESS_FAILED, AC_REFUSED);
}

static void test_texts(void) {
    ac_input in = base(AC_OP_REPLACE_TEXT);
    in.old_text.present = false;
    expect_verdict("no old", &in, AC_NO_OLD_TEXT, AC_REFUSED);
    in = base(AC_OP_PRE_COMMENCEMENT_CHANGE);
    in.helyett = true;
    expect_verdict("helyett, no old (schema 2)", &in, AC_NO_OLD_TEXT, AC_REFUSED);
    in.old_text.present = true;
    in.old_text.hull = sp(150, 160);
    expect_verdict("helyett with old", &in, 0, AC_SUPPORTED);

    in = base(AC_OP_INSERT);
    in.new_text.present = false;
    expect_verdict("no new", &in, AC_NO_NEW_TEXT, AC_REFUSED);

    in = base(AC_OP_REPEAL);
    in.new_text.present = true;
    in.new_text.hull = sp(200, 210);
    expect_verdict("repeal with text", &in, AC_TEXT_NOT_ALLOWED, AC_REFUSED);
    in = base(AC_OP_REPEAL_TEXT);
    in.new_text.present = true;
    in.new_text.hull = sp(200, 210);
    expect_verdict("repeal text with new", &in, AC_TEXT_NOT_ALLOWED, AC_REFUSED);

    in = base(AC_OP_INSERT);
    in.new_text.hull = sp(550, 650);
    expect_verdict("new text past the carrier", &in, AC_TEXT_OUTSIDE, AC_REFUSED);

    in = base(AC_OP_INSERT);
    in.opening.present = true;
    in.opening.hull = sp(190, 260);
    expect_verdict("new text in the opening words", &in, AC_TEXT_IN_CONTEXT, AC_REFUSED);
    in.opening.hull = sp(150, 199);
    expect_verdict("opening words before", &in, 0, AC_SUPPORTED);

    in = base(AC_OP_INSERT);
    snprintf(in.new_label, sizeof in.new_label, "72/B");
    in.new_label_unit = AC_UNIT_SECTION;
    expect_verdict("label mismatch", &in, AC_LABEL_MISMATCH, AC_REFUSED);
    in.new_label_unit = AC_UNIT_PARAGRAPH;
    expect_verdict("label of another kind", &in, 0, AC_SUPPORTED);
    in = base(AC_OP_INSERT);
    snprintf(in.new_label, sizeof in.new_label, "III/A");
    in.new_label_unit = AC_UNIT_CHAPTER;
    expect_verdict("chapter heading, section target", &in, AC_LABEL_MISMATCH, AC_REFUSED);
    in.targets[0].unit = AC_UNIT_CHAPTER;
    snprintf(in.targets[0].label, sizeof in.targets[0].label, "III/A");
    expect_verdict("chapter heading, chapter target", &in, 0, AC_SUPPORTED);
    /* a new title carries its unit's own label, never another unit's */
    in = base(AC_OP_REPLACE_TITLE);
    snprintf(in.new_label, sizeof in.new_label, "VIII/A");
    in.new_label_unit = AC_UNIT_CHAPTER;
    expect_verdict("new chapter in place of a title", &in, AC_LABEL_MISMATCH, AC_REFUSED);
    snprintf(in.new_label, sizeof in.new_label, "XIV");
    expect_verdict("the chapter's own heading", &in, 0, AC_SUPPORTED);
}

static void test_time(void) {
    ac_input in = base(AC_OP_INSERT);
    in.commences.kind = AC_TIME_CONDITIONAL;
    in.commences.date[0] = '\0';
    expect_verdict("conditional", &in, AC_TIME_UNRESOLVED_BIT, AC_UNRESOLVED_TEMPORAL);
    in.commences.kind = AC_TIME_UNRESOLVED;
    expect_verdict("unread", &in, AC_TIME_UNRESOLVED_BIT, AC_UNRESOLVED_TEMPORAL);

    in = base(AC_OP_INSERT);
    in.commences.kind = AC_TIME_TARGET_COMMENCEMENT;
    expect_verdict("target time, not a pre-commencement change", &in, AC_TIME_KIND,
                   AC_UNRESOLVED_TEMPORAL);
    in = base(AC_OP_PRE_COMMENCEMENT_CHANGE);
    in.commences = base(AC_OP_INSERT).commences;
    expect_verdict("pre-commencement change with a date", &in, AC_TIME_KIND,
                   AC_UNRESOLVED_TEMPORAL);
    in = base(AC_OP_INSERT);
    in.commences.kind = AC_TIME_STATUTORY_DEFAULT;
    expect_verdict("statutory default, not a court", &in, AC_TIME_KIND, AC_UNRESOLVED_TEMPORAL);

    in = base(AC_OP_INSERT);
    snprintf(in.commences.date, sizeof in.commences.date, "2026-3-18");
    expect_verdict("bad date", &in, AC_TIME_UNRESOLVED_BIT, AC_UNRESOLVED_TEMPORAL);
    in = base(AC_OP_INSERT);
    in.commences.clause = sp(0, 0);
    expect_verdict("no clause", &in, AC_TIME_EVIDENCE, AC_UNRESOLVED_TEMPORAL);
    in = base(AC_OP_INSERT);
    snprintf(in.commences.date, sizeof in.commences.date, "2026-03-16");
    expect_verdict("before promulgation", &in, AC_TIME_BEFORE, AC_UNRESOLVED_TEMPORAL);
    snprintf(in.commences.date, sizeof in.commences.date, "2026-03-17");
    expect_verdict("on promulgation", &in, 0, AC_SUPPORTED);
    in = base(AC_OP_INSERT);
    in.commences.hour = 24;
    expect_verdict("hour 24", &in, AC_TIME_HOUR, AC_UNRESOLVED_TEMPORAL);
    in = base(AC_OP_INSERT);
    in.commences.kind = 9;
    expect_verdict("unknown kind", &in, AC_BAD_INPUT, AC_UNRECOGNIZED_CLASS);
}

static void test_markers_and_classes(void) {
    ac_input in = base(AC_OP_REPLACE_TEXT);
    in.markers = AC_MARK_UNADDRESSABLE;
    expect_verdict("table", &in, AC_UNADDRESSABLE, AC_UNSUPPORTED_TARGET);
    in.markers = AC_MARK_UNRECOGNIZED;
    expect_verdict("formula", &in, AC_UNRECOGNIZED, AC_UNRECOGNIZED_CLASS);
    in.markers = AC_MARK_AMBIGUOUS;
    expect_verdict("two readings", &in, AC_AMBIGUOUS, AC_AMBIGUOUS_CLASS);
    in.markers = AC_MARK_TIME_CONDITIONAL;
    expect_verdict("marked conditional", &in, AC_TIME_UNRESOLVED_BIT, AC_UNRESOLVED_TEMPORAL);
    in = base(AC_OP_UNRESOLVED);
    expect_verdict("unresolved op", &in, AC_UNRECOGNIZED, AC_UNRECOGNIZED_CLASS);
    in.operation = 0;
    expect_verdict("op 0", &in, AC_BAD_INPUT, AC_UNRECOGNIZED_CLASS);
    in.operation = 12;
    expect_verdict("op 12", &in, AC_BAD_INPUT, AC_UNRECOGNIZED_CLASS);

    /* the order of classes: unaddressable first, then unrecognised, ambiguous,
     * time alone, anything else */
    EXPECT(cik_accept_class(AC_UNADDRESSABLE | AC_UNRECOGNIZED) == AC_UNSUPPORTED_TARGET,
           "order 1");
    EXPECT(cik_accept_class(AC_UNRECOGNIZED | AC_AMBIGUOUS) == AC_UNRECOGNIZED_CLASS, "order 2");
    EXPECT(cik_accept_class(AC_AMBIGUOUS | AC_NO_TARGET) == AC_AMBIGUOUS_CLASS, "order 3");
    EXPECT(cik_accept_class(AC_TIME_BEFORE | AC_NO_TARGET) == AC_REFUSED, "time and target");
    EXPECT(cik_accept_class(AC_TIME_BEFORE | AC_LABEL_MISMATCH) == AC_REFUSED, "time and text");
    /* monotone: no refusal bit, alone or added to any other, gives supported */
    for (unsigned b = 0; b < 31; b++)
        for (unsigned c = 0; c < 31; c++)
            EXPECT(cik_accept_class((1u << b) | (1u << c)) != AC_SUPPORTED, "bits %u %u", b, c);
    EXPECT(cik_accept_class(0) == AC_SUPPORTED, "no bit");
    for (unsigned b = 0; b < 31; b++)
        if (cik_accept_reason_name(1u << b)[0] == '\0')
            EXPECT(!((AC_TARGET_BITS | AC_TEXT_BITS | AC_TIME_BITS | AC_UNADDRESSABLE |
                      AC_UNRECOGNIZED | AC_AMBIGUOUS | AC_BAD_INPUT) &
                     (1u << b)),
                   "bit %u has no name", b);
}

/* The groups are independent: a refusal is the union of the groups' bits. */
static void test_union(void) {
    ac_input in = base(AC_OP_INSERT);
    in.target_count = 0;
    in.new_text.present = false;
    in.commences.hour = 30;
    ac_verdict v = cik_accept(&in);
    EXPECT(v.refusal == (cik_accept_targets(&in) | cik_accept_texts(&in) | cik_accept_time(&in) |
                         cik_accept_markers(&in) | cik_accept_verified(&in)) &&
               v.refusal == (AC_NO_TARGET | AC_NO_NEW_TEXT | AC_TIME_HOUR),
           "union %#x", v.refusal);
}

/* A2c: each required check, unconfirmed, refuses with its own bit, and a
 * target-class refusal; confirmations beyond the required ones change nothing
 * (positive and negative controls) */
static void test_verified(void) {
    for (uint8_t op = AC_OP_REPLACE_TEXT; op <= AC_OP_ANNUL; op++) {
        ac_input in = base(op);
        expect_verdict("verified: all confirmed", &in, 0, AC_SUPPORTED);
        /* the time check: required for a clause's calendar time only */
        uint32_t tb = (op == AC_OP_ANNUL || op == AC_OP_PRE_COMMENCEMENT_CHANGE) ? 0 : AC_VF_TIME;
        in.confirmed = (AC_VC_REQUIRED | AC_VC_TIME) & ~AC_VC_ADDRESS;
        expect_verdict("verified: address unconfirmed", &in, AC_VF_ADDRESS, AC_REFUSED);
        in.confirmed = (AC_VC_REQUIRED | AC_VC_TIME) & ~AC_VC_CARRIER;
        expect_verdict("verified: carrier unconfirmed", &in, AC_VF_CARRIER, AC_REFUSED);
        in.confirmed = AC_VC_REQUIRED;
        expect_verdict("verified: time unconfirmed", &in, tb,
                       tb ? AC_UNRESOLVED_TEMPORAL : AC_SUPPORTED);
        in.confirmed = 0;
        expect_verdict("verified: none", &in, AC_VF_ADDRESS | AC_VF_CARRIER | tb, AC_REFUSED);
        in.confirmed = 0xFFFFFFFFu;
        expect_verdict("verified: extra bits", &in, 0, AC_SUPPORTED);
        /* a time-only refusal stays temporal; with a verifier refusal it is refused */
        in = base(op);
        if (op == AC_OP_PRE_COMMENCEMENT_CHANGE || op == AC_OP_ANNUL)
            continue;
        in.commences.kind = AC_TIME_CONDITIONAL;
        expect_verdict("verified: time only", &in, AC_TIME_UNRESOLVED_BIT, AC_UNRESOLVED_TEMPORAL);
        in.confirmed = AC_VC_CARRIER | AC_VC_TIME;
        expect_verdict("verified: time and address", &in, AC_TIME_UNRESOLVED_BIT | AC_VF_ADDRESS,
                       AC_REFUSED);
        /* a target's commencement needs no clause's time */
        in = base(AC_OP_PRE_COMMENCEMENT_CHANGE);
        in.confirmed = AC_VC_REQUIRED;
        expect_verdict("verified: pre-commencement, no time check", &in, 0, AC_SUPPORTED);
        /* a court's annulment with the date its decision states: not a clause's time either */
        in = base(AC_OP_ANNUL);
        in.commences.kind = AC_TIME_ABSOLUTE;
        in.commences.clause = sp(700, 760);
        in.confirmed = AC_VC_REQUIRED;
        expect_verdict("verified: annulment, no time check", &in, 0, AC_SUPPORTED);
    }
    EXPECT(!strcmp(cik_accept_reason_name(AC_VF_ADDRESS), "verify_address") &&
               !strcmp(cik_accept_reason_name(AC_VF_CARRIER), "verify_carrier") &&
               !strcmp(cik_accept_reason_name(AC_VF_TIME), "verify_time"),
           "verifier reason names");
}

int main(void) {
    test_valid();
    test_targets();
    test_texts();
    test_scope();
    test_time();
    test_markers_and_classes();
    test_union();
    test_verified();
    if (failures) {
        fprintf(stderr, "test_accept: %d failures\n", failures);
        return 1;
    }
    printf("test_accept: all passed\n");
    return 0;
}
