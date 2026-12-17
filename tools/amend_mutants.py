#!/usr/bin/env python3
"""Mutation tests of the A2b recognition rules: each one-line mutant of
src/amend/amend.c that disables a rule must make test/test_amend.c fail.

Usage: amend_mutants.py [--cc cc]

The library is compiled from a temporary copy of src/ and include/ with the
mutant applied; the unmutated copy must pass first. Python standard library
only.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ["src/core/foundation.c", "src/scan/abbrev.c", "src/scan/scan.c", "src/check/check.c",
       "src/segment/segment.c", "src/quote/quote.c", "src/accept/accept.c", "src/addr/addr.c",
       "src/verify/verify.c", "src/verify/commence.c", "src/verify/scope.c", "src/verify/opdecide.c", "src/verify/bind.c", "src/verify/clauses.c",
       "src/verify/civil.c", "src/amend/amend.c", "src/core/sha256.c", "src/qualify/qualify.c"]

# (Not a mutant since A2c: "point in an act", the AC_UNIT_NONE of a unit
# without its section in unit_of. The independent verifier (src/verify) now
# refuses such an address too, as outside the canonical grammar; removing
# either alone changes no output: two safeguards. test_verify covers the
# verifier's.)
# (Not a mutant: the title scope's own unsupported marker in accept_input. A
# title scope is only read where the older title marker AM_INC_TITLE is set on
# the same words, so removing either alone changes no output: two safeguards.)
MUTANTS = [
    ("own sunset kept", "            if (op == AM_REPEAL && own_instrument(x, &qs, c.body_start, c.body_end)) {", "            if (0) {"),
    ("no whole instrument", "        if (!whole_target && ts.n == 0 && (op == AM_REPEAL || op == AM_CANCEL_COMMENCEMENT) &&", "        if (0 && (op == AM_REPEAL || op == AM_CANCEL_COMMENCEMENT) &&"),
    ("whole before a unit", "              match_at(x.t, to, k, \"nem lép\")))\n            continue;", "              1))\n            continue;"),
    ("no title-named division", "                size_t te = title_name(x, tq);", "                size_t te = 0;"),
    ("title quote as new text", "            if (!in_words(&e, q[k]->open) && !title_name(x, q[k]))", "            if (!in_words(&e, q[k]->open))"),
    ("bracket quote as new text", "            if (!in_words(&e, q[k]->open) && !title_name(x, q[k]))", "            if (!title_name(x, q[k]))"),
    ("brackets bounded by their own quotes", "        if (inside)\n            continue;\n        if (first_q == SIZE_MAX)", "        if (0)\n            continue;\n        if (first_q == SIZE_MAX)"),
    ("no címének", "        HAS(\" címének helyébe a következő\"))", "        0)"),
    ("címe without a space", "HAS(\" címe helyébe a következő\")", "HAS(\"címe helyébe a következő\")"),
    ("no hour", "                out->kind = AM_TIME_ABSOLUTE;\n                out->hour = hour_before(x, b, k);", "                out->kind = AM_TIME_ABSOLUTE;"),
    ("no hour on a relative date", "                out->kind = AM_TIME_RELATIVE; /* \"… a kihirdetése napján 14 órakor\" */\n                out->hour = hour_before(x, b, k);", "                out->kind = AM_TIME_RELATIVE;"),
    ("no general hour", "        out->kind = AM_TIME_ABSOLUTE;\n        out->hour = hour_before(x, general_b, general_e - strlen(\"lép hatályba\"));", "        out->kind = AM_TIME_ABSOLUTE;"),
    ("hour as an event", "            hour_before(x, from, k) == 255) ||", "            1) ||"),
    ("partial time dated", "            if (find(x, r, e, \"megállapító rendelkezés\") != SIZE_MAX) {", "            if (0) {"),
    ("pairs inherit every unit", "                    prev = *use;", "                    prev = ts;"),
    ("division over all units", "                        if (use->n > 1)\n                            own_division(", "                        if (0)\n                            own_division("),
    ("no chapter target", "    size_t ce = chapter_heading(x, b, to, chap);", "    size_t ce = 0;"),
    ("no acceptance", "        e->support = (am_support)v.cls;", "        e->support = AM_SUPPORTED;"),
    ("title chain as whole", "                return false;\n        }\n        memset(out, 0, sizeof *out);", "                ;\n        }\n        memset(out, 0, sizeof *out);"),
    ("own instrument by any mention", "        if (match_at(x.t, to, w, \"hatálybalépés\") || match_at(x.t, to, w, \"kihirdetés\"))\n            continue;", ""),
    ("renumbering split", "        if (j <= first)\n            continue;", ""),
    ("title object only for repeals", "        if (op != AM_INSERT && op != AM_ANNUL && strcmp(act, key) != 0) {", "        if ((op == AM_REPEAL || op == AM_CANCEL_COMMENCEMENT) && ts.n == 0 && strcmp(act, key) != 0) {"),
    ("title place as object", "                if (te && te <= c.body_end && !title_place(x, te)) {", "                if (te && te <= c.body_end) {"),
    ("point in a titled division", "            if (ts.n && unit_of(ts.t[0].from, lab0) == AC_UNIT_POINT)", "            if (0)"),
    ("split at a sub-point", "            (kind != L_LETTER || strlen(lab) == strlen(maxlab)))\n            return j;", "            1)\n            return j;"),
    ("sub-point as the label", "            if (!(in->target_count && in->targets[0].unit == AC_UNIT_POINT &&", "            if (1 || !(in->target_count && in->targets[0].unit == AC_UNIT_POINT &&"),
    ("title holding a section", "                        op = AM_REENACT;\n                        e.operation = op;", "                        ;"),
    # A3 phase 0: the binding of scope words (amend.h, am_bind); test_phase0_binding's fixtures
    ("no scope", "            t->scope = tl[q].scope;\n            t->scope_ev = tl[q].ev;", "            ;"),
    ("scope over every listed unit", "        switch (tl[q].kind) {", "        tl[q] = tl[np - 1];\n        switch (tl[q].kind) {"),
    ("scope of the previous designation", "        switch (tl[q].kind) {", "        tl[q] = q ? tl[q - 1] : tl[q];\n        switch (tl[q].kind) {"),
    ("labels under one head not shared", "            if (q + 1 == np)\n                break; /* nothing after", "            if (1)\n                break; /* nothing after"),
    ("repeated head shared", "                if (tl[q].bare && nx->scope != AM_SCOPE_UNBOUND &&", "                if (0 && nx->scope != AM_SCOPE_UNBOUND &&"),
    ("unknown qualifier read as the unit", "            scope_unbound(t, AM_BIND_UNKNOWN);", "            (void)0;"),
    ("unread words read as the unit", "            scope_unbound(t, AM_BIND_UNREAD);", "            (void)0;"),
    ("genitive head ends its conjunct", "        return tok_ends(t, r, e, \"nak\") || tok_ends(t, r, e, \"nek\") ? 1 : 2;", "        return 2;"),
    ("unlocated designations guessed", "            scope_unbound(&ts->t[part[p]], AM_BIND_NO_ANCHOR);", "            legacy_scope(x, qs, &ts->t[part[p]], bound[p]);"),
    ("sentences of every listed unit", "                            g.sentences = ex.t[m].sentence == AM_SENT_OTHER ? 0 : f.sentences;", "                            g.sentences = f.sentences;"),
    ("two sentence sets accepted", "        else if (sentences > 1)", "        else if (0)"),
    ("bevezető rendelkezés not opening", "                  {\"bevezető rendelkezés\", AC_SCOPE_OPENING},\n                  {\"záró", "                  {\"záró"),
    ("qualifier word ends the pair frame", "                    if (!scope_word)\n                        pos = scan;", "                    pos = scan;"),
    ("range's first label not located", "        return i + bare;", "        return 0;"),
    ("provisions read as a qualifier", "\"oszlop\", \"rész\",     \"sor\",   \"rendelkezés\"};", "\"oszlop\", \"rész\",     \"sor\"};"),
    ("unread pair keeps the frame", "                    if (!scope_word)\n                        pos = scan;", "                    (void)scope_word;"),
    ("internal as unbound", "            self_ref = own ? AM_SELF_INTERNAL : other ? AM_SELF_UNBOUND : AM_SELF_INTERNAL;", "            self_ref = own ? AM_SELF_INTERNAL : AM_SELF_UNBOUND;"),
    ("unbound as internal", "            self_ref = own ? AM_SELF_INTERNAL : other ? AM_SELF_UNBOUND : AM_SELF_INTERNAL;", "            self_ref = AM_SELF_INTERNAL;"),
    ("internal refused", "    if (e->self_ref == AM_SELF_INTERNAL)\n        in->markers |= AC_MARK_UNADDRESSABLE;", ""),
    ("no sunset event", "                st = push_event(a, out, &v);\n                continue;", "                continue;"),
    ("no ancestor act", "            subject(x, citations, &qs, p->start, first, key, false, act);\n            if (!act[0])\n                bound_name(x, &qs, &syms, p->start, first, act, &name_inc);", ""),
    ("a refused sibling ignored", "            if (e->support != AM_SUPPORTED)\n                incomplete = true;", "            ;"),
    ("an undesignated unit ignored", "                    if (!named)\n                        incomplete = true;", "                    ;"),
    ("no bracket declaration", "        size_t k = k1 < k2 ? k1 : k2;", "        size_t k = k1;"),
    ("parent scope over siblings", "            t->scope = scope_in(x, qs, t->ev.end, open_end, &t->scope_ev);\n            if (t->scope == AC_SCOPE_UNIT && body_start < limit)\n                t->scope = scope_in(x, qs, body_start, limit, &t->scope_ev);\n            continue;", "            (void)body_start;"),
    ("no item division", "                item_division(x, &qs, c.body_start, c.body_end, e.within, sizeof e.within))", "                0)"),
    ("division cut mid-character", "        while (n > 0 && (text[n] & 0xC0) == 0x80)\n            n--;", ""),
    ("no label evidence", "    t->ev_kind = AC_EV_LABEL; /* the new wording's own label names the unit */", "    t->ev_kind = AC_EV_NONE;"),
]


# Address overflow: the library built with a 24-byte address buffer, so that
# ordinary addresses overflow; test/test_overflow.c must pass, and each of
# these mutants (the failure lost) must make it fail.
OVERFLOW_MUTANTS = [  # (name, [(file, text, replacement), ...])
    ("overflow written empty, emptiness unchecked", [
        ("src/amend/amend.c", "        snprintf(dst, cap, \"%s\", SEG_ADDRESS_FAILED);", "        dst[0] = '\\0';"),
        ("src/amend/amend.c", "        failed |= e->targets[k].from[0] == '\\0' ||", "        failed |=")]),
    ("segment overflow written empty", [
        ("src/segment/segment.c", "        snprintf(dst, cap, \"%s\", SEG_ADDRESS_FAILED);", "        dst[0] = '\\0';")]),
    ("failed address accepted", [("src/amend/amend.c", "    if (failed)\n        in->markers |= AC_MARK_ADDRESS;", "")]),
    ("no address refusal", [("src/accept/accept.c", "    if (in->markers & AC_MARK_ADDRESS)\n        r |= AC_ADDRESS_FAILED;", "")]),
]


def build_and_run(cc, tree, test="test_amend.c", defs=()):
    exe = tree / "t"
    srcs = [str(tree / s) for s in LIB] + [str(tree / "test" / test)]
    r = subprocess.run([cc, "-std=c11", "-O1", "-I", str(tree / "include"), '-DCIK_VERSION_STRING="0"', *defs,
                        *srcs, "-o", str(exe)], capture_output=True, text=True)
    if r.returncode:
        return "build failed: " + r.stderr[:400]
    return subprocess.run([str(exe)], capture_output=True, text=True).returncode


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cc", default=os.environ.get("CC", "cc"))
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as d:
        tree = Path(d)
        for sub in ("src", "include", "test"):
            shutil.copytree(ROOT / sub, tree / sub)
        target = tree / "src" / "amend" / "amend.c"
        orig = target.read_text(encoding="utf-8")
        if build_and_run(a.cc, tree) != 0:
            sys.exit("amend_mutants: the unmutated parser fails its tests")
        survived = []
        for name, old, new in MUTANTS:
            if orig.count(old) != 1:
                sys.exit(f"amend_mutants: mutant '{name}': its text occurs {orig.count(old)} times")
            target.write_text(orig.replace(old, new), encoding="utf-8")
            res = build_and_run(a.cc, tree)
            if isinstance(res, str):
                sys.exit(f"amend_mutants: mutant '{name}': {res}")
            if res == 0:
                survived.append(name)
        target.write_text(orig, encoding="utf-8")
        small = ("-DSEG_ADDRESS_MAX=24",)
        if build_and_run(a.cc, tree, "test_overflow.c", small) != 0:
            sys.exit("amend_mutants: address overflow is not refused explicitly (test_overflow)")
        for name, edits in OVERFLOW_MUTANTS:
            saved = {}
            for path, old, new in edits:
                f = tree / path
                text = saved.setdefault(f, f.read_text(encoding="utf-8"))
                cur = f.read_text(encoding="utf-8")
                if cur.count(old) != 1:
                    sys.exit(f"amend_mutants: overflow mutant '{name}': its text occurs {cur.count(old)} times")
                f.write_text(cur.replace(old, new), encoding="utf-8")
            res = build_and_run(a.cc, tree, "test_overflow.c", small)
            for f, text in saved.items():
                f.write_text(text, encoding="utf-8")
            if isinstance(res, str):
                sys.exit(f"amend_mutants: overflow mutant '{name}': {res}")
            if res == 0:
                survived.append(name)
    if survived:
        sys.exit(f"amend_mutants: {len(survived)} of {len(MUTANTS)} mutants survived: {survived}")
    print(f"amend_mutants: {len(MUTANTS)}/{len(MUTANTS)} mutants rejected; address overflow refused "
          f"explicitly, {len(OVERFLOW_MUTANTS)}/{len(OVERFLOW_MUTANTS)} overflow mutants rejected")


if __name__ == "__main__":
    main()
