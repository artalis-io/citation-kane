#!/usr/bin/env python3
"""The exhaustive ordering qualification (A3 Phase 2.3, perm; docs/a3/mt-p23-perm.md): runs the
native harness build/iorder-perm (test/iorder_perm.c) over every instruction of a run, in
parallel shards, and merges the shards.

  iorder_perm.py run --engine build/iorder-perm --events RUN/EVENTS [--base BASE.json]
                     --date 2026-12-31 --label C --out DIR [--jobs 8] [--kmax 10]
                     [--legacy-run REASON]
      The run's events are opened through the run validator (a3_engine_config.guard,
      docs/a3/mt-p23-guard.md); the base defaults to the run's base.json.
      Every instruction of at least two operations: every permutation of its operations as input
      (variants array, file and combined for k <= 7; combined above), and every order of its items
      through apply_group (sem). Writes DIR/LABEL.json (per instruction, merged) and the shards'
      raw lines in DIR/LABEL-shards/. Exit 1 when a gate fails (any normalised input difference,
      a provenance or items check failing, an unsound sem node, an inexact one outside a bound
      refusal, or the replay differing from cik_ap_run). --exclude I leaves instruction I out
      (run separately, e.g. with --stride or --mode canon).

  iorder_perm.py --self-test --engine build/iorder-perm
      The harness on test/fixtures/iorder-perm: every gate passes, and the orders the fixture
      makes disagree are found where they must be.

  iorder_perm.py mutants --cc CC [--out FILE] [--real LABEL=RUN-EVENTS[,KMAX] ...]
      Every lifecycle C mutant of formal/lifecycle/checks.json whose name starts with iorder- or
      simul- is applied to a temporary copy of the tree; the harness is built there and run on the
      fixture (and on the real runs given, k <= KMAX, default 7); a mutant is caught when a gate
      fails. The unmutated tree runs first and must pass.

Python standard library only.
"""
import argparse
import concurrent.futures as cf
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

FIXTURE = ROOT / "test" / "fixtures" / "iorder-perm"
VARIANTS = ("array", "file", "combined")


def harness(engine, base, events, date, extra):
    cmd = [str(engine), "--base", str(base), "--events", str(events), "--date", date] + extra
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    wall = time.time() - t0
    lines = [json.loads(l) for l in p.stdout.splitlines() if l.strip()]
    return p.returncode, lines, wall, p.stderr


