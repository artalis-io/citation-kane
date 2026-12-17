/*
 * The operation's decision (step 4): from the facts the verifier read about an edit's
 * instruction (verify.c, check_operation), whether its operation is consistent with them.
 * Pure, so that formal/destructive can include it alone; the reference semantics is
 * formal/destructive/DestructiveDefs.lean, where destructive scope is proved conserved.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "verify.h"

uint8_t cik_vf_op_decide(const vf_op_facts *f) {
    bool destructive = f->op == AM_REPEAL || f->op == AM_REPEAL_TEXT ||
                       f->op == AM_CANCEL_COMMENCEMENT || f->op == AM_ANNUL;
    if (f->op == AM_ANNUL && !f->court)
        return VF_CONTRADICTED; /* only a court annuls */
    if (f->orphan)
        return VF_UNREAD; /* a stray closing mark: two candidate boundaries */
    if (f->target_quoted)
        return VF_CONTRADICTED; /* a target read from quoted text */
    if (destructive && f->subject == VD_CRITERION)
        return VF_CONTRADICTED; /* a provision cited as a criterion, not the predicate's subject */
    if (f->op == AM_REPEAL && f->payload_in_item)
        return VF_CONTRADICTED; /* a quoted word deleted, not the unit repealed */
    if ((f->op == AM_REPLACE_TEXT || f->op == AM_REPEAL_TEXT) &&
        (f->pairing == VP_OTHER_OLD || f->pairing == VP_OTHER_NEW))
        return VF_CONTRADICTED; /* another designation's or another pair's text */
    if (f->op == AM_INSERT && !f->verb_insert && f->verb_replace)
        return VF_CONTRADICTED; /* a re-enactment read as an insertion */
    if (f->op == AM_REENACT && !f->verb_replace && f->verb_insert)
        return VF_CONTRADICTED; /* an insertion read as a re-enactment */
    if (destructive && f->subject != VD_UNIT)
        return VF_UNREAD; /* the unit is not established as the predicate's subject */
    return VF_CONFIRMED;
}
