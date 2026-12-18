#!/usr/bin/env python3
"""Self-test for ledger consolidation integrity, run from `make check`, on synthetic answers only.

The fixture is built the way the Mt. ledger's own data is shaped:
- packet P-1 records two substitutions in one paragraph, under carriers 9 (a) and 9 (b) of one
  section, with different old and new texts. This is the 2013/252 175. § (34) and 2020/135 40. § c)
  shape;
- packet P-2 reads the same instrument again, recording only the first substitution, with a
  scope worded differently. This is a copy.

Checks:
1. `--v3` passes I1–I5.
2. `--mutant-first-payload`, the v2 defect, fails I2, I3 and I4 on the second substitution.
3. `--v2` reproduces the defect, which is why ledger v2 is kept but superseded.
4. Permuting the inputs leaves the `--v3` semantic mapping unchanged (I5).
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CONS = os.path.join(HERE, "mt_ledger_consolidate.py")
CHECK = os.path.join(HERE, "mt_ledger_check.py")


def answer(packet, ops_by_carrier, scope="words"):
    return {"packet": packet, "candidate": "TV/2099/1", "instrument_heading": "2099. évi I. törvény",
            "promulgated": "2099-01-01", "relation": "amends_mt",
            "instructions": [{"kind": "amendment", "where": {"carrier": car}, "evidence": f"{car} evidence",
                              "operations": [dict(op, scope=scope) for op in ops]}
                             for car, ops in ops_by_carrier],
            "mentions": [], "amenders_named": [], "confidence": "high", "note": ""}


def run(args, ok=True):
    # UTF-8 everywhere: on Windows the default encoding is cp1252, and the fixtures are Hungarian.
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "-X", "utf8", "-I"] + args, capture_output=True, encoding="utf-8",
                       env=env)
    if ok and r.returncode != 0:
        sys.exit(f"FAIL: {' '.join(args)}\n{r.stdout}\n{r.stderr}")
    return r


def main():
    op1 = {"operation": "REPLACE_TEXT", "mt_unit": "§ 9 (2)", "old_text": "fűződő joga", "new_text_head": "új joga",
           "new_text_tail": "új joga", "commences": "2099-03-01", "count": 1}
    op2 = {"operation": "REPLACE_TEXT", "mt_unit": "§ 9 (2)", "old_text": "fűződő jog", "new_text_head": "új jog",
           "new_text_tail": "új jog", "commences": "2099-03-01", "count": 1}
    with tempfile.TemporaryDirectory() as t:
        led = os.path.join(t, "ledger")
        os.makedirs(os.path.join(led, "answers"))
        os.makedirs(os.path.join(led, "answers-r2"))
        for name, a in (("P-1", answer("P-1", [("§ 9 (a)", [op1]), ("§ 9 (b)", [op2])])),
                        ("P-2", answer("P-2", [("§ 9 (a)", [op1])], scope="the words"))):
            with open(os.path.join(led, "answers", name + ".json"), "w", encoding="utf-8") as f:
                json.dump(a, f, ensure_ascii=False)
        ans = [os.path.join(led, "answers"), os.path.join(led, "answers-r2")]
        v3, mut, v2 = (os.path.join(t, x) for x in ("v3.json", "mut.json", "v2.json"))
        run([CONS, led, v3, "--v3"])
        run([CONS, led, mut, "--v3", "--mutant-first-payload"])
        run([CONS, led, v2, "--v2"])
        with open(v3, encoding="utf-8") as f:
            L = json.load(f)["first_order"]
        assert len(L) == 2, L
        assert {e["new_text_head"] for e in L} == {"új joga", "új jog"}, L
        r = run([CHECK, v3, "--answers"] + ans + ["--consolidator", CONS, "--ledger-dir", led])
        assert json.loads(r.stdout)["failures"] == {"I1": 0, "I2": 0, "I3": 0, "I4": 0, "I5": 0}, r.stdout
        for bad in (mut, v2):
            r = run([CHECK, bad, "--answers"] + ans + (["--derive-origins"] if bad == v2 else []), ok=False)
            f = json.loads(r.stdout)["failures"]
            assert r.returncode == 1 and f["I2"] > 0 and f["I3"] > 0 and f["I4"] > 0, (bad, r.stdout)
    print("ledger integrity: v3 passes I1-I5; the first-payload mutant and v2 are rejected")


if __name__ == "__main__":
    main()
