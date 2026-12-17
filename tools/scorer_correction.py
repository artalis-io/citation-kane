#!/usr/bin/env python3
"""The 2026-12-18 audit-scorer scope correction: re-scoring and re-adjudication packets.

Usage: scorer_correction.py rescore --audit DIR --kind baseline|stage5 --out DIR [--full FILE]
       scorer_correction.py packets --baseline DIR --stage5 DIR --rescored DIR --current RECORDS
                                    --current-views DIR --out DIR [--seed N] [--sample N]

rescore   scores every sampled record against its blind answers twice, with the original
          scope rule (any auditor scope finer than a whole unit is a target error) and with
          the corrected one (tools/qualification_audit_score.py `scope_ok`), and writes to OUT
          (a new directory; preserved outputs are never written):
          - side-by-side.json: per case, each field's original and corrected first-round
            verdict, whether any changed, and the preserved final judgement;
          - first-round.json: the first-round headline both ways (baseline: the scorer's report;
            stage 5: records agreed in every field and not foreign);
          - scope-for-adjudication.json: every auditor edit with a scope finer than a unit whose
            address the record matches but whose scope the corrected rule still judges wrong,
            with the scope's class: a row, cell or part (`finer`), not classified
            (`unclassified`), or classified but not held by the record;
          - baseline with --full (eval/a2c5/audit-full/cases.json): cases-provisional.json, the
            final judgements with each changed case whose corrected first round agrees in every
            field and whose only adjudicated fault is the target counted correct, marked
            `how: "provisional scorer correction"` (pending re-adjudication), and
            headline.json, the representative figures from both judgement sets.
packets   writes the independent re-adjudication packets to OUT, blind to every verdict:
          (a) the development qualification's 12 retrospective failures, with the current
          policy-3 records (--current, matched by carrier, operation and targets); (b) every
          case whose first-round verdict the correction changes; (c) a seeded random sample of
          cases the original rule judged right in every field. Packets are shuffled with the
          seed; set membership and the positive controls are in OUT/internal/key.json only.
          INSTRUCTIONS.md is written by hand; registered.sha256 is written afterwards.
packets-d (--baseline, --stage5, --rescored, --out as above; --seed, default 20261219) adds set
          (d), every case of the re-scoring's scope-for-adjudication.json, shuffled, as new
          batches after the existing ones, with packets-d.json and internal/key-d.json; it
          refuses to overwrite any file.

Python standard library only.
"""
import argparse
import collections
import glob
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qualification_audit_score as qas  # noqa: E402
from qualification_audit_full import cluster_boot, wilson  # noqa: E402

FIELDS = ("carrier", "instrument", "target", "operation", "old_text", "new_text", "commences")
CORRECTED = qas.scope_ok
RETRO_SCORER = ["qa-1145", "qa-1253", "qa-1328", "qa-1555", "qa-1862", "qa-1924", "qa-2077"]
RETRO_PAYLOAD = ["qa-0614", "qa-0843", "qa-1406", "qa-1600", "qa-1878"]


def original_scope_ok(rec, ed):
    """the rule as first written (tools/qualification_audit_score.py before 2026-12-18)"""
    s = (ed.get("scope") or "").strip()
    return not s or any(w in s.lower() for w in ("unit", "whole"))


def best(rec, ans, rule):
    qas.scope_ok = rule
    try:
        b, be, bn = None, None, -1
        for ed in ans.get("edits") or []:
            f = qas.score(rec, ed, ans.get("carrier"))
            n = sum(f.values()) + (2 if f["target"] and f["operation"] else 0)
            if n > bn:
                b, be, bn = f, ed, n
    finally:
        qas.scope_ok = CORRECTED
    return (b or {k: False for k in FIELDS}), be


def load(d, pattern):
    return {x["case"]: x for f in sorted(glob.glob(str(d / pattern))) for x in json.load(open(f, encoding="utf-8"))}


def audited_record(s):
    return s["step3_record"] if "collateral" in (s.get("strata") or []) else s["record"]


def first_round_baseline(man, ans, rule):
    """the first-round report of tools/qualification_audit_score.py, with the given scope rule"""
    tally = collections.defaultdict(collections.Counter)
    for s in man["sample"]:
        a = ans.get(s["case"])
        if a is None:
            continue
        f, _ = best(audited_record(s), a, rule)
        complete = all(f.values())
        for st in s["strata"]:
            t = tally[st]
            t["n"] += 1
            for k, v in f.items():
                t[k] += v
            t["complete"] += complete
    return {st: {"n": t["n"], **{k: f"{t[k]}/{t['n']}" for k in FIELDS + ("complete",)},
                 "complete_95": qas.wilson(t["complete"], t["n"])} for st, t in sorted(tally.items())}


