#!/usr/bin/env python3
"""A3 Phase 2.2: the conservation check of the automatic path (modes A and B).

**The principle.** No unresolved legislative operation may disappear silently between
extraction and reconstruction. Every record of a corpus run that could affect the Mt. must end
in exactly one accounted fate; the check fails on any record it cannot account for.

**What it reads.** The run's records file (frozen: opened read-only, its SHA-256 taken before and
after and required equal), the supplementary records when the run used them, the views index
and views, and one reconstruction run: the driver's events and manifest
(`tools/mt_reconstruct_auto.py`) and the engine's states (`amend-apply --out`). Never a ledger:
any input under `eval/a3/mt-ledger/` is refused. It reads no evaluation truth.

**Stages.** extraction (the records) -> refusal and target filtering (the driver's events) ->
reconstruction (the engine's states and applied lists).

**The population** (records that could affect the Mt.):
- `mt_target`: a record with a target in the Mt. (other than the Mt.'s own);
- `in_instruction`: a record with no Mt. target (refused, unresolved, or bound to another act)
  whose carrier overlaps an Mt. instruction (`a3_structural.mt_instructions`, the guard's own
  census, recomputed here);
- `formula_in_instruction`: an amending formula the parser saw but extracted nothing for
  (`uncovered_formula`), inside an Mt. instruction;
- `supplement`: a supplementary record (structural repeals read from gazette text);
- `own`: a record of the Mt. itself;
- `outside`: any other record or formula of an instrument whose view designates the Mt. under
  any form (`BROAD`: its number, its title words, "Mt."), promulgated on or after the Mt.
Records of instruments that never designate the Mt. (or were promulgated before it, or have no
view) are outside the population; they are counted by reason, not listed.

Every Mt. instruction is accounted too (covered by a record, or guarded).

**Fates.**
- `applied`: every event of the record applied by the engine (or certain and effective after the
  last grid date: `scheduled`);
- `held`: an event of the record not applied, and every unit it targets (or the nearest unit
  the state has) undetermined at the first grid date on or after its time, with the types of
  uncertainty the state gives (E existence, C content, S structure, T time, K completeness);
- `refused_guarded`: no event of its own; its instruction carries the completeness guard's
  UNKNOWN on the act, held in the engine;
- `superseded`: a refused record whose item a supplementary record re-extracts
  (`p22.time_from_record`); its fate is that record's;
- `inert` (A3 Phase 2.2 integration): every event of the record carries an instruction
  inventory's class `transitional` or `reference` (tools/mt_mth_inventory.py: the provision
  changes no text of the Mt.), so the engine's gate never schedules it (`cik_ap_inv_gate`,
  Lean `nondestructive_class_inert`); an Mt. instruction whose covering records are all inert is
  `inert` too (the inventory's reading: not an amendment of the Mt.);
- `irrelevant`: provably no operation on the Mt., with the reason: the Mt.'s own substantive
  text (the base), or a carrier whose own words and lead-in act on another act and designate
  the Mt. nowhere, or one that designates no act and no Mt. in its provision, section or
  heading;
- `unaccounted`: anything else. The check fails.

**Partial instructions.** A record whose own inventory reports an obligation no record meets
(`inventory.missing`), or whose group is incomplete, is held on its own targets, but the missing
operation has no unit. These are listed (`partial`); with `--strict-partial` they are unaccounted
unless their instruction carries the guard's UNKNOWN (`mt_reconstruct_auto.py --guard-partial`).

  a3_conservation.py check --records R [--supplement S] --index I --run DIR --mode A|B --out OUT.json [--strict-partial]
  a3_conservation.py scan --index I --census CENSUS.json --out OUT.json   the independent recognition scan
  a3_conservation.py --self-test --engine AMEND_APPLY                     synthetic end-to-end controls
  a3_conservation.py --guard-tests --engine AMEND_APPLY                   the guard's limitation cases (a)-(f)

Python standard library only.
"""
import argparse
import bisect
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (docs/a3/mt-p23-cfg.md)

MT = "TV/2012/1"
HERE = os.path.dirname(os.path.abspath(__file__))
# any designation of the Mt.: its number, its title words, the usual abbreviation
BROAD = re.compile(r"2012\.\s*évi\s+I\.\s*törvény|munka\s+törvénykönyv|(?<![\w.])Mt\.(?=[\s,;:)\-–]|$)|"
                   r"(?<![\w.])Mt\.-", re.I)
OLD_MT = re.compile(r"[^.]{0,80}?1992\.\s*évi\s+XXII\.", re.I)
LETTERS = (("existence", "E"), ("content", "C"), ("structure", "S"), ("time", "T"), ("completeness", "K"))


def guard_path(p):
    rp = os.path.realpath(p)
    if "/eval/a3/mt-ledger" in rp.replace(os.sep, "/") or "/mt-ledger/" in rp.replace(os.sep, "/"):
        sys.exit(f"refused: {p} is under the reference ledger; the conservation check never reads it")
    return rp


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load_module(name):
    import importlib.util
    p = os.path.join(HERE, name + ".py")
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


st = load_module("a3_structural")
NA = load_module("a3_noact_audit")


def ov(x, y):
    return x[0] < y[1] and y[0] < x[1]


def mt_targets(r):
    out = []
    for t in r.get("targets") or []:
        s = t["from"] if isinstance(t, dict) else t
        if s.startswith(MT + " "):
            out.append(t)
    return out


def unit_label(t):
    s = t["from"] if isinstance(t, dict) else t
    s = s[len(MT) + 1:] if s.startswith(MT + " ") else s
    m = re.match(r"§ (\d+(?:/[A-Z])?)", s)
    if m:
        return m.group(1)
    m = re.match(r"[^\s:]+:(\S+)", s)
    return m.group(1) if m else None


def cites_label(text, labels):
    return any(lab and re.search(r"(?<![\w/])" + re.escape(lab) + r"\.", text) for lab in labels)


# ---- the corpus -------------------------------------------------------------------------------

