#!/usr/bin/env python3
"""Self-test of tools/mt_act_inventory.py (A3 Phase 2.3, `inv`): the formula and designation
grammar, payload segmentation, the commencement reader, the four-component annotation (resolution,
instruction completeness, contradiction, unmatched operations, mode C) and the conditional
commencement evidence (admission, abstention). Short texts in the gazette's forms; the
determination quotes the wording of MK 2022/94 (H/2022/ME/30). No corpus file is read. Python
standard library only."""
import importlib.util
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("ai", os.path.join(HERE, "mt_act_inventory.py"))
ai = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ai)

fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print("test_act_inventory: FAIL:", what)


MT = "A munka törvénykönyvéről szóló 2012. évi I. törvény (a továbbiakban: Mt.)"
ACT = f"""2024. évi XC. törvény
egyes törvények módosításáról
1. A munka törvénykönyvéről szóló 2012. évi I. törvény módosítása
1. § (1) {MT} 22. § (6) bekezdése helyébe a következő rendelkezés lép, és a § a következő (7) bekezdéssel egészül ki:
„(6) Hat.
a) első,
b) második.
(7) Hét.”
(2) Az Mt. 5. alcímének címe helyébe a következő cím lép:
„5. A személyiségi jogok védelme”
(3) Az Mt. 294. § (1) bekezdése a következő k) ponttal egészül ki:
(E törvény alkalmazásában)
„k) gyermek: aki”
2. §\t\t
Az Mt.
a) 12. § (1) bekezdésében a „régi” szövegrész helyébe az „új” szöveg,
b) 13. §-ában a „másik” szövegrész helyébe a „harmadik”
szöveg
lép.
3. §\t\t
Hatályát veszti az Mt.
a) 197. § (2) és (3) bekezdése,
b) 213. § d) pontjában a „vagy” szövegrész.
4. §\t\t
Az Mt. 99. § (3) bekezdésének első mondatában a „x” szövegrész helyébe az „y” szöveg lép.
5. §\t\t
Az Mt. 10. §-a szerint kell alkalmazni a munkaszerződést.
6. §\t\t
Az Mt. a 44. §-t követően a következő 44/A. §-sal egészül ki:
„44/A. § Új szakasz.”
2. Záró rendelkezések
7. § (1) Ez a törvény – a (2) és (3) bekezdésben foglalt kivétellel – a kihirdetését követő napon lép hatályba.
(2) Az 1. § (1) bekezdése, a 2. § a) pontja és a 6. § 2025. január 1-jén lép hatályba.
(3) A 3. § 2025. július 1-jén lép hatályba.
"""
PROM = "2024-12-20"


def test_grammar():
    v = ai.ST._TextView(ACT)
    v.decision, v.date = False, PROM
    rows, ab, regime, subs = ai.inventory_view(v, "TV/2024/90", PROM, False)
    by = {r["key"]: r for r in rows}
    check(ab.get("Mt.") == "TV/2012/1", "the abbreviation is read")
    r = by.get("§ 1 (1)")
    check(r and r["class"] == "amendment" and [o["op"] for o in r["ops"]] == ["REENACT", "INSERT"],
          "re-enactment and insertion in one formula")
    check(r and r["ops"][0]["targets"] == ["§ 22 (6)"] and r["ops"][1]["targets"] == ["§ 22 (7)"], "targets of F1+F2")
    check(r and r["ops"][0]["payload"].startswith("(6) Hat.") and r["ops"][0]["payload"].endswith("b) második.")
          and r["ops"][1]["payload"] == "(7) Hét.", "the payload segmented by the units' labels at line starts")
    check(r and r["time"] == {"kind": "absolute", "date": "2025-01-01", "how": "exception"}, "time from an exception")
    r = by.get("§ 1 (2)")
    check(r and r["ops"][0]["op"] == "REPLACE_TITLE" and r["ops"][0]["targets"] == ["alcim:5"] and
          r["ops"][0]["payload"] == "5. A személyiségi jogok védelme", "a subtitle's title")
    check(r and r["time"]["kind"] == "relative" and r["time"]["date"] == "2024-12-21", "the day after promulgation")
    r = by.get("§ 1 (3)")
    check(r and r["ops"][0]["targets"] == ["§ 294 (1) k)"] and r["ops"][0]["context"]["opening"] == "E törvény alkalmazásában",
          "an insertion with its opening words")
    r = by.get("§ 2 a)")
    check(r and r["ops"][0] == dict(r["ops"][0], op="REPLACE_TEXT", targets=["§ 12 (1)"], old="régi", payload="új"),
          "a list item with the verb in the last item")
    check(r and r["time"]["date"] == "2025-01-01", "a point named by an exception")
    r = by.get("§ 2 b)")
    check(r and r["ops"][0]["targets"] == ["§ 13"] and r["time"]["date"] == "2024-12-21", "the general time for another point")
    r = by.get("§ 3 a)")
    check(r and r["class"] == "repeal" and r["ops"][0]["op"] == "REPEAL" and r["ops"][0]["targets"] == ["§ 197 (2)", "§ 197 (3)"],
          "a unit repeal")
    r = by.get("§ 3 b)")
    check(r and r["ops"][0]["op"] == "REPEAL_TEXT" and r["ops"][0]["old"] == "vagy", "a repeal of words")
    check(r and r["time"]["date"] == "2025-07-01", "a section-level exception covers its points")
    r = by.get("§ 4")
    check(r and r["class"] == "amendment" and r["ops"] == [dict(r["ops"][0], op="REPLACE_TEXT", targets=["§ 99 (3)"],
                                                                  sentence=1, old="x", payload="y")],
          "single-root: a sentence-level designation: one operation per sentence")
    r = by.get("§ 5")
    check(r and r["class"] == "transitional", "applicability language without a formula: transitional")
    r = by.get("§ 6")
    check(r and r["ops"][0]["targets"] == ["§ 44/A"] and r["ops"][0]["op"] == "INSERT", "an inserted section by position")


