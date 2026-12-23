#!/usr/bin/env python3
"""Experimental A3, Phase 2.1: semantic mutation tests of destructive-scope preservation.

Each mutant breaks one link of the chain extraction record -> driver conversion table -> engine
type -> state, and must be rejected:

- **table** mutants edit a driver's conversion table (tools/mt_reconstruct_auto.py,
  tools/mt_ledger_records.py) so that a text-level source becomes a unit-level type, or a source
  region is dropped. Each must be rejected twice: by the driver's own `check_table` (it refuses
  to run), and, with that check removed, by the census (tools/mt_scope_census.py) on the run
  the mutated driver produces (the engine unmutated).
- **engine** mutants edit src/apply/apply.c (an AnnulText executed as an AnnulUnit, the scope
  check removed). The census must flag the run of the mutated engine on the given events.
- **census** mutants edit the census itself (containment read from the base's list order, an
  existence transition accepted from a text type, a scope mismatch ignored); its self-test (the
  positive controls) must fail.

The real-data mutants need the Phase 2 inputs under --eval (outside Git):

  tools/mt_scope_mutants.py --eval ~/artalis.io/data/citation-kane/eval [--only NAME] [--cc cc]

Python standard library only. Writes only to a temporary directory.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)
AUTO, LEDGER, CENSUS, APPLY = ("tools/mt_reconstruct_auto.py", "tools/mt_ledger_records.py",
                               "tools/mt_scope_census.py", "src/apply/apply.c")

# (name, kind, file, text, replacement, mode, events for engine mutants, the flag that must appear)
MUTANTS = [
    ("C: a words annulment as AnnulUnit", "table", LEDGER,
     '    ("ANNUL", "words", True): "ANNUL_TEXT",', '    ("ANNUL", "words", True): "ANNUL",',
     "C", None, "scope_mismatch"),
    ("C: a sentence annulment as AnnulUnit", "table", LEDGER,
     '    ("ANNUL", "sentence", True): "ANNUL_TEXT",', '    ("ANNUL", "sentence", True): "ANNUL",',
     "C", None, "scope_mismatch"),
    ("C: a deletion of words as RepealUnit", "table", LEDGER,
     '    ("REPEAL_TEXT", "words", True): "REPEAL_TEXT",', '    ("REPEAL_TEXT", "words", True): "REPEAL",',
     "C", None, "scope_mismatch"),
    ("A: an annulment with old text as AnnulUnit", "table", AUTO,
     '        CONVERSION[("ANNUL", _sc, True, _se)] = "ANNUL_TEXT"',
     '        CONVERSION[("ANNUL", _sc, True, _se)] = "ANNUL"', "A", None, "scope_mismatch"),
    ("A: a record's closing-words region dropped", "table", AUTO,
     '        scopes = [{"kind": key[1] or "whole", "n": None}]',
     '        scopes = [{"kind": "whole", "n": None}]', "A", None, "scope_region_mismatch"),
    ("engine: AnnulText executed as AnnulUnit", "engine", APPLY,
     "        switch (cik_ap_op_class(e->op)) {\n        case AP_CL_STRUCTURE: {",
     "        switch (e->op == AP_OP_ANNUL_TEXT ? AP_CL_END : cik_ap_op_class(e->op)) {\n"
     "        case AP_CL_STRUCTURE: {", "C", "typed", "text_source_ended_unit"),
    ("engine: an ANNUL with old text accepted as a unit end", "engine", APPLY,
     "        if (e->old.n != 0) /* a unit-level end never carries words */\n            return false;\n",
     "", "C", "registered", "text_source_ended_unit"),
    ("engine: the scope check removed", "engine", APPLY,
     "    if (!cik_ap_scope_typed(e))\n        return AP_R_SCOPE;\n", "", "C", "registered",
     "text_source_ended_unit"),
    ("census: containment from list order", "census", CENSUS,
     "        items.sort(key=lambda x: (x[0], x[1], str(x[4])))", "", None, None, None),
    ("census: a transition by a text type accepted", "census", CENSUS,
     '            unit_by = [x for x in by if CLASS.get(byid[x]["op"]) in UNIT_CLASSES]',
     "            unit_by = by", None, None, None),
    ("census: a scope mismatch ignored", "census", CENSUS,
     '        if lev != "none" and s["origin"] != "event" and s["level"] != lev:',
     "        if False:", None, None, None),
    ("census: any resolving event qualifies", "census", CENSUS,
     '                if e["op"] not in ("REENACT", "INSERT"):', "                if False:", None, None, None),
    ("census: a container end not checked against its members", "census", CENSUS,
     "                if state in LIVE:\n                    for x in cur:", "                if False:\n                    for x in cur:",
     None, None, None),
    ("census: a container end does not reach its members", "census", CENSUS,
     '        return CLASS.get(e["op"]) == "end" and any(', '        return False and any(', None, None, None),
    ("census: membership of a container's members from list order", "census", CENSUS,
     '    for a in sorted((a for a in pos if container_kind(a)[0] or is_section(a)), key=lambda a: pos[a]):',
     '    for a in [a for a in pos if container_kind(a)[0] or is_section(a)]:', None, None, None),
    ("census: the source level read from the event", "census", CENSUS,
     '        return {"origin": p["ledger"], "operation": o["operation"], "scope": o.get("scope"),',
     '        return {"origin": "event", "operation": o["operation"], "scope": o.get("scope"),', None, None,
     None),
]


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def paths(ev):
    return {
        "ledger": ev / "a3/mt-ledger/consolidated/mt-ledger.v2.json",
        "index": ev / "a2c6/devq/views/mk/instruments/index.jsonl",
        "lexicon": ev / "a2c6/devq/lexicon.txt",
        "records": ev / "a2c6/final/run/records.jsonl",
        "mt_view": ev / "a2c6/devq/views/mk/instruments/2012-002/01.txt",
        "base": ev / "a3/phase2/base/mt-base.json",
        "dates": ev / "a3/phase2/dates.txt",
        "registered_C": Path(a3_engine_config.layout(str(ev / "a3/phase2/modes/C")).events),
    }


def driver(tree, mode, p, out, typed=True):
    ev = Path(a3_engine_config.layout(str(out)).events)
    if mode == "C":
        cmd = [sys.executable, "-I", str(tree / LEDGER), "--ledger", str(p["ledger"]), "--index", str(p["index"]),
               "--lexicon", str(p["lexicon"])]
    else:
        cmd = [sys.executable, "-I", str(tree / AUTO), "--records", str(p["records"]), "--index", str(p["index"]),
               "--mt-view", str(p["mt_view"])]
    cmd += ["--out", str(ev), "--manifest", str(out / "driver.json")] + (["--types", "typed"] if typed else [])
    return run(cmd), ev


def engine(tree, cc, out):
    exe = out / "amend-apply"
    r = run([cc, "-std=c11", "-O1", "-I", str(tree / "include"), '-DCIK_VERSION_STRING="0"',
             str(tree / "test/amend_apply.c"), str(tree / "src/core/foundation.c"),
             str(tree / "src/apply/split.c"), str(tree / "src/apply/apply.c"), "-o", str(exe)])
    if r.returncode:
        sys.exit("mt_scope_mutants: the engine does not build: " + r.stderr[:500])
    return exe


def census(tree, exe, events, mode, p, out):
    st = Path(a3_engine_config.layout(str(out)).states)
    r = run([str(exe), "--base", str(p["base"]), "--events", str(events), "--out", str(st),
             "--dates", str(p["dates"])])
    if r.returncode:
        sys.exit("mt_scope_mutants: engine run failed: " + r.stderr[-500:])
    cmd = [sys.executable, "-I", str(tree / CENSUS), "--mode", mode, "--events", str(events), "--states", str(st),
           "--base", str(p["base"]), "--out", str(out / "census.json")]
    cmd += ["--ledger", str(p["ledger"])] if mode == "C" else []
    cmd += ["--records", str(p["records"])]
    r = run(cmd)
    if r.returncode:
        sys.exit("mt_scope_mutants: census failed: " + r.stderr[-500:])
    return json.loads(r.stdout)["flags"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--eval", required=True, help="the eval data directory (Phase 2 inputs)")
    ap.add_argument("--cc", default=os.environ.get("CC", "cc"))
    ap.add_argument("--only")
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args()
    p = paths(Path(os.path.expanduser(a.eval)))
    # the registered mode C events are a run's: read through the run validator
    G = a3_engine_config.guard("mt_scope_mutants", a)
    p["registered_C"] = Path(G.open_events(str(p["registered_C"])).events_path)
    G.ready()
    results, bad = [], 0
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        clean = d / "clean"
        for sub in ("src", "include", "test", "tools"):
            shutil.copytree(ROOT / sub, clean / sub)
        # the unmutated chain flags nothing of these classes on the typed runs
        exe0 = engine(clean, a.cc, d)
        base_flags = {}
        for mode in ("A", "C"):
            o = d / f"clean-{mode}"
            o.mkdir()
            r, ev = driver(clean, mode, p, o)
            if r.returncode:
                sys.exit(f"mt_scope_mutants: the unmutated {mode} driver fails: {r.stderr[-300:]}")
            base_flags[mode] = census(clean, exe0, ev, mode, p, o)
        o = d / "clean-C-registered"
        o.mkdir()
        base_flags["C-registered"] = census(clean, exe0, p["registered_C"], "C", p, o)
        if run([sys.executable, "-I", str(clean / CENSUS), "--self-test"]).returncode:
            sys.exit("mt_scope_mutants: the unmutated census fails its self-test")
        for name, kind, f, old, new, mode, evset, want in MUTANTS:
            if a.only and a.only not in name:
                continue
            tree = d / "m"
            if tree.exists():
                shutil.rmtree(tree)
            shutil.copytree(clean, tree)
            target = tree / f
            text = target.read_text(encoding="utf-8")
            if text.count(old) != 1:
                sys.exit(f"mt_scope_mutants: mutant '{name}': its text occurs {text.count(old)} times")
            target.write_text(text.replace(old, new), encoding="utf-8")
            o = tree / "out"
            o.mkdir()
            verdict = {}
            if kind == "table":
                r, _ = driver(tree, mode, p, o)
                verdict["check_table"] = r.returncode != 0 and "crosses levels" in (r.stdout + r.stderr)
                target.write_text(target.read_text(encoding="utf-8").replace("    check_table()\n", ""),
                                  encoding="utf-8")
                r, ev = driver(tree, mode, p, o)
                if r.returncode:
                    sys.exit(f"mt_scope_mutants: mutant '{name}': the driver fails: {r.stderr[-300:]}")
                fl = census(tree, exe0, ev, mode, p, o)
                verdict["census"] = fl.get(want, 0) > base_flags[mode].get(want, 0)
                verdict["flags"] = {want: fl.get(want, 0)}
                # a region mutant does not cross levels: only the census can see it
                caught = verdict["census"] and (verdict["check_table"] or want == "scope_region_mismatch")
            elif kind == "engine":
                exe = engine(tree, a.cc, o)
                ev = p["registered_C"] if evset == "registered" else None
                if ev is None:
                    r, ev = driver(clean, mode, p, o)
                fl = census(clean, exe, ev, mode, p, o)
                b = base_flags["C-registered" if evset == "registered" else mode]
                verdict["census"] = fl.get(want, 0) > b.get(want, 0)
                verdict["flags"] = {want: fl.get(want, 0)}
                caught = verdict["census"]
            else:
                r = run([sys.executable, "-I", str(target), "--self-test"])
                caught = r.returncode != 0
                verdict["self_test_failed"] = caught
            results.append({"mutant": name, "kind": kind, "rejected": caught, **verdict})
            print(f"mt_scope_mutants: {name}: {'rejected' if caught else 'SURVIVED'} {verdict}", flush=True)
            bad += not caught
    print(json.dumps({"mutants": len(results), "rejected": len(results) - bad, "baseline": base_flags}))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