class Corpus:
    """The views, the Mt. instructions (the guard's census) and the instruments that designate
    the Mt. under any form."""

    def __init__(self, index):
        self.index = guard_path(index)
        self.vdir = os.path.dirname(self.index)
        self.rows = {x["key"]: x for x in st.load_index(index)}
        self.by_file = {x["file"]: x for x in self.rows.values() if x.get("file")}
        self.mt_date = self.rows[MT]["date"]
        self._views = {}
        self.census = {}      # file -> [instruction]
        self.mentions = set()  # files designating the Mt.
        self.excluded = {}    # file -> reason (outside the population)
        self.dec_points = {}  # file -> every recognised Court point, classified
        pat = re.compile(r"2012\.\s*évi\s+I\.\s*törvény")
        for x in self.rows.values():
            f = x.get("file")
            if not f:
                continue
            p = os.path.join(self.vdir, f)
            if not os.path.exists(p):
                self.excluded[f] = "no_view"
                continue
            if x["date"] < self.mt_date:
                self.excluded[f] = "before_mt"
                continue
            raw = open(p, encoding="utf-8").read()
            if not BROAD.search(raw):
                self.excluded[f] = "no_mt_designation"
                continue
            self.mentions.add(f)
            if x["key"] == MT or not (x["key"].startswith("TV/") or "/AB/" in x["key"]) or not pat.search(raw):
                continue
            v = self.view(f)
            v.decision = x.get("kind") == "decision" or "/AB/" in x["key"]
            v.date = x["date"]
            if v.decision:
                # every recognised Court point with its class (only the feeding ones are census
                # instructions; the others are proofs of irrelevance, with their evidence)
                self.dec_points[f] = st.mt_instructions(v, MT, st.abbreviations(v), all_decisions=True)
            ins = st.mt_instructions(v, MT, st.abbreviations(v))
            for i in ins:
                i["instrument"] = x["key"]
                i["file"] = f
            if ins:
                self.census[f] = ins

    def view(self, f):
        if f not in self._views:
            v = st.View(os.path.join(self.vdir, f))
            v.abbrev = st.abbreviations(v)
            v.provs = st.provisions(v)
            self._views[f] = v
        return self._views[f]

    def char(self, f, b):
        v = self.view(f)
        return min(bisect.bisect_left(v.byte, b), len(v.text))

    def instructions_at(self, f, span):
        return [i for i in self.census.get(f, []) if ov(span, i["span"])]

    def mt_designations(self, v, a, b):
        """Designations of the Mt. in the masked text [a, b): [(start, context, generic)], not
        counting the 1992 Mt. (or any other act named by the subject words), the Mt. cited inside
        another act's title, or an "Mt." the instrument defines for another act. `generic`: the
        subject words alone, with no number ("a munka törvénykönyvében szabályozott")."""
        out, skip = [], -1
        other_mt = v.abbrev.get("Mt.") not in (None, MT)
        for m in BROAD.finditer(v.mask, a, b):
            if m.start() < skip:
                continue
            w, end, generic = m.group(0), m.end(), False
            if w.lower().startswith("munka"):
                nx = st.ACT_RE.search(v.mask, end, min(len(v.mask), end + 60))
                if nx:
                    skip = nx.end()
                    if (nx.group(1), nx.group(2)) != ("2012", "I"):
                        continue  # the subject words of another act (the 1992 Mt.)
                    end = nx.end()
                else:
                    generic = True
            if OLD_MT.match(v.mask, m.end()) and not generic:
                continue
            if not generic and not w.startswith("Mt"):
                tail = st.TITLE_TAIL_RE.match(v.mask, end)
                if tail and not re.search(r"ejezet|észe|alcím|mellékl|\(a\s+továbbiakban", tail.group(0)):
                    continue  # inside the title of the act cited after it
            if w.startswith("Mt") and other_mt:
                continue
            out.append((m.start(), v.text[max(a, m.start() - 40):end + 40], generic))
        return out

    def proof(self, f, cbeg, cend, formula=False):
        """Why a carrier or formula at [cbeg, cend) (chars) acts on no Mt. unit: (reason, detail),
        reason None when not provable (it designates the Mt.)."""
        v = self.view(f)
        key = self.by_file[f]["key"]
        if key.startswith("R/"):
            return "decree", {"why": "a decree cannot amend an act (the Mt. is an act)"}
        if "/AB/" in key:
            pts, stop = st.decision_points(v)
            if cbeg >= stop:
                return "decision_reasoning", {"why": "in the decision's reasoning, after its operative part"}
            pt = [p for p in pts if p[0] <= cbeg < p[1]]
            s, e, lab = pt[-1] if pt else (0, stop, "decision")
            rec = [i for i in self.dec_points.get(f, []) if i["provision"] == lab]
            if rec and rec[0]["decision_class"] not in st.DECISION_FEEDS:
                return "decision_" + rec[0]["decision_class"], {"provision": lab, "evidence": rec[0]["decision_evidence"],
                                                                "interpretive": rec[0]["interpretive"]}
            acts = [k for k, _, _ in st.acts_in(v, s, e, v.abbrev)]
            des = [d for d in self.mt_designations(v, s, e) if not d[2]]
            where = {"provision": lab, "item": None}
            if MT in acts or des:
                return None, dict(where, acts=sorted(set(acts)), designations=[d[1] for d in des[:3]])
            if acts:
                return "other_act", dict(where, acts=sorted(set(acts)))
            return self.noact(v, cbeg, cend, key, f, where)
        prov = [p for p in v.provs if p[0] <= cbeg < p[1]]
        heads = [m.start() for m in st.HEAD_RE.finditer(v.mask, 0, cbeg + 1) if not st.SEC_RE.match(v.mask, m.start())]
        nsec = st.SEC_RE.search(v.mask, cbeg + 1)
        nstart = [p[0] for p in v.provs if p[0] > cbeg][:1]
        block = v.mask[heads[-1]:nsec.start()].rstrip() if heads and nsec else ""
        if (heads and nsec and (not prov or heads[-1] > prov[-1][0]) and nstart and nstart[0] == nsec.start()
                and cend <= nsec.start() and block and "§" not in block and block[-1] not in ".,;:”"
                and block.count("\n") < 4):
            # a heading (a subtitle's number and words, perhaps over several lines) after the
            # last provision start: its words are no instruction ("… hatályát vesztő szabályokról")
            return "heading", {"why": "in a heading, not in a provision", "heading": v.text[heads[-1]:heads[-1] + 120]}
        if prov:
            s, e, lab = prov[-1]
        else:
            s, e, lab = max(0, cbeg - 400), min(len(v.mask), cend + 1), "window"
        its = st.items(v, s, e) if prov else []
        lead_end = its[0][0] if its else e
        item = [it for it in its if it[0] <= cbeg < it[1]]
        if item:
            a, b = item[0][0], item[0][1]
            own = [k for k, _, _ in st.acts_in(v, a, b, v.abbrev)]
            lead = [k for k, _, _ in st.acts_in(v, s, lead_end, v.abbrev)]
            acts = own or lead
            spans = [(a, b), (s, lead_end)]
        else:
            acts = [k for k, _, _ in st.acts_in(v, s, e, v.abbrev)]
            spans = [(s, e)]
        found = [d for x, y in spans for d in self.mt_designations(v, x, y)]
        des = [d for d in found if not d[2] or not acts]
        where = {"provision": lab, "item": item[0][2] if item else None}
        if [d for d in found if d[2]] and acts:
            where["generic_mentions"] = [d[1] for d in found if d[2]][:2]
        if MT in acts or des:
            return None, dict(where, acts=sorted(set(acts)), designations=[d[1] for d in des[:3]])
        if acts:
            return "other_act", dict(where, acts=sorted(set(acts)))
        # an act cited by number that the title heuristic of a3_structural.acts_in set aside (an
        # act's words run into the next subtitle's heading) - only when the Mt. is not among them
        raw = sorted({f"TV/{m.group(1)}/{st.roman(m.group(2))}" for x, y in spans for m in st.ACT_RE.finditer(v.mask, x, y)})
        if raw and MT not in raw:
            return "other_act", dict(where, acts=raw, note="cited by number (title heuristic set it aside)")
        # no act cited by number: an abbreviation designating the amended act ("A Tpt. 5. §")
        for x, y in spans:
            ab = ABBR_RE.search(v.mask, x, y)
            if ab and ab.group(1).rstrip(".") != "Mt":
                return "other_act", dict(where, acts=[], abbreviation=ab.group(1))
        # the carrier designates no unit of any act (no section, chapter, paragraph, point,
        # subtitle or annex): it cannot amend a unit of the Mt. ("… a kollektív szerződés
        # hatályát veszti")
        own = v.mask[cbeg:max(cend, cbeg + 1)]
        if not formula and not UNIT_RE.search(own) and not [d for d in self.mt_designations(v, cbeg, max(cend, cbeg + 1)) if not d[2]]:
            return "no_unit", dict(where, why="designates no unit of any act")
        # nothing designated in the provision: its section and the heading line before the
        # section must not designate the Mt. either
        secs = [m.start() for m in st.SEC_RE.finditer(v.mask, 0, cbeg + 1)]
        sec0 = secs[-1] if secs else max(0, cbeg - 2000)
        nxt = st.SEC_RE.search(v.mask, cbeg + 1)
        nh = [m.start() for m in st.HEAD_RE.finditer(v.mask, cbeg + 1) if not st.SEC_RE.match(v.mask, m.start())][:1]
        sec1 = min([nxt.start() if nxt else len(v.mask)] + nh)
        h0 = v.mask.rfind("\n", 0, max(0, sec0 - 1)) + 1
        line = v.mask[h0:sec0].strip()
        if not line or re.match(r"(?:\d+(?:/[A-Z])?\.\s*§|\(\d+[a-z]?\)|[a-z]{1,3}\))", line) or line[-1] in ".,;:”":
            h0 = sec0  # the line before the section is no heading
        if [d for d in self.mt_designations(v, h0, sec1) if not d[2]]:
            return None, dict(where, acts=[], designations=["(section or heading)"])
        return self.noact(v, cbeg, cend, key, f, where)

    def noact(self, v, cbeg, cend, key, f, where):
        """The residual population (a3_noact_audit): positive Mt. evidence (the governing subtitle
        heading names the Mt.) is never irrelevance; one of four stated rules proves irrelevance;
        anything else is relevance unresolved, a fate of its own."""
        feat = NA.features(v, cbeg, max(cend, cbeg + 1), key, set(self.census), f)
        cls, rule = NA.classify(feat)
        if cls == "mt_evidence":
            return None, dict(where, acts=[], designations=["(governing heading names the Mt.)"],
                              heading=(feat["governing_heading"] or {}).get("words"))
        if cls == "unresolved":
            return "relevance_unresolved", dict(where, governing_heading=(feat["governing_heading"] or {}).get("words"))
        return "no_act:" + rule, where


