#!/usr/bin/env python3
"""Mutation tests of the acceptance validator: each one-line mutant of
src/accept/accept.c must make test/test_accept.c fail.

Usage: accept_mutants.py [--cc cc]

The unmutated source must pass first. Each mutant removes or weakens one
invariant; one that the tests do not reject is a gap in the tests. Python
standard library only.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# (name, the text in accept.c, its replacement): each must occur exactly once
MUTANTS = [
    ("time confirmation ignored", "&& !(in->confirmed & AC_VC_TIME))\n        r |= AC_VF_TIME;", "&& 0)\n        r |= AC_VF_TIME;"),
    ("time check for every operation", "    if (calendar && in->operation != AC_OP_ANNUL &&\n        in->operation != AC_OP_PRE_COMMENCEMENT_CHANGE && !(in->confirmed & AC_VC_TIME))", "    if (calendar && !(in->confirmed & AC_VC_TIME))"),
    ("address confirmation ignored", "        r |= AC_VF_ADDRESS;", "        ;"),
    ("carrier confirmation ignored", "        r |= AC_VF_CARRIER;", "        ;"),
    ("verifier group dropped", "cik_accept_time(in) | cik_accept_verified(in);", "cik_accept_time(in);"),
    ("confirmation of anything", "AC_VC_REQUIRED & ~in->confirmed;", "AC_VC_REQUIRED & ~in->confirmed & 0;"),
    ("no target accepted", "        return AC_NO_TARGET;", "        return 0;"),
    ("too many accepted", "        return AC_TOO_MANY_TARGETS;", "        return 0;"),
    ("self target accepted", "            r |= AC_TARGET_SELF;", "            ;"),
    ("evidence unchecked", "            r |= AC_TARGET_EVIDENCE;\n            continue;", "            ;"),
    ("evidence span past the text", "    return s.begin < s.end && s.end <= len;", "    return s.begin < s.end;"),
    ("inheritance: evidence anywhere", "    if (!evidence_local(in, t))", "    if (0)"),
    ("parent evidence in the carrier", "        return span_inside(t->ev, in->opening_words, in->text_len);",
     "        return span_inside(t->ev, in->carrier, in->text_len);"),
    ("label evidence anywhere", "        return in->new_text.present && span_inside(t->ev, in->new_text.hull, in->text_len);",
     "        return in->new_text.present;"),
    ("mixed acts", "            r |= AC_TARGET_MIXED;", "            ;"),
    ("whole for any operation", "(whole && !whole_operation(in->operation))", "(0)"),
    ("whole without instrument evidence", "whole != (t->evidence == AC_EV_INSTRUMENT)", "0"),
    ("title of anything", "            r |= AC_TITLE_TARGET;", "            ;"),
    ("schema 1 old text", "           (in->operation == AC_OP_PRE_COMMENCEMENT_CHANGE && in->helyett);",
     "           0;"),
    ("no new text accepted", "        r |= AC_NO_NEW_TEXT;", "        ;"),
    ("repeal with text", "        (in->old_text.present || in->new_text.present))\n        r |= AC_TEXT_NOT_ALLOWED;",
     "        0)\n        r |= AC_TEXT_NOT_ALLOWED;"),
    ("repeal text with new", "    if (op == AC_OP_REPEAL_TEXT && in->new_text.present)", "    if (0)"),
    ("texts outside the carrier", "            r |= AC_TEXT_OUTSIDE;", "            ;"),
    ("new text in the opening", "                r |= AC_TEXT_IN_CONTEXT;", "                ;"),
    ("label mismatch", "            !str_eq(in->new_label, t->label, AC_LABEL_MAX))\n            r |= AC_LABEL_MISMATCH;",
     "            0)\n            r |= AC_LABEL_MISMATCH;"),
    ("title of another unit", "    if (op == AC_OP_REPLACE_TITLE && in->target_count >= 1 && in->target_count <= AC_TARGETS_MAX &&", "    if (0 && in->target_count >= 1 && in->target_count <= AC_TARGETS_MAX &&"),
    ("scope anywhere", "        if (!scope_ok(in, t))\n            r |= AC_SCOPE;", ""),
    ("opening words of any unit", "        return (t->unit == AC_UNIT_SECTION || t->unit == AC_UNIT_PARAGRAPH ||\n                t->unit == AC_UNIT_POINT) &&", "        return"),
    ("scope without evidence", "               scope_words_local(in, t);\n    case AC_SCOPE_TITLE:", "               1;\n    case AC_SCOPE_TITLE:"),
    ("scope words only in the carrier", "           span_inside(t->scope_ev, in->opening_words, in->text_len);", "           0;"),
    ("title scope anywhere", "        return title_bearing(t->unit) && (op == AC_OP_REPLACE_TEXT || op == AC_OP_REPEAL_TEXT) &&", "        return (op == AC_OP_REPLACE_TEXT || op == AC_OP_REPEAL_TEXT) &&"),
    ("unknown scope accepted", "    switch (t->scope) {\n    case AC_SCOPE_UNIT:", "    if (t->scope >= AC_SCOPE_KINDS)\n        return true;\n    switch (t->scope) {\n    case AC_SCOPE_UNIT:"),
    ("failed address accepted", "    if (in->markers & AC_MARK_ADDRESS)\n        r |= AC_ADDRESS_FAILED;", ""),
    ("chapter heading", "        if (in->new_label_unit == AC_UNIT_CHAPTER &&", "        if (0 &&"),
    ("target time for any op", "        if (op != AC_OP_PRE_COMMENCEMENT_CHANGE)\n            r |= AC_TIME_KIND;\n        return r;",
     "        return r;"),
    ("pre-commencement with a date", "        r |= AC_TIME_KIND; /* takes its target's commencement, never a date of its own */",
     "        ;"),
    ("statutory default anywhere", "    if (t->kind == AC_TIME_STATUTORY_DEFAULT && op != AC_OP_ANNUL)", "    if (0)"),
    ("conditional accepted", "        return r | AC_TIME_UNRESOLVED_BIT;\n    case AC_TIME_ABSOLUTE:", "        return r;\n    case AC_TIME_ABSOLUTE:"),
    ("date shape", "    if (!date_shape(t->date))", "    if (0)"),
    ("no clause accepted", "        r |= AC_TIME_EVIDENCE;", "        ;"),
    ("retroactive date", "            return a[i] < b[i];", "            return false;"),
    ("annulment in the past refused", "    if (op != AC_OP_ANNUL && date_shape(in->promulgated)", "    if (date_shape(in->promulgated)"),
    ("hour", "    if (t->hour > 23 && t->hour != 255)", "    if (0)"),
    ("unknown time kind", "        return r | AC_BAD_INPUT;", "        return r;"),
    ("markers: table", "        r |= AC_UNADDRESSABLE;", "        ;"),
    ("markers: formula", "    if (in->operation == AC_OP_UNRESOLVED || (in->markers & AC_MARK_UNRECOGNIZED))",
     "    if (in->markers & AC_MARK_UNRECOGNIZED)"),
    ("markers: ambiguous", "        r |= AC_AMBIGUOUS;", "        ;"),
    ("markers: time", "    if (in->markers & (AC_MARK_TIME_CONDITIONAL | AC_MARK_TIME_UNREAD))", "    if (0)"),
    ("bad operation", "    if (in->operation < AC_OP_REPLACE_TEXT || in->operation > AC_OP_UNRESOLVED)", "    if (0)"),
    ("class order", "    if (refusal & AC_UNADDRESSABLE)\n        return AC_UNSUPPORTED_TARGET;", ""),
    ("time class with a target bit", "    if ((refusal & AC_TIME_BITS) && !(refusal & (AC_TARGET_BITS | AC_TEXT_BITS)))",
     "    if (refusal & AC_TIME_BITS)"),
    ("verdict drops a group", "cik_accept_targets(in) | cik_accept_texts(in) |", "cik_accept_targets(in) |"),
]


def build_and_run(cc, src, tmp):
    exe = tmp / "t"
    r = subprocess.run([cc, "-std=c11", "-O1", "-I", str(ROOT / "src" / "accept"), str(ROOT / "test" / "test_accept.c"),
                        str(src), "-o", str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        return "build failed: " + r.stderr[:300]
    r = subprocess.run([str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cc", default=os.environ.get("CC", "cc"))
    a = ap.parse_args()
    orig = (ROOT / "src" / "accept" / "accept.c").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        shutil.copy(ROOT / "src" / "accept" / "accept.h", tmp / "accept.h")
        src = tmp / "accept.c"
        src.write_text(orig, encoding="utf-8")
        if build_and_run(a.cc, src, tmp) != 0:
            sys.exit("accept_mutants: the unmutated validator fails its tests")
        survived = []
        for name, old, new in MUTANTS:
            if orig.count(old) != 1:
                sys.exit(f"accept_mutants: mutant '{name}': its text occurs {orig.count(old)} times")
            src.write_text(orig.replace(old, new), encoding="utf-8")
            res = build_and_run(a.cc, src, tmp)
            if isinstance(res, str):
                sys.exit(f"accept_mutants: mutant '{name}': {res}")
            if res == 0:
                survived.append(name)
    if survived:
        sys.exit(f"accept_mutants: {len(survived)} of {len(MUTANTS)} mutants survived: {survived}")
    print(f"accept_mutants: {len(MUTANTS)}/{len(MUTANTS)} mutants rejected")


if __name__ == "__main__":
    main()