def first_round_stage5(man, ans, rule):
    out = collections.Counter()
    for s in man["sample"]:
        a = ans.get(s["case"])
        if a is None:
            continue
        f, _ = best(s["record"], a, rule)
        agreed = all(f.values()) and not a.get("foreign")
        key = "qualified" if s["qualified"] else "unqualified"
        out[key + "_n"] += 1
        out[key + "_agreed"] += agreed
        out["target_right"] += f["target"]
    return dict(out)


def headline(cases):
    est = [c for c in cases if "estimate" in c["strata"]]
    w = [1 / c["pi"] for c in est]
    k = sum(c["ok"] for c in est)
    crit = sum(c["severity"] == "critical" for c in est)
    out = {"estimate": {"n": len(est), "correct": k, "correct_95_wilson": wilson(k, len(est)),
                        "correct_95_cluster": cluster_boot([(c["instrument"], c["ok"]) for c in est]),
                        "weighted_correct": round(sum(wi * c["ok"] for wi, c in zip(w, est)) / sum(w), 4),
                        "critical": crit, "critical_95_wilson": wilson(crit, len(est)),
                        "critical_95_cluster": cluster_boot([(c["instrument"], c["severity"] == "critical")
                                                             for c in est]),
                        "instruments_with_error": len({c["instrument"] for c in est if not c["ok"]})}}
    for st in ("corrected_dates", "rebound", "newly_accepted", "carrier_other", "groups", "collateral"):
        cs = [c for c in cases if st in c["strata"]]
        out[st] = {"n": len(cs), "correct": sum(c["ok"] for c in cs)}
    cur = [c for c in cases if not c["ok"] and "collateral" not in c["strata"]]
    out["wrong_current_records"] = len(cur)
    out["reconstruction_critical"] = sum(1 for c in cur if c["level"] == "qualified_for_application")
    return out


