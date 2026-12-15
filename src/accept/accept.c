/*
 * The acceptance validator (A2b): invariants over a proposed edit and its
 * evidence (accept.h, docs/design/a2b-acceptance.md). Each clause below is
 * one invariant of the model; the order of the clauses does not matter,
 * since every one only adds bits.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "accept.h"

#include <stddef.h>

/* ---- spans ------------------------------------------------------------------ */

static bool span_valid(ac_span s, uint64_t len) {
    return s.begin < s.end && s.end <= len;
}

/* s lies inside w (w valid) */
static bool span_inside(ac_span s, ac_span w, uint64_t len) {
    return span_valid(s, len) && span_valid(w, len) && w.begin <= s.begin && s.end <= w.end;
}

static bool span_overlap(ac_span a, ac_span b) {
    return a.begin < a.end && b.begin < b.end && a.begin < b.end && b.begin < a.end;
}

/* a bounded string is non-empty and terminated inside its buffer */
static bool str_ok(const char *s, size_t cap) {
    if (s[0] == '\0')
        return false;
    for (size_t i = 1; i < cap; i++)
        if (s[i] == '\0')
            return true;
    return false;
}

static bool str_eq(const char *a, const char *b, size_t cap) {
    /* both terminated inside their buffers, and equal (no library call: the
     * model and CBMC read exactly this loop) */
    for (size_t i = 0; i < cap; i++) {
        if (a[i] != b[i])
            return false;
        if (a[i] == '\0')
            return true;
    }
    return false;
}

/* "YYYY-MM-DD": the shape only (the calendar is the date stage's) */
static bool date_shape(const char d[11]) {
    for (int i = 0; i < 10; i++) {
        bool dash = i == 4 || i == 7;
        if (dash ? d[i] != '-' : (d[i] < '0' || d[i] > '9'))
            return false;
    }
    return d[10] == '\0';
}

/* a before b, both of shape "YYYY-MM-DD": the first differing digit decides */
static bool date_before(const char a[11], const char b[11]) {
    for (int i = 0; i < 10; i++)
        if (a[i] != b[i])
            return a[i] < b[i];
    return false;
}

/* ---- targets ------------------------------------------------------------------ */

static bool whole_operation(uint8_t op) {
    return op == AC_OP_REPEAL || op == AC_OP_CANCEL_COMMENCEMENT ||
           op == AC_OP_CHANGE_COMMENCEMENT || op == AC_OP_REPLACE_TITLE;
}

/* units that carry a title: a section's own title too ("A 13. § címe") */
static bool title_bearing(uint8_t unit) {
    return unit == AC_UNIT_INSTRUMENT || unit == AC_UNIT_PART || unit == AC_UNIT_CHAPTER ||
           unit == AC_UNIT_SUBTITLE || unit == AC_UNIT_ANNEX || unit == AC_UNIT_SECTION;
}

/* where a target's evidence must lie: never in a sibling's text */
static bool evidence_local(const ac_input *in, const ac_target *t) {
    switch (t->evidence) {
    case AC_EV_CITED:
    case AC_EV_CONTEXT:
    case AC_EV_INSTRUMENT:
        return span_inside(t->ev, in->carrier, in->text_len);
    case AC_EV_PARENT:
        return span_inside(t->ev, in->opening_words, in->text_len);
    case AC_EV_LABEL:
        return in->new_text.present && span_inside(t->ev, in->new_text.hull, in->text_len);
    default:
        return false;
    }
}

/* A scope selects a region the unit has and the operation acts in: opening
 * and closing words belong to a unit with enumerated parts (a section,
 * paragraph or point) and take a text change or a re-enactment or repeal of
 * those words; a title belongs to a title-bearing unit and takes a text change.
 * A scope is evidenced by its words inside the carrier or the parent's opening
 * words. */
/* A scope's words lie where its target's evidence may: in the carrier, or in
 * a list parent's opening words ("14. § Az R. 1. melléklet címében a) …") */
static bool scope_words_local(const ac_input *in, const ac_target *t) {
    return span_inside(t->scope_ev, in->carrier, in->text_len) ||
           span_inside(t->scope_ev, in->opening_words, in->text_len);
}

