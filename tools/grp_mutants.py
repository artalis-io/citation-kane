#!/usr/bin/env python3
"""Mutation tests of mode C's instruction grouping by independent parts (A3 Phase 2.3, correction 9,
`--instruction parts`; docs/a3/mt-p23-grp.md; correction 10, `--instruction points`, the criterion
modes A and B share; docs/a3/mt-p23-isol.md).

The grouping lives in the driver (tools/mt_ledger_records.py), not in the engine: the engine applies
each instruction the driver names atomically. Each one-line mutant weakens one link of the rule that
decides when two carrier provisions are independent: a criterion that no longer refuses a dependent
pair, or the footprint that separates a title change from the operations inside its unit. Each must
make `mt_ledger_records.py --self-test` fail. The unmutated copy must pass first.

Usage: grp_mutants.py. Python standard library only; writes only to a temporary directory.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORDS = "tools/mt_ledger_records.py"

MUTANTS = [  # (name, text, replacement), all in RECORDS
    ("C1: every operation's footprint separated from the units inside its target",
     '                        if ox["op"] == "REPLACE_TITLE" and strictly_inside(b, a, cont):',
     '                        if strictly_inside(b, a, cont):'),
    ("C1: a title change related to the units inside it (correction 8's relation)",
     '        rel, apart = footprint_related(A, B, cont)\n        out["C1_disjoint_effects"]',
     '        rel, apart = [[a, b] for a in A["targets"] for b in B["targets"] if related(a, b, cont)], []\n'
     '        out["C1_disjoint_effects"]'),
    ("C4: a commencement naming the other part accepted",
     '        out["C4_commencement_established"]["holds"] = not tu and not dep',
     '        out["C4_commencement_established"]["holds"] = not tu'),
    ("C7: the order interaction never refuses",
     '            if hit and not (engine_title_apart(oa, ob) or engine_title_apart(ob, oa)):',
     '            if False and not (engine_title_apart(oa, ob) or engine_title_apart(ob, oa)):'),
    ("C7: the engine's title_apart never holds",
     '    return all(canon(a).startswith("§") for a in y["targets"])',
     '    return False'),
    ("C8: a structural operation inside a retitled unit accepted",
     '        if structural_op(ops[p["inside_ledger"]]):',
     '        if False:'),
    ("C8: a re-enactment at section level is not structural",
     '    return not (o["op"] == "REENACT" and not SECTION_OR_ABOVE.match(canon(o["targets"][0])))',
     '    return o["op"] != "REENACT"'),
    ("C8: renumbering words ignored",
     '        if w:\n            out.append({"renumbering_words"',
     '        if False:\n            out.append({"renumbering_words"'),
    ("hold: a part without its own closing predicate applied",
     '    miss = [k for k in ("act", "predicate") if not f.get(k)]', '    miss = [k for k in ("act",) if not f.get(k)]'),
    ("hold: a part without the act in its introductory words applied",
     '    miss = [k for k in ("act", "predicate") if not f.get(k)]', '    miss = [k for k in ("predicate",) if not f.get(k)]'),
    ("hold: never applied",
     '        hold = hold_incomplete(events[1:], cands, points) if parts else []', '        hold = []'),
    ("C9: an incomplete formula joins again (the section absorbs the part)",
     '        own = [f is not None for f in (fa, fb)]',
     '        own = [f is not None and f.get("act") and f.get("predicate") for f in (fa, fb)]'),
    ("C9: \"helyébe\" read as the closing predicate",
     'r"\\b(?:lép|lépnek|', 'r"\\b(?:helyébe|lép|lépnek|'),
    ("C5: points of one paragraph are separate instructions",
     '    out["C5_complete_instructions"] = {"holds": ia is not None and ib is not None and ia != ib,',
     '    out["C5_complete_instructions"] = {"holds": True,'),
    ("--instruction parts runs correction 8's criteria",
     '        extra["grouping"] = regroup(events, side, cont, cx, instruction in ("parts", "points"),',
     '        extra["grouping"] = regroup(events, side, cont, cx, False,'),
    # correction 10 (`--instruction points`, docs/a3/mt-p23-isol.md): points with their shared words
    # distributed; modes A and B use the same functions (tools/mt_p23_isol.py regroup)
    ("C10: a point without its own designation accepted",
     '("no own designation", p["designates"]),', '("no own designation", True),'),
    ("C10: a payload in the shared words accepted",
     '("payload in shared words", p["quotations"] or not X.get("needs_quotation"))',
     '("payload in shared words", True)'),
    ("C10: subpoints of one point separated",
     '    if pa["point"].split(")")[0] == pb["point"].split(")")[0]:', '    if False:'),
    ("C10: an unlocated carrier accepted",
     '    if not (located(A) and located(B)):\n        return False, "carrier not located"',
     '    if False:\n        return False, "carrier not located"'),
    ("C10: the shared words not distributed (the point's own words only)",
     '"formula": own_formula(intro + " " + mine + " " + tail, abbrevs),', '"formula": own_formula(mine, abbrevs),'),
    ("C10: the closing words after the last quotation not distributed",
     '    tail = own_words(view, dep, [close[-1] + 1, last[1]]) if close else ""', '    tail = ""'),
    ("C10: numbered points not recognised",
     '    num = re.match(r"\\s*(\\d{1,2})\\.(?!\\s*§)", c[m.end():]) if m and m.group(4) is None else None',
     '    num = None'),
    ("--instruction points runs correction 9's criteria",
     '                                    instruction == "points")', '                                    False)'),
]


def run(path):
    r = subprocess.run([sys.executable, "-I", str(path), "--self-test"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return ("pass" if r.returncode == 0 else "fail"), (r.stdout + r.stderr)[-1500:]


def main():
    if len(sys.argv) > 1:
        sys.exit(__doc__)
    tmp = Path(tempfile.mkdtemp(prefix="grp-mutants-"))
    try:
        shutil.copytree(ROOT / "tools", tmp / "tools")   # the driver imports its sibling tools
        base = tmp / RECORDS
        st, out = run(base)
        if st != "pass":
            sys.exit(f"grp_mutants: the unmutated copy does not pass:\n{out}")
        src = base.read_text(encoding="utf-8")
        bad = []
        for k, (name, frm, to) in enumerate(MUTANTS):
            if src.count(frm) != 1:
                sys.exit(f"grp_mutants: mutant '{name}': text not found exactly once in {RECORDS}")
            base.write_text(src.replace(frm, to), encoding="utf-8")
            st, _ = run(base)
            print(f"{'rejected' if st != 'pass' else 'SURVIVED'}: {name}")
            if st == "pass":
                bad.append(name)
        base.write_text(src, encoding="utf-8")
        if bad:
            sys.exit(f"grp_mutants: {len(bad)} mutant(s) survived")
        print(f"grp_mutants: all {len(MUTANTS)} mutants rejected")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
