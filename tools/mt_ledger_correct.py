#!/usr/bin/env python3
"""Experimental A3: write a new ledger version from an earlier one and adjudicated payload
corrections (docs/a3/mt-p23-l128.md). The earlier version is never modified.

A correction spec (JSON) names the base ledger with its digest, the new version and its note, and
for each corrected first-order entry:
- `entry`: its index in `first_order` (ledger:NNN);
- `expect`: fields the entry must have in the base (instrument, carrier, mt_unit, operation and
  the fields being corrected), so a spec cannot land on another entry;
- `adjudication`: the adjudication record, with its digest;
- `answers`: the readers' answer files, with digests. Each gives the unit's `paragraphs`
  (label and text); the readers must agree after the preregistered normalisation (NFC, white
  space, soft hyphens). The **text of record** is the section label (from `section_label`)
  followed by each paragraph's label and text, from the first answer file;
- `head` (optional): the new payload head; by default the entry's.

The tool sets the payload's tail to the shortest word suffix of the text of record with which
mode C's own payload rule (tools/mt_ledger_records.py `find_payload`, on the instrument's view)
extracts exactly the text of record, and stops if there is none: the correction is checked
against the gazette view, not only copied from the readers. It records on the entry what it was,
what changed, the adjudication and the text of record's digest, and on the ledger the version
note and the correction list. It refuses to overwrite an existing file.

  tools/mt_ledger_correct.py --spec SPEC.json --index INDEX --lexicon LEX --out LEDGER.vX.json
  tools/mt_ledger_correct.py --self-test
"""
import argparse
import copy
import hashlib
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mt_ledger_primary as lp  # noqa: E402
import mt_ledger_records as lr  # noqa: E402


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def need(p, digest, what):
    if not os.path.exists(p):
        raise SystemExit(f"mt_ledger_correct: {what} {p} does not exist")
    if sha(p) != digest:
        raise SystemExit(f"mt_ledger_correct: {what} {p}: digest {sha(p)} is not {digest}")


def record_text(answers, section_label):
    texts = []
    for a in answers:
        x = json.load(open(a["path"], encoding="utf-8"))
        paras = x.get("paragraphs") or []
        if not paras:
            raise SystemExit(f"mt_ledger_correct: {a['path']} has no paragraphs")
        texts.append(lp.N(" ".join([section_label] + [p["label"] + " " + p["text"] for p in paras])))
    if len(set(texts)) != 1:
        raise SystemExit("mt_ledger_correct: the readers' texts differ after normalisation")
    return texts[0]


def shortest_tail(view, head, text, lex, sec):
    words = text.split(" ")
    for k in range(1, len(words) + 1):
        tail = " ".join(words[-k:])
        got, ev = lr.find_payload(view, head, tail, lex, None, sec)
        if got is not None and lp.N(got) == text:
            return tail, ev
    return None, None


def correct(L, spec, idx, vdir, lex):
    out = copy.deepcopy(L)
    done = []
    for c in spec["corrections"]:
        n = c["entry"]
        o = out["first_order"][n]
        for k, v in c["expect"].items():
            if o.get(k) != v:
                raise SystemExit(f"mt_ledger_correct: ledger:{n:03d}: {k} is {o.get(k)!r}, the spec expects {v!r}")
        need(c["adjudication"]["path"], c["adjudication"]["sha256"], "adjudication")
        for a in c["answers"]:
            need(a["path"], a["sha256"], "answers")
        text = record_text(c["answers"], c["section_label"])
        head = c.get("head") or o["new_text_head"]
        if not text.startswith(lp.N(head)):
            raise SystemExit(f"mt_ledger_correct: ledger:{n:03d}: the text of record does not start with the head")
        inst = o["instrument"]
        if inst not in idx:
            raise SystemExit(f"mt_ledger_correct: ledger:{n:03d}: no view for {inst}")
        vf = os.path.join(vdir, idx[inst]["file"])
        view = open(vf, encoding="utf-8", newline="").read()
        sec = c["section_label"].split(".")[0] if c["section_label"].endswith("§") else None
        tail, ev = shortest_tail(view, head, text, lex, sec)
        if tail is None:
            raise SystemExit(f"mt_ledger_correct: ledger:{n:03d}: the view does not give the text of record "
                             "under the payload rule with any tail")
        was = {k: o.get(k) for k in ("new_text_head", "new_text_tail")}
        o["new_text_head"], o["new_text_tail"] = head, tail
        o["correction"] = {"version": spec["version"], "was": was,
                           "now": {"new_text_head": head, "new_text_tail": tail},
                           "adjudication": c["adjudication"], "answers": c["answers"],
                           "text_of_record": {"chars": len(text), "sha256": hashlib.sha256(text.encode()).hexdigest(),
                                              "view": idx[inst]["file"], "view_sha256": sha(vf),
                                              "view_span": ev["span"]},
                           "reason": c.get("reason")}
        done.append({"entry": f"ledger:{n:03d}", "instrument": inst, "carrier": o["carrier"], "mt_unit": o["mt_unit"],
                     "was": was, "now": o["correction"]["now"], "adjudication": c["adjudication"],
                     "text_of_record_sha256": o["correction"]["text_of_record"]["sha256"]})
    out["version_note"] = spec["version_note"]
    out["version_history"] = list(L.get("version_history") or []) + [
        {"version": spec["version"], "base": spec["base"], "note": spec["version_note"], "corrections": done}]
    return out, done