def test_parts():
    check(ai.expand({"from": "§ 99 (3a)", "to": "§ 99 (3c)"}) == {"§ 99 (3a)", "§ 99 (3b)", "§ 99 (3c)"}, "lettered range")
    check(ai.expand({"from": "§ 295 (1) h)", "to": "§ 295 (1) i)"}) == {"§ 295 (1) h)", "§ 295 (1) i)"}, "point range")
    check(ai.expand({"from": "§ 1 (1) c)", "to": "§ 1 (1) d)"}) is None,
          "a point range a digraph may fall in (c) cs) d)) is not expanded")
    check(ai.segment_payload("(3) A.\n(3a) B.\n(3b) C.", [["§ 1 (3)"], ["§ 1 (3a)", "§ 1 (3b)"]]) == ["(3) A.\n", "(3a) B.\n(3b) C."],
          "segments")
    check(ai.segment_payload("(3) A (4) bekezdés.\n(5) B.", [["§ 1 (3)"], ["§ 1 (4)"]]) is None, "a label not at a line start")
    check(ai.read_when("2014. március 15-én", "2014-01-01") == ("absolute", "2014-03-15"), "a date")
    check(ai.read_when("a kihirdetését követő 8. napon", "2013-11-22") == ("relative", "2013-11-30"), "the 8th day")
    check(ai.read_when("az e törvény kihirdetését követő második hónap első napján", "2013-06-20") == ("relative", "2013-08-01"),
          "the first day of the second month")
    check(ai.read_when("a 27/2021. (I. 29.) Korm. rendelet szerinti veszélyhelyzet megszűnésekor", "x")[0] == "conditional",
          "a conditional commencement")
    lst = ai.read_list("Az 1–30. §, a 31. § (1) és (3)−(5) bekezdése, a 72. § 1., 3. pontjai, a 3–11. alcím és az 1. melléklet")
    kinds = [(d["kind"], d.get("lo"), d.get("hi")) for d in lst]
    check(("sec", "1", "30") in kinds and ("sub", "3", "11") in kinds and ("annex", "1", "1") in kinds and
          not any(k == "unread" for k, _, _ in kinds), "an exception list")
    d31 = [d for d in lst if d["kind"] == "sec" and d["lo"] == "31"]
    check(sorted(sum((d["par"] for d in d31), [])) == ["1", "3", "4", "5"], "paragraphs continued after a section")

    def cov(sec, par):
        r = [ai.covers(d, sec, par, None, "2") for d in lst]
        return None if None in r else any(r)
    check(cov("31", "4") is True and cov("31", "2") is False and cov("31", None) is None and cov("17", None) is True,
          "granularity: a paragraph list against a whole section is undecided")
    check(ai.read_list("1–30. § és a választás napja")[-1]["secs"] is None, "an unread part naming no section: undecided")
    check(ai._secs_named("a 10–12. § a választás napján") == ["10", "11", "12"], "an unread part's range is expanded")
    u = ai.read_list("a 34. §-sal megállapított Eht. 149/A. §-át megelőző alcíme")
    check(u[0]["kind"] == "unread" and u[0]["secs"] == ["34"], "another act's text set by an own section: that section only")
    check(ai.covers({"kind": "unread", "secs": None}, "5", None, None) is None, "an unread part without sections: undecided")
    # an exception paragraph named by the general clause but not read: the regime is not read
    v = ai.ST._TextView("1. § Az Mt. 1. §-a helyébe a következő rendelkezés lép:\n„1. § X.”\n"
                        "2. § (1) Ez a törvény – a (2) bekezdésben foglalt kivétellel – a kihirdetését követő napon lép hatályba.\n"
                        "(2) Az 1. § a választás napján lép hatályba.\n")
    reg = ai.commencement(v, "2020-01-01", {})
    check(ai.time_for(reg, "1", None, None, None, None)[0] is None, "an exception whose time is not read covers its section")
    check(ai.time_for(reg, "3", None, None, None, None)[1] == "2020-01-02", "other sections keep the general time")
    v = ai.ST._TextView("2. § (1) Ez a törvény – a (2)–(3) bekezdésben foglalt kivétellel – 2020. január 1-jén lép hatályba.\n"
                        "(2) Az 1. § 2020. július 1-jén lép hatályba.\n")
    check(ai.commencement(v, "2019-12-01", {})["status"] != "read", "a named exception paragraph missing: not read")


def ev(eid, ins, carrier, op, targets, new, eff="2025-01-01", certain=False, reasons=("pre_inv_missing",), old=None,
       ctx=None, verify=None, refusal=None, code="held:identity_verified"):
    e = {"id": eid, "instruction": ins, "instrument": "TV/2024/90", "op": op, "targets": targets, "new": new, "old": old,
         "pre_commencement": False, "effective": eff, "certain": certain, "context": ctx,
         "provenance": {"record": eid, "carrier": "TV/2024/90 " + carrier}, "position": [1, 0], "promulgated": PROM,
         "blockers": []}
    if not certain:
        e["blockers"] = [{"code": code, "evidence": {
            "all": list(reasons), "reasons": list(reasons), "refusal": refusal or [],
            "verify": verify or {"address": "confirmed", "carrier": "confirmed", "instrument": "confirmed",
                                 "operation": "confirmed", "time": "confirmed"}}}]
    return e


def inventory():
    v = ai.ST._TextView(ACT)
    v.decision, v.date = False, PROM
    rows, ab, regime, subs = ai.inventory_view(v, "TV/2024/90", PROM, False)
    return {"inventory": [{"instrument": "TV/2024/90", "file": "x", "promulgated": PROM, "decision": False,
                           "commencement": regime, "renumbering": False, "provisions": rows}]}


