#!/usr/bin/env python3
"""Mutation tests of the independent verifier (src/verify, A2c): each one-line
mutant of src/verify/verify.c that disables a rule must make test/test_verify.c
fail.

Usage: verify_mutants.py [--cc cc]

The library is compiled from a temporary copy of src/ and include/ with the
mutant applied; the unmutated copy must pass first. Not mutants, being
second safeguards whose removal changes no verdict: the title flag in
cik_vf_names, src/verify/scope.c (a title-named unit has no label, so the label comparison refuses
it as well), and the "named unit without the target's level" test there (the
label comparison against an absent level refuses it), and the refusal of
an overflowing designator list in chain_sels (the designator guard refuses
the unread rest of the list as well), and the refusal of an exception embedded
in a specific clause's list (a misread of it leaves a selector skipping a level,
which the level guard of check_time refuses). Python standard library only.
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
F = "src/verify/verify.c"
CL = "src/verify/clauses.c"

# (name, from, to) mutate verify.c; (name, from, to, file) another file
MUTANTS = [
    ("C1: exceptions dropped", "        if (has_exc) {\n            /* the exception's chain", "        if (0) {\n            /* the exception's chain", CL),
    ("C1: an unplaced hatályba ignored", "            /* a \"hatályba\" it cannot place: unreadable */\n            if (out->unreadable < 8) {", "            continue;\n            if (out->unreadable < 8) {", CL),
    ("C1: designator guard off", "        if (designator_word(t, i, w) != SIZE_MAX)\n            return 1;", "        if (0)\n            return 1;", CL),
    ("C1: another document's publication read as own", "        if (!prom || !own_publication(t, b, k)) {", "        if (!prom) {", CL),
    ("C1: no 'de legkorábban' event", "    if (find(t, b, e, \"legkor\\xC3\\xA1\\x62\\x62\\x61n\") != SIZE_MAX ||", "    if (0 ||", CL),
    ("C1: relative day off by one", "            put_date(&out, base + (long)n);", "            put_date(&out, base + (long)n - 1);", CL),
    ("C1: the verb broken over a line missed", "        while (kb > 0 && is_ws(c->t[kb - 1]))", "        while (kb > 0 && c->t[kb - 1] == ' ')", CL),
    ("C1: partial dating ignored", "            pc->partial = true;", "            pc->partial = false;", CL),
    ("C1: an empty excepted unit accepted", "            if (!hit[q])\n                cl->except_unread = true;", "            ;", CL),
    ("C1: past tense read as a clause", "            if (narrative)\n                continue;", "            ;", CL),
    ("C1: section range with both designators read as two", "                        if (t3.type == K_N_SECTION) {", "                        if (0) {"),
    ("C1: the foreign-names guard off", "    if (cik_vf_foreign_names(c, cl, &x))\n        return VF_UNREAD;", "    ;"),
    ("C1: whole words for the instrument itself", "        if (w - s == n && memcmp(t + s, self_nouns[q], n) == 0)", "        if (w - s >= n && memcmp(t + w - n, self_nouns[q], n) == 0)", CL),
    ("C1: chapters not placed", "        if (l->kind == CA_CHAPTER) {\n            /* the same sequence check", "        if (0) {\n            /* the same sequence check", CL),
    ("C1: a stray number in a subject ignored", "        if (is_digit(t[i]))\n            return i;", "        if (0)\n            return i;", CL),
    ("C1: own units after the subject's end dropped", "            return describes_other(c->t, stop, e); /* the subject ended before this chain */", "            return true;", CL),
    ("C1: an item's label read as a stray label", "        if (line_start && label) {", "        if (0) {", CL),
    ("C1: no space after a range's dash", "        if (d && d + 1 < len && t[d] == ' ' && digit(t[d + 1]))\n            d++;", "        if (0)\n            d++;"),
    ("C1: no stray dot after the section sign", "        else if (e + 1 < len && t[e] == '.' && (t[e + 1] == ',' || t[e + 1] == ';'))", "        else if (0)"),
    ("C1: designated foreign sentences guarded too", "    if (designated)\n        return 0;", "    ;", CL),
    ("C1: a wrapped citation read as a heading", "        return !(at(t, len, k, \"pont\") || at(t, len, k, \"alpont\") || at(t, len, k, SECT) ||", "        return 1 || !(at(t, len, k, \"pont\") || at(t, len, k, \"alpont\") || at(t, len, k, SECT) ||"),
    ("C1: an exception's last word not the subject's end", "    static const char *const own[] = {\"kiv\\xC3\\xA9tellel\",", "    static const char *const own[] = {\"#\",", CL),
    ("C1: a second instrument's clauses read", "    if (second_heading(c)) {", "    if (0) {", CL),
    ("C1: a hidden subtitle heading ignored", "            if (before && (!after || after == before + 1 || after == before) &&", "            if (before &&", CL),
    ("C1: a skipped level read as no cover", "                if (a->level > u->level)\n                    return VF_UNREAD;", "                if (0)\n                    return VF_UNREAD;"),
    ("C1: an adjectival date read as a time", "            if (w - e2 - 1 < 2 || match(t, len, e2 + 1, \"i \") || (w - e2 == 2 && t[e2 + 1] == 'i'))\n                return 0;", "            ;", CL),
    ("C1: the whole list made partial", "            cl.nsel--;", "            cl.nsel = 0;", CL),
    ("C1: the list after a partial phrase dropped", "            if (nchains > 1 || nsec > 1) {", "            if (0) {", CL),
    ("C1: a change before commencement dated by the amending act", "        takes_effect_form(c, (size_t)e->carrier_span.begin, (size_t)e->carrier_span.end))", "        0)"),
    ("C1: a mixed list's helyébe item made pre-commencement", "    if (!own_form)\n        return false;", "    (void)own_form;"),
    ("C1: a carrier running into the own clause", "    if (carrier_runs_into_own_clause(c, e))\n        return VF_UNREAD;", "    ;"),
    ("C5: a designation the chain stopped short of", "    if (last > 0 && designation_continues(c->t, c->len, end))", "    if (0)"),
    ("C5: a named part does not make its unit inexact", "        exact[k] = !(k + 1 < ch->n && ch->p[k + 1].title);", "        exact[k] = true;"),
    ("C5: an inexact path confirms", "            if (exact[k])\n                return VF_CONFIRMED;", "            return VF_CONFIRMED;", "src/verify/scope.c"),
    ("C5: a deeper path names its ancestor", "            return false; /* the path designates deeper than the target: broadening */", "            continue;", "src/verify/scope.c"),
    ("C1: the level guard on unanchored selectors", "            if (sl->type != VS_UNITS || sl->n == 0 || sl->s[0].level != 0)", "            if (sl->type != VS_UNITS || sl->n == 0)"),
    ("C2: the first designation governs (nested titles)", "        if (n) {\n            memcpy(key, d.key, VF_KEY_MAX);\n            *where = n;", "        if (n) {\n            if (!found)\n                memcpy(key, d.key, VF_KEY_MAX);\n            *where = n;", "src/verify/bind.c"),
    ("C2: a declaration without its article ignored", "            m = b_at(c->t, c->len, k, decl + 2);", "            m = 0;", "src/verify/bind.c"),
    ("C2: names matched with case", "            a = (unsigned char)(a + 32);", "            ;", "src/verify/bind.c"),
    ("C2: e törvény anywhere", "            if (j < c->len && (b_digit(c->t[j]) || c->t[j] == '('))\n                return i + n;", "            return i + n;", "src/verify/bind.c"),
    ("C2: an undeclared abbreviation read through", "    if (w >= i - 1 || !((c->t[w] >= 'A' && c->t[w] <= 'Z') || c->t[w] == 0xC3 || c->t[w] == 0xC5))\n        return false;\n    return true;", "    return false;", "src/verify/bind.c"),
    ("C2: the evidence's own designation ignored", "        if (cik_vf_designation(c->t, c->len, at, &d)) {\n            memcpy(key, d.key, VF_KEY_MAX);\n            return VF_CONFIRMED;\n        }", "        (void)d;", "src/verify/bind.c"),
    ("C2: a dash read into an issuer", "           ((t[j] >= 'A' && t[j] <= 'Z') || (t[j] >= 'a' && t[j] <= 'z') || t[j] == 0xC3 ||\n            t[j] == 0xC5)) {", "           b_letter(t[j])) {", "src/verify/bind.c"),
    ("C2: a joint decree without együttes", "        if (!e)\n            return 0;\n        j = b_skip_ws(t, len, j + e);", "        j = b_skip_ws(t, len, j + e);", "src/verify/bind.c"),
    ("C2: törvényerejű rendelet keyed as an act", "        if (!w || b_at(t, len, k, TORVENY \"erej\")) /* \"törvényerejű rendelet\": not keyed */", "        if (!w)", "src/verify/bind.c"),
    ("C2: the address confirmed without its instrument", "    if (r->status[3] != VF_CONFIRMED)\n        bits &= ~(uint32_t)VF_ADDRESS;", "    ;"),
    ("C2: a contradicted instrument confirmed", "        if (strcmp(got, want) != 0)\n            contradicted = true; /* read on: a correction needs every target's instrument */", "        ;"),
    ("C2: quoted designations read", "    bool found = false;\n    for (size_t i = b; i < e; i++) {\n        if (cik_vf_quoted(c, i))\n            continue;", "    bool found = false;\n    for (size_t i = b; i < e; i++) {", "src/verify/bind.c"),
    ("I: the own heading's date unchecked", "    out->own_date_mismatch = !own_date_agrees(c, promulgated);", "    out->own_date_mismatch = false;", CL),
    ("I: the own heading's year unchecked", "        if (hy != y)\n            return false;", "        (void)hy;", CL),
    ("C2: a name matched inside a longer one", "    if (i > 0 && (b_letter(c->t[i - 1]) || b_digit(c->t[i - 1]) || c->t[i - 1] == '/'))", "    if (i > 0 && b_letter(c->t[i - 1]))", "src/verify/bind.c"),
    ("C2: a declaration's words read as a name", "            i = q;\n            continue;\n        }", "            (void)q;\n        }", "src/verify/bind.c"),
    ("C2: a name across a line unmatched", "            if (j >= len || !b_ws(t[j]))\n                return 0;\n            while (j < len && b_ws(t[j]))\n                j++;", "            if (j >= len || t[j] != ' ')\n                return 0;\n            j++;", "src/verify/bind.c"),
    ("I: any first-line designation taken for the heading", "        if (z != eol)\n            return true; /* not a heading line: nothing to compare */", "        (void)z;", CL),
    ("C2: an establishing reference read through (carrier)", "        return unknown_abbrev_before(c, at, where) || establishing(c, where, at) ? VF_UNREAD", "        return unknown_abbrev_before(c, at, where) ? VF_UNREAD", "src/verify/bind.c"),
    ("C2: an establishing reference read through (parent)", "        return establishing(c, where, oe) || establishing(c, carrier_begin, at) ? VF_UNREAD", "        return establishing(c, carrier_begin, at) ? VF_UNREAD", "src/verify/bind.c"),
    ("C2: an establishing reference in the item read through", "        return establishing(c, where, oe) || establishing(c, carrier_begin, at) ? VF_UNREAD", "        return establishing(c, where, oe) ? VF_UNREAD", "src/verify/bind.c"),
    ("C5: an establishing reference read as a target", "            if (establishing_after(c->t, c->len, ee)) {", "            if (0) {"),
    ("Q4: a quoted deletion payload repealed as the unit", "    if (f->op == AM_REPEAL && f->payload_in_item)", "    if (0)", "src/verify/opdecide.c"),
    ("Q4: another designation's or pair's text", "        (f->pairing == VP_OTHER_OLD || f->pairing == VP_OTHER_NEW))", "        0)", "src/verify/opdecide.c"),
    ("Q4: a re-enactment read as an insertion", "    if (f->op == AM_INSERT && !f->verb_insert && f->verb_replace)", "    if (0)", "src/verify/opdecide.c"),
    ("Q4: an insertion read as a re-enactment", "    if (f->op == AM_REENACT && !f->verb_replace && f->verb_insert)", "    if (0)", "src/verify/opdecide.c"),
    ("Q4: a target read from quoted text", "    if (f->target_quoted)", "    if (0)", "src/verify/opdecide.c"),
    ("Q4: a stray closing mark ignored", "    if (f->orphan)", "    if (0)", "src/verify/opdecide.c"),
    ("Q4: an annulment by any instrument", "    if (f->op == AM_ANNUL && !f->court)", "    if (0)", "src/verify/opdecide.c"),
    ("Q4 facts: the payload never seen", "                f.payload_in_item = true;", "                ;"),
    ("Q4 facts: any old text the designation's", "            uint8_t pr = VP_OTHER_OLD;", "            uint8_t pr = VP_OWN;"),
    ("Q4 facts: any new text paired", "                            pr = VP_OTHER_NEW;", "                            ;"),
    ("Q4 facts: a quoted target never seen", "            f.target_quoted = true;", "            ;"),
    ("Q4 facts: the court read for any instrument", "    f.court = strstr(key, \"/AB/\") != NULL;", "    f.court = true;"),
    ("Q4: the carrier without its operation", "    if (r->status[4] != VF_CONFIRMED)\n        bits &= ~(uint32_t)VF_CARRIER;", "    ;"),
    ("Q4: a pair chain across designations", "                if (says(c, gb, ge, SECT) || says(c, gb, ge, \"bekezd\") ||\n                    says(c, gb, ge, \"pontj\") || says(c, gb, ge, \"pontb\") ||\n                    says(c, gb, ge, \"mell\\xC3\\xA9klet\") || says(c, gb, ge, \")\"))", "                if (0)"),
    ("Q4 facts: a named unit taken for a payload", "                if (!name)\n                    f.payload_in_item = true;", "                f.payload_in_item = true;"),
    ("Q2: inline quotations never recovered", "            if (depth > 0 && inline_open && line_label(t, len, s, &l) &&", "            if (0 && line_label(t, len, s, &l) &&"),
    ("Q2: instruction-line recovery off", "            if (depth > 0 && line_label(t, len, s, &l) && instruction_line(t, len, s) &&", "            if (0 && line_label(t, len, s, &l) && instruction_line(t, len, s) &&"),
    ("Q2: a missing opening never recovered", "                start = le + 1;    /* the opening mark missing */", "                ;"),
    ("Q2: a premature close never extended", "                start = kb; /* a block quotation closed too early */", "                ;"),
    ("Q3: the unclosed quotation's operation accepted", "            return true;      /* the operation whose quotation never closed */", "            ;"),
    ("Q3: a doubtful recovery trusted", "                return true; /* a doubtful recovery, and the carrier lies in its region */", "                ;"),
    ("Q2: an own instruction in the gap ignored", "        if (k != SIZE_MAX && !instr_between) {", "        if (k != SIZE_MAX) {"),
    ("C: the carrier's paragraph dropped", "            par = l;", "            ;"),
    ("C1: leap years", "    return (y % 4 == 0 && y % 100 != 0) || y % 400 == 0;", "    return y % 4 == 0;", "src/verify/civil.c"),
    ("no refinement (siblings merge)", "        if (!g->sep_before && g->level > p->level && p->n) {", "        if (0) {"),
    ("label evidence unchecked", "            if (cik_label_cmp(kind, got, want) != 0)\n                return VF_CONTRADICTED;", "            ;"),
    ("a range names anything", "    if (s->hi[0] == '\\0')\n        return cik_label_cmp(kind, s->lo, label) == 0;", "    if (s->hi[0] == '\\0')\n        return true;", "src/verify/scope.c"),
    ("a target below the named unit", "            if (l < minl)\n                continue;\n            return false;", "            continue;", "src/verify/scope.c"),
    ("labels unchecked", "        if (at_l[l] && !cik_vf_step_has(at_l[l], lv->kind[l], lv->label[l]))\n            return false;", "        ;", "src/verify/scope.c"),
    ("non-canonical target read", "        if (!cik_addr_parse(tg->from, strlen(tg->from), &from))\n            return VF_CONTRADICTED; /* not a canonical address */", "        cik_addr_parse(tg->from, strlen(tg->from), &from);"),
    ("parent alone for an item", "            uint8_t st = scope_of(ic.p, ic.n, ex, &from, &to, range);", "            uint8_t st = scope_of(pc.p, np, ex, &from, &to, range);"),
    ("unread as confirmed", "    return unread ? VF_UNREAD : VF_CONFIRMED;", "    return VF_CONFIRMED;"),
    ("carrier's own label unchecked", "    if (li == SIZE_MAX || c->lines[li].at != b)\n        return VF_CONTRADICTED;", "    if (li == SIZE_MAX)\n        return VF_CONTRADICTED;"),
    ("quotations ignored", "            if (depth++ == 0) {\n                qopen = i;", "            if (0) {\n                qopen = i;"),
    ("no resync", "section_number(l.label) == last_section + 1 && last_section) {\n                depth = 0;", "section_number(l.label) == last_section + 1 && last_section) {\n                (void)0;"),
    ("lower case opens a unit", "    if (upper(c) || c == '[')\n        return true;", "    if (1)\n        return true;"),
    ("paragraph between unchecked", "            if (c->lines[k].kind == CA_PARAGRAPH && c->lines[k].at < b)\n                return VF_CONTRADICTED;", "            ;"),
    ("no distributive reading", "            b->nalt[p->level] = p->n - 1;", "            b->nalt[p->level] = 0;"),
    ("no item resync", "next_label(last_point, want) && strcmp(l.label, want) == 0 && ends_item(t, i)) {\n                depth = 0;", "next_label(last_point, want) && strcmp(l.label, want) == 0 && ends_item(t, i)) {\n                (void)0;"),
    ("item resync at any label", "next_label(last_point, want) && strcmp(l.label, want) == 0 && ends_item(t, i)) {", "next_label(last_point, want) && ends_item(t, i)) {"),
    ("reference continuation opens a point", "        if (tk.e < len && ws(t[tk.e]) && !continues_reference(t, len, tk.e)) {\n            l->kind = CA_POINT;", "        if (tk.e < len && ws(t[tk.e])) {\n            l->kind = CA_POINT;"),
    ("any annex mention is a heading", "        if (n2.type == K_N_ANNEX && annex_heading(t, len, n2.e)) {", "        if (n2.type == K_N_ANNEX) {"),
    ("no minus-sign range", "    if ((e = at(t, len, i, \"\\xE2\\x88\\x92\")))\n        return e;", "    ;"),
    ("a decision's carrier unread", "        return VF_CONFIRMED; /* the instrument itself (a court's decision): the key matched */", "        return VF_UNREAD;"),
    ("a section found past an annex", "            if (!own && l->kind == CA_ANNEX && want->kind == CA_SECTION)\n                break;", "            ;"),
    ("no paragraph resync", "strcmp(l.label, want) == 0 && ends_quote(t, i)) {\n                depth = 0;", "strcmp(l.label, want) == 0 && ends_quote(t, i)) {\n                (void)0;"),
    ("no quote-closed item", "    if (k >= 3 && (memcmp(t + k - 3, QCLOSE, 3) == 0))\n        return true;", "    ;"),
    ("typewriter close ignored", "        if (t[i] == '\"' && depth) {", "        if (0) {"),
    ("spaced dash continues", "    if (dash(t, len, e)) /* \"1–4.\": attached; \"14. – az …\" is an item's text */", "    if (dash(t, len, w))"),
    ("pending instruction read as an item", "            if (e->instruction_acts_on[0])\n                ni = 0;", "            ;"),
    ("other instrument's carrier", "        strncmp(a.instrument, key, CA_KEY_MAX) != 0)", "        0)"),
    ("wrong ancestor label passes", "                if (cik_label_cmp(want->kind, l->label, want->label) == 0) {", "                if (1) {"),
]


def build_and_test(tmp, cc):
    objs = []
    for s in LIB:
        o = Path(tmp) / (Path(s).stem + ".o")
        r = subprocess.run([cc, "-std=c11", "-I", str(Path(tmp) / "include"), "-c", str(Path(tmp) / s),
                            "-o", str(o)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            return None, r.stderr
        objs.append(str(o))
    exe = Path(tmp) / "test_verify"
    r = subprocess.run([cc, "-std=c11", "-I", str(Path(tmp) / "include"), str(Path(tmp) / "test/test_verify.c"),
                        *objs, "-o", str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        return None, r.stderr
    r = subprocess.run([str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stderr


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cc", default=os.environ.get("CC", "cc"))
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for d in ("src", "include", "test"):
            shutil.copytree(ROOT / d, Path(tmp) / d)
        rc, err = build_and_test(tmp, a.cc)
        if rc != 0:
            print("verify_mutants: the unmutated copy fails:", err)
            sys.exit(1)
        survived = []
        for m in MUTANTS:
            name, frm, to = m[:3]
            f = m[3] if len(m) > 3 else F
            orig = (ROOT / f).read_text(encoding="utf-8")
            if orig.count(frm) != 1:
                print(f"verify_mutants: {name}: the anchor occurs {orig.count(frm)} times")
                sys.exit(1)
            (Path(tmp) / f).write_text(orig.replace(frm, to), encoding="utf-8")
            rc, err = build_and_test(tmp, a.cc)
            (Path(tmp) / f).write_text(orig, encoding="utf-8")
            if rc is None:
                print(f"verify_mutants: {name}: does not compile: {err[:300]}")
                sys.exit(1)
            if rc == 0:
                survived.append(name)
    if survived:
        print("verify_mutants: survived:", ", ".join(survived))
        sys.exit(1)
    print(f"verify_mutants: {len(MUTANTS)}/{len(MUTANTS)} mutants rejected")


if __name__ == "__main__":
    main()