def main_write(a):
    spec = json.load(open(a.spec, encoding="utf-8"))
    need(spec["base"]["path"], spec["base"]["sha256"], "base ledger")
    if os.path.exists(a.out):
        raise SystemExit(f"mt_ledger_correct: {a.out} exists; a ledger version is never overwritten")
    if os.path.realpath(a.out) == os.path.realpath(spec["base"]["path"]):
        raise SystemExit("mt_ledger_correct: the output is the base ledger")
    L = json.load(open(spec["base"]["path"], encoding="utf-8"))
    idx = {}
    for line in open(a.index, encoding="utf-8"):
        x = json.loads(line)
        idx[x["key"]] = x
    out, done = correct(L, spec, idx, os.path.dirname(a.index), lr.lexicon(a.lexicon))
    with open(a.out, "x", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({"out": a.out, "sha256": sha(a.out), "corrections": done}, ensure_ascii=False, indent=1))


def self_test():
    with tempfile.TemporaryDirectory() as td:
        view = ("95. § Az Mt. 128. §-a helyébe a következő rendelkezés lép:\n„128. § (1) Egy szöveg, kell kiadni.\n"
                "(2) Kettő szöveg, kell kiadni.”\n96. § Más.\n")
        os.makedirs(os.path.join(td, "v"))
        open(os.path.join(td, "v", "x.txt"), "w", encoding="utf-8").write(view)
        idx = {"TV/1": {"file": "x.txt"}}

        def dump(name, obj):
            p = os.path.join(td, name)
            json.dump(obj, open(p, "w", encoding="utf-8"), ensure_ascii=False)
            return {"path": p, "sha256": sha(p)}
        r1 = dump("r1.json", {"paragraphs": [{"label": "(1)", "text": "Egy szöveg, kell kiadni."},
                                             {"label": "(2)", "text": "Kettő  szöveg, kell kiadni."}]})
        r2 = dump("r2.json", {"paragraphs": [{"label": "(1)", "text": "Egy szöveg, kell kiadni."},
                                             {"label": "(2)", "text": "Kettő szöveg, kell kiadni."}]})
        adj = dump("adj.json", {"verdict": "(1) and (2)"})
        L = {"first_order": [{"instrument": "TV/1", "carrier": "95. §", "mt_unit": "§ 128", "operation": "REENACT",
                              "new_text_head": "128. § (1) Egy", "new_text_tail": "kell kiadni."}],
             "version_note": "v1"}
        spec = {"version": "v2", "version_note": "v2: one correction", "base": {"path": "b", "sha256": "x"},
                "corrections": [{"entry": 0, "expect": {"mt_unit": "§ 128", "new_text_tail": "kell kiadni."},
                                 "adjudication": adj, "answers": [r1, r2], "section_label": "128. §"}]}
        out, done = correct(L, spec, idx, os.path.join(td, "v"), {})
        o = out["first_order"][0]
        assert o["new_text_tail"] == "Kettő szöveg, kell kiadni.", o
        assert L["first_order"][0]["new_text_tail"] == "kell kiadni." and L["version_note"] == "v1"
        got, _ = lr.find_payload(view, o["new_text_head"], o["new_text_tail"], {}, None, "128")
        assert got == "128. § (1) Egy szöveg, kell kiadni. (2) Kettő szöveg, kell kiadni.", got
        assert out["version_note"] == "v2: one correction" and out["version_history"][0]["corrections"][0][
            "entry"] == "ledger:000"
        # refusals: another entry, a changed adjudication, readers who disagree, a text the view lacks
        for mut in ("expect", "digest", "readers", "view"):
            s2 = copy.deepcopy(spec)
            c = s2["corrections"][0]
            if mut == "expect":
                c["expect"]["mt_unit"] = "§ 129"
            elif mut == "digest":
                c["adjudication"] = dict(adj, sha256="0" * 64)
            elif mut == "readers":
                c["answers"] = [r1, dump("r3.json", {"paragraphs": [{"label": "(1)", "text": "Egy szöveg."}]})]
            else:
                c["answers"] = [dump("r4.json", {"paragraphs": [{"label": "(1)", "text": "Egy szöveg, kell kiadni."},
                                                                {"label": "(2)", "text": "Három."}]})]
            try:
                correct(L, s2, idx, os.path.join(td, "v"), {})
            except SystemExit:
                continue
            raise AssertionError(f"accepted the {mut} mutant")
    print("mt_ledger_correct: self-test passed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--spec")
    ap.add_argument("--index")
    ap.add_argument("--lexicon")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return
    if not (a.spec and a.index and a.lexicon and a.out):
        ap.error("--spec, --index, --lexicon and --out are required")
    main_write(a)


if __name__ == "__main__":
    main()