def test_annotate():
    inv = inventory()
    # a complete instruction held by the pipeline's own inventory: both events certain
    a = ev("a", "i1", "§ 1 (1)", "REENACT", ["§ 22 (6)"], "(6) Hat. a) első, b) második.",
           reasons=("pre_instruction", "pre_inv_missing", "pre_inv_surplus"))
    b = ev("b", "i1", "§ 1 (1)", "INSERT", ["§ 22 (7)"], "(7) Hét.", reasons=("pre_instruction", "pre_inv_missing"))
    out, log, um = ai.annotate([a, b], inv, "A")
    by = {e["id"]: e for e in out}
    check(by["a"]["certain"] and by["b"]["certain"] and by["a"]["inventory"]["class"] == "amendment" and
          all(by["a"]["inventory"]["evidence"].values()), "a complete instruction with all four components: certain")
    # one sibling's payload differs: neither is resolved, the differing one is held by contradiction
    b2 = dict(b, new="(7) Más.")
    out, log, um = ai.annotate([a, b2], inv, "A")
    by = {e["id"]: e for e in out}
    check(not by["a"]["certain"] and not by["b"]["certain"] and any(x["code"] == "inventory" for x in by["b"]["blockers"]),
          "a sibling's payload contradicted: the instruction stays held")
    # one sibling missing: the instruction is incomplete, the other stays held, the operation is an UNKNOWN
    out, log, um = ai.annotate([a], inv, "A")
    by = {e["id"]: e for e in out}
    check(not by["a"]["certain"] and len(um) == 1 and any(e["op"] == "UNKNOWN" and e["targets"] == ["§ 22 (7)"] for e in out),
          "an operation read with no event: incomplete, a held UNKNOWN on its target")
    # time differs: contradiction, held
    c = ev("c", "i2", "§ 1 (2)", "REPLACE_TITLE", ["alcim:5"], "5. A személyiségi jogok védelme", eff="2024-12-21",
           reasons=("pre_inv_unresolved",))
    out, _, _ = ai.annotate([c], inv, "A")
    check(out[0]["certain"], "a title replacement with all four: certain")
    out, _, _ = ai.annotate([dict(c, effective="2025-02-01")], inv, "A")
    check(not out[0]["certain"] and out[0]["blockers"][-1]["evidence"]["contradicted"] == ["time"], "another date: held (T)")
    # a refusal, an unconfirmed verdict or another reason is never resolved
    out, _, _ = ai.annotate([dict(c, blockers=[{"code": "held:refused", "evidence": {"all": ["no_witness"], "refusal": ["x"]}}])],
                            inv, "A")
    check(not out[0]["certain"], "a refused event is not resolved")
    out, _, _ = ai.annotate([ev("c", "i2", "§ 1 (2)", "REPLACE_TITLE", ["alcim:5"], "5. A személyiségi jogok védelme",
                                eff="2024-12-21", reasons=("pre_inv_unresolved", "pre_payload_join"))], inv, "A")
    check(not out[0]["certain"], "another integrity reason is not resolved")
    out, _, _ = ai.annotate([ev("c", "i2", "§ 1 (2)", "REPLACE_TITLE", ["alcim:5"], "5. A személyiségi jogok védelme",
                                eff="2024-12-21", reasons=("pre_inv_unresolved",),
                                verify={"address": "unread", "time": "confirmed"})], inv, "A")
    check(not out[0]["certain"], "an unread address is not resolved")
    # pre_instruction is not resolved when the instrument renumbers Mt. units
    inv2 = json.loads(json.dumps(inv))
    inv2["inventory"][0]["renumbering"] = True
    out, _, _ = ai.annotate([a, b], inv2, "A")
    check(not any(e["certain"] for e in out), "renumbering: instruction atomicity is not resolved")
    # a certain event: unread grammar leaves it, a contradiction holds it
    d = ev("d", "i3", "§ 4", "REPLACE_TEXT", ["§ 99 (3)"], "y", old="x", certain=True)
    out, log, _ = ai.annotate([d], inv, "A")
    check(out[0]["certain"] and log[0]["outcome"] == "as given", "a certain event the grammar cannot read: as given")
    e = ev("e", "i4", "§ 2 a)", "REPLACE_TEXT", ["§ 12 (1)"], "más", old="régi", certain=True)
    out, log, _ = ai.annotate([e], inv, "A")
    check(not out[0]["certain"] and log[0]["outcome"] == "held (contradiction)", "a certain event contradicted: held")
    # a record against a transitional class: held, never inert
    f = ev("f", "i5", "§ 5", "REENACT", ["§ 10"], "10. § X.", certain=True)
    out, log, _ = ai.annotate([f], inv, "A")
    check(not out[0]["certain"] and not out[0].get("inert") and out[0]["inventory"]["class"] == "unclassified",
          "a record against a transitional class: held, not inert")
    # unit repeal extracted as one event per unit
    g1 = ev("g1", "i6", "§ 3 a)", "REPEAL", ["§ 197 (2)"], None, eff="2025-07-01", reasons=("pre_inv_unresolved",))
    g2 = ev("g2", "i6", "§ 3 a)", "REPEAL", ["§ 197 (3)"], None, eff="2025-07-01", reasons=("pre_inv_unresolved",))
    out, log, um = ai.annotate([g1, g2], inv, "A")
    check(all(e["certain"] for e in out) and not um and out[0]["inventory"]["class"] == "repeal",
          "a repeal of two units as two events: certain, repeal class")
    # mode C: contradiction only, no event added, nothing resolved
    out, log, um = ai.annotate([dict(a, id="ledger:1", certain=True, blockers=[], provenance={"carrier": "§ 1 (1)"})], inv, "C")
    check(len(out) == 1 and out[0]["certain"], "C: a ledger operation the inventory agrees with; no UNKNOWN added")
    out, log, um = ai.annotate([dict(b, id="ledger:2", new="(7)Hét.", certain=True, blockers=[], context=None,
                                     provenance={"carrier": "§ 1 (1)"})], inv, "C")
    check(out[0]["certain"], "C: a space is no contradiction, and no context stated is none")
    out, log, um = ai.annotate([dict(b, id="ledger:3", new="(7) Nyolc.", certain=True, blockers=[], context=None,
                                     provenance={"carrier": "§ 1 (1)"})], inv, "C")
    check(not out[0]["certain"], "C: other words are a contradiction")


def test_mech_t():
    """mechanism T: the inventory as the witness of the components the verifier left unread"""
    inv = inventory()
    unread_t = {"address": "confirmed", "carrier": "confirmed", "instrument": "confirmed", "operation": "confirmed",
                "time": "unread"}

    def refused(eid="t", ref=("verify_time",), reasons=("no_witness", "pre_group"), verify=None, eff="2024-12-21",
                file="x"):
        e = ev(eid, "i2", "§ 1 (2)", "REPLACE_TITLE", ["alcim:5"], "5. A személyiségi jogok védelme", eff=eff,
               code="held:refused", reasons=reasons, refusal=list(ref), verify=verify or dict(unread_t))
        e["provenance"]["file"] = file
        return e

    out, _, _ = ai.annotate([refused()], inv, "A")
    check(out[0]["certain"] and out[0]["provenance"]["inventory_resolution"]["witness"]["supplied"] == ["time"],
          "T: a time the verifier left unread, witnessed by the inventory's clause: certain")
    out, _, _ = ai.annotate([refused(reasons=("no_witness", "pre_group", "pre_time"), ref=("time_unresolved",))], inv, "A")
    check(out[0]["certain"], "T: an unresolved (conditional) record time, the inventory's calendar time: certain")
    out, _, _ = ai.annotate([refused(verify=dict(unread_t, time="contradicted"))], inv, "A")
    check(not out[0]["certain"], "T: a contradicted time is never supplied")
    out, _, _ = ai.annotate([refused(verify=dict(unread_t, address="unread"))], inv, "A")
    check(not out[0]["certain"], "T: another unread verdict the refusal does not name")
    out, _, _ = ai.annotate([refused(ref=("verify_time", "verify_carrier"))], inv, "A")
    check(not out[0]["certain"], "T: a refusal of another component")
    out, _, _ = ai.annotate([refused(reasons=("no_witness", "pre_group", "pre_payload_join"))], inv, "A")
    check(not out[0]["certain"], "T: another integrity reason")
    out, _, _ = ai.annotate([refused(reasons=("no_witness", "witness_text"))], inv, "A")
    check(not out[0]["certain"], "T: an identity reason the refusal does not cause")
    out, _, _ = ai.annotate([refused(file="other.txt")], inv, "A")
    check(not out[0]["certain"], "T: the inventory read another view")
    out, _, _ = ai.annotate([refused(eff="2025-01-01")], inv, "A")
    check(not out[0]["certain"] and out[0]["blockers"][-1]["code"] == "inventory", "T: another date: contradiction, held")
    # circular witness: the instruction's own words are the clause the time is read from
    inv2 = json.loads(json.dumps(inv))
    for r in inv2["inventory"][0]["provisions"]:
        if r["key"] == "§ 1 (2)":
            r["time_clause"] = list(r["chars"])
    out, _, _ = ai.annotate([refused()], inv2, "A")
    check(not out[0]["certain"], "T: a time read from the instruction itself is no independent witness (circular)")
    # circular evidence: the event's date set by evidence naming its own instrument
    inv3 = json.loads(json.dumps(inv))
    for r in inv3["inventory"][0]["provisions"]:
        if r["key"] == "§ 1 (2)":
            r["time"] = {"kind": None, "date": None, "how": "regime_unread_clause"}
    e = refused(ref=("time_unresolved",), reasons=("no_witness", "pre_group", "pre_time"))
    e["provenance"]["time_evidence"] = {"determination": "TV/2024/90", "file": "det.txt"}
    out, _, _ = ai.annotate([e], inv3, "A")
    check(not out[0]["certain"], "T: evidence from the event's own instrument is circular")
    e["provenance"]["time_evidence"] = {"determination": "H/2022/ME/30", "file": "x"}
    out, _, _ = ai.annotate([e], inv3, "A")
    check(not out[0]["certain"], "T: evidence read from the event's own view is circular")
    e["provenance"]["time_evidence"] = {"determination": "H/2022/ME/30", "file": "det.txt"}
    out, _, _ = ai.annotate([e], inv3, "A")
    check(out[0]["certain"], "T: typed evidence of another instrument is a witness of the time")