static bool scope_ok(const ac_input *in, const ac_target *t) {
    uint8_t op = in->operation;
    switch (t->scope) {
    case AC_SCOPE_UNIT:
        return true;
    case AC_SCOPE_OPENING:
    case AC_SCOPE_CLOSING:
        return (t->unit == AC_UNIT_SECTION || t->unit == AC_UNIT_PARAGRAPH ||
                t->unit == AC_UNIT_POINT) &&
               (op == AC_OP_REPLACE_TEXT || op == AC_OP_REPEAL_TEXT || op == AC_OP_REENACT ||
                op == AC_OP_REPEAL) &&
               scope_words_local(in, t);
    case AC_SCOPE_TITLE:
        return title_bearing(t->unit) && (op == AC_OP_REPLACE_TEXT || op == AC_OP_REPEAL_TEXT) &&
               scope_words_local(in, t);
    default:
        return false;
    }
}

uint32_t cik_accept_targets(const ac_input *in) {
    uint32_t r = 0;
    if (in->target_count == 0)
        return AC_NO_TARGET;
    if (in->target_count > AC_TARGETS_MAX)
        return AC_TOO_MANY_TARGETS;
    const ac_target *first = &in->targets[0];
    for (uint32_t i = 0; i < in->target_count; i++) {
        const ac_target *t = &in->targets[i];
        if (!str_ok(t->instrument, sizeof t->instrument) || t->unit == AC_UNIT_NONE ||
            t->unit >= AC_UNIT_KINDS || t->evidence == AC_EV_NONE || t->evidence >= AC_EV_KINDS ||
            !span_valid(t->ev, in->text_len)) {
            r |= AC_TARGET_EVIDENCE;
            continue;
        }
        if (str_eq(t->instrument, in->self, AC_KEY_MAX))
            r |= AC_TARGET_SELF;
        if (!evidence_local(in, t))
            r |= AC_TARGET_OUTSIDE;
        if (!str_eq(t->instrument, first->instrument, AC_KEY_MAX))
            r |= AC_TARGET_MIXED;
        bool whole = t->unit == AC_UNIT_INSTRUMENT;
        if (whole != (t->evidence == AC_EV_INSTRUMENT) ||
            (whole && !whole_operation(in->operation)))
            r |= AC_WHOLE_OPERATION;
        if (in->operation == AC_OP_REPLACE_TITLE && !title_bearing(t->unit) && !in->within_title)
            r |= AC_TITLE_TARGET;
        if (!scope_ok(in, t))
            r |= AC_SCOPE;
    }
    return r;
}

/* ---- texts ---------------------------------------------------------------------- */

static bool needs_old(const ac_input *in) {
    return in->operation == AC_OP_REPLACE_TEXT || in->operation == AC_OP_REPEAL_TEXT ||
           (in->operation == AC_OP_PRE_COMMENCEMENT_CHANGE && in->helyett);
}

static bool needs_new(uint8_t op) {
    return op == AC_OP_REPLACE_TEXT || op == AC_OP_REENACT || op == AC_OP_INSERT ||
           op == AC_OP_REPLACE_TITLE || op == AC_OP_PRE_COMMENCEMENT_CHANGE;
}

static bool numbered(uint8_t unit) {
    return unit == AC_UNIT_SECTION || unit == AC_UNIT_PARAGRAPH || unit == AC_UNIT_POINT;
}