UNIT_RE = re.compile(r"§|[Ff]ejezet|bekezdés|\bpont|alcím|mellékl|\b[Rr]ész[ée]\b|szakasz")
ABBR_RE = re.compile(r"(?<![\w.])(?:A|Az|a|az)\s+([A-ZÁÉÍÓÖŐÚÜŰ][\w\-]*\.?)\s+(?:\d+(?:/[A-Z])?\.\s*§|[IVXLC]+\.\s*[Ff]ejezet|"
                     r"\d+\.\s*(?:számú\s+)?mellékl|\w+\s+[Rr]észe|\d+(?:/[A-Z])?\.\s*alcím)")


# ---- the run ----------------------------------------------------------------------------------

class Run:
    """A reconstruction run: the driver's events and manifest, the engine's states."""

    def __init__(self, d):
        self.dir = d
        self.events = [json.loads(line) for line in open(os.path.join(d, "events.jsonl"), encoding="utf-8")]
        man = os.path.join(d, "driver.json")
        self.driver = json.load(open(man)) if os.path.exists(man) else {}
        self.by_record, self.guard_by_span, self.by_id = {}, {}, {}
        for e in self.events:
            self.by_id[e["id"]] = e
            rec = (e.get("provenance") or {}).get("record")
            if rec:
                self.by_record.setdefault(rec, []).append(e)
            for b in e.get("blockers") or []:
                if b["code"] in ("completeness_unextracted", "completeness_partial"):
                    ev = b["evidence"]
                    self.guard_by_span[(ev["file"], tuple(ev["span"]))] = e
        sd = os.path.join(d, "states")
        self.dates = sorted(os.path.basename(p)[:-len(".applied.json")] for p in glob.glob(os.path.join(sd, "*.applied.json")))
        self.applied = {}
        for dt in self.dates:
            self.applied[dt] = set(json.load(open(os.path.join(sd, dt + ".applied.json"))))
        self._states = {}

    def state(self, dt):
        if dt not in self._states:
            units = {}
            for line in open(os.path.join(self.dir, "states", dt + ".jsonl"), encoding="utf-8"):
                u = json.loads(line)
                units[u["address"]] = u
            self._states[dt] = units
        return self._states[dt]

    @staticmethod
    def addresses(e):
        out = []
        for t in e.get("targets") or ([e["target"]] if "target" in e else []):
            if t is None:
                out.append("")
            elif isinstance(t, dict):
                out += [t["from"], t["to"]]
            else:
                out.append(t)
        # the engine's own spelling of container kinds ("alcim:5" -> "alcím:5")
        return [re.sub(r"^alcim:", "alcím:", re.sub(r"^resz:", "rész:", a)) for a in out] or [""]

    @staticmethod
    def parent(a):
        if not a:
            return None
        if a.startswith("§ "):
            parts = a.split(" ")
            return " ".join(parts[:-1]) if len(parts) > 2 else ""
        return ""

    def fate(self, e):
        """The engine's fate of one event: (fate, detail)."""
        inv = e.get("inventory") or {}
        if inv.get("class") in INERT_CLASSES:
            return "inert", {"inventory": inv["class"], "provision": inv.get("provision")}
        eff = e.get("effective") or e.get("promulgated")
        later = [d for d in self.dates if eff and d >= eff]
        if eff is None:
            later = list(self.dates)
        if any(e["id"] in self.applied[d] for d in later):
            return "applied", {}
        if not later:
            return ("scheduled" if e.get("certain") else "held"), {"after_grid": eff}
        d0 = later[0]
        units = self.state(d0)
        typed, where = set(), []
        for a in self.addresses(e):
            u, x = None, a
            while x is not None:
                u = units.get(x)
                if u is not None:
                    break
                x = self.parent(x)
            if u is None:
                return "unaccounted", {"why": "target not in the state", "date": d0, "address": a}
            if u.get("determined"):
                return "unaccounted", {"why": "not applied and its unit determined", "date": d0, "address": u["address"]}
            stt = u.get("status") or {}
            for k, letter in LETTERS:
                if stt.get(k, "known") != "known":
                    typed.add(letter)
            where.append(u["address"])
        return "held", {"date": d0, "units": where, "typed": "".join(l for _, l in LETTERS if l in typed)}


INERT_CLASSES = ("transitional", "reference")


def inert_self_test():
    """an inventory-inert event is accounted (`inert`), whatever the state of its unit; an
    event without that class on a determined unit stays unaccounted"""
    r = Run.__new__(Run)
    r.dates = ["2012-07-01"]
    r.applied = {"2012-07-01": set()}
    st = {"§ 276 (2)": {"address": "§ 276 (2)", "determined": True}}
    r.state = lambda d: st
    e = {"id": "x", "op": "REPEAL", "target": "§ 276 (2)", "effective": "2012-07-01", "certain": False,
         "inventory": {"class": "transitional", "provision": "15 (1)"}}
    ok = r.fate(e)[0] == "inert"
    e2 = dict(e, inventory={"class": "amendment"})
    ok &= r.fate(e2)[0] == "unaccounted"
    e3 = {k: v for k, v in e.items() if k != "inventory"}
    ok &= r.fate(e3)[0] == "unaccounted"
    return ok


# ---- the check --------------------------------------------------------------------------------