C71 = f"""2024. évi XCI. törvény
1. § {MT} a 44. §-t követően a következő 24/A. alcímmel egészül ki:
„24/A. Különös feltételek
44/A. § (1) A munkáltató nem létesíthet munkaviszonyt.
(2) Az (1) bekezdés
205. § (3) bekezdés a) pontja szerinti esetben nem alkalmazható.
44/B. § Ez a második szakasz.”
2. § Ez a törvény a kihirdetését követő napon lép hatályba.
"""


def c71_ops(text):
    v = ai.ST._TextView(text)
    v.decision, v.date = False, PROM
    rows, ab, regime, subs = ai.inventory_view(v, "TV/2024/91", PROM, False)
    return {r["key"]: r for r in rows}.get("§ 1")


def test_mech_c71():
    """C71: a compound subtitle insertion, its membership read from the payload's lines"""
    r = c71_ops(C71)
    check(r and r["class"] == "amendment" and r["ops"][0]["op"] == "INSERT" and r["ops"][0]["formula"] == "F2-compound"
          and r["ops"][0]["targets"] == ["alcim:24/A", "§ 44/A", "§ 44/B"],
          "C71: the subtitle and its sections; a citation at a line start is no member")
    check(r and r["ops"][0]["payload"].startswith("24/A. Különös feltételek 44/A. § (1)"), "C71: the whole quotation")
    for what, text in (("another label in the heading", C71.replace("„24/A. Különös", "„24/B. Különös")),
                       ("a section opening inside a line", C71.replace("nem alkalmazható.\n44/B. §", "nem alkalmazható. 44/B. §")),
                       ("a section out of order", C71.replace("44/B. § Ez", "44. § Ez")),
                       ("a nested quotation", C71.replace("második szakasz.", "„második” szakasz.")),
                       ("a line like another heading", C71.replace("44/B. § Ez a második szakasz.",
                                                                    "25. Másik alcím\n44/B. § Ez a második szakasz.")),
                       ("no section after the heading", C71.replace("44/A. § (1) A munkáltató", "A munkáltató"))):
        r = c71_ops(text)
        check(r and r["class"] == "unclassified" and r["uncertainty"]["code"].startswith("formula_unread:compound"),
              "C71 refuses: " + what)
    # annotation: pre_semantics falls only with the compound reading
    v = ai.ST._TextView(C71)
    v.decision, v.date = False, PROM
    rows, ab, regime, subs = ai.inventory_view(v, "TV/2024/91", PROM, False)
    inv = {"inventory": [{"instrument": "TV/2024/91", "file": "x", "promulgated": PROM, "decision": False,
                          "commencement": regime, "renumbering": False, "provisions": rows}]}
    pay = rows[0]["ops"][0]["payload"]

    def c(reasons, targets=("alcim:24/A", "§ 44/A", "§ 44/B")):
        e = ev("k", "i7", "§ 1", "INSERT", list(targets), pay, eff="2024-12-21", reasons=reasons)
        e["instrument"] = "TV/2024/91"
        e["provenance"]["carrier"] = "TV/2024/91 § 1"
        return e
    out, _, _ = ai.annotate([c(("pre_semantics", "pre_inv_missing"))], inv, "A")
    check(out[0]["certain"], "C71: the compound reading resolves the operation disagreement")
    out, _, _ = ai.annotate([c(("pre_semantics", "pre_payload_repair"))], inv, "A")
    check(not out[0]["certain"], "C71: a payload repair still holds it")
    out, _, _ = ai.annotate([c(("pre_semantics",), targets=("alcim:24/A", "§ 44/A"))], inv, "A")
    check(not out[0]["certain"], "C71: a membership the event reads otherwise: contradiction, held")
    inv0 = inventory()
    e = ev("m", "i2", "§ 1 (2)", "REPLACE_TITLE", ["alcim:5"], "5. A személyiségi jogok védelme", eff="2024-12-21",
           reasons=("pre_semantics",))
    out, _, _ = ai.annotate([e], inv0, "A")
    check(not out[0]["certain"], "C71: another formula's operation disagreement is not resolved")


DEC = """Az Alkotmánybíróság 9/2024. (XII. 20.) AB határozata
a munka törvénykönyvéről szóló 2012. évi I. törvény 65. § (5) bekezdése „a felmondás közlését megelőzően”
szövegrésze alaptörvény-ellenességének megállapításáról és megsemmisítéséről
h a t á r o z a t o t:
1. Az Alkotmánybíróság megállapítja, hogy a munka törvénykönyvéről szóló 2012. évi I. törvény 65. § (5) bekezdése
„a felmondás közlését megelőzően” szövegrésze alaptörvény-ellenes, ezért azt megsemmisíti.
2. Az Alkotmánybíróság megállapítja, hogy a munka törvénykönyvéről szóló 2012. évi I. törvény 65. § (5) bekezdésének
„a felmondás közlését megelőzően” szövegrésze a folyamatban lévő ügyekben nem alkalmazható.
3. Az Alkotmánybíróság ezt a határozatát a Magyar Közlönyben közzéteszi.
I n d o k o l á s
[1] A 2011. évi CLI. törvény 45. § (4) bekezdése szerint az Alkotmánybíróság eltérően is meghatározhatja.
"""
ABTV_EV = {"default_rule": True, "file": "abtv.txt", "view_sha256": "s", "amendments": [
    {"instrument": "TV/2013/131", "promulgated": "2013-07-12", "paragraph": "1a", "how": "insert",
     "new": "(1a) Az Alkotmánybíróság az Alaptörvény módosítását visszamenőleges hatállyal semmisíti meg."},
    {"instrument": "TV/2025/111", "promulgated": "2025-12-19", "paragraph": "1", "how": "helyébe", "new": "(1) Más."}]}