def plan(listing, kmax, jobs):
    """(instance, k, shards, variants) per instruction."""
    out = []
    for x in listing:
        k = x["k"]
        if k > kmax:
            out.append((x["instance"], k, 0, ""))
            continue
        variants = "array,file,combined" if k <= 7 else "combined"
        shards = 1 if k <= 7 else max(jobs * 4, math.factorial(k) // 100000)
        out.append((x["instance"], k, shards, variants))
    return out


def merge(parts):
    """The shards of one instruction (lines of the harness) into one record."""
    parts = sorted(parts, key=lambda p: int(p["shard"].split("/")[0]))
    head = {k: parts[0][k] for k in ("instance", "instruction", "date", "phase", "k",
                                      "block_groups", "events", "classes", "permutations")}
    rec = dict(head, shards=len(parts), cpu_s=round(sum(p["cpu_s"] for p in parts), 3),
               provenance_check=all(p["provenance_check"] for p in parts))
    if not rec["provenance_check"]:
        rec["provenance_why"] = next(p["provenance_why"] for p in parts if not p["provenance_check"])
    if "input" in parts[0]:
        inp = {"cpu_s": round(sum(p["input"]["cpu_s"] for p in parts), 3)}
        for v in VARIANTS:
            if v not in parts[0]["input"]:
                continue
            r = {"evaluated": 0, "raw": 0, "cls": 0, "norm": 0}
            for p in parts:
                q = p["input"][v]
                for f in ("evaluated", "raw", "cls", "norm"):
                    r[f] += q[f]
                for lv in ("raw", "cls", "norm"):
                    if "first_" + lv in q and "first_" + lv not in r:
                        r["first_" + lv] = q["first_" + lv]
            inp[v] = r
        rec["input"] = inp
    if "sem" in parts[0]:
        s0 = parts[0]["sem"]
        sem = {f: s0[f] for f in ("items", "substitutions", "held", "bound")}
        sem["items_check"] = all(p["sem"]["items_check"] for p in parts)
        sem["evaluated"] = sum(p["sem"]["evaluated"] for p in parts)
        sem["orders"] = math.factorial(s0["items"])
        sem["refused_orders"] = sum(p["sem"]["refused_orders"] for p in parts)
        sem["cpu_s"] = round(sum(p["sem"]["cpu_s"] for p in parts), 3)
        nodes = {}
        for p in parts:
            for n in p["sem"]["nodes"]:
                m = nodes.setdefault(n["i"], dict(n, dis=0))
                m["dis"] |= n["dis"]
        unsound = inexact = 0
        for n in nodes.values():
            cd, cx, cw = n["c"]
            rd, rx, rw = n["r"]
            d = n["dis"]
            ed, ex, ew = cd and not d & 1, cx and not d & 2, cw and not d & 4
            sound = ((not rd or (ed and n["values_equal"])) and (not rx or ex) and (not rw or ew))
            exact = (bool(rd) == bool(ed) and bool(rx) == bool(ex) and bool(rw) == bool(ew)
                     and n["iorder"] == (d != 0) and n["values_equal"])
            n["sound"], n["exact"] = sound, exact
            unsound += not sound
            inexact += not exact
        sem["nodes"] = [nodes[i] for i in sorted(nodes)]
        sem["unsound"], sem["inexact"] = unsound, inexact
        rec["sem"] = sem
    return rec


def gate(rec):
    """The reasons a merged record fails (empty: passes)."""
    bad = []
    if not rec["provenance_check"]:
        bad.append("provenance")
    for v in VARIANTS:
        q = rec.get("input", {}).get(v)
        if q and q["norm"]:
            bad.append("input-" + v)
        if q and q["evaluated"] != rec["permutations"]:
            bad.append("input-" + v + "-incomplete")
    s = rec.get("sem")
    if s:
        if not s["items_check"]:
            bad.append("items")
        if s["evaluated"] != s["orders"]:
            bad.append("sem-incomplete")
        if s["unsound"]:
            bad.append("sem-unsound")
        if s["inexact"] and not s["bound"]:
            bad.append("sem-inexact")
    return bad


def run(engine, base, events, date, label, out, jobs, kmax, mode="both", exclude=(), qual=None):
    out = Path(out)
    rc, lines, _, err = harness(engine, base, events, date, ["--list"])
    if rc != 0 or not lines or not lines[0].get("replay"):
        return {"label": label, "replay": False, "why": (lines[0] if lines else err)}, ["replay"]
    head, listing = lines[0], lines[1:]
    tasks = []
    for inst, k, shards, variants in plan(listing, kmax, jobs):
        if inst in exclude:
            continue
        for s in range(shards):
            tasks.append((inst, k, s, shards, variants))
    tasks.sort(key=lambda t: -math.factorial(t[1]) // t[3])  # the long ones first
    sd = out / (label + "-shards")
    sd.mkdir(parents=True, exist_ok=True)
    results, walls = {}, {}
    t0 = time.time()

    def one(t):
        inst, k, s, n, variants = t
        extra = ["--instance", str(inst), "--shard", "%d/%d" % (s, n), "--kmax", str(kmax),
                 "--variants", variants, "--mode", mode]
        rc, ls, wall, err = harness(engine, base, events, date, extra)
        if rc != 0 or len(ls) != 2:
            raise RuntimeError("instance %d shard %d/%d: exit %d: %s" % (inst, s, n, rc, err[-500:]))
        (sd / ("i%03d-s%04d.jsonl" % (inst, s))).write_text(
            "".join(json.dumps(l, ensure_ascii=False) + "\n" for l in ls), encoding="utf-8")
        return inst, ls[1], wall

    with cf.ThreadPoolExecutor(max_workers=jobs) as ex:
        for inst, line, wall in ex.map(one, tasks):
            results.setdefault(inst, []).append(line)
            walls[inst] = walls.get(inst, 0.0) + wall
    recs, failures = [], []
    for x in listing:
        inst = x["instance"]
        if inst in exclude:
            recs.append(dict(x, evaluated="excluded"))
            continue
        if inst not in results:
            recs.append(dict(x, evaluated="above_kmax"))
            failures.append("instance %d above kmax" % inst)
            continue
        rec = merge(results[inst])
        rec["shard_wall_s"] = round(walls[inst], 1)
        rec["gate"] = gate(rec)
        if rec["gate"]:
            failures.append("instance %d: %s" % (inst, ",".join(rec["gate"])))
        recs.append(rec)
    summary = {**(qual or {}), "label": label, "base": str(base), "events": str(events), "date": date,
               "replay": head, "jobs": jobs, "kmax": kmax, "wall_s": round(time.time() - t0, 1),
               "cpu_s": round(sum(r.get("cpu_s", 0) for r in recs), 1),
               "instructions": len(recs), "failures": failures, "results": recs}
    (out / (label + ".json")).write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return summary, failures


# ---- the self-test ----------------------------------------------------------------------------

EXPECT_IORDER = {"I2": ["§ 2"], "I3": ["§ 3"], "I4": ["§ 4", "§ 5"], "I5": ["§ 6"]}


def self_test(engine):
    with tempfile.TemporaryDirectory() as td:
        summary, failures = run(engine, FIXTURE / "base.json", FIXTURE / "fixture-events.jsonl",
                                "2020-12-31", "fixture", td, 4, 8)
    errs = list(failures)
    by = {r["instruction"]: r for r in summary.get("results", [])}
    if sorted(by) != ["I1", "I10", "I11", "I2", "I3", "I4", "I5", "I6", "I7", "I8", "I9"]:
        errs.append("instructions %s" % sorted(by))
    for ins, units in EXPECT_IORDER.items():
        got = sorted(n["address"] for n in by[ins]["sem"]["nodes"] if n["iorder"])
        if got != units:
            errs.append("%s: instruction_order on %s, expected %s" % (ins, got, units))
    if not by["I6"]["sem"]["bound"] or by["I6"]["sem"]["orders"] != 40320:
        errs.append("I6: the bound refusal over 8! orders")
    if by["I1"]["sem"]["substitutions"] != 1 or by["I1"]["sem"]["nodes"]:
        errs.append("I1: one substitution, determined in every order")
    if not by["I9"]["sem"]["held"]:
        errs.append("I9: held")
    if by["I7"]["classes"] != 1 or by["I7"]["input"]["array"]["raw"] == 0:
        errs.append("I7: one class of two, the raw blockers name either")
    for ins, r in by.items():  # A3 Phase 2.3 (prov): no input order changes a byte, but for I7
        for v in VARIANTS:
            if ins != "I7" and r["input"].get(v, {}).get("raw"):
                errs.append("%s: %s variant: %d raw differences (%s)"
                            % (ins, v, r["input"][v]["raw"], r["input"][v].get("first_raw")))
    if errs:
        print("iorder_perm self-test: FAIL\n  " + "\n  ".join(errs))
        return 1
    print("iorder_perm self-test: pass (%d instructions, %d permutations)"
          % (len(by), sum(r["permutations"] for r in by.values())))
    return 0


# ---- the mutants ------------------------------------------------------------------------------

COPY = ["src", "include", "test", "mk", "Makefile", "VERSION", "config", "cli", "data"]


def mutants(cc, outfile, real, names, jobs, fixture_kmax=8):
    checks = json.loads((ROOT / "formal/lifecycle/checks.json").read_text(encoding="utf-8"))["lean"]["c_mutants"]
    ms = [m for m in checks if m["name"].startswith(("iorder-", "simul-"))]
    if names:
        ms = [m for m in ms if m["name"] in names]
    report = []
    with tempfile.TemporaryDirectory() as td:
        base = Path(td) / "base"
        base.mkdir()
        for c in COPY:
            src = ROOT / c
            if src.is_dir():
                shutil.copytree(src, base / c)
            elif src.exists():
                shutil.copy2(src, base / c)
        for m in [None] + ms:
            name = m["name"] if m else "(unmutated)"
            tree = Path(td) / "t"
            if tree.exists():
                shutil.rmtree(tree)
            shutil.copytree(base, tree)
            if m:
                f = tree / m["file"]
                s = f.read_text(encoding="utf-8")
                if s.count(m["from"]) != 1:
                    report.append({"mutant": name, "error": "edit does not apply once"})
                    print(json.dumps(report[-1]), flush=True)
                    continue
                f.write_text(s.replace(m["from"], m["to"]), encoding="utf-8")
            # a mutant may leave a function unused: built without -Werror
            b = subprocess.run(["make", "-C", str(tree), "CC=" + cc, "WARN=-std=c11",
                                "build/iorder-perm"],
                               capture_output=True, text=True, encoding="utf-8")
            if b.returncode != 0:
                report.append({"mutant": name, "error": "build failed", "log": b.stderr[-800:]})
                print(json.dumps(report[-1]), flush=True)
                continue
            eng = tree / "build" / "iorder-perm"
            entry = {"mutant": name, "theorem": m["theorem"] if m else None, "runs": {}}
            sets = [("fixture", FIXTURE / "base.json", FIXTURE / "fixture-events.jsonl", "2020-12-31",
                     fixture_kmax)]
            for lab, bp, ep, kmax in real:
                sets.append((lab, bp, ep, "2026-12-31", kmax))
            for lab, bp, ep, date, kmax in sets:
                t0 = time.time()
                with tempfile.TemporaryDirectory() as od:
                    summary, failures = run(eng, bp, ep, date, lab, od, jobs, kmax)
                kinds = sorted({f.split(": ", 1)[-1] for f in failures if "above kmax" not in f})
                entry["runs"][lab] = {"caught": bool(kinds), "gates": kinds,
                                      "failures": [f for f in failures if "above kmax" not in f][:12],
                                      "wall_s": round(time.time() - t0, 1)}
            entry["caught"] = any(v["caught"] for v in entry["runs"].values())
            report.append(entry)
            print(json.dumps({"mutant": name, "caught": entry.get("caught"),
                              "runs": {k: v["gates"] for k, v in entry["runs"].items()}}),
                  flush=True)
    if outfile:
        Path(outfile).write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    base_ok = report and report[0]["mutant"] == "(unmutated)" and not report[0].get("caught")
    return 0 if base_ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", choices=["run", "mutants"])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--engine")
    ap.add_argument("--base")
    ap.add_argument("--events")
    ap.add_argument("--date", default="2026-12-31")
    ap.add_argument("--label")
    ap.add_argument("--out")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    ap.add_argument("--kmax", type=int, default=10)
    ap.add_argument("--cc", default="cc")
    ap.add_argument("--real", action="append", default=[])
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--fixture-kmax", type=int, default=8,
                    help="mutants: the fixture's largest instruction evaluated (8 includes the bound)")
    ap.add_argument("--exclude", type=int, action="append", default=[],
                    help="run: instructions (instance numbers) left out (run separately)")
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args()
    G = a3_engine_config.guard("iorder_perm", a)
    real = []
    if a.cmd == "run":
        if not a.events:
            ap.error("run: --events is required")
        r = G.open_events(a.events)
        events, base = r.events_path, a.base or r.file("base.json")
    for x in a.real:  # mutants: LABEL=RUN-EVENTS[,KMAX]
        lab, rest = x.split("=", 1)
        parts = rest.split(",")
        r = G.open_events(parts[0])
        real.append((lab, r.file("base.json"), r.events_path, int(parts[1]) if len(parts) > 1 else 7))
    G.ready()
    if a.self_test:
        return self_test(a.engine or str(ROOT / "build" / "iorder-perm"))
    if a.cmd == "run":
        summary, failures = run(a.engine, base, events, a.date, a.label, a.out, a.jobs, a.kmax,
                                exclude=set(a.exclude), qual=G.labelled({}))
        print(G.dumps({"label": a.label, "instructions": summary.get("instructions"),
                          "wall_s": summary.get("wall_s"), "cpu_s": summary.get("cpu_s"),
                          "failures": failures}))
        return 1 if failures else 0
    if a.cmd == "mutants":
        return mutants(a.cc, a.out, real, a.only, a.jobs, a.fixture_kmax)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
