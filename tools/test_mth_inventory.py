#!/usr/bin/env python3
"""Self-test of tools/mt_mth_inventory.py (A3 Phase 2.2): the classes, the four components, the
quotation resynchronisation and the event annotation, on short texts in the Mth.'s forms. The
provisions quote the gazette's wording (MK 2012/80) or are made up in its forms; no corpus file
is read. Python standard library only."""
import importlib.util
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("inv", os.path.join(HERE, "mt_mth_inventory.py"))
inv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inv)

MTH = """2012. évi LXXXVI. törvény
ELSŐ RÉSZ
ÁTMENETI RENDELKEZÉSEK
1. § (1) E törvénynek más jogszabályban alkalmazandó rövid megjelölése: Mth.
(2) A munka törvénykönyvéről szóló 2012. évi I. törvényt (a továbbiakban: Mt.) a hatálybalépésekor fennálló jogviszonyokra is alkalmazni kell.
2. § (1) A kollektív szerződés – ha a kollektív szerződést kötő szakszervezet az Mt. 276. §
(2)–(3) bekezdése alapján nem jogosult kollektív szerződés kötésére – 2013. január 1. napján hatályát veszti.
(2) Hatályát veszti az Mt. 12. § (2) bekezdése.
(3) A Munka Törvénykönyvéről szóló 1992. évi XXII. törvény 5. §-a 2012. július 1-jén hatályát veszti.
MÁSODIK RÉSZ
MÓDOSÍTÓ RENDELKEZÉSEK
1. A sportról szóló 2004. évi I. törvény módosítása
3. § A sportról szóló 2004. évi I. törvény 8. §-a helyébe a következő rendelkezés lép:
„8. § A sportolóra az Mt. rendelkezéseit kell alkalmazni, (a továbbiakban: Mt.),
4. § nem szakasz.
2. A munka törvénykönyvéről szóló 2012. évi I. törvény módosítása
4. § (1) Az Mt. 46. § (1) bekezdés e) pontja a következő szöveggel lép hatályba:
„e) a szabadság mértékéről, valamint”
(2) Az Mt. 205–206. §-a a következő szöveggel lép hatályba:
„205. § Első szakasz.
206. § Második szakasz.”
(3) Az Mt. 298. §-a a következő szöveggel lép hatályba:
„298. § (1) E törvény – a (2) bekezdés szerinti kivétellel – 2012. július 1. napján lép hatályba.
(2) E törvény
a) 53. §-a,
b) 115–131. §-a
2013. január 1. napján lép hatályba.”
(4) Az Mt. 99. §-a, valamint 100. §-a a következő szöveggel lép hatályba:
„99. § Szöveg.”
(5) Az Mt. 53. § (2) bekezdése a következő szöveggel lép hatályba:
„(2) Szöveg.”
HARMADIK RÉSZ
3. Záró rendelkezések
5. § (1) E törvény – a (2)–(3) bekezdésben foglalt kivétellel – 2012. július 1. napján lép hatályba.
(2) A 3. § 2012. július 2-án lép hatályba.
(3) A 2. § (2) bekezdése 2013. január 1. napján lép hatályba.
"""
MT = "298. § (1) E törvény 2012. július 1. napján lép hatályba.\n"

fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print(f"test_mth_inventory: FAIL: {what}")


def build(postponed="withhold"):
    t = MTH
    provs, dep, anom = inv.provisions(t)
    with tempfile.TemporaryDirectory() as d:
        mt = os.path.join(d, "mt.txt")
        open(mt, "w", encoding="utf-8").write(MT)
        timing = inv.mth_timing(t, provs, dep)
        mtc = inv.mt_commencement(mt)
    recs = inv.postponed_timing([inv.classify(t, dep, p, timing, mtc) for p in provs], postponed)
    return {r["key"]: r for r in recs}, anom, timing