def dec_rows(text, date="2024-12-20"):
    v = ai.ST._TextView(text)
    v.decision, v.date = True, date
    rows, ab, regime, subs = ai.inventory_view(v, "H/2024/AB/9", date, True)
    return rows


def test_mech_ab():
    """AB: Constitutional Court decisions, the annulled words and the time (Abtv. § 45 (1))"""
    rows = dec_rows(DEC)
    rep = [r for r in rows if r["class"] == "repeal"]
    check(len(rep) == 1 and rep[0]["key"] == "decision:1" and rep[0]["ops"][0]["targets"] == ["§ 65 (5)"] and
          rep[0]["ops"][0]["old"] == "a felmondás közlését megelőzően", "AB: the annulled words of point 1")
    dt = rep[0]["decision_time"]
    check(dt["outcome"] == "default" and dt["applicability"] == ["decision:2"],
          "AB: no time of its own (the reasoning's § 45 (4) is not the operative part); point 2 restricts applicability only")
    one = lambda txt: [r for r in dec_rows(txt) if r["class"] == "repeal"][0]["decision_time"]
    pf = DEC.replace("ezért azt megsemmisíti.", "ezért azt 2025. június 30. napjával megsemmisíti.")
    check(one(pf)["outcome"] == "explicit" and one(pf)["date"] == "2025-06-30", "AB: pro futuro: the decision's own date")
    two = pf.replace("3. Az Alkotmánybíróság ezt", "3. A rendelkezés 2025. július 1-jén hatályát veszti.\n4. Az Alkotmánybíróság ezt")
    check(one(two)["outcome"] == "ambiguous" and one(two)["date"] is None, "AB: two dates: refused")
    check(one(DEC.replace("ezért azt megsemmisíti.", "ezért azt visszamenőleges hatállyal megsemmisíti."))["outcome"]
          == "retrospective", "AB: retrospective without a date: refused")
    check(one(DEC.replace("ezért azt megsemmisíti.", "ezért azt megsemmisíti, így az nem lép hatályba."))["outcome"]
          == "prevention", "AB: prevention of commencement: refused")
    check(one(DEC.replace("3. Az Alkotmánybíróság ezt", "3. Az Abtv. 45. § (4) bekezdése alapján rendelkezik.\n4. Az ezt"))
          ["outcome"] == "departure", "AB: a departure invoked without a date: refused")
    st = one(DEC.replace("3. Az Alkotmánybíróság ezt", "3. A megsemmisített rendelkezés a határozat hivatalos lapban való "
                         "közzétételét követő napon hatályát veszti.\n4. Az Alkotmánybíróság ezt"))
    check(st["outcome"] == "stated_default" and st["date"] == "2024-12-21", "AB: the default in the decision's own words")
    # the Abtv. version
    check(ai.abtv_version(ABTV_EV, "2024-12-20")[0] is None, "AB: (1) as promulgated; (1a) does not name (1)")
    check(ai.abtv_version(ABTV_EV, "2026-01-05")[0] == "abtv_version_unread", "AB: (1) replaced by then: version unread")
    bad = json.loads(json.dumps(ABTV_EV))
    bad["amendments"][0]["new"] = "(1a) Az (1) bekezdéstől eltérően a határozat napján."
    check(ai.abtv_version(bad, "2024-12-20")[0] == "abtv_version_unread", "AB: a paragraph naming (1): version unread")
    check(ai.abtv_version(dict(ABTV_EV, default_rule=False), "2024-12-20")[0] == "abtv_unread", "AB: (1) not read")
    check(ai.abtv_version(ABTV_EV, "2011-12-01")[0] == "abtv_not_in_force", "AB: before the Abtv.")
    # annotation

    def dev(text, eff="2024-12-21", old="a felmondás közlését megelőzően", reasons=("pre_inv_unresolved",)):
        inv = {"inventory": [{"instrument": "H/2024/AB/9", "file": "d.txt", "promulgated": "2024-12-20", "decision": True,
                              "commencement": None, "renumbering": False, "provisions": dec_rows(text)}]}
        e = ev("ab", "d#0", "1.", "ANNUL_TEXT", ["§ 65 (5)"], None, eff=eff, old=old, reasons=reasons,
               verify={"address": "confirmed", "carrier": "confirmed", "instrument": "confirmed", "operation": "confirmed",
                       "time": "unread"})
        e["instrument"] = "H/2024/AB/9"
        e["provenance"].update(carrier="H/2024/AB/9 1.", file="d.txt")
        e["scope"] = {"kind": "whole", "n": None}
        return inv, e
    inv, e = dev(DEC)
    out, log, _ = ai.annotate([e], inv, "A", abtv=ABTV_EV)
    check(out[0]["certain"] and out[0]["inventory"]["evidence"]["time"]["how"] == "abtv_45_1",
          "AB: the default dates the decision: certain")
    out, _, _ = ai.annotate([e], inv, "A")
    check(not out[0]["certain"], "AB: without the Abtv. evidence nothing is dated")
    out, _, _ = ai.annotate([e], inv, "A", abtv=dict(ABTV_EV, file="d.txt"))
    check(not out[0]["certain"], "AB: the rule read from the decision's own view is circular")
    inv, e = dev(pf)
    out, _, _ = ai.annotate([e], inv, "A", abtv=ABTV_EV)
    check(not out[0]["certain"] and out[0]["blockers"][-1]["evidence"]["contradicted"] == ["time"],
          "AB: pro futuro: the default date is contradicted, never applied")
    inv, e = dev(pf, eff="2025-06-30")
    out, _, _ = ai.annotate([e], inv, "A", abtv=ABTV_EV)
    check(out[0]["certain"], "AB: pro futuro with the decision's own date: certain")
    inv, e = dev(DEC.replace("ezért azt megsemmisíti.", "ezért azt visszamenőleges hatállyal megsemmisíti."))
    out, _, _ = ai.annotate([e], inv, "A", abtv=ABTV_EV)
    check(not out[0]["certain"], "AB: retrospective: held")
    inv, e = dev(DEC, old="a felmondás közlését")
    out, _, _ = ai.annotate([e], inv, "A", abtv=ABTV_EV)
    check(not out[0]["certain"], "AB: other words: held (contradiction)")
    inv, e = dev(DEC, reasons=("pre_inv_unresolved", "pre_payload_join"))
    out, _, _ = ai.annotate([e], inv, "A", abtv=ABTV_EV)
    check(not out[0]["certain"], "AB: another reason: held")