uint32_t cik_accept_texts(const ac_input *in) {
    uint32_t r = 0;
    uint8_t op = in->operation;
    if (needs_old(in) && !in->old_text.present)
        r |= AC_NO_OLD_TEXT;
    if (needs_new(op) && !in->new_text.present)
        r |= AC_NO_NEW_TEXT;
    if ((op == AC_OP_REPEAL || op == AC_OP_CANCEL_COMMENCEMENT) &&
        (in->old_text.present || in->new_text.present))
        r |= AC_TEXT_NOT_ALLOWED;
    if (op == AC_OP_REPEAL_TEXT && in->new_text.present)
        r |= AC_TEXT_NOT_ALLOWED;
    const ac_text *all[4] = {&in->old_text, &in->new_text, &in->opening, &in->closing};
    for (int k = 0; k < 4; k++)
        if (all[k]->present && !span_inside(all[k]->hull, in->carrier, in->text_len))
            r |= AC_TEXT_OUTSIDE;
    /* the old and new texts are never the opening or closing words */
    for (int k = 0; k < 2; k++)
        for (int m = 2; m < 4; m++)
            if (all[k]->present && all[m]->present && span_overlap(all[k]->hull, all[m]->hull))
                r |= AC_TEXT_IN_CONTEXT;
    /* the new wording's own label is the first target's: a numbered unit of
     * the same kind has the same label; a chapter heading opens only the
     * chapter's own record */
    /* a new title opening with a label carries the unit's own label ("5. A
     * személyiségi jogok védelme" for subtitle 5): never another unit's, as
     * a new chapter's heading put in place of a title */
    if (op == AC_OP_REPLACE_TITLE && in->target_count >= 1 && in->target_count <= AC_TARGETS_MAX &&
        in->new_label[0] != '\0' && !str_eq(in->new_label, in->targets[0].label, AC_LABEL_MAX))
        r |= AC_LABEL_MISMATCH;
    if ((op == AC_OP_INSERT || op == AC_OP_REENACT) && in->target_count >= 1 &&
        in->target_count <= AC_TARGETS_MAX && in->new_label[0] != '\0') {
        const ac_target *t = &in->targets[0];
        if (numbered(t->unit) && in->new_label_unit == t->unit &&
            !str_eq(in->new_label, t->label, AC_LABEL_MAX))
            r |= AC_LABEL_MISMATCH;
        if (in->new_label_unit == AC_UNIT_CHAPTER &&
            (t->unit != AC_UNIT_CHAPTER || !str_eq(in->new_label, t->label, AC_LABEL_MAX)))
            r |= AC_LABEL_MISMATCH;
    }
    return r;
}

/* ---- time -------------------------------------------------------------------------- */

uint32_t cik_accept_time(const ac_input *in) {
    const ac_time *t = &in->commences;
    uint8_t op = in->operation;
    uint32_t r = 0;
    if (t->hour > 23 && t->hour != 255)
        r |= AC_TIME_HOUR;
    switch (t->kind) {
    case AC_TIME_TARGET_COMMENCEMENT:
        if (op != AC_OP_PRE_COMMENCEMENT_CHANGE)
            r |= AC_TIME_KIND;
        return r;
    case AC_TIME_UNRESOLVED:
    case AC_TIME_CONDITIONAL:
        return r | AC_TIME_UNRESOLVED_BIT;
    case AC_TIME_ABSOLUTE:
    case AC_TIME_RELATIVE:
    case AC_TIME_STATUTORY_DEFAULT:
        break;
    default:
        return r | AC_BAD_INPUT;
    }
    /* a calendar time */
    if (op == AC_OP_PRE_COMMENCEMENT_CHANGE)
        r |= AC_TIME_KIND; /* takes its target's commencement, never a date of its own */
    if (t->kind == AC_TIME_STATUTORY_DEFAULT && op != AC_OP_ANNUL)
        r |= AC_TIME_KIND; /* a rule of law, only for a court's annulment */
    if (!date_shape(t->date))
        return r | AC_TIME_UNRESOLVED_BIT;
    if (t->kind != AC_TIME_STATUTORY_DEFAULT && !span_valid(t->clause, in->text_len))
        r |= AC_TIME_EVIDENCE;
    /* never before promulgation; a court may annul with effect in the past */
    if (op != AC_OP_ANNUL && date_shape(in->promulgated) && date_before(t->date, in->promulgated))
        r |= AC_TIME_BEFORE;
    return r;
}

/* ---- recognition's markers ------------------------------------------------------------ */

uint32_t cik_accept_markers(const ac_input *in) {
    uint32_t r = 0;
    if (in->operation < AC_OP_REPLACE_TEXT || in->operation > AC_OP_UNRESOLVED)
        r |= AC_BAD_INPUT;
    if (in->operation == AC_OP_UNRESOLVED || (in->markers & AC_MARK_UNRECOGNIZED))
        r |= AC_UNRECOGNIZED;
    if (in->markers & AC_MARK_UNADDRESSABLE)
        r |= AC_UNADDRESSABLE;
    if (in->markers & AC_MARK_AMBIGUOUS)
        r |= AC_AMBIGUOUS;
    if (in->markers & (AC_MARK_TIME_CONDITIONAL | AC_MARK_TIME_UNREAD))
        r |= AC_TIME_UNRESOLVED_BIT;
    if (in->markers & AC_MARK_ADDRESS)
        r |= AC_ADDRESS_FAILED;
    return r;
}