def rescore(a):
    d, out = Path(a.audit), Path(a.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"scorer_correction: {out} is not empty; preserved outputs are never overwritten")
    out.mkdir(parents=True, exist_ok=True)
    man = json.load(open(d / "manifest.json", encoding="utf-8"))
    ans = load(d, "answers-*.json")
    ver = load(d, "adjudication/verdict-*.json")
    full = {x["case"]: x for x in json.load(open(a.full, encoding="utf-8"))} if a.full else {}
    rows, review = [], []
    for s in man["sample"]:
        an = ans.get(s["case"])
        if an is None:
            continue
        rec = audited_record(s)
        fo, _ = best(rec, an, original_scope_ok)
        fc, _ = best(rec, an, CORRECTED)
        v = ver.get(s["case"])
        fj = full.get(s["case"])
        rows.append({"case": s["case"], "strata": s.get("strata") or [s.get("mechanism")],
                     "record_scope": rec.get("scope"), "record_sentences": rec.get("sentences"),
                     "original": fo, "corrected": fc, "changed": fo != fc,
                     "original_complete": all(fo.values()), "corrected_complete": all(fc.values()),
                     "adjudicated": None if v is None else {"record_correct": v.get("record_correct"),
                                                            "wrong_fields": v.get("wrong_fields"),
                                                            "severity": v.get("severity")},
                     "final_judgement": None if fj is None else {"ok": fj["ok"], "wrong_fields": fj["wrong_fields"],
                                                                 "how": fj["how"]}})
        # the address agrees with a scoped auditor edit, yet the corrected rule still says wrong
        for ed in an.get("edits") or []:
            cls = qas.scope_class(ed.get("scope"))
            if cls[0] == "whole":
                continue
            qas.scope_ok = lambda r, e: True
            addr_ok = qas.score(rec, ed, an.get("carrier"))["target"]
            qas.scope_ok = CORRECTED
            if addr_ok and not CORRECTED(rec, ed):
                review.append({"case": s["case"], "auditor_scope": ed.get("scope"), "class": cls[0],
                               "record_operation": rec.get("operation"), "record_scope": rec.get("scope"),
                               "record_targets": rec.get("targets"), "auditor_target": ed.get("target")})
    changed = [r for r in rows if r["changed"]]
    (out / "side-by-side.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    (out / "changed.json").write_text(json.dumps(changed, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "scope-for-adjudication.json").write_text(json.dumps(review, ensure_ascii=False, indent=1) + "\n",
                                                     encoding="utf-8")
    fr = (first_round_baseline if a.kind == "baseline" else first_round_stage5)
    first = {"original": fr(man, ans, original_scope_ok), "corrected": fr(man, ans, CORRECTED)}
    (out / "first-round.json").write_text(json.dumps(first, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    summary = {"audit": str(d), "kind": a.kind, "cases": len(rows), "changed": len(changed),
               "changed_cases": [r["case"] for r in changed],
               "scope_for_adjudication": sorted({x["case"] for x in review})}
    if full:
        prov = []
        ch = {r["case"]: r for r in changed}
        for c in json.load(open(a.full, encoding="utf-8")):
            r = ch.get(c["case"])
            if (r and r["corrected_complete"] and not c["ok"] and c["how"] == "adjudicated"
                    and c["wrong_fields"] == ["target"]):
                c = dict(c, ok=True, wrong_fields=[], severity="none", how="provisional scorer correction")
                summary.setdefault("provisionally_correct", []).append(c["case"])
            prov.append(c)
        (out / "cases-provisional.json").write_text(json.dumps(prov, ensure_ascii=False, indent=0) + "\n",
                                                    encoding="utf-8")
        orig_cases = json.load(open(a.full, encoding="utf-8"))
        h = {"original": headline(orig_cases), "provisional": headline(prov),
             "note": "provisional: pending the independent re-adjudication; the preserved judgements stand"}
        (out / "headline.json").write_text(json.dumps(h, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


def view_line(path, offset):
    try:
        b = Path(path).read_bytes()
    except OSError:
        return None
    return b.count(b"\n", 0, offset) + 1


def packets(a):
    out = Path(a.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"scorer_correction: {out} is not empty; registered packets are never overwritten")
    audits = {"baseline": Path(a.baseline), "stage5": Path(a.stage5)}
    man, pk, ans = {}, {}, {}
    for name, d in audits.items():
        for s in json.load(open(d / "manifest.json", encoding="utf-8"))["sample"]:
            man[s["case"]] = (name, s)
        for p in json.load(open(d / "packets.json", encoding="utf-8")):
            pk[p["case"]] = p
        ans.update(load(d, "answers-*.json"))
    changed = []
    for name in audits:
        changed += json.load(open(Path(a.rescored) / name / "summary.json", encoding="utf-8"))["changed_cases"]
    sets = collections.defaultdict(list)
    for c in RETRO_SCORER + RETRO_PAYLOAD:
        sets[c].append("a")
    for c in changed:
        sets[c].append("b")
    pool = []
    for c, (name, s) in sorted(man.items()):
        an = ans.get(c)
        if an is None or c in sets or (name == "stage5" and an.get("foreign")):
            continue
        f, _ = best(audited_record(s), an, original_scope_ok)
        if all(f.values()):
            pool.append(c)
    rnd = random.Random(a.seed)
    for c in rnd.sample(pool, a.sample):
        sets[c].append("c")
    # the current policy-3 records of the (a) cases
    want = {}
    for c in RETRO_SCORER + RETRO_PAYLOAD:
        r = audited_record(man[c][1])
        want[(r["carrier"], r["operation"], json.dumps(r["targets"], sort_keys=True, ensure_ascii=False))] = c
    current = collections.defaultdict(list)
    for line in open(a.current, encoding="utf-8"):
        if '"operation"' not in line:
            continue
        x = json.loads(line)
        k = (x.get("carrier"), x.get("operation"), json.dumps(x.get("targets"), sort_keys=True, ensure_ascii=False))
        if k in want:
            current[want[k]].append(x)
    cases = sorted(sets)
    rnd.shuffle(cases)
    out.mkdir(parents=True, exist_ok=True)
    (out / "internal").mkdir()
    plist, key = [], []
    for i, c in enumerate(cases, 1):
        name, s = man[c]
        p = pk[c]
        pid = f"R-{i:03d}"
        rec = audited_record(s)
        x = {"packet": pid, "case": c, "audit": name, "instrument": p["instrument"],
             "promulgated": p.get("promulgated"),
             "source": {"file": p["file"], "line": p["line"], "opening_words": p.get("opening_words")},
             "record_as_audited": rec}
        if "a" in sets[c]:
            cur = current.get(c, [])
            x["current_records"] = []
            for r in cur:
                vp = str(Path(a.current_views) / "mk" / "instruments" / r["file"])
                line = view_line(vp, (r.get("carrier_span") or [0])[0])
                x["current_records"].append({"source": {"file": vp, "line": line}, "record": r})
        plist.append(x)
        key.append({"packet": pid, "case": c, "audit": name, "sets": sets[c],
                    "positive_control": "c" in sets[c],
                    "basis": ("the blind auditor and the original scorer agreed in every field" if "c" in sets[c]
                              else "retrospective failure" if "a" in sets[c] else "first-round verdict changed"),
                    "current_records_found": len(current.get(c, [])) if "a" in sets[c] else None})
    (out / "packets.json").write_text(json.dumps(plist, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for i in range(0, len(plist), 25):
        (out / f"batch-{i // 25 + 1:02d}.json").write_text(
            json.dumps(plist[i:i + 25], ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "internal" / "key.json").write_text(json.dumps(
        {"seed": a.seed, "sample": a.sample, "sample_pool": len(pool), "packets": key}, ensure_ascii=False,
        indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"packets": len(plist), "a": sum("a" in v for v in sets.values()),
                      "b": sum("b" in v for v in sets.values()), "c": sum("c" in v for v in sets.values()),
                      "sample_pool": len(pool),
                      "current_records": {c: len(current.get(c, [])) for c in RETRO_SCORER + RETRO_PAYLOAD}},
                     indent=1))


def packets_d(a):
    """set (d): every case of scope-for-adjudication.json, as new batches beside the registered ones"""
    out = Path(a.out)
    existing = json.load(open(out / "packets.json", encoding="utf-8"))
    nb = len(sorted(out.glob("batch-*.json")))
    audits = {"baseline": Path(a.baseline), "stage5": Path(a.stage5)}
    man, pk = {}, {}
    for name, d in audits.items():
        for s in json.load(open(d / "manifest.json", encoding="utf-8"))["sample"]:
            man[s["case"]] = (name, s)
        for p in json.load(open(d / "packets.json", encoding="utf-8")):
            pk[p["case"]] = p
    cases = sorted({x["case"] for name in audits
                    for x in json.load(open(Path(a.rescored) / name / "scope-for-adjudication.json", encoding="utf-8"))})
    random.Random(a.seed).shuffle(cases)
    plist, key = [], []
    for i, c in enumerate(cases, len(existing) + 1):
        name, s = man[c]
        p = pk[c]
        pid = f"R-{i:03d}"
        plist.append({"packet": pid, "case": c, "audit": name, "instrument": p["instrument"],
                      "promulgated": p.get("promulgated"),
                      "source": {"file": p["file"], "line": p["line"], "opening_words": p.get("opening_words")},
                      "record_as_audited": audited_record(s)})
        key.append({"packet": pid, "case": c, "audit": name, "sets": ["d"], "positive_control": False,
                    "basis": "address matches a scoped auditor edit the corrected rule still judges wrong"})
    files = {"packets-d.json": plist, "internal/key-d.json": {"seed": a.seed, "packets": key}}
    for i in range(0, len(plist), 25):
        files[f"batch-{nb + i // 25 + 1:02d}.json"] = plist[i:i + 25]
    clash = [f for f in files if (out / f).exists()]
    if clash:
        raise SystemExit(f"scorer_correction: {clash} exist; registered files are never overwritten")
    for f, v in files.items():
        (out / f).write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"packets": len(plist), "files": sorted(files),
                      "by_audit": dict(collections.Counter(k["audit"] for k in key))}, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("rescore")
    r.add_argument("--audit", required=True)
    r.add_argument("--kind", required=True, choices=("baseline", "stage5"))
    r.add_argument("--out", required=True)
    r.add_argument("--full")
    p = sub.add_parser("packets")
    for k in ("--baseline", "--stage5", "--rescored", "--current", "--current-views", "--out"):
        p.add_argument(k, required=True)
    p.add_argument("--seed", type=int, default=20261218)
    p.add_argument("--sample", type=int, default=40)
    q = sub.add_parser("packets-d")
    for k in ("--baseline", "--stage5", "--rescored", "--out"):
        q.add_argument(k, required=True)
    q.add_argument("--seed", type=int, default=20261219)
    a = ap.parse_args()
    {"rescore": rescore, "packets": packets, "packets-d": packets_d}[a.mode](a)


if __name__ == "__main__":
    main()