PR_ACT = f"""2024. évi XCII. törvény
1. § {MT} 11. §-a helyébe a következő rendelkezés lép:
„11. § A legalább „Bizalmas!” minősítésű adat védelme.”
2. § Ez a törvény a kihirdetését követő napon lép hatályba.
"""


def pr_case(d, text, inserted, carrier_text=None):
    """a repaired issue (the text), its source (the text less the inserted spaces) and map, and the
    record of § 1 with its issue span"""
    import hashlib
    src, ins = [], []
    k = 0
    for i, ch in enumerate(text):
        if i in inserted:
            ins.append(i - k)
            k += 1
            continue
        src.append(ch)
    issue = os.path.join(d, "9999-001.txt")
    with open(issue, "w", encoding="utf-8") as f:
        f.write(text)
    rep = os.path.join(d, "repair")
    os.makedirs(rep, exist_ok=True)
    with open(os.path.join(rep, "9999-001.json"), "w", encoding="utf-8") as f:
        json.dump({"source_sha256": hashlib.sha256("".join(src).encode()).hexdigest(),
                   "repaired_sha256": hashlib.sha256(text.encode()).hexdigest(), "inserted_spaces_at": ins}, f)
    ct = carrier_text or text[text.index("1. §"):text.index("2. §")]
    a = len(text[:text.index(ct)].encode())
    return {"dir": rep, "index": {"v.txt": {"file": "v.txt", "issue": "9999-001", "issue_text": issue}}}, \
        [a, a + len(ct.encode())]


def test_mech_pr():
    """PR: a repair-inserted space at a nested quotation boundary"""
    q0, q1 = PR_ACT.index(" „Bizalmas"), PR_ACT.index("” minősítésű") + 1
    with tempfile.TemporaryDirectory() as d:
        rep, span = pr_case(d, PR_ACT, {q0, q1})
        e = {"provenance": {"file": "v.txt", "issue_span": span}}
        check(ai.repair_check(e, rep) is None, "PR: spaces on the outer sides of an inner quotation")
        check(ai.repair_check(e, None) == "repair_evidence", "PR: no repair evidence: held")
        w = PR_ACT.index("minősítésű") + 4
        t2 = PR_ACT[:w] + " " + PR_ACT[w:]
        rep2, span2 = pr_case(d, t2, {w})
        check(ai.repair_check({"provenance": {"file": "v.txt", "issue_span": span2}}, rep2) ==
              "repair_not_quotation_boundary", "PR: a space inside a word: held")
        lab = PR_ACT.index(" A legalább")
        rep3, span3 = pr_case(d, PR_ACT, {lab})
        check(ai.repair_check({"provenance": {"file": "v.txt", "issue_span": span3}}, rep3) ==
              "repair_not_quotation_boundary", "PR: a space after a label: held")
        t4 = PR_ACT.replace("lép:\n„11. §", "lép: „11. §")
        rep4, span4 = pr_case(d, t4, {t4.index(" „11. §")})
        check(ai.repair_check({"provenance": {"file": "v.txt", "issue_span": span4}}, rep4) ==
              "repair_not_quotation_boundary", "PR: a space before the outer quotation (the payload's boundary): held")
        t5 = PR_ACT.replace("lép:\n„11. §", "lépés „11. §")
        rep5, span5 = pr_case(d, t5, {t5.index(" „11. §")})
        check(ai.repair_check({"provenance": {"file": "v.txt", "issue_span": span5}}, rep5) ==
              "repair_not_quotation_boundary", "PR: a space before the outer opening mark after a letter: held")
        t6 = PR_ACT.replace("védelme.”\n", "védelme.” x\n")
        rep6, span6 = pr_case(d, t6, {t6.index(" x\n")})
        check(ai.repair_check({"provenance": {"file": "v.txt", "issue_span": span6}}, rep6) ==
              "repair_not_quotation_boundary", "PR: a space after the outer closing mark: held")
        amb = PR_ACT.replace("„Bizalmas!” minősítésű", "„Bizalmas!” szöveg minősítésű")
        rep5, span5 = pr_case(d, amb, {amb.index(" „Bizalmas")})
        check(ai.repair_check({"provenance": {"file": "v.txt", "issue_span": span5}}, rep5) == "quotation_ambiguous",
              "PR: an inner closing mark before the formula's words: the boundary is ambiguous")
        unb = PR_ACT.replace("„Bizalmas!” minősítésű", "„Bizalmas! minősítésű")
        rep6, span6 = pr_case(d, unb, {unb.index(" „Bizalmas")})
        check(ai.repair_check({"provenance": {"file": "v.txt", "issue_span": span6}}, rep6) == "quotation_unbalanced",
              "PR: unbalanced quotation marks: held")
        deep = PR_ACT.replace("„Bizalmas!”", "„Bi „za „l” ma” s!”")
        rep7, span7 = pr_case(d, deep, {deep.index(" „Bi")})
        check(ai.repair_check({"provenance": {"file": "v.txt", "issue_span": span7}}, rep7) == "quotation_too_deep",
              "PR: nesting deeper than two: held")
        rep8, span8 = pr_case(d, PR_ACT, {q0, q1})
        with open(os.path.join(rep8["dir"], "9999-001.json"), encoding="utf-8") as f:
            mm = json.load(f)
        mm["repaired_sha256"] = "0" * 64
        with open(os.path.join(rep8["dir"], "9999-001.json"), "w", encoding="utf-8") as f:
            json.dump(mm, f)
        check(ai.repair_check({"provenance": {"file": "v.txt", "issue_span": span8}}, rep8) == "repair_map_mismatch",
              "PR: a map of another text: held")
        # annotation: the inventory's reading equals the event's words, the hold falls
        rep, span = pr_case(d, PR_ACT, {q0, q1})
        v = ai.ST._TextView(PR_ACT)
        v.decision, v.date = False, PROM
        rows, ab, regime, subs = ai.inventory_view(v, "TV/2024/92", PROM, False)
        inv = {"inventory": [{"instrument": "TV/2024/92", "file": "v.txt", "promulgated": PROM, "decision": False,
                              "commencement": regime, "renumbering": False, "provisions": rows}]}
        e = ev("p", "i8", "§ 1", "REENACT", ["§ 11"], "11. § A legalább „Bizalmas!” minősítésű adat védelme.",
               eff="2024-12-21", reasons=("pre_payload_repair",))
        e["instrument"] = "TV/2024/92"
        e["provenance"].update(carrier="TV/2024/92 § 1", file="v.txt", issue_span=span)
        out, _, _ = ai.annotate([e], inv, "A", repairs=rep)
        check(out[0]["certain"], "PR: repair at nested marks, words read by the inventory: certain")
        out, _, _ = ai.annotate([e], inv, "A")
        check(not out[0]["certain"], "PR: without the repair maps: held")
        out, _, _ = ai.annotate([dict(e, new="11. § A legalább „Bizalmas!”minősítésű adat védelme.")], inv, "A", repairs=rep)
        check(not out[0]["certain"], "PR: other words than the inventory's: held")