/* ---- the verifier's confirmations (A2c) ----------------------------------------------- */

uint32_t cik_accept_verified(const ac_input *in) {
    uint32_t r = 0, missing = AC_VC_REQUIRED & ~in->confirmed;
    if (missing & AC_VC_ADDRESS)
        r |= AC_VF_ADDRESS;
    if (missing & AC_VC_CARRIER)
        r |= AC_VF_CARRIER;
    bool calendar =
        in->commences.kind == AC_TIME_ABSOLUTE || in->commences.kind == AC_TIME_RELATIVE;
    if (calendar && in->operation != AC_OP_ANNUL &&
        in->operation != AC_OP_PRE_COMMENCEMENT_CHANGE && !(in->confirmed & AC_VC_TIME))
        r |= AC_VF_TIME;
    return r;
}

/* ---- the verdict ------------------------------------------------------------------------ */

uint8_t cik_accept_class(uint32_t refusal) {
    if (refusal == 0)
        return AC_SUPPORTED;
    /* a recognised amendment the library cannot address is a positive first */
    if (refusal & AC_UNADDRESSABLE)
        return AC_UNSUPPORTED_TARGET;
    if (refusal & (AC_UNRECOGNIZED | AC_BAD_INPUT))
        return AC_UNRECOGNIZED_CLASS;
    if (refusal & AC_AMBIGUOUS)
        return AC_AMBIGUOUS_CLASS;
    if ((refusal & AC_TIME_BITS) && !(refusal & (AC_TARGET_BITS | AC_TEXT_BITS)))
        return AC_UNRESOLVED_TEMPORAL;
    return AC_REFUSED;
}

ac_verdict cik_accept(const ac_input *in) {
    uint32_t r = cik_accept_markers(in) | cik_accept_targets(in) | cik_accept_texts(in) |
                 cik_accept_time(in) | cik_accept_verified(in);
    ac_verdict v = {cik_accept_class(r), r};
    return v;
}

const char *cik_accept_reason_name(uint32_t bit) {
    switch (bit) {
    case AC_NO_TARGET:
        return "no_target";
    case AC_TARGET_SELF:
        return "target_self";
    case AC_TARGET_EVIDENCE:
        return "target_evidence";
    case AC_TARGET_OUTSIDE:
        return "target_outside";
    case AC_TARGET_MIXED:
        return "target_mixed";
    case AC_WHOLE_OPERATION:
        return "whole_operation";
    case AC_TITLE_TARGET:
        return "title_target";
    case AC_TOO_MANY_TARGETS:
        return "too_many_targets";
    case AC_NO_OLD_TEXT:
        return "no_old_text";
    case AC_NO_NEW_TEXT:
        return "no_new_text";
    case AC_TEXT_NOT_ALLOWED:
        return "text_not_allowed";
    case AC_TEXT_OUTSIDE:
        return "text_outside";
    case AC_TEXT_IN_CONTEXT:
        return "text_in_context";
    case AC_SCOPE:
        return "scope";
    case AC_ADDRESS_FAILED:
        return "address_failed";
    case AC_LABEL_MISMATCH:
        return "label_mismatch";
    case AC_TIME_UNRESOLVED_BIT:
        return "time_unresolved";
    case AC_TIME_KIND:
        return "time_kind";
    case AC_TIME_EVIDENCE:
        return "time_evidence";
    case AC_TIME_BEFORE:
        return "time_before_promulgation";
    case AC_TIME_HOUR:
        return "time_hour";
    case AC_UNADDRESSABLE:
        return "unaddressable";
    case AC_UNRECOGNIZED:
        return "unrecognized";
    case AC_AMBIGUOUS:
        return "ambiguous";
    case AC_VF_ADDRESS:
        return "verify_address";
    case AC_VF_CARRIER:
        return "verify_carrier";
    case AC_VF_TIME:
        return "verify_time";
    case AC_BAD_INPUT:
        return "bad_input";
    default:
        return "";
    }
}