def check(records, supplement, corpus, run, strict_partial=False):
    """The accounting: (rows, instruments, summary). Every row has stage, class, fate."""
    rows, partial = [], []
    excluded = {}
    sup = []
    if supplement:
        for line in open(supplement, encoding="utf-8"):
            r = json.loads(line)
            if "ids" in r:
                sup.append(r)
    resolved = {(r.get("p22") or {}).get("time_from_record"): r for r in sup if (r.get("p22") or {}).get("time_from_record")}

    def event_fates(r):
        evs = run.by_record.get(r["ids"]["record"], [])
        if not evs:
            return "unaccounted", {"why": "dropped by the driver: no event"}, []
        fs = [(e["id"], *run.fate(e)) for e in evs]
        if any(f == "unaccounted" for _, f, _ in fs):
            return "unaccounted", {"why": "dropped at reconstruction", "events": fs}, fs
        if all(f == "inert" for _, f, _ in fs):
            return "inert", {"events": [(i, f, d) for i, f, d in fs]}, fs
        if all(f in ("applied", "scheduled") for _, f, _ in fs):
            return "applied", {"events": [(i, f) for i, f, _ in fs]}, fs
        typed = "".join(sorted({c for _, f, d in fs if f == "held" for c in d.get("typed", "")},
                               key="ECSTK".index))
        return "held", {"events": [(i, f) for i, f, _ in fs], "typed": typed,
                        "blockers": sorted({b["code"] for e in evs for b in e.get("blockers") or []})}, fs

    def guarded(f, ins):
        for i in ins:
            g = run.guard_by_span.get((f, tuple(i["span"])))
            if g is not None:
                fate, det = run.fate(g)
                return g["id"], fate, det
        return None, None, None

    def note_partial(r, cls):
        inv = r.get("inventory") or {}
        if inv.get("missing") or r.get("group_incomplete"):
            ins = corpus.instructions_at(r["file"], r.get("carrier_span") or r["ids"]["span"])
            gid, gf, _ = guarded(r["file"], ins)
            p = {"record": r["ids"]["record"], "instrument": r["instrument"], "carrier": r.get("carrier"),
                 "class": cls, "inventory": inv, "group_incomplete": r.get("group_incomplete"),
                 "guard": gid, "guard_fate": gf}
            partial.append(p)
            return p
        return None

    def record_row(r, src):
        f = r.get("file")
        span = r.get("carrier_span") or r["ids"]["span"]
        row = {"stage": "extraction", "source": src, "record": r["ids"]["record"], "instrument": r.get("instrument"),
               "file": f, "carrier": r.get("carrier"), "operation": r.get("operation"),
               "level": r["qualification"]["level"], "refusal": r.get("refusal")}
        if r.get("instrument") == MT:
            row.update({"class": "own", "fate": "irrelevant",
                        "reason": "the Mt.'s own substantive provision (read as the base, never as an amendment)"})
            return row
        ts = mt_targets(r)
        if ts:
            row["class"] = "supplement" if src == "supplement" else "mt_target"
            row["targets"] = ts
            fate, det, _ = event_fates(r)
            row.update(stage="reconstruction" if fate != "unaccounted" else row["stage"], fate=fate, detail=det)
            p = note_partial(r, row["class"])
            if p:
                row["partial"] = True
                if strict_partial and not (p["guard"] and p["guard_fate"] == "held"):
                    row.update(fate="unaccounted", detail=dict(det, why="partial instruction without the guard"))
            return row
        if f not in corpus.mentions:
            excluded[corpus.excluded.get(f, "no_view")] = excluded.get(corpus.excluded.get(f, "no_view"), 0) + 1
            return None
        ins = corpus.instructions_at(f, span)
        if ins:
            row["class"] = "in_instruction"
            row["instructions"] = [(i["provision"], i["item"]) for i in ins]
            row["targets"] = r.get("targets")
            s = resolved.get(r["ids"]["record"])
            if s is not None:
                fate, det, _ = event_fates(s)
                row.update(stage="reconstruction", fate="superseded" if fate != "unaccounted" else "unaccounted",
                           detail={"by": s["ids"]["record"], "fate": fate, **det})
                return row
            gid, gf, gdet = guarded(f, ins)
            if gid and gf == "held":
                row.update(stage="reconstruction", fate="refused_guarded", detail={"guard": gid, **gdet})
            else:
                row.update(fate="unaccounted", detail={"why": "no event and no guard on its instruction",
                                                       "guard": gid, "guard_fate": gf})
            return row
        reason, det = corpus.proof(f, corpus.char(f, span[0]), corpus.char(f, span[1]))
        row["class"] = "outside"
        if reason == "relevance_unresolved":
            row.update(fate="relevance_unresolved", reason="no_act", detail=det)
        elif reason:
            row.update(fate="irrelevant", reason=reason, detail=det)
        else:
            row.update(fate="unaccounted", detail=dict(det, why="carrier designates the Mt. but no instruction was recognised"))
        return row

    for line in open(records, encoding="utf-8"):
        if '"ids"' not in line and '"uncovered_formula"' not in line:
            continue
        r = json.loads(line)
        if "ids" in r:
            row = record_row(r, "records")
            if row:
                rows.append(row)
            continue
        f = r.get("file")
        if r.get("instrument") == MT or f not in corpus.mentions:
            if f not in corpus.mentions:
                k = corpus.excluded.get(f, "no_view")
                excluded[k] = excluded.get(k, 0) + 1
            if r.get("instrument") == MT:
                rows.append({"stage": "extraction", "source": "records", "class": "own", "fate": "irrelevant",
                             "formula": r["uncovered_formula"], "instrument": MT, "file": f,
                             "reason": "a formula word in the Mt.'s own text"})
            continue
        pos = r["uncovered_formula"]["pos"]
        row = {"stage": "extraction", "source": "records", "formula": r["uncovered_formula"],
               "instrument": r.get("instrument"), "file": f}
        ins = corpus.instructions_at(f, [pos, pos + 1])
        if ins:
            row["class"] = "formula_in_instruction"
            row["instructions"] = [(i["provision"], i["item"]) for i in ins]
            e = run.by_id.get(f'uncovered:{r["instrument"]}:{r["uncovered_formula"]["issue_pos"]}')
            gid, gf, gdet = guarded(f, ins)
            if e is not None:
                fate, det = run.fate(e)
                row.update(stage="reconstruction", fate="held" if fate == "held" else "unaccounted", detail=det)
            elif gid and gf == "held":
                row.update(stage="reconstruction", fate="refused_guarded", detail={"guard": gid, **gdet})
            else:
                row.update(fate="unaccounted", detail={"why": "formula inside an Mt. instruction with no event or guard"})
        else:
            c = corpus.char(f, pos)
            reason, det = corpus.proof(f, c, c + 1, formula=True)
            row["class"] = "outside"
            if reason == "relevance_unresolved":
                row.update(fate="relevance_unresolved", reason="no_act", detail=det)
            elif reason:
                row.update(fate="irrelevant", reason=reason, detail=det)
            else:
                row.update(fate="unaccounted", detail=dict(det, why="formula where the Mt. is designated, no instruction recognised"))
        rows.append(row)
    for r in sup:
        row = record_row(r, "supplement")
        if row:
            rows.append(row)
    # the instructions
    srecs = {}
    for r in sup:
        srecs.setdefault(r["file"], []).append(r)
    cov_by_file = {}
    for row in rows:
        if row.get("class") in ("mt_target", "supplement") and row.get("fate") != "unaccounted":
            cov_by_file.setdefault(row["file"], []).append(row)
    spans = {}
    for line in open(records, encoding="utf-8"):
        if '"TV/2012/1 ' not in line:
            continue
        r = json.loads(line)
        if "ids" in r and mt_targets(r):
            spans[r["ids"]["record"]] = (r.get("carrier_span") or r["ids"]["span"], mt_targets(r))
    for r in sup:
        spans[r["ids"]["record"]] = (r.get("carrier_span") or r["ids"]["span"], mt_targets(r))
    insrows = []
    for f, inss in sorted(corpus.census.items()):
        v = corpus.view(f)
        for i in inss:
            cov = []
            for row in cov_by_file.get(f, []):
                sp, ts = spans.get(row["record"], (None, []))
                if sp is None or not ov(sp, i["span"]):
                    continue
                hit = [j for j in inss if ov(sp, j["span"])]
                if len(hit) > 1 and not cites_label(v.text[i["chars"][0]:i["chars"][1]], [unit_label(t) for t in ts]):
                    continue
                cov.append(row["record"])
            g = run.guard_by_span.get((f, tuple(i["span"])))
            gf = run.fate(g)[0] if g else None
            out = {"stage": "instruction", "class": "instruction", "instrument": i["instrument"], "file": f,
                   "provision": i["provision"], "item": i["item"], "span": i["span"], "covered": cov,
                   "guard": g["id"] if g else None}
            fates = {r["record"]: r["fate"] for r in cov_by_file.get(f, [])}
            if g and gf == "held":
                out["fate"] = "guarded"
            elif cov and all(fates.get(x) == "inert" for x in cov):
                out["fate"] = "inert"
                out["detail"] = {"why": "every covering record is inert by the instruction inventory"}
            elif cov:
                out["fate"] = "covered"
            else:
                out["fate"] = "unaccounted"
                out["detail"] = {"why": "no record covers it and no guard", "guard_fate": gf}
            insrows.append(out)
    return rows, insrows, partial, excluded


