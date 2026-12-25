#!/usr/bin/env python3
"""Mutation tests of the geometry-free mode A mechanisms of A3 Phase 2.3 (`mech`,
docs/a3/mt-p23-mech.md) in tools/mt_act_inventory.py: the act inventory as identity and time
witness (T), the payload repair at nested quotation marks (PR), the compound subtitle insertion
(C71), Constitutional Court decisions dated by Abtv. § 45 (1) (AB) and the single-root readings
(sentence designations, unread clauses' units, the verifier's undated clause).

Each one-line mutant weakens one condition of a rule; each must make tools/test_act_inventory.py
fail. The unmutated copy must pass first.

Usage: mech_mutants.py. Python standard library only; writes only to a temporary directory.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = "tools/mt_act_inventory.py"
TEST = "tools/test_act_inventory.py"

MUTANTS = [  # (name, text, replacement), all in TOOL
    # T
    ("T: a refusal of any component accepted",
     '        if not ref or any(x not in T_REFUSAL for x in ref):\n            return "refusal"',
     '        if not ref:\n            return "refusal"'),
    ("T: a contradicted verdict supplied by the reading",
     '        if any(v.get(k) != "unread" and not (k == "time" and v.get(k) == "contradicted" and undated(e)) for k in need):\n            return "verdict"',
     '        if False:\n            return "verdict"'),
    ("T: other unconfirmed verdicts accepted",
     '        if any(x != "confirmed" and not (k == "time" and x == "unread") for k, x in v.items() if k not in need) or \\',
     '        if False or \\'),
    ("T: any reason accepted",
     '        if not allr <= RESOLVABLE | T_REASONS | ({"pre_instruction"} if allow_instruction else set()) | compound(e) | \\\n                repaired(e):\n            return "reasons"',
     '        if False:\n            return "reasons"'),
    ("T: another view's reading accepted",
     '        if (e.get("provenance") or {}).get("file") != ii.get("file"):\n            return "witness_view"',
     '        if False:\n            return "witness_view"'),
    ("T: evidence from the event's own instrument accepted (circular)",
     '            if not te.get("determination") or te.get("determination") == e.get("instrument") or \\',
     '            if not te.get("determination") or \\'),
    ("T: evidence from the event's own view accepted (circular)",
     '                    te.get("file") == (e.get("provenance") or {}).get("file"):',
     '                    False:'),
    ("T: a time read from the instruction's own words accepted (circular)",
     '            if not cl or not ch or not (cl[1] <= ch[0] or ch[1] <= cl[0]):\n                return "time_circular"',
     '            if not cl or not ch:\n                return "time_circular"'),
    # C71
    ("C71: a section opening inside a line counted as a member",
     '        if b not in starts:\n            return None, "compound_membership:inline_section"',
     '        if False:\n            return None, "compound_membership:inline_section"'),
    ("C71: another heading inside the subtitle accepted",
     '        if HEADING_RX.match(t):\n            # another heading',
     '        if False:\n            # another heading'),
    ("C71: sections out of order accepted",
     '    if None in keys or any(b <= a for a, b in zip(keys, keys[1:])):',
     '    if None in keys:'),
    ("C71: a nested quotation's units read as members",
     '    if "„" in payload or "”" in payload:\n        return None, "compound_membership:quotation"',
     '    if False:\n        return None, "compound_membership:quotation"'),
    ("C71: the heading's label not checked",
     '    if not h or h.group(1) != label or SECTION_RX.match(lines[0].strip()):',
     '    if not h or SECTION_RX.match(lines[0].strip()):'),
    ("C71: a citation at a line start read as a section",
     'SECTION_RX = re.compile(r"^(\\d+(?:/[A-Z])?)\\.[ \\t]*§[ \\t]+(?:\\(1\\)[ \\t]+)?[A-ZÁÉÍÓÖŐÚÜŰ]")',
     'SECTION_RX = re.compile(r"^(\\d+(?:/[A-Z])?)\\.[ \\t]*§")'),
    ("C71: any operation disagreement resolved",
     '        return {"pre_semantics"} if op.get("formula") == "F2-compound" and e.get("op") == "INSERT" else set()',
     '        return {"pre_semantics"}'),
    # AB
    ("AB: a decision's own date ignored (the default applied to pro futuro)",
     '    dates = sorted({iso(*m.groups()) for m in AB_DATE.finditer(op)})',
     '    dates = []'),
    ("AB: two dates: the first taken",
     '        out.update(outcome="explicit" if len(dates) == 1 else "ambiguous", date=dates[0] if len(dates) == 1 else None,',
     '        out.update(outcome="explicit", date=dates[0],'),
    ("AB: prevention of commencement read as an annulment",
     '    if "nem lép hatályba" in op:',
     '    if False:'),
    ("AB: retrospective annulment read as the default",
     '    elif re.search(r"visszamenőleg|visszaható|ex tunc", op):',
     '    elif False:'),
    ("AB: a departure read as the default",
     '    elif re.search(r"45\\. § \\(4\\)|eltérően (?:határoz|állapít)", op):',
     '    elif False:'),
    ("AB: an amendment of (1) ignored",
     '        if x["paragraph"] in (None, "1") or x.get("new") is None or "(1) bekezdés" in (x.get("new") or ""):',
     '        if x.get("new") is None or "(1) bekezdés" in (x.get("new") or ""):'),
    ("AB: an inserted paragraph naming (1) ignored",
     '        if x["paragraph"] in (None, "1") or x.get("new") is None or "(1) bekezdés" in (x.get("new") or ""):',
     '        if x["paragraph"] in (None, "1") or x.get("new") is None:'),
    ("AB: the default rule not read",
     '    if not abtv or not abtv.get("default_rule"):',
     '    if not abtv:'),
    ("AB: the rule from the decision's own view accepted (circular)",
     '                if not t.get("abtv") or t["abtv"].get("file") == (e.get("provenance") or {}).get("file"):',
     '                if not t.get("abtv"):'),
    ("AB: the annulled words not compared",
     '        comp["payload"] = {"text": None, "old": op["old"]} if ws(e.get("old")) == op["old"] and not ws(e.get("new")) else None',
     '        comp["payload"] = {"text": None, "old": op["old"]}'),
    ("AB: the time witness check skipped for identity-verified records",
     '        return allr <= ok and not ev.get("refusal") and not others and bool(e.get("effective")) and \\\n            time_witness(e) is None',
     '        return allr <= ok and not ev.get("refusal") and not others and bool(e.get("effective"))'),
    ("AB: an applicability point naming the annulled provision not listed",
     '        if "nem alkalmazható" in seg and not re.search(r"\\bmegsemmisíti\\b", seg):',
     '        if "nem alkalmazható" in seg and "megsemmisít" not in seg:'),
    # PR
    ("PR: any inserted space accepted",
     '        if not (before or after):\n            return "repair_not_quotation_boundary"',
     '        if False:\n            return "repair_not_quotation_boundary"'),
    ("PR: a space at the outer quotation accepted (depth not checked)",
     '        before = seg[q + 1] == "„" and seg[q - 1].isalnum() and d_at[q] >= 1',
     '        before = seg[q + 1] == "„" and seg[q - 1].isalnum()'),
    ("PR: a space after the outer quotation accepted (depth not checked)",
     '        after = seg[q - 1] == "”" and seg[q + 1].isalnum() and d_at[q] >= 1',
     '        after = seg[q - 1] == "”" and seg[q + 1].isalnum()'),
    ("PR: an ambiguous inner boundary accepted",
     '            if depth >= 1 and re.match(r"\\s*(?:szöveg|rendelkezés(?:ek)? lép)", seg[k + 1:k + 30]):',
     '            if False:'),
    ("PR: unbalanced marks accepted",
     '    if depth != 0:\n        return "quotation_unbalanced"',
     '    if False:\n        return "quotation_unbalanced"'),
    ("PR: deeper nesting accepted",
     '    if mx > 2:\n        return "quotation_too_deep"',
     '    if False:\n        return "quotation_too_deep"'),
    ("PR: a map of another text accepted",
     '    if hashlib.sha256(raw).hexdigest() != m.get("repaired_sha256"):',
     '    if False:'),
    ("PR: the hold falls without the check",
     '        return {"pre_payload_repair"} if repairs is not None and repair_check(e, repairs) is None else set()',
     '        return {"pre_payload_repair"}'),
    # single-root
    ("SR: an operation of one sentence matches any event",
     '        if "sentence" not in o:\n            return True',
     '        if True:\n            return True'),
    ("SR: an unread clause naming a chapter or the act bounded by its sections",
     '    if re.search(r"[Ff]ejezet|\\b[Rr]ész(?:e|ében)?\\b|\\b[Ee] törvény(?! kihirdet)|[Ee]z a törvény", head):\n        return None',
     '    if False:\n        return None'),
    ("SR: a named subtitle's sections not covered",
     '            if not (a and b and x) or a <= x <= b:\n                return None  # in a named subtitle, or its subtitle unknown',
     '            if False:\n                return None  # in a named subtitle, or its subtitle unknown'),
    ("SR: a verifier clause with a date yields",
     '        return len(key) >= 20 and len(hit) == 1 and hit[0]["kind"] in ("event", "unread") and not hit[0].get("date")',
     '        return len(key) >= 20 and len(hit) == 1'),
    ("SR: several matching verifier clauses accepted",
     '        return len(key) >= 20 and len(hit) == 1 and hit[0]["kind"] in ("event", "unread") and not hit[0].get("date")',
     '        return len(key) >= 20 and len(hit) >= 1 and hit[0]["kind"] in ("event", "unread") and not hit[0].get("date")'),
    ("SR: a contradiction yields without the verifier's clauses",
     '        if not verifier:\n            return False',
     '        if not verifier:\n            return True'),
    ("SR: a decision's sentence not read",
     '            found.append((f"§ {w.group(\'sec\')} ({w.group(\'par\')})", ORD_SENT.get(w.group("ord")), ws(w.group("w"))))',
     '            found.append((f"§ {w.group(\'sec\')} ({w.group(\'par\')})", None, ws(w.group("w"))))'),
]


def run(tmp):
    r = subprocess.run([sys.executable, "-I", str(tmp / TEST)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return ("pass" if r.returncode == 0 else "fail"), (r.stdout + r.stderr)[-1500:]


def main():
    if len(sys.argv) > 1:
        sys.exit(__doc__)
    tmp = Path(tempfile.mkdtemp(prefix="mech-mutants-"))
    try:
        shutil.copytree(ROOT / "tools", tmp / "tools")
        shutil.copytree(ROOT / "test" / "fixtures", tmp / "test" / "fixtures")
        st, out = run(tmp)
        if st != "pass":
            sys.exit(f"mech_mutants: the unmutated copy does not pass:\n{out}")
        base = tmp / TOOL
        src = base.read_text(encoding="utf-8")
        bad = []
        for name, frm, to in MUTANTS:
            if src.count(frm) != 1:
                sys.exit(f"mech_mutants: mutant '{name}': text not found exactly once in {TOOL}")
            base.write_text(src.replace(frm, to), encoding="utf-8")
            st, _ = run(tmp)
            print(f"{'rejected' if st != 'pass' else 'SURVIVED'}: {name}")
            if st == "pass":
                bad.append(name)
        base.write_text(src, encoding="utf-8")
        if bad:
            sys.exit(f"mech_mutants: {len(bad)} mutant(s) survived")
        print(f"mech_mutants: all {len(MUTANTS)} mutants rejected")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