SR_ACT = f"""2024. évi XCIII. törvény
1. Az első cím
1. § {MT} 9. § (3) bekezdés első és második mondatában a „régi” szövegrész helyébe az „új” szöveg lép.
2. A második cím
2. § {MT} 94. § (4) bekezdése helyébe a következő rendelkezés lép:
„(4) Négy.”
3. Záró rendelkezések
3. § (1) Ez a törvény – a (2)–(3) bekezdésben meghatározott kivétellel – a kihirdetését követő napon lép hatályba.
(2) A 4. § és az 1. melléklet a Budapest 26085/1114 helyrajzi számú ingatlanra vonatkozó eljárás jogerős lezárását követő napon lép hatályba.
(3) Az 1. alcím 2025. március 1-jén lép hatályba.
"""


def test_mech_single_root():
    v = ai.ST._TextView(SR_ACT)
    v.decision, v.date = False, PROM
    rows, ab, regime, subs = ai.inventory_view(v, "TV/2024/93", PROM, False)
    by = {r["key"]: r for r in rows}
    r = by.get("§ 1")
    check(r and [(o["sentence"], o["old"], o["payload"]) for o in r["ops"]] == [(1, "régi", "új"), (2, "régi", "új")],
          "single-root: two sentences named: two operations")
    check(r and r["time"]["date"] == "2025-03-01", "single-root: a subtitle exception")
    r = by.get("§ 2")
    check(regime["status"] == "read" and r and r["time"] == {"kind": "relative", "date": "2024-12-21", "how": "general"},
          "single-root: a clause whose time is unread names only its units: the general time for the others")
    v2 = ai.ST._TextView(SR_ACT.replace("(2) A 4. § és az 1. melléklet", "(2) A 4. § és a II. Fejezet"))
    v2.decision, v2.date = False, PROM
    rows2, _, reg2, _ = ai.inventory_view(v2, "TV/2024/93", PROM, False)
    check(reg2["status"] != "read", "single-root: an unread clause naming a chapter: the regime stays unread")
    v3 = ai.ST._TextView(SR_ACT.replace("(2) A 4. § és az 1. melléklet", "(2) A 4. § és a 2. alcím"))
    v3.decision, v3.date = False, PROM
    rows3, _, _, _ = ai.inventory_view(v3, "TV/2024/93", PROM, False)
    check({r["key"]: r for r in rows3}["§ 2"]["time"]["date"] is None, "single-root: a section in a named subtitle: unread")
    check(ai.clause_units("(5) A 10–12. § és a 3–4. alcím a feltétel bekövetkezésekor lép hatályba.") ==
          (["10", "11", "12"], [{"lo": "3", "hi": "4"}]), "single-root: the units an unread clause names")
    check(ai.clause_units("(5) A 10–12. § és e törvény egyéb rendelkezése a feltételkor lép hatályba.") is None,
          "single-root: the act as a whole: unread")
    inv = {"inventory": [{"instrument": "TV/2024/93", "file": "x", "promulgated": PROM, "decision": False,
                          "commencement": regime, "renumbering": False, "provisions": rows}]}

    def sev(n, ref="verify_address", verify=None):
        e = ev(f"s{n}", "i9", "§ 1", "REPLACE_TEXT", ["§ 9 (3)"], "új", old="régi", eff="2025-03-01", code="held:refused",
               reasons=("no_witness", "pre_group"), refusal=[ref],
               verify=verify or {"address": "unread", "carrier": "confirmed", "instrument": "confirmed",
                                 "operation": "confirmed", "time": "confirmed"})
        e["instrument"] = "TV/2024/93"
        e["provenance"].update(carrier="TV/2024/93 § 1", file="x")
        e["scope"] = {"kind": "sentence", "n": n}
        return e
    out, _, _ = ai.annotate([sev(1), sev(2)], inv, "A")
    check(all(e["certain"] for e in out), "single-root: both sentences' events, the address read: certain")
    w = sev(1)
    w["scope"] = {"kind": "whole", "n": None}
    out, _, um = ai.annotate([w, sev(2)], inv, "A")
    check(not any(e["certain"] for e in out), "single-root: an event of the whole paragraph matches no sentence's operation")
    # the verifier's undated clause
    vt = {"address": "confirmed", "carrier": "confirmed", "instrument": "confirmed", "operation": "confirmed",
          "time": "contradicted"}
    ver = {"instruments": {"TV/2024/93": {"clauses": [
        {"kind": "date", "date": "2024-12-21", "text": "Ez a törvény – a (2)–(3) bekezdésben meghatározott kivétellel"},
        {"kind": "event", "date": None, "text": "Az 1. alcím 2025. március 1-jén lép hatályba."}]}}}
    out, _, _ = ai.annotate([sev(1, "verify_time", vt), sev(2, "verify_time", vt)], inv, "A", verifier=ver)
    check(all(e["certain"] for e in out), "single-root: the verifier read no date for the clause: its contradiction yields")
    out, _, _ = ai.annotate([sev(1, "verify_time", vt), sev(2, "verify_time", vt)], inv, "A")
    check(not any(e["certain"] for e in out), "single-root: without the verifier's clauses a contradiction stands")
    ver2 = json.loads(json.dumps(ver))
    ver2["instruments"]["TV/2024/93"]["clauses"][1].update(kind="date", date="2025-04-01")
    out, _, _ = ai.annotate([sev(1, "verify_time", vt), sev(2, "verify_time", vt)], inv, "A", verifier=ver2)
    check(not any(e["certain"] for e in out), "single-root: the verifier read another date: the contradiction stands")
    ver3 = json.loads(json.dumps(ver))
    ver3["instruments"]["TV/2024/93"]["clauses"].append(dict(ver["instruments"]["TV/2024/93"]["clauses"][1]))
    out, _, _ = ai.annotate([sev(1, "verify_time", vt), sev(2, "verify_time", vt)], inv, "A", verifier=ver3)
    check(not any(e["certain"] for e in out), "single-root: two verifier clauses match: not decided")
    # a decision's sentence designation
    d = ai.decision_ops("1. Az Alkotmánybíróság megállapítja, hogy a munka törvénykönyvéről szóló 2012. évi I. törvény "
                        "146. § (2) bekezdés második mondatának utolsó fordulata („ , vagy egyébként alkalmatlan”) "
                        "alaptörvény-ellenes, és azt megsemmisíti.")
    check(d[0] and d[0][0]["targets"] == ["§ 146 (2)"] and d[0][0]["sentence"] == 2 and
          d[0][0]["old"] == ", vagy egyébként alkalmatlan", "single-root: a decision's sentence designation")