def ev(eid, carrier, op, targets, new=None, certain=False, eff="2012-07-01", pre=True, reasons=None):
    reasons = reasons if reasons is not None else ["pre_target_commencement", "pre_inv_unresolved"]
    return {"id": eid, "instrument": "TV/2012/86", "op": op, "pre_commencement": pre, "targets": targets,
            "new": new, "effective": eff, "certain": certain,
            "blockers": [] if certain else [{"code": "held:identity_verified", "evidence": {
                "all": reasons, "reasons": reasons, "refusal": [],
                "verify": {"address": "confirmed", "carrier": "confirmed", "instrument": "confirmed",
                           "operation": "confirmed", "time": "unread"}}}],
            "provenance": {"carrier": f"TV/2012/86 § {carrier}"}}


def main():
    R, anom, timing = build()
    # provisions and the quotation resynchronisation
    check("1 (1)" in R and R["1 (1)"]["class"] == "none", "a provision without a mention is none")
    check(R["1 (2)"]["class"] == "transitional", "an applicability rule is transitional")
    check(len(anom) == 1 and R["3"]["class"] == "unclassified" and
          R["3"]["uncertainty"]["code"] == "quotation_unbalanced", "an open quotation: resync, unclassified")
    check("4 (1)" in R and R["4 (1)"]["section"] == 4, "the act's next section after a resync is read")
    # a destructive verb whose Mt. designation is a criterion: transitional, never a repeal
    check(R["2 (1)"]["class"] == "transitional" and R["2 (1)"]["evidence"]["destructive_verb"] == "hatályát veszti",
          "a criterion before a destructive verb: transitional")
    # an Mt. designation as the destructive verb's subject: not decided by the rules, held
    check(R["2 (2)"]["class"] == "unclassified", "a repeal formula on the Mt. is not read as transitional")
    check(R["2 (3)"]["class"] == "none", "the 1992 Labour Code is not the Mt.")
    # amendments: four components
    a = R["4 (1)"]
    check(a["class"] == "amendment" and a["missing"] == [] and
          a["evidence"]["target"]["addresses"] == ["§ 46 (1) e)"] and
          a["evidence"]["payload"]["text"] == "e) a szabadság mértékéről, valamint" and
          a["evidence"]["time"]["date"] == "2012-07-01", "an amendment's four components")
    check(R["4 (2)"]["evidence"]["target"]["addresses"] == ["§ 205", "§ 206"], "a section range")
    check(R["4 (3)"]["class"] == "commencement" and
          R["4 (3)"]["commencement"]["postponed"]["from"] == "2013-01-01" and
          len(R["4 (3)"]["commencement"]["postponed"]["sections"]) == 18, "a commencement instruction")
    check(R["4 (4)"]["class"] == "amendment" and "target" in R["4 (4)"]["missing"],
          "a designation outside the grammar leaves the target unestablished")
    check(timing["sections_excepted"] == [2, 3], "the exceptions' sections")
    check(R["4 (5)"]["missing"] == ["time"] and R["4 (5)"]["evidence"]["time_withheld"]["instruction"] == "4 (3)",
          "a change of a postponed section: its timing is not established")
    # --postponed pre: the same change as a pre-commencement wording change, its timing kept
    Rp = build("pre")[0]
    check(Rp["4 (5)"]["missing"] == [] and Rp["4 (5)"]["evidence"]["time"]["date"] == "2012-07-01" and
          Rp["4 (5)"]["evidence"]["time_postponed_target"]["target_commences"] == "2013-01-01" and
          "time_withheld" not in Rp["4 (5)"]["evidence"],
          "--postponed pre: a change of a postponed section before it commences keeps its timing")
    check(all(Rp[k] == R[k] for k in R if k != "4 (5)"), "--postponed pre changes nothing else")
    # annotation, modes A and B
    inventory = {"provisions": list(R.values())}
    events = [
        ev("e1", "4 (1)", "REENACT", ["§ 46 (1) e)"], "e) a szabadság mértékéről, valamint"),
        ev("e2", "4 (2)", "REENACT", [{"from": "§ 205", "to": "§ 206"}], "205. § Első szakasz. 206. § Második szakasz.",
           reasons=["pre_target_commencement", "pre_inv_unresolved", "pre_payload_repair"]),
        ev("e3", "2 (1)", "REPEAL", ["§ 276 (2)"], certain=True, pre=False),
        ev("e4", "4 (1)", "REENACT", ["§ 46 (1) e)"], "e) más szöveg"),
        ev("e5", "4 (1)", "REENACT", ["§ 46 (1) e)"], "e) a szabadság mértékéről, valamint", eff="2012-08-01"),
        ev("e6", "1 (1)", "REPEAL", ["§ 1"], certain=True, pre=False),
        ev("e7", "4 (4)", "REENACT", ["§ 99"], "99. § Szöveg."),
    ]
    out, log, unmatched = inv.annotate(events, inventory, "A")
    by = {e["id"]: e for e in out}
    lg = {x["event"]: x for x in log}
    check(by["e1"]["certain"] and by["e1"]["blockers"] == [] and by["e1"]["inventory"]["class"] == "amendment",
          "all four components resolve the inventory and timing reasons")
    check(not by["e2"]["certain"] and by["e2"]["blockers"][0]["evidence"]["all"] == ["pre_payload_repair"],
          "another reason keeps the record held")
    check(by["e3"]["inventory"]["class"] == "transitional" and lg["e3"]["outcome"] == "inert",
          "a repeal from a transitional provision: inert")
    check(not by["e4"]["certain"] and lg["e4"]["missing"] == ["payload"] and
          by["e4"]["blockers"][-1]["evidence"]["typed"] == ["C"], "a different payload: held (C)")
    check(lg["e5"]["missing"] == ["time"] and by["e5"]["blockers"][-1]["evidence"]["typed"] == ["T"],
          "a different date: held (T)")
    check(by["e6"]["inventory"]["class"] == "unclassified" and not by["e6"]["certain"],
          "an event from a provision without a mention: unclassified, held")
    check(lg["e7"]["missing"] == ["target"], "an unread target: held (E)")
    check(unmatched == ["4 (3)", "4 (5)"] and any(e["id"].endswith(":4 (3)") and e["op"] == "UNKNOWN" and not e["certain"]
                                         for e in out), "a change without an event: a held UNKNOWN event")
    # payload geometry (A3 Phase 2.3a): an established geometry resolves pre_payload_repair only
    pl = R["4 (2)"]["evidence"]["payload"]
    geo_ok = {"span": pl["span"], "established": True, "original_ws": pl["text"], "recovered_ws": pl["text"],
              "counts": {"repair_confirmed": 1}, "boundary": {}, "lines": [{"page": 3}],
              "decisions": [{"kind": "repair_confirmed"}, {"kind": "missing_space", "page": 3}]}

    def e2():
        return ev("e2", "4 (2)", "REENACT", [{"from": "§ 205", "to": "§ 206"}],
                  "205. § Első szakasz. 206. § Második szakasz.",
                  reasons=["pre_target_commencement", "pre_inv_unresolved", "pre_payload_repair"])
    geo = {"4 (2)": dict(geo_ok), "_version": "t", "_sha256": "0"}
    o, _, _ = inv.annotate([e2()], inventory, "A", geo)
    check(o[0]["certain"] and o[0]["provenance"]["payload_geometry"]["provision"] == "4 (2)" and
          o[0]["provenance"]["payload_geometry"]["changed"] is False,
          "geometry: an established payload resolves the repair reason")
    geo["4 (2)"] = dict(geo_ok, recovered_ws="205. § Első szakasz. 206. § Második sza kasz.")
    o, _, _ = inv.annotate([e2()], inventory, "A", geo)
    check(o[0]["certain"] and o[0]["new"] == "205. § Első szakasz. 206. § Második sza kasz." and
          o[0]["provenance"]["payload_geometry"]["original_new"] == "205. § Első szakasz. 206. § Második szakasz." and
          o[0]["provenance"]["payload_geometry"]["corrections"] == [{"kind": "missing_space", "page": 3}],
          "geometry: the recovered payload is applied, the record's text kept as evidence")
    geo["4 (2)"] = dict(geo_ok, established=False, why="page 3: gap 0.070 em")
    o, _, _ = inv.annotate([e2()], inventory, "A", geo)
    ev2 = o[0]["blockers"][0]["evidence"]
    check(not o[0]["certain"] and ev2["all"] == ["pre_payload_repair"] and
          ev2["payload_geometry"] == {"why": "page 3: gap 0.070 em", "typed": ["C"]},
          "geometry: an abstention keeps the hold, typed C")
    geo["4 (2)"] = dict(geo_ok, recovered_ws="205. § Első szakasz. 206. § Második Szakasz.")
    o, _, _ = inv.annotate([e2()], inventory, "A", geo)
    check(not o[0]["certain"], "geometry: a recovered text differing in more than spaces is refused")
    geo["4 (2)"] = dict(geo_ok, span=[0, 1])
    o, _, _ = inv.annotate([e2()], inventory, "A", geo)
    check(not o[0]["certain"], "geometry: another span is not the inventory's payload")
    o, _, _ = inv.annotate([e2()], inventory, "A", {"_version": "t", "_sha256": "0"})
    check(not o[0]["certain"] and o[0]["blockers"][0]["evidence"]["payload_geometry"]["typed"] == ["C"],
          "geometry: a provision without geometry stays held")
    o, _, _ = inv.annotate([ev("e1", "4 (1)", "REENACT", ["§ 46 (1) e)"], "e) a szabadság mértékéről, valamint")],
                           inventory, "A", {"_version": "t", "_sha256": "0"})
    check(o[0]["certain"] and "payload_geometry" not in o[0]["provenance"],
          "geometry: an event without a repair reason is unchanged")
    # mode C: the inventory only contradicts
    c1 = dict(ev("c1", "4 (2)", "REENACT", ["§ 206"], "206. § Második szakasz."), certain=True, blockers=[])
    c2 = dict(ev("c2", "4 (2)", "REENACT", ["§ 206"], "206. § Más."), certain=True, blockers=[])
    c3 = dict(ev("c3", "4 (1)", "REENACT", ["§ 46 (1) e)"], "e) a szabadság mértékérő l, valamint"), certain=True, blockers=[])
    out, log, _ = inv.annotate([c1, c2, c3], inventory, "C")
    lg = {x["event"]: x for x in log}
    by = {e["id"]: e for e in out}
    check(lg["c1"]["outcome"] == "as given" and by["c1"]["certain"], "C: a ledger part of a range agrees")
    check(lg["c2"]["contradicted"] == ["payload"] and not by["c2"]["certain"], "C: a contradicted payload is held")
    check(lg["c3"]["outcome"] == "as given", "C: a space is no contradiction")
    # isolation
    try:
        inv.guard("/x/eval/a3/mt-ledger/consolidated/l.json")
        check(False, "the ledger is refused")
    except SystemExit:
        pass
    # the inventory is admissible in modes A and B only with structural repeals or the guard
    # (the § 227 (1) b) counterexample, test/fixtures/a3-p22-inventory-chapter.json)
    fx = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                     "test", "fixtures", "a3-p22-inventory-chapter.json"), encoding="utf-8"))
    case = fx["cases"][0]
    check(fx["source"]["instrument"] == "TV/2016/49" and fx["source"]["container"] == "fejezet:XVII" and
          case["unit"] == "§ 227 (1) b)" and case["expected_state"] == "repealed" and
          case["unsafe_observed"]["state"] == "in_force", "the inventory-chapter counterexample fixture")
    with tempfile.TemporaryDirectory() as d:
        def man(obj):
            p = os.path.join(d, "driver.json")
            json.dump(obj, open(p, "w"))
            return p
        check(inv.structural_refusal(None) is not None, "no driver manifest: refused")
        check(inv.structural_refusal(man({"version": "x"})) is not None, "neither supplement nor guard: refused")
        check(inv.structural_refusal(man({"guard": {"instructions": 0}})) is None, "the guard: admissible")
        check(inv.structural_refusal(man({"supplement": {"path": "s"}})) is None, "the supplement: admissible")
    if fails:
        sys.exit(1)
    print("test_mth_inventory: passed")


if __name__ == "__main__":
    main()