def summarise(rows, insrows, partial, excluded):
    tab = {}
    for r in rows + insrows:
        k = f'{r["class"]}|{r.get("stage")}|{r["fate"]}'
        tab[k] = tab.get(k, 0) + 1
    irr = {}
    for r in rows:
        if r["fate"] == "irrelevant":
            k = f'{r["class"]}|{r.get("reason", "")[:60]}'
            irr[k] = irr.get(k, 0) + 1
    return {"by_class_stage_fate": dict(sorted(tab.items())), "irrelevant_by_reason": dict(sorted(irr.items())),
            "outside_population": excluded, "partial_records": len(partial),
            "relevance_unresolved": sum(1 for r in rows if r["fate"] == "relevance_unresolved"),
            "unaccounted": sum(1 for r in rows + insrows if r["fate"] == "unaccounted")}


def cmd_check(a):
    rec = guard_path(a.records)
    h0 = sha(rec)
    s0 = sha(guard_path(a.supplement)) if a.supplement else None
    corpus = Corpus(a.index)
    a3_engine_config.guard_runs("a3_conservation", a.run)
    run = Run(a.run)
    rows, insrows, partial, excluded = check(rec, a.supplement, corpus, run, a.strict_partial)
    if sha(rec) != h0 or (a.supplement and sha(a.supplement) != s0):
        sys.exit("conservation: a frozen records file changed while it was read")
    summ = summarise(rows, insrows, partial, excluded)
    out = {"version": "cik-a3-p22-conservation/1", "mode": a.mode, "strict_partial": a.strict_partial,
           "inputs": {"records": {"path": rec, "sha256": h0},
                      **({"supplement": {"path": os.path.realpath(a.supplement), "sha256": s0}} if a.supplement else {}),
                      "index": {"path": corpus.index, "sha256": sha(corpus.index)},
                      "events": {"path": os.path.join(os.path.realpath(a.run), "events.jsonl"),
                                 "sha256": sha(os.path.join(a.run, "events.jsonl"))},
                      "tool": {"path": os.path.abspath(__file__), "sha256": sha(os.path.abspath(__file__))}},
           "summary": summ, "partial": partial,
           "unaccounted": [r for r in rows + insrows if r["fate"] == "unaccounted"],
           "relevance_unresolved": [r for r in rows if r["fate"] == "relevance_unresolved"],
           "irrelevant": [r for r in rows if r["fate"] == "irrelevant"],
           "rows": [r for r in rows if r["fate"] not in ("irrelevant", "relevance_unresolved")], "instructions": insrows}
    json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps({"mode": a.mode, "run": a.run, "unaccounted": summ["unaccounted"],
                      "relevance_unresolved": summ["relevance_unresolved"],
                      "table": summ["by_class_stage_fate"]}, ensure_ascii=False))
    return 1 if summ["unaccounted"] else 0


# ---- the recognition scan -----------------------------------------------------------------------

def cmd_scan(a):
    """Independent estimate of what the recognition step misses: every provision of an act,
    decision or decree (promulgated on or after the Mt.) with an amending formula and a
    designation of the Mt. under any form outside quoted payloads, not inside a provision the
    census recognised. Each hit is classified; the rest is listed for reading."""
    corpus = Corpus(a.index)
    cen = json.load(open(guard_path(a.census)))
    rec = {}
    for i in cen["instructions"]:
        rec.setdefault(i["file"], []).append(i["chars"])
    hits, stats = [], {}
    for f in sorted(corpus.mentions):
        x = corpus.by_file[f]
        if x["key"] == MT:
            continue
        kind = "act" if x["key"].startswith("TV/") else "decision" if "/AB/" in x["key"] else "other"
        v = corpus.view(f)
        decision = kind == "decision"
        # a decision: its operative part only, with a broader set of operative words than the
        # census reads ("alaptörvény-ellenes volt", "nem alkalmazható")
        provs = v.provs if not decision else st.decision_points(v)[0]
        for s, e, lab in provs:
            seg = v.mask[s:e]
            if not (DEC_BROAD if decision else st.FORMULA_RE).search(seg):
                continue
            # a recognised instruction in this provision: its lead-in designation is recognised
            inprov = any(s <= c0 < e for c0, _ in rec.get(f, []))
            kept = {d[0]: d for d in corpus.mt_designations(v, s, e)}
            for m in BROAD.finditer(v.mask, s, e):
                p = m.start()
                inside = any(c0 <= p < c1 for c0, c1 in rec.get(f, []))
                seg_words = v.mask[s:e]
                if inside:
                    k = "recognised"
                elif decision and lab == "decision:0":
                    k = "decision_title_and_preamble"
                elif decision and re.search(r"elutasítja|visszautasítja", seg_words) and not re.search(r"megsemmisíti\b", seg_words):
                    k = "decision_rejects_petition"
                elif decision and re.search(r"mulasztás", seg_words):
                    k = "decision_legislative_omission (no text change)"
                elif decision and re.search(r"nem\s+alkalmazható", seg_words) and not re.search(r"megsemmisíti\b", seg_words):
                    k = "decision_unconstitutional_or_non_application_without_annulment"
                elif p not in kept and OLD_MT.match(v.mask, m.end()):
                    k = "old_mt_1992"
                elif m.group(0).startswith("Mt") and v.abbrev.get("Mt.") not in (None, MT):
                    k = "abbreviation_of_another_act"
                elif p not in kept:
                    k = "inside_another_acts_title_or_other_act"
                elif kept[p][2]:
                    k = "generic_subject_words (no number)"
                elif inprov:
                    k = "lead_in_of_recognised_instruction"
                elif kind == "other":
                    k = "decree_or_other (cannot amend an act)"
                else:
                    k = "review"
                stats[f"{kind}|{k}"] = stats.get(f"{kind}|{k}", 0) + 1
                if k not in ("recognised", "lead_in_of_recognised_instruction"):
                    hits.append({"instrument": x["key"], "file": f, "kind": kind, "class": k, "provision": lab,
                                 "words": m.group(0), "context": v.text[max(s, p - 160):p + 160]})
    out = {"version": "cik-a3-p22-recognition-scan/1", "census": {"path": os.path.realpath(a.census), "sha256": sha(a.census)},
           "instruments_designating_mt": len(corpus.mentions), "excluded": _count(corpus.excluded.values()),
           "no_file_rows": sum(1 for x in corpus.rows.values() if not x.get("file")),
           "stats": dict(sorted(stats.items())), "hits": hits}
    json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out["stats"], ensure_ascii=False))