DET = """A miniszterelnök 30/2022. (VI. 7.) ME határozata
a veszélyhelyzettel összefüggő egyes szabályozási kérdésekről szóló 2021. évi CXXX. törvény
egyes rendelkezései, valamint a veszélyhelyzet megszűnésével összefüggő szabályozási kérdésekről szóló
2022. évi V. törvény hatálybalépéséről
A jogalkotásról szóló 2010. évi CXXX. törvény 11. §-a alapján, a veszélyhelyzettel összefüggő egyes szabályozási kérdésekről szóló
2021. évi CXXX. törvény 104. § (6) bekezdése, valamint a veszélyhelyzet megszűnésével összefüggő szabályozási kérdésekről
szóló 2022. évi V. törvény 118. § (5) bekezdése szerinti jogkörömben eljárva a következő határozatot hozom:
Megállapítottam, hogy a veszélyhelyzet kihirdetéséről és a veszélyhelyzeti intézkedések hatálybalépéséről szóló
27/2021. (I. 29.) Korm. rendelet szerinti veszélyhelyzet megszűnésének időpontja mint hatálybalépési feltétel
2022. június 1. napján következett be, ezáltal
a) a veszélyhelyzettel összefüggő egyes szabályozási kérdésekről szóló 2021. évi CXXX. törvény 3–11. alcíme,
16. alcíme, 39–41. alcíme, 79. §-a és 1. melléklete, valamint
b) a veszélyhelyzet megszűnésével összefüggő szabályozási kérdésekről szóló 2022. évi V. törvény
hatálybalépésének naptári napja 2022. június 1., azaz kettőezerhuszonkettő június első napja.
"""


def test_evidence():
    d = ai.read_determination(DET)
    check(d and d["date"] == "2022-06-01" and d["condition_instrument"] == "27/2021. (I. 29.) Korm. rendelet",
          "the determination's date and condition")
    check(d and [a["act"] for a in d["acts"]] == ["TV/2021/130", "TV/2022/5"] and d["acts"][1]["scope"] == "act",
          "per act: units, the whole act")
    check(d and {(x["act"], x["provision"]) for x in d["delegations"]} ==
          {("TV/2021/130", "104. § (6) bekezdése"), ("TV/2022/5", "118. § (5) bekezdése")}, "the delegations it cites")
    check(ai.read_determination(DET.replace("2022. június 1., azaz", "2022. június 2., azaz")) is None,
          "two different dates in the determination: not read")
    units = d["acts"][0]["units"]
    row = {"act": "TV/2021/130", "subtitles": {"74": "39", "64": "29", "80": "41"}, "determination_scope": "units",
           "determination_units": units, "delegation_cited": "104. § (6) bekezdése",
           "conditional_provisions": [{"scope": "units", "text": "(4) …", "units": ai.read_list(
               "3–11. alcím, a 29. alcím, a 64. §, a 39–41. alcím, a 79. §")}]}
    evd = {"determinations": [{"instrument": "H/2022/ME/30", "file": "f", "view_sha256": "s",
                               "fact": {"date": "2022-06-01"}, "corroboration": {"agrees": True}, "acts": [row]}]}
    dt, prov = ai.evidence_time(evd, "TV/2021/130", "74")
    check(dt == "2022-06-01" and prov["subtitle"] == "39", "a section in a subtitle both list: the date")
    dt, prov = ai.evidence_time(evd, "TV/2021/130", "64")
    check(dt is None and "ambiguous" in prov["why"], "the act's provision lists it, the determination does not: abstain")
    dt, prov = ai.evidence_time(evd, "TV/2021/130", "200")
    check(dt is None, "a section neither lists: no time")
    gen = {"act": "TV/2022/5", "subtitles": {"64": "33", "19": "8"}, "determination_scope": "act",
           "determination_units": None, "delegation_cited": "118. § (5) bekezdése",
           "conditional_provisions": [{"scope": "act_general", "text": "(1) …", "except_from": "2", "except_to": "4"}]}
    evd2 = {"determinations": [dict(evd["determinations"][0], acts=[gen])]}
    exc = [{"designations": ai.read_list("A 19. § és a 41. alcím")}]
    check(ai.evidence_time(evd2, "TV/2022/5", "64", exc)[0] == "2022-06-01", "the general conditional clause")
    check(ai.evidence_time(evd2, "TV/2022/5", "19", exc)[0] is None, "a section excepted from it: no date")
    check(ai.evidence_time(evd2, "TV/2022/5", "64", None)[0] is None, "exceptions not read: no date")
    # the event: the evidence sets the date only
    inv = {"inventory": [{"instrument": "TV/2022/5", "file": "x", "promulgated": "2022-05-26", "decision": False,
                          "commencement": {"exceptions": exc}, "renumbering": False, "provisions": []}]}
    e = ev("h", "i9", "§ 64", "REENACT", ["§ 298 (5)"], "(5) X.", eff=None, code="held:refused",
           reasons=("no_witness", "pre_time"))
    e["instrument"] = "TV/2022/5"
    e["provenance"]["carrier"] = "TV/2022/5 § 64"
    out, log, _ = ai.annotate([e], inv, "A", evd2, use_inventory=False)
    check(out[0]["effective"] == "2022-06-01" and not out[0]["certain"] and
          out[0]["provenance"]["time_evidence"]["determination"] == "H/2022/ME/30",
          "the evidence dates a held event and resolves nothing else")


def test_admissibility():
    fx = json.load(open(os.path.join(os.path.dirname(HERE), "test", "fixtures", "a3-p22-inventory-chapter.json"),
                        encoding="utf-8"))
    check(fx["cases"][0]["unit"] == "§ 227 (1) b)", "the counterexample fixture")
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "driver.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"version": "x"}, f)
        check(ai.structural_refusal(p) is not None and ai.structural_refusal(None) is not None,
              "without structural repeals or the guard: refused")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"guard": {"instructions": 1}}, f)
        check(ai.structural_refusal(p) is None, "with the guard: admissible")
    try:
        ai.guard("/x/eval/a3/mt-ledger/consolidated/l.json")
        check(False, "the ledger is refused")
    except SystemExit:
        pass
    try:
        ai.guard("/x/eval/a3/p23/heldout/s.json")
        check(False, "the held-out sample is refused")
    except SystemExit:
        pass


def main():
    test_grammar()
    test_parts()
    test_annotate()
    test_mech_t()
    test_mech_c71()
    test_mech_ab()
    test_mech_pr()
    test_mech_single_root()
    test_evidence()
    test_admissibility()
    if fails:
        sys.exit(1)
    print("test_act_inventory: passed")


if __name__ == "__main__":
    main()