DEC_BROAD = re.compile(r"alaptörvény-ellenes|megsemmisít|hatályát\s+veszti|nem\s+lép\s+hatályba|marad\s+hatályban|"
                       r"nem\s+alkalmazható", re.I)


def _count(xs):
    out = {}
    for x in xs:
        out[x] = out.get(x, 0) + 1
    return out


# ---- synthetic controls ---------------------------------------------------------------------------

MT_TITLE = "a munka törvénykönyvéről szóló 2012. évi I. törvény"
BASE = ("I. FEJEZET\nÁLTALÁNOS RENDELKEZÉSEK\n1. Cím\n1. §\t\t(1) Első bekezdés.\n(2) Második bekezdés.\n"
        "2. §\t\tMásodik szakasz.\n3. §\t\tHarmadik szakasz.\nII. FEJEZET\nZÁRÓ RENDELKEZÉSEK\n"
        "4. §\t\tE törvény 2012. július 1. napján lép hatályba.\n5. §\t\tÖtödik szakasz.\n6. §\t\tHatodik szakasz.\n")
DATES = ["2012-07-01", "2013-02-01", "2013-06-01", "2014-01-01", "2014-02-01", "2014-06-01"]


class Synth:
    """A synthetic corpus: the views index, the Mt. view, instrument views and records."""

    def __init__(self, root):
        self.root = root
        self.vdir = os.path.join(root, "views")
        os.makedirs(os.path.join(self.vdir, "2012-002"))
        self.index = [{"key": MT, "kind": "act", "date": "2012-01-06", "file": "2012-002/01.txt"}]
        self.write("2012-002/01.txt", "4. § E törvény 2012. július 1. napján lép hatályba.\n")
        self.records = []
        self.supplement = []

    def write(self, f, text):
        p = os.path.join(self.vdir, f)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        return text

    def instrument(self, key, date, f, text, kind="act"):
        self.index.append({"key": key, "kind": kind, "date": date, "file": f})
        self.text = {} if not hasattr(self, "text") else self.text
        self.text[f] = self.write(f, text)

    def span(self, f, words, end_words=None):
        t = self.text[f]
        a = t.index(words)
        b = t.index(end_words, a) + len(end_words) if end_words else a + len(words)
        return [len(t[:a].encode("utf-8")), len(t[:b].encode("utf-8"))]

    def record(self, key, f, span, op, targets, level="qualified_for_application", date="2013-02-01",
               refusal=None, rid=None, supplement=False, **extra):
        rid = rid or hashlib.sha256(json.dumps([f, span, op, targets]).encode()).hexdigest()
        r = {"ids": {"record": rid, "span": span, "member": 0, "group": 0, "text": "0"},
             "qualification": {"level": level, "reasons": 0, "all": 0}, "operation": op,
             "targets": targets, "carrier_span": span, "issue_span": span, "instruction": len(self.records),
             "file": f, "instrument": key, "carrier": key, "commences": {"date": date, "kind": "absolute"} if date else
             {"unresolved": "conditional", "kind": "conditional"}, "old_text": None, "new_text": extra.pop("new_text", None),
             "sentences": None, "refusal": refusal or [], "verify": None, "acceptance": "accepted",
             "opening": None, "closing": None, **extra}
        (self.supplement if supplement else self.records).append(r)
        return rid

    def formula(self, key, f, pos):
        self.records.append({"uncovered_formula": {"pos": pos, "issue_pos": pos}, "instrument": key, "file": f})

    def flush(self):
        with open(os.path.join(self.vdir, "index.jsonl"), "w", encoding="utf-8", newline="") as fh:
            for x in self.index:
                fh.write(json.dumps(x, ensure_ascii=False) + "\n")
        for name, rs in (("records.jsonl", self.records), ("supplement.jsonl", self.supplement)):
            with open(os.path.join(self.root, name), "w", encoding="utf-8", newline="") as fh:
                for r in rs:
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    def run(self, engine, name, flags):
        """The driver and the engine on the synthetic corpus: a run directory."""
        self.flush()
        d = os.path.join(self.root, name)
        os.makedirs(os.path.join(d, "states"))
        base = os.path.join(self.root, "base.txt")
        if not os.path.exists(base):
            with open(base, "w", encoding="utf-8", newline="") as fh:
                fh.write(BASE)
            with open(os.path.join(self.root, "dates.txt"), "w", encoding="utf-8", newline="") as fh:
                fh.write("\n".join(DATES) + "\n")
        bj = os.path.join(d, "base.json")
        with open(bj, "w", encoding="utf-8") as fh:
            subprocess.run([engine, "--split", base], stdout=fh, check=True)
        sup = ["--supplement", os.path.join(self.root, "supplement.jsonl")] if self.supplement and "--supplement" in flags else []
        cmd = [sys.executable, "-I", os.path.join(HERE, "mt_reconstruct_auto.py"), "--records",
               os.path.join(self.root, "records.jsonl"), "--index", os.path.join(self.vdir, "index.jsonl"),
               "--mt-view", os.path.join(self.vdir, "2012-002/01.txt"), "--out", os.path.join(d, "events.jsonl"),
               "--manifest", os.path.join(d, "driver.json"), "--types", "typed"] + sup + \
              [x for x in flags if x != "--supplement"]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
        subprocess.run([engine, "--base", bj, "--events", os.path.join(d, "events.jsonl"), "--out",
                        os.path.join(d, "states"), "--dates", os.path.join(self.root, "dates.txt")],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return d

    def check(self, d, strict=False):
        corpus = Corpus(os.path.join(self.vdir, "index.jsonl"))
        sup = os.path.join(self.root, "supplement.jsonl") if self.supplement else None
        rows, insrows, partial, excluded = check(os.path.join(self.root, "records.jsonl"), sup, corpus, Run(d), strict)
        return rows, insrows, partial, excluded


def build_synthetic(root):
    s = Synth(root)
    f = "2013-001/01.txt"
    s.instrument("TV/2013/1", "2013-01-10", f,
                 f"1. §\t\tA {MT_TITLE[2:]} (a továbbiakban: Mt.) 1. § (1) bekezdése helyébe a következő rendelkezés lép:\n"
                 "„(1) Új első bekezdés.”\n"
                 "2. §\t\tAz Mt. 2. §-a hatályát veszti.\n"
                 "3. §\t\tHatályát veszti az Mt.\na) 3. §-a,\nb) II. Fejezete.\n"
                 "4. §\t\tA polgári törvénykönyvről szóló 2013. évi V. törvény 5. §-a hatályát veszti.\n"
                 "5. §\t\tAz Mt. 5. §-a helyébe a következő rendelkezés lép, és a 6. §-a hatályát veszti.\n"
                 "6. §\t\tE törvény 2013. február 1-jén lép hatályba.\n")
    s.instrument("TV/2013/2", "2013-01-20", "2013-002/01.txt",
                 "1. §\t\tA vízgazdálkodásról szóló 1995. évi LVII. törvény 2. §-a hatályát veszti.\n")
    return s, f


def self_test(engine):
    ok = True

    def expect(cond, what):
        nonlocal ok
        if not cond:
            ok = False
            print(f"a3_conservation self-test FAILED: {what}")

    expect(inert_self_test(), "an inventory-inert event is accounted, any other hold on a determined unit is not")

    def fates(rows, insrows):
        return {(r["class"], r.get("carrier") or (r.get("provision"), r.get("item")) or ""): r["fate"]
                for r in rows + insrows}

    with tempfile.TemporaryDirectory() as root:
        s, f = build_synthetic(root)
        r1 = s.record("TV/2013/1", f, s.span(f, "1. §", "”\n"), "REENACT", [f"{MT} § 1 (1)"],
                      new_text="(1) Új első bekezdés.\n", carrier="TV/2013/1 § 1")
        s.record("TV/2013/1", f, s.span(f, "a) 3. §-a,"), "REPEAL", [f"{MT} § 3"], carrier="TV/2013/1 § 3 a)")
        refused = s.record("TV/2013/1", f, s.span(f, "b) II. Fejezete."), "REPEAL", [], level="refused",
                           refusal=["no_target"], carrier="TV/2013/1 § 3 b)")
        s.record("TV/2013/1", f, s.span(f, "4. §", "veszti.\n"), "REPEAL", ["TV/2013/5 § 5"], carrier="TV/2013/1 § 4")
        s.record("TV/2013/1", f, s.span(f, "5. §\t\tAz Mt. 5.", "veszti.\n"), "REENACT", [f"{MT} § 5"],
                 new_text="5. § Új ötödik.\n", carrier="TV/2013/1 § 5")
        s.record("TV/2013/1", f, s.span(f, "5. §\t\tAz Mt. 5.", "veszti.\n"), "REPEAL", [], level="refused",
                 refusal=["no_target"], carrier="TV/2013/1 § 5 (second)")
        s.record("TV/2013/2", "2013-002/01.txt", [0, 60], "REPEAL", ["TV/1995/57 § 2"], carrier="TV/2013/2 § 1")
        # a formula word outside the Mt.'s run of carriers (an open item of the driver)
        s.formula("TV/2013/1", f, s.span(f, "6. §\t\tE törvény")[0] + 30)
        # 1. no guard: the uncovered § 2, the refused chapter item and the partial § 5 vanish
        d = s.run(engine, "plain", [])
        rows, insrows, partial, _ = s.check(d)
        fa = fates(rows, insrows)
        un = sorted(str(k) for k, v in fa.items() if v == "unaccounted")
        expect(fa[("mt_target", "TV/2013/1 § 1")] == "applied", "the re-enactment is applied")
        expect(fa[("in_instruction", "TV/2013/1 § 3 b)")] == "unaccounted", "without the guard the refused item is unaccounted")
        expect(fa[("in_instruction", "TV/2013/1 § 5 (second)")] == "unaccounted", "the partial instruction's refused record is unaccounted")
        expect(fa[("instruction", ("s:2", None))] == "unaccounted", "without the guard the instruction with no record is unaccounted")
        expect(fa[("outside", "TV/2013/1 § 4")] == "irrelevant", "a repeal of another act is irrelevant")
        expect(("outside", "TV/2013/2 § 1") not in fa, "an instrument that never designates the Mt. is outside the population")
        irr = [r for r in rows if r["fate"] == "irrelevant" and r["class"] == "outside"]
        expect([r["reason"] for r in irr] == ["other_act"], f"one irrelevant row: {irr}")
        # the own commencement clause of an instrument with Mt. instructions: relevance unresolved,
        # a fate of its own (it may time the Mt. amendments), not a failure
        expect([r["fate"] for r in rows if r.get("formula")] == ["relevance_unresolved"], "own clause: relevance unresolved")
        expect(len(un) == 4, f"four unaccounted without the guard: {un}")
        # 2. the guard: every one accounted (the refused records guarded, the instruction guarded)
        d = s.run(engine, "guard", ["--guard"])
        rows, insrows, partial, _ = s.check(d)
        fa = fates(rows, insrows)
        expect(not [k for k, v in fa.items() if v == "unaccounted"], f"the guard accounts for everything: {fa}")
        expect(fa[("in_instruction", "TV/2013/1 § 3 b)")] == "refused_guarded", "the refused item is guarded")
        expect(fa[("in_instruction", "TV/2013/1 § 5 (second)")] == "refused_guarded", "the partial instruction is guarded")
        expect(fa[("instruction", ("s:2", None))] == "guarded", "the instruction with no record is guarded")
        expect(fa[("mt_target", "TV/2013/1 § 1")] in ("applied", "held"), "the re-enactment has a fate under the guard")
        # 3. a supplementary record re-extracting the refused item supersedes it
        s.record("TV/2013/1", f, s.span(f, "b) II. Fejezete."), "REPEAL", [f"{MT} fejezet:II"], supplement=True,
                 acceptance="p22_structural", p22={"time_from_record": refused}, carrier="TV/2013/1 § 3 b) (p22)")
        d = s.run(engine, "prime", ["--supplement", "--guard"])
        rows, insrows, partial, _ = s.check(d)
        fa = fates(rows, insrows)
        expect(fa[("in_instruction", "TV/2013/1 § 3 b)")] == "superseded", "the supplement supersedes the refused item")
        expect(fa[("supplement", "TV/2013/1 § 3 b) (p22)")] in ("held", "applied"), "the supplementary record has a fate")
        expect(not [k for k, v in fa.items() if v == "unaccounted"], f"prime: everything accounted: {fa}")
        # 4. a held event whose unit the engine reports determined is unaccounted (a silent hold)
        run = Run(d)
        e = dict(run.by_record[r1][0], id="synthetic-held", certain=False)
        run.by_id[e["id"]] = e
        st0 = run.state(run.dates[1])
        for a in list(st0):
            st0[a] = dict(st0[a], determined=True)
        expect(run.fate(e)[0] == "unaccounted", "a held event on a determined unit is unaccounted")
        # 5. partial records: strict mode without the guard's partial rule
        s.records[0]["inventory"] = {"missing": 1, "obligations": 2, "result": 3, "surplus": 0, "why": 0}
        d = s.run(engine, "strict", ["--supplement", "--guard"])
        rows, insrows, partial, _ = s.check(d, strict=True)
        expect(len(partial) == 1 and [r for r in rows if r.get("partial")][0]["fate"] == "unaccounted",
               "strict: a partial record without the guard is unaccounted")
        d = s.run(engine, "strict-guard", ["--supplement", "--guard", "--guard-partial"])
        rows, insrows, partial, _ = s.check(d, strict=True)
        expect(len(partial) == 1 and partial[0]["guard"] and [r for r in rows if r.get("partial")][0]["fate"] != "unaccounted",
               "strict: with --guard-partial the partial instruction is guarded")
    if not ok:
        sys.exit(1)
    print("a3_conservation self-test: passed (no guard, guard, supplement, silent hold, partial strict)")


def guard_tests(engine):
    """The completeness guard's limitation cases (a)-(f) on synthetic inputs: for each, whether
    the guard catches it and the uncertainty that results. A case the guard does not catch is
    asserted as not caught: a known silent risk, pinned so a change is noticed."""
    res = {}
    with tempfile.TemporaryDirectory() as root:
        s = Synth(root)
        F = "2014-001/01.txt"
        s.instrument("TV/2014/1", "2014-01-05", F,
                     f"1. §\t\tA {MT_TITLE[2:]} (a továbbiakban: Mt.) 2. §-a hatályát veszti.\n"            # (a)
                     "2. §\t\tAz Mt. 3. §-a hatályát veszti.\n"                                              # (b)
                     "3. §\t\tAz Mt. 5. §-a helyébe a következő rendelkezés lép, és a 6. §-a hatályát veszti.\n"  # (c)
                     "4. §\t\tAz Mt. 1. § (2) bekezdése hatályát veszti.\n"                                  # (d1)
                     "5. §\t\tAz Mt. 6. §-a hatályát veszti.\n"                                              # (d2)
                     "6. §\t\tAz Mt. 1. § (1) bekezdése hatályát veszti.\n"                                  # (f)
                     "7. §\t\tE törvény 2014. február 1-jén lép hatályba.\n")
        s.instrument("TV/2014/2", "2014-01-06", "2014-002/01.txt",
                     "1. §\t\tA munka törvénykönyvéről szóló törvény 3. §-a hatályát veszti.\n"             # (e1)
                     "2. §\t\tAz Mt. 5. §-a hatályát veszti.\n")                                             # (e2)
        s.instrument("TV/2014/3", "2014-01-07", "2014-003/01.txt",
                     "1. §\t\tA közalkalmazottak jogállásáról szóló 1992. évi XXXIII. törvény 25. §-ában az „Mt. 2. §” "
                     "szövegrész helyébe az „Mt. 3. §” szöveg lép.\n")                                       # (e3)
        T = s.text[F]
        sp = lambda w, e="\n": s.span(F, w, e)
        s.record("TV/2014/1", F, sp("2. §\t\tAz Mt. 3."), "REPEAL", [], level="refused", refusal=["no_target"],
                 date="2014-02-01", carrier="(b)")
        s.record("TV/2014/1", F, sp("3. §\t\tAz Mt. 5."), "REENACT", [f"{MT} § 5"], date="2014-02-01",
                 new_text="5. § Új.\n", carrier="(c) extracted")
        s.record("TV/2014/1", F, sp("4. §\t\tAz Mt. 1."), "REPEAL", ["TV/2011/1 § 1 (2)"], date="2014-02-01", carrier="(d1)")
        s.record("TV/2014/1", F, sp("5. §\t\tAz Mt. 6."), "REPEAL", [f"{MT} § 2"], date="2014-02-01", carrier="(d2)")
        s.record("TV/2014/1", F, sp("6. §\t\tAz Mt. 1. § (1)"), "REPEAL", [f"{MT} § 1 (1)"], date=None,
                 level="structurally_verified", carrier="(f)")
        s.flush()
        d = s.run(engine, "guard", ["--guard"])
        man = json.load(open(os.path.join(d, "driver.json")))
        census = {(r["instrument"], r["provision"]): r for r in man["guard"]["census"]}
        evs = {e["id"]: e for e in (json.loads(x) for x in open(os.path.join(d, "events.jsonl"), encoding="utf-8"))}
        guard_ev = {e["blockers"][0]["evidence"]["provision"]: e for e in evs.values()
                    if e["blockers"] and e["blockers"][0]["code"].startswith("completeness")}
        run = Run(d)

        def caught(prov):
            e = guard_ev.get(prov)
            if not e:
                return None
            fate, det = run.fate(e)
            return {"event": e["id"], "code": e["blockers"][0]["code"], "effective": e["effective"],
                    "engine": fate, "typed": det.get("typed")}

        res["a_no_records"] = caught("s:1")
        res["b_refused_target"] = caught("s:2")
        res["c_partial_unflagged"] = caught("s:3")
        res["d1_bound_to_another_act"] = caught("s:4")
        res["d2_wrong_mt_unit"] = caught("s:5")
        res["e1_title_without_number"] = ("TV/2014/2", "s:1") in census
        res["e2_undefined_abbreviation"] = ("TV/2014/2", "s:2") in census
        res["e3_mt_named_in_another_acts_payload"] = ("TV/2014/3", "s:1") in census
        fe = [e for e in evs.values() if (e.get("provenance") or {}).get("carrier") == "(f)"]
        res["f_unresolved_time_record"] = {"certain": fe[0]["certain"], "effective": fe[0]["effective"],
                                           "engine": run.fate(fe[0])[0], "typed": run.fate(fe[0])[1].get("typed")} if fe else None
        # (c) flagged: the pipeline's inventory reports the missing obligation
        s.records[1]["inventory"] = {"missing": 1, "obligations": 2, "result": 3, "surplus": 0, "why": 0}
        d2 = s.run(engine, "guard-partial", ["--guard", "--guard-partial"])
        evs2 = [json.loads(x) for x in open(os.path.join(d2, "events.jsonl"), encoding="utf-8")]
        res["c_partial_flagged_with_guard_partial"] = any(
            e["blockers"] and e["blockers"][0]["code"] == "completeness_partial" and
            e["blockers"][0]["evidence"]["provision"] == "s:3" for e in evs2)
    want = {
        "a_no_records": lambda v: v and v["code"] == "completeness_unextracted" and v["effective"] is None and v["engine"] == "held",
        "b_refused_target": lambda v: v and v["effective"] == "2014-02-01" and v["engine"] == "held" and v["typed"],
        "c_partial_unflagged": lambda v: v is None,                     # known silent risk
        "d1_bound_to_another_act": lambda v: v and v["code"] == "completeness_unextracted" and v["engine"] == "held",
        "d2_wrong_mt_unit": lambda v: v is None,                        # known silent risk
        "e1_title_without_number": lambda v: v is False,                # known silent risk
        "e2_undefined_abbreviation": lambda v: v is False,              # known silent risk
        "e3_mt_named_in_another_acts_payload": lambda v: v is False,    # correct: no Mt. operation
        "f_unresolved_time_record": lambda v: v and not v["certain"] and v["effective"] is None and v["engine"] == "held",
        "c_partial_flagged_with_guard_partial": lambda v: v is True,
    }
    bad = [k for k, f in want.items() if not f(res.get(k))]
    for k in want:
        print(f"a3_conservation guard case {k}: {json.dumps(res.get(k), ensure_ascii=False)}")
    if bad:
        print(f"a3_conservation guard tests FAILED: {bad}")
        sys.exit(1)
    print(f"a3_conservation guard tests: {len(want)} cases as documented")


def main():
    if sys.argv[1:2] in (["--self-test"], ["--guard-tests"]):
        ap = argparse.ArgumentParser()
        ap.add_argument("--self-test", action="store_true")
        ap.add_argument("--guard-tests", action="store_true")
        ap.add_argument("--engine", required=True)
        a = ap.parse_args()
        return self_test(a.engine) if a.self_test else guard_tests(a.engine)
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--records", required=True)
    c.add_argument("--supplement")
    c.add_argument("--index", required=True)
    c.add_argument("--run", required=True)
    c.add_argument("--mode", required=True, choices=("A", "B"))
    c.add_argument("--out", required=True)
    c.add_argument("--strict-partial", action="store_true")
    s = sub.add_parser("scan")
    s.add_argument("--index", required=True)
    s.add_argument("--census", required=True)
    s.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.cmd == "check":
        sys.exit(cmd_check(a))
    cmd_scan(a)


if __name__ == "__main__":
    main()
