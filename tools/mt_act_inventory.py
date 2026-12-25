#!/usr/bin/env python3
"""Experimental A3, Phase 2.3 (`inv`): the instruction inventory of every amending act citing the
Mt., and typed evidence for conditional commencement (docs/a3/mt-p23-inv.md).

Generalises the Mth. inventory (tools/mt_mth_inventory.py, docs/a3/mt-p22-mth.md) from the Mth. to
every act or Constitutional Court decision of the corpus whose view cites the Mt. (TV/2012/1). The
Mth. itself stays with its own tool (this one skips it). Reads only gazette views (the views index
and the view files next to it), an event file and, for `evidence`, the determination instruments;
never a ledger, a reader answer, a score or an evaluation file.

**Provisions and classes.** Each view is cut into provisions outside quoted payloads
(tools/a3_structural.py: sections, paragraphs, list items); a provision that cites the Mt. outside
quotations (its number, its title or the abbreviation the instrument defines for it) gets exactly
one class:

| Class | Meaning | Rule (in this order) |
| --- | --- | --- |
| `amendment` | a change of the Mt.'s wording | an amending formula whose subject is the Mt. that the grammar reads completely |
| `repeal` | a repeal or annulment of Mt. units or words | as above, with a destructive formula |
| `commencement` | a change of the Mt.'s commencement clause | an amendment whose payload is a commencement clause |
| `unclassified` | the rules do not decide | an amending formula on the Mt. the grammar cannot read completely, or a formula whose subject is not established |
| `transitional` | which law applies to what; no wording change | no amending formula; applicability language |
| `reference` | any other mention (a criterion, another act's payload) | no amending formula on the Mt. |

A decision point is classified by `a3_structural.decision_class`; a textually effective point on
the Mt. is `repeal`, an unresolved one `unclassified`, the others `reference`.

**The four components** of each operation the grammar reads, each with its character span in the
view: operation (the formula: re-enactment, insertion, title replacement, text replacement, text or
unit repeal), target (one closed designation grammar; anything else leaves the target and so the
provision unread), payload (the quotation(s), segmented by the units' labels at line starts;
the bracketed opening and parenthesised closing words as context), time (the instrument's own
commencement provisions read for the provision's section: the general clause and every exception
list, each of whose designations must be read, or the time is not established; a conditional
commencement is established only by typed evidence, `evidence` below).

**Matching events** (`annotate`), by the event's carrier label (`§ N (k) x)`) within the
instrument; all events of one instruction (the records' carrier span) against all operations the
inventory reads in that provision:
- Modes A and B. An instruction is **complete** when its events and the operations read match one
  to one (type and target address set). For a complete instruction whose every event has all four
  components equal to the inventory's reading, a held event whose only hold is the record
  pipeline's own instruction inventory (`pre_inv_missing`, `pre_inv_surplus`,
  `pre_inv_unresolved`), with the record identity verified, every verifier verdict confirmed (an
  unread time is the inventory's) and no refusal, becomes certain. `pre_instruction` (instruction
  atomicity) is resolved only when every event of the instruction ends certain and the instrument
  has no renumbering formula on the Mt. (the dependency route of `cik_q_dependent`); the closure
  is iterated to a fixpoint. A certain event is never made uncertain for a component the grammar
  cannot read; it is held (typed) when the inventory **contradicts** it (reads another type,
  target, payload or date). A transitional or reference class never makes an event inert here:
  a record against the class is a contradiction, held.
- Mode C. The ledger's operations are adjudicated; the inventory only contradicts (payload
  compared without white space).
- An operation read in a provision that has events but matched by none is reported
  (`unmatched`) and, when its target is read, becomes a held UNKNOWN event on that target
  (`inventory_unmatched`): never a silent omission. Provisions without any event are the
  completeness guard's (`mt_reconstruct_auto.py --guard`).

**Admissibility.** Modes A and B are annotated only when the driver ran with structural repeal
extraction or the completeness guard (`--driver-manifest`): the Mth. inventory alone produced the
§ 227 (1) b) unsafe recovery (test/fixtures/a3-p22-inventory-chapter.json).

**Conditional commencement evidence** (`evidence`). A typed, provenance-carrying input for a fact
established by another gazette instrument: a determination that a commencement condition occurred.
It is admitted for an act only when (all read from the instruments' own words):
1. the determination is in the corpus and states the date the condition occurred and, per act,
   the units whose commencement it fixes (its operative list is read completely);
2. the act's own text delegates the determination to its author (the provision the determination
   cites says that the date is fixed by an individual decision published in the gazette);
3. the act's conditional commencement provision names the same condition (the same instrument
   designation) as the determination;
4. independent verification: a second instrument (the condition's own source: the decree ending
   the emergency, in force on the same date) agrees on the date, or the check is recorded failed
   and the evidence is not admitted.
For an event, the evidence fixes the time only when the carrier's section lies in a unit that both
the act's conditional provision and the determination list (subtitle membership from the act's own
headings); a unit the act's provision lists but the determination omits, or the converse, is an
abstention (scope ambiguous), recorded. Evidence fixes the date only; it never resolves any other
hold.

  mt_act_inventory.py inventory --index I --out INV.json
  mt_act_inventory.py evidence --index I --out EVIDENCE.json
  mt_act_inventory.py annotate --index I --inventory INV.json --events IN.jsonl --mode A|B|C
        --events-out OUT.jsonl --manifest M.json [--driver-manifest D.json] [--evidence E.json]
        [--no-inventory] [--allow-without-structural]
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import re
import sys

MT = "TV/2012/1"
MTH = "TV/2012/86"
FORBIDDEN = ("/eval/a3/mt-ledger", "/mt-ledger/", "/phase2/readers", "/phase2/score", "/p21/eval",
             "/eval-dev", "/eval-final", "/p23/heldout", "/p23/eval")
MONTHS = {"január": 1, "február": 2, "március": 3, "április": 4, "május": 5, "június": 6,
          "július": 7, "augusztus": 8, "szeptember": 9, "október": 10, "november": 11, "december": 12}
RESOLVABLE = {"pre_inv_missing", "pre_inv_surplus", "pre_inv_unresolved", "pre_target_commencement"}
# mechanism T (docs/a3/mt-p23-mech.md § 2): a record the verifier refused only because it could not
# read a component (its time, or its address), every other verdict confirmed, held below identity
# for that reason alone. The refusal names the component the act inventory must supply.
T_REFUSAL = {"verify_time": "time", "time_unresolved": "time", "verify_address": "address"}
# the reasons that follow from such a refusal and nothing else: no identity witness is issued for an
# unsupported record (Q_NO_WITNESS), its group is incomplete while it is refused (Q_PRE_GROUP), and a
# conditional time is no calendar time (Q_PRE_TIME)
T_REASONS = {"no_witness", "pre_group", "pre_time"}
TYPED = {"op": "E", "target": "E", "payload": "C", "time": "T"}


def _st():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "a3_structural.py")
    spec = importlib.util.spec_from_file_location("a3_structural", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ST = _st()


def guard(path):
    p = os.path.realpath(path).replace("\\", "/")
    for f in FORBIDDEN:
        if f in p:
            sys.exit(f"refused: {path} is outside this tool's inputs ({f})")
    return p


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def ws(s):
    return " ".join((s or "").split())


def iso(y, mon, d):
    return f"{int(y):04d}-{MONTHS[mon]:02d}-{int(d):02d}"


def add_days(d, n):
    return (datetime.date.fromisoformat(d) + datetime.timedelta(days=n)).isoformat()


# ---- addresses --------------------------------------------------------------------------------

HU = ["a", "b", "c", "cs", "d", "dz", "dzs", "e", "f", "g", "gy", "h", "i", "j", "k", "l", "ly", "m",
      "n", "ny", "o", "p", "q", "r", "s", "sz", "t", "ty", "u", "v", "w", "x", "y", "z", "zs"]


def _seq_points(lo, hi):
    """points lo..hi: the Hungarian list sequence (a3_structural.next_labels) from lo; None when
    hi is not reached within 40 steps (a digraph or a sub-point prefix stays as written)"""
    m1, m2 = re.match(r"^([a-z]*?)([a-z]{1,3})$", lo), re.match(r"^([a-z]*?)([a-z]{1,3})$", hi)
    if len(lo) == 1 and len(hi) == 1:
        # a range that passes a letter a digraph may follow (c cs, g gy, n ny, …) is ambiguous: the
        # list may or may not use the digraph
        if any(lo <= x < hi for x in "cdglnstz"):
            return None
        out, cur = [lo], lo
        for _ in range(40):
            if cur == hi:
                return out
            nx = sorted(ST.next_labels(cur))
            if not nx:
                return None
            cur = nx[0] if len(nx) == 1 else (nx[0] if nx[0] == hi else nx[-1] if len(nx[-1]) == 1 else nx[0])
            out.append(cur)
        return None
    # sub-points "ka)–kc)": a common prefix and single letters
    if m1 and m2 and len(lo) == 2 and len(hi) == 2 and lo[0] == hi[0]:
        r = _seq_points(lo[1], hi[1])
        return [lo[0] + x for x in r] if r else None
    return None


def _seq_pars(lo, hi):
    a, b = re.match(r"^(\d+)([a-z]?)$", lo), re.match(r"^(\d+)([a-z]?)$", hi)
    if not a or not b:
        return None
    if not a.group(2) and not b.group(2):
        x, y = int(a.group(1)), int(b.group(1))
        return [str(n) for n in range(x, y + 1)] if x <= y <= x + 40 else None
    if a.group(1) == b.group(1) and a.group(2) and b.group(2) and a.group(2) <= b.group(2):
        return [a.group(1) + chr(c) for c in range(ord(a.group(2)), ord(b.group(2)) + 1)]
    return None


def expand(t):
    """an event or inventory target (an address, or {"from", "to"}) as a set of addresses, or
    None when a range cannot be expanded"""
    if isinstance(t, str):
        return {t}
    a, b = t["from"], t["to"]
    pa = re.match(r"^(§ \d+(?:/[A-Z])?) \((\d+[a-z]?)\)$", a)
    pb = re.match(r"^(§ \d+(?:/[A-Z])?) \((\d+[a-z]?)\)$", b)
    if pa and pb and pa.group(1) == pb.group(1):
        r = _seq_pars(pa.group(2), pb.group(2))
        return {f"{pa.group(1)} ({x})" for x in r} if r else None
    qa = re.match(r"^(.* )([a-z]{1,3})\)$", a)
    qb = re.match(r"^(.* )([a-z]{1,3})\)$", b)
    if qa and qb and qa.group(1) == qb.group(1):
        r = _seq_points(qa.group(2), qb.group(2))
        return {f"{qa.group(1)}{x})" for x in r} if r else None
    sa, sb = re.match(r"^§ (\d+)$", a), re.match(r"^§ (\d+)$", b)
    if sa and sb and int(sa.group(1)) <= int(sb.group(1)) <= int(sa.group(1)) + 40:
        return {f"§ {n}" for n in range(int(sa.group(1)), int(sb.group(1)) + 1)}
    return None


def addr_set(ts):
    out = set()
    for t in ts or []:
        x = expand(t)
        if x is None:
            return None
        out |= x
    return out


def labels_of(addr):
    """the label a unit starts with in a payload: "(7)", "k)", "13/B. §", "5/A." (subtitle)"""
    if addr.startswith("alcim:"):
        return addr[6:] + "."
    m = re.match(r"^§ (\d+(?:/[A-Z])?)(?: \((\d+[a-z]?)\))?(?: ([a-z]{1,3})\))?(?: ([a-z]{2,3})\))?$", addr)
    if not m:
        return None
    s, p, pt, sub = m.groups()
    if sub:
        return sub + ")"
    if pt:
        return pt + ")"
    if p:
        return f"({p})"
    return f"{s}. §"


# ---- designations -----------------------------------------------------------------------------

S = r"(\d+(?:/[A-Z])?)"
PARQ = r"\((\d+[a-z]?)\)"
PT = r"([a-z]{1,3})\)"
# nominative / accusative designation of existing units (the object of "helyébe")
DESIG = [
    (re.compile(r"^" + S + r"\. §(?:-(?:a|e|át|ét))?$"), "sec"),
    (re.compile(r"^" + S + r"\. és " + S + r"\. §-(?:a|e)$"), "sec_two"),
    (re.compile(r"^" + S + r"–" + S + r"\. §-(?:a|e)$"), "sec_range"),
    (re.compile(r"^" + S + r"\. § " + PARQ + r" bekezdés " + PT + r" pont " + PT + r" alpontja$"), "sub"),
    (re.compile(r"^" + S + r"\. § " + PARQ + r" bekezdése$"), "par"),
    (re.compile(r"^" + S + r"\. § " + PARQ + r"–" + PARQ + r" bekezdése$"), "par_range"),
    (re.compile(r"^" + S + r"\. § " + PARQ + r" és " + PARQ + r" bekezdése$"), "par_two"),
    (re.compile(r"^" + S + r"\. § " + PARQ + r" bekezdés " + PT + r" pontja$"), "pt"),
    (re.compile(r"^" + S + r"\. § " + PARQ + r" bekezdés " + PT + r" és " + PT + r" pontja$"), "pt_two"),
    (re.compile(r"^" + S + r"\. § " + PARQ + r" bekezdés " + PT + r"–" + PT + r" pontja$"), "pt_range"),
    (re.compile(r"^" + S + r"\. § " + PARQ + r" bekezdés " + PT + r" pont " + PT + r" alpontja$"), "sub"),
    (re.compile(r"^" + S + r"\. § " + PT + r" pontja$"), "secpt"),
    (re.compile(r"^" + S + r"\. alcíme$"), "subtitle"),
]
SENT_NUM = {"első": 1, "második": 2, "harmadik": 3, "negyedik": 4, "ötödik": 5, "hatodik": 6}
SENT_ORD = "|".join(SENT_NUM)
# locative designations (where words are replaced or repealed)
LOC = [
    (re.compile(r"^" + S + r"\. §-(?:ában|ében)$"), "sec"),
    (re.compile(r"^" + S + r"\. § " + PARQ + r" bekezdésében$"), "par"),
    (re.compile(r"^" + S + r"\. § " + PARQ + r" bekezdés " + PT + r" pontjában$"), "pt"),
    (re.compile(r"^" + S + r"\. § " + PARQ + r" bekezdés " + PT + r" pont " + PT + r" alpontjában$"), "sub"),
    (re.compile(r"^" + S + r"\. § " + PT + r" pontjában$"), "secpt"),
    # single-root (§ 9 (3)): sentences of a paragraph, "… (3) bekezdés(ének) első és második mondatában"
    (re.compile(r"^" + S + r"\. § " + PARQ + r" bekezdés(?:ének)? (" + SENT_ORD + r")(?:(?:,| és) (" + SENT_ORD +
                r"))?(?:(?:,| és) (" + SENT_ORD + r"))? mondatában$"), "par_sent"),
]
# the new units of an insertion ("a következő … -val/-vel egészül ki")
NEW = [
    (re.compile(r"^" + PARQ + r" bekezdéssel$"), "par"),
    (re.compile(r"^" + PARQ + r"–" + PARQ + r" bekezdéssel$"), "par_range"),
    (re.compile(r"^" + PARQ + r" és " + PARQ + r" bekezdéssel$"), "par_two"),
    (re.compile(r"^" + PT + r" ponttal$"), "pt"),
    (re.compile(r"^" + PT + r" és " + PT + r" ponttal$"), "pt_two"),
    (re.compile(r"^" + PT + r"–" + PT + r" ponttal$"), "pt_range"),
    (re.compile(r"^" + S + r"\. §-(?:sal|szal|vel|el|al|mal|nal|tal|zal|ral|lal|gyel|dal|kal|vel)$"), "sec"),
    (re.compile(r"^" + S + r"\. alcím címmel$"), "subtitle"),
]


def _one(rx_list, d):
    for rx, kind in rx_list:
        m = rx.match(d)
        if m:
            return kind, m.groups()
    return None, None


def read_desig(d, loc=False):
    """(addresses or ranges, kind) of an existing-unit designation; (None, None) when unread"""
    kind, g = _one(LOC if loc else DESIG, ws(d))
    if kind is None:
        return None, None
    if kind == "sec":
        return [f"§ {g[0]}"], kind
    if kind == "sec_two":
        return [f"§ {g[0]}", f"§ {g[1]}"], kind
    if kind == "sec_range":
        return [{"from": f"§ {g[0]}", "to": f"§ {g[1]}"}], kind
    if kind == "par":
        return [f"§ {g[0]} ({g[1]})"], kind
    if kind == "par_range":
        return [{"from": f"§ {g[0]} ({g[1]})", "to": f"§ {g[0]} ({g[2]})"}], kind
    if kind == "par_two":
        return [f"§ {g[0]} ({g[1]})", f"§ {g[0]} ({g[2]})"], kind
    if kind == "pt":
        return [f"§ {g[0]} ({g[1]}) {g[2]})"], kind
    if kind == "pt_two":
        return [f"§ {g[0]} ({g[1]}) {g[2]})", f"§ {g[0]} ({g[1]}) {g[3]})"], kind
    if kind == "pt_range":
        return [{"from": f"§ {g[0]} ({g[1]}) {g[2]})", "to": f"§ {g[0]} ({g[1]}) {g[3]})"}], kind
    if kind == "sub":
        return [f"§ {g[0]} ({g[1]}) {g[2]}) {g[3]})"], kind
    if kind == "secpt":
        return [f"§ {g[0]} {g[1]})"], kind
    if kind == "par_sent":
        ns = [SENT_NUM[x] for x in g[2:] if x]
        if len(set(ns)) != len(ns) or ns != sorted(ns):
            return None, None
        return [f"§ {g[0]} ({g[1]})"], ("par_sent", tuple(ns))
    if kind == "subtitle":
        return [f"alcim:{g[0]}"], kind
    return None, None


def read_parent(p, prev):
    """the unit an insertion extends: "a §", "a bekezdés", "a 139. §", "az 55. § (1) bekezdése",
    or (p None) the formula's own designation `prev`. Returns a prefix address or None."""
    if p is None:
        if prev and len(prev) == 1 and isinstance(prev[0], str):
            return prev[0]
        return None
    p = ws(p)
    first = prev[0] if prev else None
    if isinstance(first, dict):
        first = first["from"]
    if p in ("a §", "a szakasz"):
        m = re.match(r"^(§ \d+(?:/[A-Z])?)", first or "")
        return m.group(1) if m else None
    if p == "a bekezdés":
        m = re.match(r"^(§ \d+(?:/[A-Z])?) (\(\d+[a-z]?\))", first or "")
        return f"{m.group(1)} {m.group(2)}" if m else None
    m = re.match(r"^az? " + S + r"\. §(?:-a)?$", p)
    if m:
        return f"§ {m.group(1)}"
    m = re.match(r"^az? " + S + r"\. § " + PARQ + r" bekezdése$", p)
    if m:
        return f"§ {m.group(1)} ({m.group(2)})"
    return None


def read_new(n, parent):
    kind, g = _one(NEW, ws(n))
    if kind is None:
        return None
    if kind == "sec":
        return [f"§ {g[0]}"]
    if kind == "subtitle":
        return [f"alcim:{g[0]}"]
    if parent is None:
        return None
    if kind in ("par", "par_range", "par_two") and not re.match(r"^§ \d+(?:/[A-Z])?$", parent):
        return None
    if kind in ("pt", "pt_two", "pt_range") and not re.match(r"^§ \d+(?:/[A-Z])?(?: \(\d+[a-z]?\))?$", parent):
        return None
    if kind == "par":
        return [f"{parent} ({g[0]})"]
    if kind == "par_range":
        return [{"from": f"{parent} ({g[0]})", "to": f"{parent} ({g[1]})"}]
    if kind == "par_two":
        return [f"{parent} ({g[0]})", f"{parent} ({g[1]})"]
    if kind == "pt":
        return [f"{parent} {g[0]})"]
    if kind == "pt_two":
        return [f"{parent} {g[0]})", f"{parent} {g[1]})"]
    if kind == "pt_range":
        return [{"from": f"{parent} {g[0]})", "to": f"{parent} {g[1]})"}]
    return None


# ---- an instruction's skeleton ------------------------------------------------------------------

def skeleton(text):
    """(skeleton, quotations, contexts): every top-level quotation „…” replaced by ⟦k⟧; a line
    "[…]" or "(…)" standing alone outside quotations (the amended act's context words) replaced
    by ⟪k⟫. Quotations: [(start, end, text)] relative to `text`; an unbalanced quotation gives
    None."""
    out, quotes, ctx = [], [], []
    i, n = 0, len(text)
    depth, qs = 0, None
    while i < n:
        ch = text[i]
        if depth == 0 and ch in "[(" and (i == 0 or text[i - 1] == "\n"):
            close = "]" if ch == "[" else ")"
            j = text.find(close, i)
            nl = text.find("\n„", i)
            # a context line: closes before the next quotation starts and ends a line
            if j > 0 and (nl < 0 or j < nl) and (j + 1 == n or text[j + 1] in "\n\r ") and "„" not in text[i:j]:
                inner = text[i + 1:j]
                # "(1) …" is a paragraph label, not a context
                if not re.match(r"^\d+[a-z]?$", inner.strip()):
                    ctx.append((i, j + 1, ws(inner)))
                    out.append(f" ⟪{len(ctx) - 1}⟫ ")
                    i = j + 1
                    continue
        if ch == "„":
            if depth == 0:
                qs = i
            depth += 1
        elif ch == "”":
            if depth == 0:
                return None, None, None
            depth -= 1
            if depth == 0:
                quotes.append((qs, i + 1, text[qs + 1:i]))
                out.append(f" ⟦{len(quotes) - 1}⟧ ")
                i += 1
                continue
        if depth == 0:
            out.append(ch)
        i += 1
    if depth:
        return None, None, None
    return ws("".join(out)), quotes, ctx


def segment_payload(payload, units):
    """the payload's parts for consecutive unit groups: units is a list of address lists (one per
    operation, in payload order). Each group starts at its first unit's label at a line start;
    every other unit of a group must follow in order. Returns [text] or None."""
    lines = payload
    starts = []
    pos = 0
    flat = []
    for g, grp in enumerate(units):
        for k, a in enumerate(grp):
            flat.append((g, k, a))
    found = []
    for g, k, a in flat:
        lb = labels_of(a)
        if lb is None:
            return None
        rx = re.compile(r"(?:^|\n)" + re.escape(lb) + r"(?=[\s\t])")
        m = rx.search(lines, pos)
        if not m:
            return None
        p = m.start() + (1 if lines[m.start()] == "\n" else 0)
        found.append((g, k, p))
        pos = p + 1
    for g in range(len(units)):
        starts.append(next(p for gg, k, p in found if gg == g and k == 0))
    starts.append(len(lines))
    if starts[0] != len(lines) - len(lines.lstrip()):
        return None  # text before the first unit
    return [lines[starts[g]:starts[g + 1]] for g in range(len(units))]


def unit_list(ts):
    """a target list as the units it names, in order (ranges expanded); None if unexpandable"""
    out = []
    for t in ts:
        x = expand(t)
        if x is None:
            return None
        if isinstance(t, str):
            out.append(t)
        else:
            # order the expansion as the range runs
            lo = t["from"]
            seq = sorted(x, key=lambda a: (len(a), a))
            if lo in seq:
                seq.remove(lo)
                seq = [lo] + seq
            out += seq
    return out


SUBJ = r"(?P<subj>(?:\(\d+[a-z]?\)\s+)?(?:\d+(?:/[A-Z])?\.\s*§\s+(?:\(\d+[a-z]?\)\s+)?)?(?:E törvény hatályba lépésével egyidejűleg )?)"


def mt_subject(sk, abbrevs):
    """the Mt. as the formula's subject at the skeleton's start: (rest, how) or (None, None)"""
    names = [re.escape(a) for a in abbrevs] + [r"[Aa] munka törvénykönyvéről szóló 2012\. évi I\. törvény(?: \(a továbbiakban: [^)]{1,12}\))?"]
    m = re.match(SUBJ + r"(?:[Aa]z? )?(?P<act>" + "|".join(names) + r")\s+(?P<rest>.*)$", sk)
    if not m:
        return None, None
    return m.group("rest"), m.group("act")


def parse_repeal(sk, quotes, abbrevs):
    """"Hatályát veszti az Mt. <designation>." (units) or "… <locative> a ⟦a⟧ szövegrész." (words)"""
    names = [re.escape(a) for a in abbrevs] + [r"[Aa] munka törvénykönyvéről szóló 2012\. évi I\. törvény(?: \(a továbbiakban: [^)]{1,12}\))?"]
    m = re.match(SUBJ + r"Hatályát veszti (?:az? )?(?:" + "|".join(names) + r")\s+(?P<rest>.*?)[.,;]?(?: (?:és|valamint))?\s*$", sk)
    if not m:
        return None, None
    rest = m.group("rest")
    w = re.match(r"^(?P<d>.+?) (?:az?) ⟦(?P<a>\d+)⟧ szövegrész(?:e)?$", rest)
    if w:
        tg, kind = read_desig(w.group("d"), loc=True)
        if tg is None or isinstance(kind, tuple):
            return None, "designation"
        return [{"op": "REPEAL_TEXT", "targets": tg, "pre": False, "old": ws(quotes[int(w.group("a"))][2]),
                 "payload": None, "context": None, "formula": "R-words"}], None
    if "⟦" in rest:
        return None, "formula"
    tg, kind = read_desig(rest)
    if tg is None or kind == "subtitle":
        return None, "designation"
    return [{"op": "REPEAL", "targets": tg, "pre": False, "old": None, "payload": None, "context": None,
             "formula": "R-units"}], None


def parse_ops(sk, quotes, ctx, abbrevs, item_tail=False):
    if re.search(r"Hatályát veszti", sk[:200]):
        ops, why = parse_repeal(sk, quotes, abbrevs)
        return (ops, why) if ops is not None or why else (None, "subject")
    if item_tail:
        # a list item of a provision whose last item carries the verb ("… szöveg lép.")
        sk = re.sub(r"(⟦\d+⟧)(?: szöveg)?\s*(?:,|;|\.)?(?: (?:és|valamint))?\s*$", r"\1 szöveg lép.", sk)
    return _parse_ops(sk, quotes, ctx, abbrevs)


def _parse_ops(sk, quotes, ctx, abbrevs):
    """the operations of one instruction skeleton on the Mt. Returns (ops, None) or (None, why).
    op: {op, pre, targets, payload: text | None, old, context: {opening, closing}, formula}"""
    rest, act = mt_subject(sk, abbrevs)
    if rest is None:
        return None, "subject"
    Q = r"⟦(?P<q>\d+)⟧"
    C = r"(?:⟪(?P<oc>\d+)⟫ )?"
    CE = r"(?: ⟪(?P<cc>\d+)⟫)?"

    def cx(m, g):
        i = m.group(g)
        return ctx[int(i)][2] if i is not None else None

    def qt(m, g="q"):
        return quotes[int(m.group(g))][2]

    # F1 (+F2): re-enactment, optionally followed by an insertion, one quotation
    m = re.match(r"^(?P<d>.+?) helyébe a következő (?:rendelkezés|rendelkezések) (?:lép|lépnek)"
                 r"(?:,? (?:és )?(?:ezzel egyidejűleg )?(?P<p>a §|a bekezdés|az? \d+(?:/[A-Z])?\. §(?: \(\d+[a-z]?\) bekezdése)?)?"
                 r" ?(?:ezzel egyidejűleg )?a következő (?P<n>.+?) (?:egészül ki|kiegészül))?: " + C + Q + CE + r"\s*$", rest)
    if m:
        tg, kind = read_desig(m.group("d"))
        if tg is None:
            return None, "designation"
        ops = [{"op": "REENACT", "targets": tg}]
        if m.group("n"):
            par = read_parent(m.group("p"), tg)
            nt = read_new(m.group("n"), par)
            if nt is None:
                return None, "new_units"
            ops.append({"op": "INSERT", "targets": nt})
        return _payload_ops(ops, qt(m), cx(m, "oc"), cx(m, "cc"), "F1")
    # F2: insertion only
    m = re.match(r"^(?:(?P<d>.+?) )?a következő (?P<n>.+?) (?:egészül ki|kiegészül): " + C + Q + CE + r"\s*$", rest)
    if m:
        d = m.group("d") or ""
        pos = re.match(r"^(?:(?:a|az) \d+(?:/[A-Z])?\. §-t követően|(?:a|az) \d+(?:/[A-Z])?\. alcím címét megelőzően|"
                       r"a [A-ZÁÉÍÓÖŐÚÜŰ][a-záéíóöőúüű]+ Rész címét megelőzően|)$", d)
        cm = re.match(r"^(\d+(?:/[A-Z])?)\. alcímmel$", ws(m.group("n")))
        if pos and cm:
            # C71: a compound insertion, a new subtitle with its sections in one quotation
            ts, why = compound_subtitle(cm.group(1), qt(m))
            if ts is None:
                return None, why
            if cx(m, "oc") or cx(m, "cc"):
                return None, "compound_context"
            return [{"op": "INSERT", "targets": ts, "pre": False, "old": None, "payload": ws(qt(m)),
                     "context": {"opening": None, "closing": None}, "formula": "F2-compound"}], None
        if pos and re.match(r"^\d+(?:/[A-Z])?\. (?:alcím címmel|§-(?:sal|szal|vel|el|al|mal|nal|tal|zal|ral|lal|gyel|dal|kal))$", ws(m.group("n"))):
            nt = read_new(m.group("n"), None)
            return _payload_ops([{"op": "INSERT", "targets": nt}], qt(m), cx(m, "oc"), cx(m, "cc"), "F2-position")
        tg, kind = read_desig(d)
        if tg is None or kind not in ("sec", "par", "pt"):
            return None, "designation"
        nt = read_new(m.group("n"), tg[0])
        if nt is None:
            return None, "new_units"
        return _payload_ops([{"op": "INSERT", "targets": nt}], qt(m), cx(m, "oc"), cx(m, "cc"), "F2")
    # F3: a subtitle's title
    m = re.match(r"^(?P<n>\d+(?:/[A-Z])?)\. alcímének címe helyébe a következő cím lép: " + Q + r"\s*$", rest)
    if m:
        return _payload_ops([{"op": "REPLACE_TITLE", "targets": [f"alcim:{m.group('n')}"]}], qt(m), None, None, "F3")
    # F6: "… az alábbiak szerint módosul:" with the whole unit
    m = re.match(r"^(?P<d>.+?) az alábbiak szerint módosul: " + Q + r"\s*$", rest)
    if m:
        tg, kind = read_desig(m.group("d"))
        if tg is None or kind not in ("sec", "par"):
            return None, "designation"
        return _payload_ops([{"op": "REENACT", "targets": tg}], qt(m), None, None, "F6")
    # F7: words replaced: "<loc> a ⟦a⟧ szövegrész helyébe a(z) ⟦b⟧ szöveg lép." (one pair)
    m = re.match(r"^(?P<d>.+?) (?:az?) ⟦(?P<a>\d+)⟧ szövegrész helyébe (?:az? )?⟦(?P<b>\d+)⟧ szöveg lép\.?\s*$", rest)
    if m:
        tg, kind = read_desig(m.group("d"), loc=True)
        if tg is None:
            return None, "designation"
        op = {"op": "REPLACE_TEXT", "targets": tg, "pre": False, "old": ws(qt(m, "a")), "payload": ws(qt(m, "b")),
              "context": None, "formula": "F7"}
        if isinstance(kind, tuple) and kind[0] == "par_sent":
            # the words of each named sentence: one operation per sentence, as the record splits them
            return [dict(op, sentence=n, formula="F7-sentence") for n in kind[1]], None
        return [op], None
    return None, "formula"


HEADING_RX = re.compile(r"^(\d+(?:/[A-Z])?)\.[ \t]+[A-ZÁÉÍÓÖŐÚÜŰ]")
# a section's opening: its label, then "(1)" or the text, which opens with a capital; a citation at a
# line start continues in lower case ("205. § (3) bekezdés a) pont")
SECTION_RX = re.compile(r"^(\d+(?:/[A-Z])?)\.[ \t]*§[ \t]+(?:\(1\)[ \t]+)?[A-ZÁÉÍÓÖŐÚÜŰ]")
SECTION_ANY = re.compile(r"(?<![\d/])(\d+(?:/[A-Z])?)\.[ \t]*§[ \t\n]+(?:\(1\)[ \t\n]+)?[A-ZÁÉÍÓÖŐÚÜŰ]")


def compound_subtitle(label, payload):
    """C71: the units of an inserted subtitle quoted with its sections ("… a következő 24/A. alcímmel
    egészül ki: „24/A. Cím\n44/A. § …”"). The membership is read from the payload's own lines: the
    first line is the subtitle's heading with the label the formula names; every other line that
    opens a unit at section level is a section of it, in strictly increasing order, all in one
    sequence after the heading. Returns ([alcim:N, § a, § b, ...], None) or (None, why): another
    heading inside, no section, a section out of order or repeated, a nested quotation (the units
    of a quoted text are not the subtitle's) or a section label not at a line start leave the
    membership unread."""
    if "„" in payload or "”" in payload:
        return None, "compound_membership:quotation"
    lines = payload.split("\n")
    h = HEADING_RX.match(lines[0].strip())
    if not h or h.group(1) != label or SECTION_RX.match(lines[0].strip()):
        return None, "compound_membership:heading"
    secs = []
    for ln in lines[1:]:
        t = ln.strip()
        sm = SECTION_RX.match(t)
        if sm:
            secs.append(sm.group(1))
            continue
        if HEADING_RX.match(t):
            # another heading, or a numbered point that cannot be told from one: membership unread
            return None, "compound_membership:heading"
    # a section sign after a section label inside running text ("a 44/A. § (2) bekezdés") is a
    # reference, but a line that *starts* "N. §" and is not a section of the subtitle cannot be told
    # apart: every one is a member, and their order must be strict
    # a section opening that does not start a line cannot be told from a citation: unread
    starts = {0}
    for k, ch in enumerate(payload):
        if ch == "\n":
            starts.add(k + 1)
    for mm in SECTION_ANY.finditer(payload):
        b = mm.start()
        while b > 0 and payload[b - 1] in " \t":
            b -= 1
        if b not in starts:
            return None, "compound_membership:inline_section"
    if not secs or not lines[1].strip() or not SECTION_RX.match(lines[1].strip()):
        return None, "compound_membership:sections"
    keys = [sec_num(x) for x in secs]
    if None in keys or any(b <= a for a, b in zip(keys, keys[1:])):
        return None, "compound_membership:order"
    return [f"alcim:{label}"] + [f"§ {x}" for x in secs], None


def _payload_ops(ops, payload, opening, closing, formula):
    groups = []
    for o in ops:
        ul = unit_list(o["targets"])
        if ul is None:
            return None, "range"
        groups.append(ul)
    if len(ops) == 1 and ops[0]["op"] in ("REPLACE_TITLE",):
        segs = [payload]
    elif len(ops) == 1 and ops[0]["op"] == "INSERT" and isinstance(ops[0]["targets"][0], str) and \
            ops[0]["targets"][0].startswith("alcim:"):
        segs = [payload]
    else:
        segs = segment_payload(payload, groups)
        if segs is None:
            return None, "payload_segments"
    out = []
    for o, s in zip(ops, segs):
        out.append(dict(o, pre=False, old=None, payload=ws(s), context={"opening": opening, "closing": closing},
                        formula=formula))
    return out, None


# ---- commencement ----------------------------------------------------------------------------

DATE = r"(\d{4})\.\s+(" + "|".join(MONTHS) + r")\s+(\d{1,2})\.?(?:-(?:án|én|jén|ján|-án)|\s+napján)"
ORDW = {"első": 1, "második": 2, "harmadik": 3, "negyedik": 4, "ötödik": 5, "hatodik": 6, "hetedik": 7,
        "nyolcadik": 8, "kilencedik": 9, "tizedik": 10, "tizenötödik": 15, "huszadik": 20, "harmincadik": 30,
        "harmincegyedik": 31, "negyvenötödik": 45, "hatvanadik": 60, "hatvanegyedik": 61, "kilencvenedik": 90}
GEN = re.compile(r"^(?:\d+\.\s*§\s+)?(?:\(1\)\s+)?(?:Ez a|E) törvény(?: – (?P<exc>a \(\d+\)(?:–\(\d+\)| és \(\d+\))? bekezdés\w* (?:foglalt|meghatározott) kivétel\w*) –)? (?P<when>.+?) "
                 r"lép hatályba(?:,? és (?P<expiry>.{0,80}?) hatályát veszti)?\.?$")
EXC = re.compile(r"^(?:\d+\.\s*§\s+)?(?:\(\d+[a-z]?\)\s+)?(?:Az?|E törvény) (?P<list>.+?) (?P<when>(?:" + DATE +
                 r"|(?:az? )?(?:e törvény )?kihirdetés(?:é)?t követő .+?|.+?(?:kor)))\s+lép(?:nek)? hatályba\.?$")


def read_when(w, prom):
    """(kind, date): absolute, relative (from promulgation), conditional, or unread"""
    w = ws(w)
    m = re.fullmatch(DATE, w)
    if m:
        return "absolute", iso(*m.groups())
    m = re.fullmatch(r"(?:az? )?(?:e törvény )?kihirdetés(?:é)?t követő (?:(\d+)\.|(\w+))? ?napon", w)
    if m:
        if m.group(1):
            return "relative", add_days(prom, int(m.group(1)))
        if m.group(2) is None:
            return "relative", add_days(prom, 1)
        if m.group(2) in ORDW:
            return "relative", add_days(prom, ORDW[m.group(2)])
        return "unread", None
    m = re.fullmatch(r"(?:az? )?(?:e törvény )?kihirdetését követő (?:(második|harmadik) )?hónap első napján", w)
    if m:
        d = datetime.date.fromisoformat(prom).replace(day=1)
        for _ in range({None: 1, "második": 2, "harmadik": 3}[m.group(1)]):
            d = (d + datetime.timedelta(days=32)).replace(day=1)
        return "relative", d.isoformat()
    if re.search(r"(?:megszűnésekor|hatályvesztésekor|hatálybalépésekor|napján, ha|feltétel)", w):
        return "conditional", None
    return "unread", None


def _range(tok, kind):
    """a label or label range: "(1)–(4)" / "c)–g)" / "1–45." / "3–11" -> a list, or None"""
    tok = tok.strip()
    if kind == "par":
        m = re.fullmatch(r"\((\d+[a-z]?)\)(?:–\((\d+[a-z]?)\))?", tok)
        if not m:
            return None
        return [m.group(1)] if not m.group(2) else _seq_pars(m.group(1), m.group(2))
    if kind == "pt":
        m = re.fullmatch(r"([a-z]{1,3})\)(?:–([a-z]{1,3})\))?", tok)
        if not m:
            return None
        return [m.group(1)] if not m.group(2) else _seq_points(m.group(1), m.group(2))
    if kind == "num":
        m = re.fullmatch(r"(\d+)\.?(?:–(\d+)\.?)?", tok)
        if not m:
            return None
        lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
        return [str(x) for x in range(lo, hi + 1)] if lo <= hi <= lo + 300 else None
    return None


def read_list(lst):
    """an exception list as designations; each {kind: sec|sub|chap|annex|unread, lo, hi, par, pt,
    secs} with par/pt sets (None = the whole unit). A part the grammar cannot read is kept as
    `unread` with the section numbers it names (None when it names none: unread for all)."""
    t = ws(lst).replace("−", "–").replace("‒", "–")
    t = re.sub(r"(?<![\w(])([a-z])–([a-z])\)", r"\1)–\2)", t)
    t = re.sub(r"(\d+)\.\s*melléklet\s*–\s*(\d+)\.\s*melléklet", r"\1–\2. melléklet", t)
    t = re.sub(r"\s*;\s*", ", ", t)
    # another act's text as an own section sets it ("a … szóló 2013. évi CXXXV. törvény e törvény 8. §-ával
    # megállapított 17/K. § (2) bekezdése"): the act's title may hold separators; keep the own section
    t = re.sub(r"(?:(?<=^)|(?<=, ))(?:az? )?[^,]*?szóló \d{4}\. évi [IVXLCDM]+\. törvény (?:e törvény )?"
               r"(\d+(?:/[A-Z])?)\. §-(?:ával|ével) megállapított", r"\1. §-ával megállapított", t)
    parts = [p for p in re.split(r",\s*|\s+és\s+|\s+valamint\s+|\s+továbbá\s+", t) if p.strip()]
    out, cur, pending = [], None, []
    sec_rx = re.compile(r"^(\d+(?:/[A-Z])?)\.?(?:\s*§)?\s*(?:–\s*(\d+(?:/[A-Z])?)\.\s*§|–(\d+(?:/[A-Z])?)\.\s*§)(?:-a|-e)?$")
    for raw in parts:
        p = raw.strip()
        for _ in range(3):
            p = re.sub(r"^(?:az?|e törvény|E törvény|valamint|továbbá|és)\s+", "", p)
        p = re.sub(r"\s+", " ", p)
        # bare number before "N. melléklet" / "N. §" / "N. alcím" / "N. pontja": takes the next part's kind
        if re.fullmatch(r"\d+(?:/[A-Z])?(?:–\d+)?\.?", p) and not re.fullmatch(r"\d+", p) or re.fullmatch(r"\d+\.", p):
            pending.append(p.rstrip("."))
            continue
        d = None
        m = re.fullmatch(r"(\d+(?:/[A-Z])?)(?:\.\s*§)?\s*–\s*(\d+(?:/[A-Z])?)\.\s*§(?:-a|-e)?", p)
        if m:
            d = {"kind": "sec", "lo": m.group(1), "hi": m.group(2), "par": None, "pt": None}
            cur = None
        m2 = None if d else re.fullmatch(r"(\d+(?:/[A-Z])?)\.\s*§(?:-a|-e|-át)?(?:\s+(?P<rest>.+))?", p)
        if m2:
            sec = m2.group(1)
            rest = (m2.group("rest") or "").strip()
            cur = {"sec": sec, "par": None}
            d = _sub(sec, rest, cur) or {"kind": "unread", "text": p, "secs": [sec]}
        if d is None and not m and not m2:
            ms = re.fullmatch(r"(\d+(?:/[A-Z])?)(?:\.)?(?:–(\d+(?:/[A-Z])?))?\.\s*alcím(?:e|ei|a)?", p)
            mc = re.fullmatch(r"([IVXLC]+(?:/[A-Z])?)\.?(?:–([IVXLC]+))?\.\s*[Ff]ejezet(?:e|ei)?", p)
            ma = re.fullmatch(r"(\d+)(?:–(\d+))?\.\s*mellékle(?:t|te|tei)", p)
            if ms:
                d = {"kind": "sub", "lo": ms.group(1), "hi": ms.group(2) or ms.group(1)}
            elif mc:
                d = {"kind": "chap", "lo": mc.group(1), "hi": mc.group(2) or mc.group(1)}
            elif ma:
                d = {"kind": "annex", "lo": ma.group(1), "hi": ma.group(2) or ma.group(1)}
            elif cur is not None and re.match(r"^[\(a-z\d]", p):
                # a continuation of the current section: "(6)–(9) bekezdése", "d) pontja", "47–52. pontja";
                # unread, it stays within that section
                d = _sub(cur["sec"], p, cur) or {"kind": "unread", "text": p, "secs": [cur["sec"]]}
        if d is None and re.match(r"^(?:Az?|E törvény)\s", p):
            p = re.sub(r"^(?:Az?|E törvény)\s+", "", p)
            out_before = len(out)
            sub = read_list(p)
            if sub and not any(x["kind"] == "unread" for x in sub):
                out += sub
                for b in pending:
                    out.append({"kind": "unread", "text": b, "secs": None})
                pending = []
                continue
        if d is None:
            mm = re.match(r"^(?:.*\be törvény )?(\d+(?:/[A-Z])?)\.\s*§-(?:sal|szal|vel|ével|ával|el|al|mal|nal|tal|zal|ral|lal|gyel|dal|kal) megállapított ", p)
            if mm:
                # text of another act as an own section sets it: within that section only
                out.append({"kind": "unread", "text": p, "secs": [mm.group(1)]})
                for b in pending:
                    out.append({"kind": "unread", "text": b, "secs": None})
                pending = []
                continue
            d = {"kind": "unread", "text": p, "secs": _secs_named(p)}
        for b in pending:
            if d["kind"] == "sec" and d.get("pt") and all(x.isdigit() for x in d["pt"]) and \
                    _range(b, "num") and d.get("lo") == d.get("hi"):
                d["pt"] = sorted(set(d["pt"]) | set(_range(b, "num")), key=int)
                continue
            if "–" in b:
                out.append({"kind": "unread", "text": b, "secs": None})
                continue
            if d["kind"] in ("sub", "annex", "chap"):
                out.append(dict(d, lo=b, hi=b))
            elif d["kind"] == "sec" and d.get("par") is None and d.get("pt") is None:
                out.append({"kind": "sec", "lo": b, "hi": b, "par": None, "pt": None})
            else:
                out.append({"kind": "unread", "text": b, "secs": None})
        pending = []
        out.append(d)
    for b in pending:
        out.append({"kind": "unread", "text": b, "secs": None})
    return out


def _secs_named(p):
    """the sections an unread part names, ranges expanded; None when it may name more (a subtitle,
    chapter or annex, a range that cannot be expanded, or a number that is not a section's)"""
    if re.search(r"alcím|[Ff]ejezet|mellékle", p):
        return None
    secs, rest = [], p
    for m in re.finditer(r"(\d+(?:/[A-Z])?)\.?\s*(?:§\s*)?–\s*(\d+(?:/[A-Z])?)\.\s*§|(\d+(?:/[A-Z])?)\.\s*§", p):
        if m.group(3):
            secs.append(m.group(3))
        else:
            a, b = sec_num(m.group(1)), sec_num(m.group(2))
            if not (a and b) or a[1] or b[1] or b[0] < a[0] or b[0] - a[0] > 300:
                return None
            secs += [str(x) for x in range(a[0], b[0] + 1)]
    if not secs:
        return None
    # any other number before a section sign is a section this reading missed
    left = re.sub(r"(\d+(?:/[A-Z])?)\.?\s*(?:§\s*)?–\s*(\d+(?:/[A-Z])?)\.\s*§|(\d+(?:/[A-Z])?)\.\s*§", " ", p)
    if re.search(r"\d+\.\s*(?:,|és|–)", left):
        return None
    return secs


def _sub(sec, rest, cur):
    """the part of a section designation after "N. §": paragraphs, points, numbered points"""
    rest = rest.strip()
    if not rest:
        return {"kind": "sec", "lo": sec, "hi": sec, "par": None, "pt": None}
    m = re.fullmatch(r"(?P<p>\(\d+[a-z]?\)(?:–\(\d+[a-z]?\))?)(?:\s+bekezdés(?:e|ei|ének|ben)?)?(?:\s+(?P<pt>(?:[a-z]{1,3}\)(?:–[a-z]{1,3}\))?)|(?:\d+(?:–\d+)?\.))(?:\s+(?:pont(?:ja|jai)?|alpont(?:ja)?))?)?", rest)
    if m:
        pars = _range(m.group("p"), "par")
        if pars is None:
            return None
        cur["par"] = pars[-1] if len(pars) == 1 else None
        pt = None
        if m.group("pt"):
            k = "num" if m.group("pt")[0].isdigit() else "pt"
            pt = _range(re.sub(r"\s+(?:pont(?:ja|jai)?|alpont(?:ja)?)$", "", m.group("pt")), k)
            if pt is None or len(pars) != 1:
                return None
        return {"kind": "sec", "lo": sec, "hi": sec, "par": list(pars), "pt": list(pt) if pt else None}
    m = re.fullmatch(r"(?P<pt>[a-z]{1,3}\)(?:–[a-z]{1,3}\))?|\d+(?:–\d+)?\.)(?:\s+(?:pont(?:ja|jai)?|alpont(?:ja)?))?", rest)
    if m:
        k = "num" if m.group("pt")[0].isdigit() else "pt"
        pt = _range(m.group("pt"), k)
        if pt is None:
            return None
        return {"kind": "sec", "lo": sec, "hi": sec, "par": [cur["par"]] if cur.get("par") else None, "pt": list(pt),
                "par_inherited": bool(cur.get("par"))}
    m = re.fullmatch(r"bekezdés(?:e|ei)?", rest)
    if m:
        return None
    return None


def sec_num(s):
    m = re.match(r"^(\d+)(?:/([A-Z]))?$", s or "")
    return (int(m.group(1)), m.group(2) or "") if m else None


def covers(des, sec, par, item, subtitle=None, chapter=None):
    """True / False / None (the designation may cover part of the provision, or is unread)"""
    if isinstance(des, tuple):  # the evidence's (kind, groups) form
        kind, g = des
        des = {"sec": {"kind": "sec", "lo": g[0], "hi": g[0], "par": None, "pt": None},
               "sec_range": {"kind": "sec", "lo": g[0], "hi": g[1], "par": None, "pt": None},
               "sub": {"kind": "sub", "lo": g[0], "hi": g[0]}, "sub_range": {"kind": "sub", "lo": g[0], "hi": g[1]},
               "annex": {"kind": "annex"}}.get(kind, {"kind": "unread", "secs": None})
    k = des["kind"]
    if k == "unread":
        if des.get("secs") is None:
            return None
        if sec in des["secs"]:
            return None
        for r in des.get("subs") or []:
            a, b, x = sec_num(r["lo"]), sec_num(r["hi"]), sec_num(subtitle)
            if not (a and b and x) or a <= x <= b:
                return None  # in a named subtitle, or its subtitle unknown
        return False
    if k == "annex":
        return False
    if k == "sub":
        a, b, x = sec_num(des["lo"]), sec_num(des["hi"]), sec_num(subtitle)
        if not (a and b):
            return None
        if subtitle is None:
            return None
        return a <= x <= b if x else None
    if k == "chap":
        if chapter is None:
            return None
        a, b, x = ST.roman(des["lo"].split("/")[0]), ST.roman(des["hi"].split("/")[0]), ST.roman(chapter.split("/")[0])
        return (a <= x <= b) if a and b and x and "/" not in des["lo"] + chapter else None
    a, b, x = sec_num(des["lo"]), sec_num(des["hi"]), sec_num(sec)
    if not (a and b and x):
        return None
    if not a <= x <= b:
        return False
    if des.get("par") is None and des.get("pt") is None:
        return True
    if des.get("par") is not None:
        if par is None:
            return None
        if par not in des["par"]:
            return False
        if des.get("pt") is None:
            return True
        if item is None:
            return None
        return item in des["pt"]
    # points of a section without paragraphs (or numbered points)
    if item is None:
        return None
    return item in des["pt"]


def headings(view):
    """section number -> (subtitle number, chapter numeral) above it, from the instrument's own
    headings outside quotations"""
    out, sub, chap = {}, None, None
    rx = re.compile(r"(?m)^(?:([IVXLC]+(?:/[A-Z])?)\.\s+(?:FEJEZET|Fejezet)\b|(\d+(?:/[A-Z])?)\.\s+[A-ZÁÉÍÓÖŐÚÜŰ][^\n§]*$|(\d+(?:/[A-Z])?)\.\s*§)")
    for m in rx.finditer(view.mask):
        if m.group(1):
            chap, sub = m.group(1), None
        elif m.group(2) is not None and not ST.SEC_RE.match(view.mask, m.start()):
            sub = m.group(2)
        elif m.group(3) is not None:
            out.setdefault(m.group(3), (sub, chap))
    return out


def subtitles(view):
    return {k: v[0] for k, v in headings(view).items()}


def commencement(view, prom, abbrevs):
    """the instrument's commencement regime from its own provisions outside quotations: the one
    general clause ("Ez a törvény … lép hatályba"), the other paragraphs of its section, and any
    other provision that begins with a designation of the instrument's own units and ends "… lép
    hatályba"; another act's commencement (an act or abbreviation cited, "kiegészülve", "nem lép
    hatályba") is no clause of this instrument"""
    provs = ST.provisions(view)
    gens, excs, unread = [], [], []
    gen_sec = None

    def clip(seg):
        """the clause without a heading or the signatures the provision's span runs into"""
        m = re.search(r"(lép(?:nek)? hatályba(?:,? és .{0,80}? hatályát veszti)?\.)\s+(?P<tail>.*)$", seg)
        if m and re.match(r"^(?:[IVXLC]+\. (?:FEJEZET|Fejezet)\b.*|\d+(?:/[A-Z])?\. [A-ZÁÉÍÓÖŐÚÜŰ][^§]*|.*\bs\. k\..*)$",
                          m.group("tail")):
            return seg[:m.end(1)]
        return seg

    sec_of = {}
    cur = None
    for s, e, lab in provs:
        if lab.startswith("s:"):
            cur = lab[2:]
        sec_of[s] = cur
    for s, e, lab in provs:
        seg = clip(ws(view.mask[s:e]))
        if GEN.match(seg) and not ST.acts_in(view, s, e, abbrevs):
            gen_sec = sec_of[s]
    par_status = {}
    for s, e, lab in provs:
        seg = clip(ws(view.mask[s:e]))
        own_sec = sec_of[s] == gen_sec and gen_sec is not None
        pm = re.match(r"^(?:\d+(?:/[A-Z])?\.\s*§\s+)?\((\d+[a-z]?)\)", seg)
        pno = pm.group(1) if pm else None
        if not re.search(r"lép(?:nek)? hatályba", seg):
            if own_sec and pno:
                par_status.setdefault(pno, "no_clause")
            continue
        other = re.search(r"szöveggel lép hatályba|helyébe|kiegészülve lép|[Nn]em lép hatályba", seg)
        if other or (ST.acts_in(view, s, e, abbrevs) and not own_sec):
            # another act's commencement or change, not a clause of this instrument
            if own_sec and pno:
                par_status[pno] = "other_act" if other and ST.acts_in(view, s, e, abbrevs) else "unread"
            continue
        if own_sec and pno:
            par_status[pno] = "clause"
        g = GEN.match(seg)
        if g:
            kind, date = read_when(g.group("when"), prom)
            gens.append({"kind": kind, "date": date, "text": seg[:300], "span": [s, e], "exceptions": g.group("exc"),
                         "expiry": g.group("expiry")})
            continue
        if not own_sec and not re.match(r"^(?:\d+\.\s*§\s+)?(?:\(\d+[a-z]?\)\s+)?(?:Az?|E törvény) (?:\d|[IVXLC]+\.)", seg):
            continue  # substantive wording, not a commencement clause
        x = EXC.match(seg)
        if x:
            kind, date = read_when(x.group("when"), prom)
            des = read_list(x.group("list"))
            named = clause_units(seg) if any(d["kind"] == "unread" and d.get("secs") is None for d in des) else None
            if named:
                # single-root (§ 94 (4)): a part of the list unread for every unit: the clause's own units
                # bound it; unread (no time) for each of them
                des = [{"kind": "unread", "text": seg[:200], "secs": named[0], "subs": named[1]}]
            excs.append({"designations": des, "kind": kind, "date": date, "text": seg[:300], "span": [s, e]})
            continue
        secs = re.findall(r"(\d+(?:/[A-Z])?)\.\s*§", seg)
        if secs and not re.search(r"alcím|[Ff]ejezet|mellékle|[Ee] törvény(?! \d)", seg.split(" lép")[0]):
            # a clause whose time is not read: unread for the sections it names only
            excs.append({"designations": [{"kind": "unread", "text": seg[:200], "secs": secs}], "kind": "unread",
                         "date": None, "text": seg[:300], "span": [s, e]})
            continue
        named = clause_units(seg)
        if named:
            # single-root (§ 94 (4)): a clause whose time is not read, but whose units are: unread for
            # the sections it names and the sections of the subtitles it names, no other
            excs.append({"designations": [{"kind": "unread", "text": seg[:200], "secs": named[0], "subs": named[1]}],
                         "kind": "unread", "date": None, "text": seg[:300], "span": [s, e]})
            continue
        unread.append({"text": seg[:300], "span": [s, e], "why": "clause"})
    # every exception paragraph the general clause names must be a read clause of this instrument
    if len(gens) == 1 and gens[0].get("exceptions"):
        ns = re.findall(r"\((\d+)\)", gens[0]["exceptions"])
        rng = list(range(int(ns[0]), int(ns[-1]) + 1)) if "–" in gens[0]["exceptions"] and len(ns) == 2 else [int(x) for x in ns]
        for k in rng:
            st = par_status.get(str(k))
            if st not in ("clause", "other_act"):
                unread.append({"text": f"exception paragraph ({k}): {st or 'missing'}", "span": None, "why": "exception_paragraph"})
    status = "read" if len(gens) == 1 and not unread else ("no_general" if not gens else
                                                         "several_general" if len(gens) > 1 else "unread_clause")
    return {"general": gens[0] if len(gens) == 1 else None, "generals": gens, "exceptions": excs,
            "unread": unread, "status": status}


def clause_units(seg):
    """single-root (§ 94 (4)): the own units an otherwise unread commencement clause names, read
    over its whole text up to "lép hatályba": every "N. §" (ranges expanded) and every "N. alcím"
    (ranges kept). (secs, subs) or None when the clause may name a unit by another means: a chapter
    or part, the act as a whole, a range that cannot be expanded, or nothing at all."""
    head = seg.split(" lép hatályba")[0]
    head = re.sub(r"^(?:\d+(?:/[A-Z])?\.\s*§\s+)?(?:\(\d+[a-z]?\)\s+)?", "", head)
    if not re.match(r"^(?:Az?|E törvény) (?:\d|[IVXLC]+\.)", head):
        return None
    if re.search(r"[Ff]ejezet|\b[Rr]ész(?:e|ében)?\b|\b[Ee] törvény(?! kihirdet)|[Ee]z a törvény", head):
        return None
    secs = []
    for m in re.finditer(r"(\d+(?:/[A-Z])?)\.?\s*(?:§\s*)?–\s*(\d+(?:/[A-Z])?)\.\s*§|(\d+(?:/[A-Z])?)\.\s*§", head):
        if m.group(3):
            secs.append(m.group(3))
            continue
        a, b = sec_num(m.group(1)), sec_num(m.group(2))
        if not (a and b) or a[1] or b[1] or b[0] < a[0] or b[0] - a[0] > 300:
            return None
        secs += [str(x) for x in range(a[0], b[0] + 1)]
    subs = []
    for m in re.finditer(r"(\d+(?:/[A-Z])?)\.?(?:\s*–\s*(\d+(?:/[A-Z])?))?\.\s*alcím", head):
        subs.append({"lo": m.group(1), "hi": m.group(2) or m.group(1)})
    if re.search(r"alcím", head) and not subs:
        return None
    if not secs and not subs:
        return None
    return secs, subs


def time_for(regime, sec, par, item, subtitle, chapter):
    """(kind, date, how): the time the regime gives a provision"""
    if regime["status"] != "read":
        return None, None, "regime_" + regime["status"]
    hits = []
    for x in regime["exceptions"]:
        c = [covers(d, sec, par, item, subtitle, chapter) for d in x["designations"]]
        if any(v is None for v in c):
            return None, None, "exception_granularity_or_unread"
        if any(c):
            hits.append(x)
    if len(hits) > 1:
        return None, None, "several_exceptions"
    src = hits[0] if hits else regime["general"]
    return src["kind"], src["date"], ("exception" if hits else "general")


def time_clause(regime, sec, par, item, subtitle, chapter):
    """the span of the clause time_for reads the provision's time from (None when it reads none)"""
    kind, date, how = time_for(regime, sec, par, item, subtitle, chapter)
    if how not in ("exception", "general"):
        return None
    if how == "general":
        return regime["general"].get("span")
    for x in regime["exceptions"]:
        if any(covers(d, sec, par, item, subtitle, chapter) for d in x["designations"]):
            return x.get("span")
    return None


# ---- the inventory ---------------------------------------------------------------------------

MT_PAT = re.compile(r"2012\.\s*évi\s+I\.\s*törvény|munka\s+törvénykönyv")
RENUMBER = re.compile(r"számozás|jelölése\s+\S+\s*(?:-ra|-re)\s+változik|számozása", re.I)
APPLIC = re.compile(r"alkalmaz|irányadó|érteni|tekinteni|hatálybalép|hatályba lép|eltérően|megilleti|illeti meg")


def provision_units(view):
    """the provisions with keys: [(key, start, end, section, paragraph, item)] in document order.
    A section whose first line carries "(1)" is its paragraph (1); items of a list provision are
    their own units ("§ 175 (34) b)")."""
    out = []
    sec = None
    for s, e, lab in ST.provisions(view):
        if lab.startswith("s:"):
            sec = lab[2:]
            m = re.match(r"\d+(?:/[A-Z])?\.\s*§[ \t]*\((\d+[a-z]?)\)", view.mask[s:s + 40])
            par = m.group(1) if m else None
        else:
            par = lab[2:]
        if sec is None:
            continue
        key = f"§ {sec}" + (f" ({par})" if par else "")
        out.append((key, s, e, sec, par, None))
        for a, b, il in ST.items(view, s, e):
            out.append((f"{key} {il})", a, b, sec, par, il))
    return out


def classify_unit(view, abbrevs, key, s, e, sec, par, item, lead, prov_end=None):
    """the class and operations of one provision (or list item) citing the Mt."""
    acts = {k for k, _, _ in ST.acts_in(view, s, e, abbrevs)}
    if item is not None and not acts and lead:
        acts = {k for k, _, _ in ST.acts_in(view, lead[0], lead[1], abbrevs)}
    if MT not in acts:
        return None
    seg = view.mask[s:e]
    formula = bool(ST.FORMULA_RE.search(seg)) or (item is not None and lead and ST.FORMULA_RE.search(view.mask[lead[0]:lead[1]]))
    rec = {"key": key, "span": view.bspan(s, e), "chars": [s, e], "section": sec, "paragraph": par, "item": item,
           "acts": sorted(acts), "text": ws(view.text[s:e])[:400]}
    if not formula:
        rec["class"] = "transitional" if APPLIC.search(seg) else "reference"
        rec["rule"] = "no amending formula; " + ("applicability language" if rec["class"] == "transitional" else "a citation")
        return rec
    text = re.sub(r"\n[^\n„”]*\bs\. k\.,[^„”]*$", "", view.text[s:e])
    item_tail = False
    if item is not None and lead:
        whole = re.sub(r"\n[^\n„”]*\bs\. k\.,[^„”]*$", "", view.text[lead[0]:prov_end])
        item_tail = bool(re.search(r"(?:szöveg|szövegek)\s+lép(?:nek)?\.\s*$", whole))
        text = view.text[lead[0]:lead[1]] + " " + re.sub(r"^[a-z]{1,3}\)\s*", "", text)
    sk, quotes, ctx = skeleton(text)
    if sk is None:
        rec.update({"class": "unclassified", "uncertainty": {"code": "quotation_unbalanced", "typed": ["E", "C"]}})
        return rec
    ab_mt = [a for a, k in abbrevs.items() if k == MT]
    if len(acts) > 1 and not mt_subject(sk, ab_mt)[0] and not re.match(SUBJ + r"Hatályát veszti (?:az? )?(?:" +
            "|".join([re.escape(x) for x in ab_mt] + [r"[Aa] munka törvénykönyvéről"]) + r")", sk):
        # another act's change that cites the Mt. outside quotations: the Mt. is not its subject
        rec["class"] = "reference"
        rec["rule"] = "an amending formula whose subject is another act"
        return rec
    ops, why = parse_ops(sk, quotes, ctx, ab_mt, item_tail)
    if ops is None:
        rec.update({"class": "unclassified", "uncertainty": {"code": "formula_unread:" + why, "typed": ["E", "C"]},
                    "skeleton": sk[:400]})
        return rec
    destructive = any(o["op"] in ("REPEAL", "REPEAL_TEXT", "ANNUL", "ANNUL_TEXT") for o in ops)
    commencement_payload = any(o.get("payload") and re.search(r"E törvény[^„”]{0,200}lép hatályba", o["payload"]) for o in ops)
    rec["class"] = "repeal" if destructive else "commencement" if commencement_payload else "amendment"
    rec["ops"] = ops
    rec["skeleton"] = sk[:400]
    return rec


def inventory_view(view, key, date, decision):
    abbrevs = ST.abbreviations(view)
    rows = []
    if decision:
        pts, stop = ST.decision_points(view)
        for s, e, lab in pts:
            if lab == "decision:0" and len(pts) > 1:
                continue
            acts = {k for k, _, _ in ST.acts_in(view, s, min(e, stop), abbrevs)}
            if MT not in acts:
                continue
            cls, evid, interp = ST.decision_class(view, s, min(e, stop))
            c = {"textually_effective": "repeal", "unresolved": "unclassified"}.get(cls, "reference")
            row = {"key": lab, "span": view.bspan(s, e), "chars": [s, e], "class": c, "decision_class": cls,
                   "text": ws(view.text[s:e])[:400],
                   "missing": ["time"] if c == "repeal" else None,
                   "note": "the decision's time is not stated in its own words (not established here)"
                   if c == "repeal" else None}
            if c == "repeal":
                ops, why = decision_ops(view.text[s:min(e, stop)])
                row["ops"] = ops
                if why:
                    row["ops_unread"] = why
            rows.append(row)
        if pts:
            dt = decision_time(view, pts, stop, date)
            for r in rows:
                if r["class"] == "repeal":
                    r["decision_time"] = dt
        return rows, abbrevs, None, {}
    units = provision_units(view)
    prov_span = {}
    for k, s, e, sec, par, il in units:
        if il is None:
            prov_span[k] = (s, e)
    regime = commencement(view, date, abbrevs)
    heads = headings(view)
    subs = {k: v[0] for k, v in heads.items()}
    seen = {}
    listed = {k.rsplit(" ", 1)[0] for k, s, e, sec, par, il in units if il is not None}
    for k, s, e, sec, par, il in units:
        if il is None and k in listed:
            continue  # a list provision: its items are the instructions
        lead = None
        if il is not None:
            pk = k.rsplit(" ", 1)[0]
            ps, pe = prov_span[pk]
            its = ST.items(view, ps, pe)
            lead = (ps, its[0][0]) if its else None
        r = classify_unit(view, abbrevs, k, s, e, sec, par, il, lead, prov_span.get(k.rsplit(" ", 1)[0], (0, e))[1])
        if r is None:
            continue
        seen[k] = seen.get(k, 0) + 1
        kind, d, why = time_for(regime, sec, par, il, *(heads.get(sec) or (None, None)))
        r["subtitle"] = subs.get(sec)
        r["time"] = {"kind": kind, "date": d, "how": why}
        r["time_clause"] = time_clause(regime, sec, par, il, *(heads.get(sec) or (None, None)))
        rows.append(r)
    for r in rows:
        if seen.get(r["key"], 0) > 1:
            r["class"] = "unclassified"
            r["uncertainty"] = {"code": "duplicate_key", "typed": ["E"]}
            r.pop("ops", None)
    return rows, abbrevs, regime, subs


# ---- Constitutional Court decisions (mechanism AB, docs/a3/mt-p23-mech.md § 4) ------------------

MT_NAME = r"munka törvénykönyvéről szóló 2012\. évi I\. törvény"
ORD_SENT = {"első": 1, "második": 2, "harmadik": 3, "negyedik": 4, "ötödik": 5, "hatodik": 6}
DEC_WORDS = re.compile(r"(?P<sec>\d+(?:/[A-Z])?)\. § \((?P<par>\d+[a-z]?)\) bekezdés(?:e|ének)?"
                       r"(?: (?P<ord>" + "|".join(ORD_SENT) + r") mondatának (?:(?:utolsó|első) )?fordulata)?"
                       r" ?\(? ?„(?P<w>[^„”]*)”\)?(?: szövegrésze)?")


def decision_ops(text):
    """the annulment an operative point states on the Mt.: "… az Mt. N. § (k) bekezdés(ének) „W”
    szövegrésze … megsemmisíti", or "… N. § (k) bekezdés <ordinal> mondatának utolsó fordulata („W”)
    … megsemmisíti". Every designation of the Mt.'s words in the point must read the same; returns
    ([op], None) or (None, why)"""
    t = ws(text)
    if not re.search(r"\bmegsemmisíti\b", t):
        return None, "no_annulment"  # the verb; "a megsemmisített rendelkezés" annuls nothing
    found = []
    for m in re.finditer(MT_NAME + r" ", t):
        w = DEC_WORDS.match(t, m.end())
        if w:
            found.append((f"§ {w.group('sec')} ({w.group('par')})", ORD_SENT.get(w.group("ord")), ws(w.group("w"))))
    if not found:
        return None, "designation"
    if len(set(found)) != 1:
        return None, "designations_differ"
    tg, sent, words = found[0]
    op = {"op": "ANNUL_TEXT", "targets": [tg], "pre": False, "old": words, "payload": None, "context": None,
          "formula": "AB-words"}
    if sent:
        op["sentence"] = sent
    return [op], None


AB_DATE = re.compile(r"(\d{4})\.\s+(" + "|".join(MONTHS) + r")\s+(\d{1,2})\.?\s*(?:napjával|napján|"
                     r"-(?:ával|ével|jével|jával|án|én|jén|ján))")


def decision_time(view, pts, stop, published):
    """The typed time outcome of a decision's operative part (every point, up to its reasoning):
    - `prevention`: the annulled provision does not enter into force ("nem lép hatályba"): refused;
    - `retrospective`: annulment back in time ("visszamenőleg", "visszaható", "ex tunc"): refused
      unless a date fixes it, and then it is `explicit`;
    - `explicit`: the decision fixes its own date (pro futuro or back in time): that date, when every
      date it states agrees (else `ambiguous`, refused); the default is never applied to it;
    - `departure`: the decision invokes the Court's power to depart (Abtv. § 45 (4)) without a date:
      refused;
    - `stated_default`: the decision states the default in its own words ("… közzétételét követő
      napon hatályát veszti"): the day after its publication;
    - `default`: none of these: Abtv. § 45 (1) as in force on the publication date decides it (the
      `abtv` evidence), the day after publication.
    Points restricting applicability ("nem alkalmazható") change no text and are listed (`applicability`)."""
    op = ws(view.text[pts[0][0]:stop]) if pts else ""
    out = {"published": published, "applicability": [], "statements": []}
    for s, e, lab in pts:
        seg = ws(view.text[s:min(e, stop)])
        if "nem alkalmazható" in seg and not re.search(r"\bmegsemmisíti\b", seg):
            out["applicability"].append(lab)
    dates = sorted({iso(*m.groups()) for m in AB_DATE.finditer(op)})
    if "nem lép hatályba" in op:
        out.update(outcome="prevention", date=None)
    elif dates:
        out.update(outcome="explicit" if len(dates) == 1 else "ambiguous", date=dates[0] if len(dates) == 1 else None,
                   statements=dates)
    elif re.search(r"visszamenőleg|visszaható|ex tunc", op):
        out.update(outcome="retrospective", date=None)
    elif re.search(r"45\. § \(4\)|eltérően (?:határoz|állapít)", op):
        out.update(outcome="departure", date=None)
    elif re.search(r"közzétételét követő napon hatályát veszti", op):
        out.update(outcome="stated_default", date=add_days(published, 1))
    else:
        out.update(outcome="default", date=None)
    return out


ABTV = "TV/2011/151"
ABTV_NAME = r"(?:Alkotmánybíróságról szóló 2011\. évi CLI\. törvény|Abtv\.)"
ABTV_AMEND = re.compile(ABTV_NAME + r" 45\. §(?:-a| \((?P<par>\d+[a-z]?)\) bekezdés(?:e|ében))?"
                        r" (?P<how>helyébe|a következő|szövegrész|hatályát veszti)")


def cmd_abtv(a):
    """Abtv. § 45 (1) as promulgated (read from its view) and every amendment of § 45 in the corpus
    (an act whose words amend it: "… 45. § (k) bekezdése helyébe …", "… 45. §-a a következő …
    bekezdéssel egészül ki"), each with its promulgation date and its new words"""
    vdir = os.path.dirname(guard(a.index))
    idx = ST.load_index(a.index)
    row = next((x for x in idx if x["key"] == ABTV), None)
    if not row:
        sys.exit("mt_act_inventory abtv: the Abtv. is not in the corpus")
    p = os.path.join(vdir, row["file"])
    t = ws(open(p, encoding="utf-8").read())
    m = re.search(r"45\. § \(1\) (?P<w>.+?)(?= \(2\) )", t)
    base = m.group("w") if m else None
    default = bool(base and re.search(r"megsemmisítésről szóló határozatának a hivatalos lapban való közzétételét "
                                      r"követő napon hatályát veszti", base))
    amendments = []
    for x in idx:
        if not x.get("file") or not x["key"].startswith("TV/") or x["key"] == ABTV:
            continue
        q = os.path.join(vdir, x["file"])
        if not os.path.exists(q):
            continue
        raw = open(q, encoding="utf-8").read()
        if "CLI. törvény" not in raw and "Abtv." not in raw:
            continue
        tt = ws(raw)
        for mm in ABTV_AMEND.finditer(tt):
            tail = tt[mm.end():mm.end() + 1200]
            q1 = re.search(r"„(.*?)”", tail)
            par, how = mm.group("par"), mm.group("how")
            ins = re.match(r" \((\d+[a-z]?)\) bekezdéssel egészül ki", tail) if how == "a következő" else None
            if how == "a következő" and par is None:
                # "45. §-a a következő (1a) bekezdéssel egészül ki": the inserted paragraph; anything
                # else stays unread (paragraph None: the whole section)
                par, how = (ins.group(1), "insert") if ins else (None, "unread")
            amendments.append({"instrument": x["key"], "file": x["file"], "promulgated": x["date"],
                               "paragraph": par, "how": how,
                               "text": tt[mm.start():mm.end() + 160], "new": q1.group(1) if q1 else None})
    out = {"version": "cik-a3-p23-abtv/1", "instrument": ABTV, "file": row["file"], "view_sha256": sha(p),
           "promulgated": row["date"], "paragraph_1": base, "default_rule": default,
           "amendments": sorted(amendments, key=lambda y: (y["promulgated"], y["instrument"])),
           "inputs": {"index": {"path": os.path.realpath(a.index), "sha256": sha(a.index)}, "tool_sha256": sha(__file__)}}
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"default_rule": default, "amendments": [(y["promulgated"], y["instrument"], y["paragraph"], y["how"])
                                                              for y in out["amendments"]]}, ensure_ascii=False))


def abtv_version(abtv, published):
    """(None, version) when Abtv. § 45 (1) as promulgated is the text in force for a decision published
    on `published`: no amendment of paragraph (1) or of the whole section promulgated by then, and
    every other paragraph inserted or replaced by then leaves (1) untouched (its words do not name
    the (1) bekezdés). Else (why, None)."""
    if not abtv or not abtv.get("default_rule"):
        return "abtv_unread", None
    if published < "2012-01-01":
        return "abtv_not_in_force", None
    seen = []
    for x in abtv.get("amendments") or []:
        if x["promulgated"] > published:
            continue
        if x["paragraph"] in (None, "1") or x.get("new") is None or "(1) bekezdés" in (x.get("new") or ""):
            return "abtv_version_unread", None
        seen.append(f"{x['instrument']} ({x['paragraph']})")
    return None, {"instrument": ABTV, "paragraph": "45. § (1)", "as": "promulgated", "file": abtv.get("file"),
                  "view_sha256": abtv.get("view_sha256"), "other_paragraphs_amended": seen}


def cmd_inventory(a):
    vdir = os.path.dirname(guard(a.index))
    out = []
    for x in ST.load_index(a.index):
        k = x["key"]
        if k in (MT, MTH) or not x.get("file") or not (k.startswith("TV/") or "/AB/" in k):
            continue
        p = os.path.join(vdir, x["file"])
        if not os.path.exists(p):
            continue
        if not MT_PAT.search(open(p, encoding="utf-8").read()):
            continue
        v = ST.View(p)
        dec = x.get("kind") == "decision" or "/AB/" in k
        v.decision, v.date = dec, x["date"]
        rows, ab, regime, subs = inventory_view(v, k, x["date"], dec)
        if not rows:
            continue
        out.append({"instrument": k, "file": x["file"], "view_sha256": sha(p), "promulgated": x["date"],
                    "decision": dec, "abbreviations": ab, "commencement": regime,
                    "renumbering": bool(RENUMBER.search(" ".join(r["text"] for r in rows if r["class"] in
                                                                  ("amendment", "repeal", "unclassified")))),
                    "provisions": rows})
    counts = {}
    for i in out:
        for r in i["provisions"]:
            counts[r["class"]] = counts.get(r["class"], 0) + 1
    inv = {"version": "cik-a3-p23-act-inventory/1", "act": MT,
           "inputs": {"index": {"path": os.path.realpath(a.index), "sha256": sha(a.index)}, "tool_sha256": sha(__file__)},
           "instruments": len(out), "counts": counts, "inventory": out}
    json.dump(inv, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"instruments": len(out), "counts": counts}, ensure_ascii=False))


# ---- conditional commencement evidence -------------------------------------------------------

DETERMINATION = re.compile(r"Megállapítottam, hogy (?P<cond>.+?) mint hatálybalépési feltétel (?P<date>" + DATE.replace("(?:-(?:án|én|jén|ján|-án)|\\s+napján)", r"\s+napján") +
                           r") következett be, ezáltal (?P<list>.+?) hatálybalépésének naptári napja (?P<date2>\d{4}\.\s+\w+\s+\d{1,2})\.")
DELEG = re.compile(r"(?P<act>\d{4}\. évi [IVXLCDM]+\. törvény) (?P<prov>\d+\. § \(\d+\) bekezdése)")


def _act_key(s):
    m = ST.ACT_RE.search(s)
    return f"TV/{m.group(1)}/{ST.roman(m.group(2))}" if m else None


def read_determination(text):
    """the determination's own words: the condition, the date, and per act the units"""
    t = ws(text)
    m = DETERMINATION.search(t)
    if not m:
        return None
    dm = re.match(DATE.replace("(?:-(?:án|én|jén|ján|-án)|\\s+napján)", r"\s+napján"), m.group("date"))
    date = iso(*dm.groups())
    d2 = re.match(r"(\d{4})\.\s+(\w+)\s+(\d{1,2})", m.group("date2"))
    if not d2 or d2.group(2) not in MONTHS or iso(*d2.groups()) != date:
        return None
    cond = m.group("cond")
    ci = re.search(r"(\d+/\d{4}\. \([IVXLC]+\. \d+\.\) Korm\. rendelet) szerinti veszélyhelyzet megszűnés", cond)
    acts = []
    for part in re.split(r"(?:^|,? valamint )?\b([a-z])\) ", m.group("list")):
        pass
    pts = re.split(r"\s*\b[a-z]\)\s+", m.group("list"))
    for p in [x for x in pts if x.strip()]:
        p = re.sub(r",?\s*valamint\s*$", "", p.strip()).strip().rstrip(",")
        k = _act_key(p)
        if not k:
            return None
        am = ST.ACT_RE.search(p)
        tail = p[am.end():].strip()
        if not tail:
            acts.append({"act": k, "scope": "act", "units": None, "words": p})
            continue
        lst = read_list(tail)
        if any(u["kind"] == "unread" for u in lst):
            return None
        acts.append({"act": k, "scope": "units", "units": lst, "words": p})
    deleg = [{"act": _act_key(x.group("act")), "provision": x.group("prov")} for x in DELEG.finditer(t[:m.start()])]
    return {"condition": cond, "condition_instrument": ci.group(1) if ci else None, "date": date, "acts": acts,
            "delegations": [d for d in deleg if d["act"] and d["act"] != "TV/2010/130"]}


def read_act_conditional(view, prom, cond_instrument):
    """an act's conditional commencement provision(s) naming the condition, and the delegation
    provision (the date fixed by an individual decision in the gazette)"""
    out, deleg = [], []
    for s, e, lab in ST.provisions(view):
        seg = ws(view.text[s:e])
        if cond_instrument and cond_instrument in seg and "megszűnésekor lép hatályba" in seg:
            m = re.match(r"^(?:\d+\.\s*§\s+)?(?:\((\d+)\)\s+)?(?P<body>.+?) a " + re.escape(cond_instrument) +
                         r" szerinti veszélyhelyzet megszűnésekor lép hatályba\.", seg)
            if m:
                body = m.group("body")
                g = re.match(r"^(?:Ez a|E) törvény(?: – a \((\d+)\)–\((\d+)\) bekezdésben foglalt kivétellel –)?$", body)
                if g:
                    out.append({"paragraph": m.group(1), "scope": "act_general", "span": [s, e], "text": seg[:400],
                                "except_from": g.group(1), "except_to": g.group(2)})
                else:
                    lst = read_list(re.sub(r"^(?:A|Az)\s+", "", body))
                    if any(u["kind"] == "unread" for u in lst):
                        lst = None
                    out.append({"paragraph": m.group(1), "scope": "units", "units": lst, "span": [s, e], "text": seg[:400]})
        if re.search(r"hatálybalépésének (?:naptári napját|időpontját) a miniszterelnök .*egyedi határozatával állapítja meg", seg):
            m = re.match(r"^(?:\d+\.\s*§\s+)?\((\d+)\)", seg)
            deleg.append({"paragraph": m.group(1) if m else None, "span": [s, e], "text": seg[:400]})
    return out, deleg


def cmd_evidence(a):
    vdir = os.path.dirname(guard(a.index))
    idx = {x["key"]: x for x in ST.load_index(a.index)}
    ev = {"version": "cik-a3-p23-commencement-evidence/1", "determinations": [], "abstentions": []}
    for dk, corr in ((a.determination, a.corroboration),):
        x = idx.get(dk)
        if not x:
            ev["abstentions"].append({"instrument": dk, "why": "not in the corpus"})
            continue
        p = os.path.join(vdir, x["file"])
        text = open(guard(p), encoding="utf-8").read()
        det = read_determination(text)
        if det is None:
            ev["abstentions"].append({"instrument": dk, "why": "the determination's words are not read completely"})
            continue
        # corroboration: the condition's own source ends the emergency, in force on the date
        cx = idx.get(corr)
        verified = None
        if cx:
            ct = ws(open(guard(os.path.join(vdir, cx["file"])), encoding="utf-8").read())
            ends = det["condition_instrument"] and re.search(re.escape(det["condition_instrument"]) +
                                                             r" szerinti,? .{0,400}?veszélyhelyzetet megszünteti", ct)
            inf = re.search(r"Ez a rendelet " + DATE + r" lép hatályba", ct)
            cdate = iso(*inf.groups()) if inf else None
            verified = {"instrument": corr, "file": cx["file"], "view_sha256": sha(os.path.join(vdir, cx["file"])),
                        "ends_condition": bool(ends), "in_force": cdate, "agrees": bool(ends) and cdate == det["date"]}
        entry = {"instrument": dk, "file": x["file"], "view_sha256": sha(p), "published": x["date"],
                 "fact": {"kind": "condition_occurred", "condition": det["condition"],
                          "condition_instrument": det["condition_instrument"], "date": det["date"]},
                 "corroboration": verified, "acts": []}
        if not (verified and verified["agrees"]):
            ev["abstentions"].append({"instrument": dk, "why": "independent verification failed or missing",
                                      "corroboration": verified})
            continue
        for act in det["acts"]:
            ax = idx.get(act["act"])
            if not ax:
                ev["abstentions"].append({"instrument": dk, "act": act["act"], "why": "the act is not in the corpus"})
                continue
            v = ST.View(os.path.join(vdir, ax["file"]))
            conds, deleg = read_act_conditional(v, ax["date"], det["condition_instrument"])
            cited = [d for d in det["delegations"] if d["act"] == act["act"]]
            dp = cited[0]["provision"] if cited else None
            dpar = re.search(r"\((\d+)\)", dp).group(1) if dp else None
            ok_deleg = bool(dp and any(d["paragraph"] == dpar for d in deleg))
            row = {"act": act["act"], "file": ax["file"], "view_sha256": sha(os.path.join(vdir, ax["file"])),
                   "determination_scope": act["scope"],
                   "determination_units": act["units"],
                   "delegation_cited": dp, "delegation_in_act": ok_deleg,
                   "conditional_provisions": conds, "subtitles": subtitles(v)}
            if not ok_deleg or not conds or any(c.get("scope") == "units" and c.get("units") is None for c in conds):
                ev["abstentions"].append({"instrument": dk, "act": act["act"],
                                          "why": "the act's delegation or conditional provision is not read",
                                          "delegation_in_act": ok_deleg, "conditional_provisions": conds})
                continue
            entry["acts"].append(row)
        ev["determinations"].append(entry)
    ev["inputs"] = {"index": {"path": os.path.realpath(a.index), "sha256": sha(a.index)}, "tool_sha256": sha(__file__)}
    json.dump(ev, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"determinations": [(d["instrument"], d["fact"]["date"], [x["act"] for x in d["acts"]])
                                         for d in ev["determinations"]], "abstentions": len(ev["abstentions"])},
                     ensure_ascii=False))


def evidence_time(evd, instrument, sec, regime_exceptions=None):
    """(date, provenance) when the evidence fixes the time of a provision of section `sec` of
    `instrument`; (None, abstention) when it does not"""
    for d in (evd or {}).get("determinations", []):
        for row in d["acts"]:
            if row["act"] != instrument:
                continue
            sub = row["subtitles"].get(sec)
            in_det = row["determination_scope"] == "act" or any(
                covers(u, sec, None, None, sub) for u in row["determination_units"])
            in_act = None
            for c in row["conditional_provisions"]:
                if c["scope"] == "units":
                    if any(covers(u, sec, None, None, sub) for u in c["units"]):
                        in_act = c
                elif c["scope"] == "act_general":
                    in_act = in_act or c
            if in_act is None:
                return None, {"why": "the act's conditional provisions do not reach the section", "determination": d["instrument"]}
            if in_act["scope"] == "act_general" and in_act.get("except_from"):
                # a section an exception paragraph names has its own (unconditional) time
                if regime_exceptions is None:
                    return None, {"why": "exceptions of the general conditional clause not read", "determination": d["instrument"]}
                for x in regime_exceptions:
                    c = [covers(z, sec, None, None, sub) for z in x["designations"]]
                    if any(v is None for v in c) or any(c):
                        return None, {"why": "the section is (or may be) excepted from the conditional clause",
                                      "determination": d["instrument"]}
            if not in_det:
                return None, {"why": "scope ambiguous: the act's conditional provision reaches the section, the "
                                     "determination does not list it", "determination": d["instrument"]}
            return d["fact"]["date"], {"determination": d["instrument"], "file": d["file"], "view_sha256": d["view_sha256"],
                                       "fact": d["fact"], "corroboration": d["corroboration"],
                                       "act_provision": in_act["text"][:200], "subtitle": sub,
                                       "delegation": row["delegation_cited"], "typed": "T resolved by evidence"}
    return None, None


# ---- annotation -----------------------------------------------------------------------------

def carrier_of(e, instrument, mode):
    c = (e.get("provenance") or {}).get("carrier") or ""
    c = c.replace(instrument, "").strip()
    return c or None


def ev_targets(e):
    ts = e.get("targets")
    if not ts:
        t = e.get("target")
        ts = [t] if t is not None else []
    return ts


def components(e, op, time, mode):
    """the four components of event e against an inventory operation; mode C compares without
    white space. Returns ({comp: evidence or None}, contradictions)"""
    comp, contra = {}, []
    same_op = e["op"] == op["op"] and bool(e.get("pre_commencement")) == bool(op.get("pre"))
    comp["op"] = {"formula": op["formula"], "type": op["op"]} if same_op else None
    if not same_op:
        contra.append("op")
    es, os_ = addr_set(ev_targets(e)), addr_set(op["targets"])
    if es is None or os_ is None:
        same = json.dumps(ev_targets(e), sort_keys=True) == json.dumps(op["targets"], sort_keys=True)
        comp["target"] = {"as_written": op["targets"]} if same else None
    else:
        comp["target"] = {"addresses": sorted(os_)} if es == os_ else None
        if es != os_:
            contra.append("target")
    strip = (lambda s: ws(s).replace(" ", "")) if mode == "C" else ws
    if op["op"] in ("REPEAL", "ANNUL", "REPEAL_TEXT", "ANNUL_TEXT"):
        pay_ok = not ws(e.get("new")) and strip(e.get("old")) == strip(op.get("old"))
        comp["payload"] = {"text": None, "old": op.get("old")} if pay_ok else None
        if not pay_ok:
            contra.append("payload")
        return _time_comp(comp, contra, e, time)
    pay_ok = op.get("payload") is not None and strip(e.get("new")) == strip(op["payload"])
    if op.get("old") is not None or e.get("old"):
        pay_ok = pay_ok and strip(e.get("old")) == strip(op.get("old"))
    ctx_e = e.get("context") or {}
    ctx_o = op.get("context") or {}
    ctx_ok = all(strip(ctx_e.get(k)) == strip(ctx_o.get(k)) for k in ("opening", "closing"))
    comp["payload"] = {"text": op.get("payload"), "context": ctx_o} if pay_ok and ctx_ok else None
    # a contradiction needs a value on both sides: the words differ, or the event states context
    # words the inventory reads otherwise (mode C's ledger states none)
    ctx_contra = any(ws(ctx_e.get(k)) and strip(ctx_e.get(k)) != strip(ctx_o.get(k)) for k in ("opening", "closing"))
    if op.get("payload") is not None and ((ws(e.get("new")) and not pay_ok) or ctx_contra):
        contra.append("payload")
    return _time_comp(comp, contra, e, time)


def _time_comp(comp, contra, e, time):
    t = time or {}
    comp["time"] = {"date": t.get("date"), "how": t.get("how"), "kind": t.get("kind")} \
        if t.get("date") and t.get("kind") in ("absolute", "relative", "evidence") and e.get("effective") == t["date"] else None
    if t.get("date") and t.get("kind") in ("absolute", "relative", "evidence") and e.get("effective") and \
            e.get("effective") != t["date"]:
        contra.append("time")
    return comp, contra


def match_instruction(evs, ops):
    """one-to-one matching of an instruction's events to the operations read (type and target
    set); (pairs {event id: op index}, unmatched events, unmatched ops)"""
    pairs, used = {}, set()

    def same_sentence(e, o):
        # an operation read for one sentence matches only the event of that sentence
        if "sentence" not in o:
            return True
        sc = e.get("scope") or {}
        return sc.get("kind") == "sentence" and sc.get("n") == o["sentence"]
    for e in evs:
        es = addr_set(ev_targets(e))
        cand = [k for k, o in enumerate(ops) if k not in used and o["op"] == e["op"] and same_sentence(e, o) and
                ((es is not None and addr_set(o["targets"]) == es) or
                 json.dumps(o["targets"], sort_keys=True) == json.dumps(ev_targets(e), sort_keys=True))]
        if len(cand) == 1:
            pairs[e["id"]] = cand[0]
            used.add(cand[0])
    # a unit repeal of several units extracted as one event per unit: the events partition it
    for k, o in enumerate(ops):
        if k in used or o["op"] != "REPEAL":
            continue
        want = addr_set(o["targets"])
        part = [e for e in evs if e["id"] not in pairs and e["op"] == "REPEAL" and addr_set(ev_targets(e))
                and addr_set(ev_targets(e)) <= (want or set())]
        got = set()
        for e in part:
            got |= addr_set(ev_targets(e))
        if want and got == want and sum(len(addr_set(ev_targets(e))) for e in part) == len(want):
            for e in part:
                pairs[e["id"]] = ("part", k)
            used.add(k)
    return pairs, [e for e in evs if e["id"] not in pairs], [k for k in range(len(ops)) if k not in used]


def structural_refusal(manifest):
    if not manifest:
        return "modes A and B need --driver-manifest (the inventory is admissible only with --supplement or --guard)"
    m = json.load(open(guard(manifest), encoding="utf-8"))
    if not (m.get("supplement") or m.get("guard") is not None):
        return ("the driver ran without --supplement and without --guard: the inventory alone is not admissible "
                "(test/fixtures/a3-p22-inventory-chapter.json)")
    return None


# ---- payload repair at nested quotation marks (mechanism PR, docs/a3/mt-p23-mech.md § 5) ---------

def repair_check(e, rep):
    """None when every space the extraction repair (mk_text.py --respace) inserted in the record's
    carrier lies at a nested quotation boundary, else why not. `rep`: {"dir": the repair maps,
    "index": {view file: index row}}. The record's span (provenance.issue_span, bytes of the
    repaired issue text) is read in the repaired text; the map's digest must be that text's. A
    space is at a nested boundary when it separates a letter or digit from an inner quotation
    mark on the mark's outer side (before an inner „, after an inner ”) inside the outer quotation
    (depth at least 1 after the inner pair). The quotation marks of the carrier must be balanced,
    nested at most two deep, and no inner closing mark may be followed by the formula's own words
    ("szöveg", "szövegrész", "rendelkezés lép"): then the inner mark could be the outer boundary."""
    if not rep:
        return "repair_evidence"
    pv = e.get("provenance") or {}
    row = (rep.get("index") or {}).get(pv.get("file"))
    span = pv.get("issue_span")
    if not row or not span or not row.get("issue_text") or not row.get("issue"):
        return "repair_unlocated"
    mp = os.path.join(rep["dir"], row["issue"] + ".json")
    if not os.path.exists(mp):
        return "repair_map_missing"
    rep.setdefault("used", {})[row["issue"]] = sha(mp)
    raw = open(guard(row["issue_text"]), "rb").read()
    m = json.load(open(guard(mp), encoding="utf-8"))
    if hashlib.sha256(raw).hexdigest() != m.get("repaired_sha256"):
        return "repair_map_mismatch"
    t = raw.decode("utf-8")
    a, b = len(raw[:span[0]].decode("utf-8", "ignore")), len(raw[:span[1]].decode("utf-8", "ignore"))
    seg = t[a:b]
    depth, d_at, mx = 0, [], 0
    for k, ch in enumerate(seg):
        d_at.append(depth)
        if ch == "„":
            depth += 1
            mx = max(mx, depth)
        elif ch == "”":
            depth -= 1
            if depth < 0:
                return "quotation_unbalanced"
            if depth >= 1 and re.match(r"\s*(?:szöveg|rendelkezés(?:ek)? lép)", seg[k + 1:k + 30]):
                return "quotation_ambiguous"
    if depth != 0:
        return "quotation_unbalanced"
    if mx > 2:
        return "quotation_too_deep"
    ins = [p + k - a for k, p in enumerate(m.get("inserted_spaces_at") or []) if a <= p + k < b]
    for q in ins:
        if seg[q] != " " or q == 0 or q + 1 >= len(seg):
            return "repair_unlocated"
        before = seg[q + 1] == "„" and seg[q - 1].isalnum() and d_at[q] >= 1
        after = seg[q - 1] == "”" and seg[q + 1].isalnum() and d_at[q] >= 1
        if not (before or after):
            return "repair_not_quotation_boundary"
    return None


def decision_result(evs, ii, abtv, mode):
    """mechanism AB: an instruction of a Constitutional Court decision against the inventory's reading
    of its operative point (decision_ops) and the decision's time (decision_time, with Abtv. § 45 (1)
    for the default). Returns (res, row) as for an act's provision, or (None, why)."""
    inst = ii["instrument"]
    rep = [r for r in ii["provisions"] if r["class"] == "repeal"]
    carriers = {carrier_of(e, inst, mode) for e in evs}
    if len(carriers) != 1:
        return None, "carrier not unique"
    c = carriers.pop()
    if c is None:
        r = rep[0] if len(rep) == 1 else None
    else:
        m = re.fullmatch(r"(\d{1,2})\.", c)
        r = next((x for x in rep if m and x["key"] == f"decision:{m.group(1)}"), None)
    if r is None or not r.get("ops"):
        return None, "no annulment read for the carrier"
    dt = r.get("decision_time") or {}
    t, why = None, None
    if dt.get("outcome") == "default":
        why, ver = abtv_version(abtv, dt.get("published") or "")
        if ver:
            t = {"kind": "decision", "date": add_days(dt["published"], 1), "how": "abtv_45_1", "outcome": "default",
                 "abtv": ver}
    elif dt.get("outcome") in ("stated_default", "explicit") and dt.get("date"):
        t = {"kind": "decision", "date": dt["date"], "how": dt["outcome"], "outcome": dt["outcome"]}
    else:
        why = "decision_time:" + str(dt.get("outcome"))
    op = r["ops"][0]
    res = {"key": r["key"], "class": "repeal", "events": {}, "complete": len(evs) == 1, "decision_time": dt,
           "time_refused": why}
    for e in evs:
        comp, contra = {}, []
        comp["op"] = {"formula": op["formula"], "type": op["op"]} if e["op"] == op["op"] else None
        es, os_ = addr_set(ev_targets(e)), addr_set(op["targets"])
        comp["target"] = {"addresses": sorted(os_)} if es == os_ else None
        sc = e.get("scope") or {}
        sent_ok = (sc.get("kind") == "sentence" and sc.get("n") == op["sentence"]) if op.get("sentence") else \
            sc.get("kind") in (None, "whole")
        if not sent_ok:
            comp["target"] = None
        comp["payload"] = {"text": None, "old": op["old"]} if ws(e.get("old")) == op["old"] and not ws(e.get("new")) else None
        comp["time"] = t if t and e.get("effective") == t["date"] else None
        for k in ("op", "target", "payload"):
            if comp[k] is None:
                contra.append(k)
        if t and e.get("effective") and e["effective"] != t["date"]:
            contra.append("time")
        res["events"][e["id"]] = {"comp": comp, "contra": contra}
    return res, r


def annotate(events, inv, mode, evd=None, use_inventory=True, abtv=None, repairs=None, verifier=None):
    by_inst = {i["instrument"]: i for i in (inv or {}).get("inventory", [])}
    out = [json.loads(json.dumps(e)) for e in events]
    log, unmatched_ops = [], []
    groups = {}
    for e in out:
        inst = e.get("instrument")
        if inst in (MT, MTH) or e["id"].startswith(("guard:", "uncovered:", "inventory:", "base:")):
            continue
        if mode in ("A", "B") and not (e.get("provenance") or {}).get("record"):
            continue
        # mode C: the ledger groups whole sections into one instruction; compare per carrier
        gk = carrier_of(e, inst, mode) if mode == "C" else e.get("instruction")
        groups.setdefault((inst, gk), []).append(e)
    # 1. conditional commencement evidence: the time of an undated event
    if evd:
        for (inst, ins), evs in groups.items():
            ii = by_inst.get(inst)
            for e in evs:
                if e.get("effective"):
                    continue
                c = carrier_of(e, inst, mode) or ""
                m = re.match(r"^§ (\d+(?:/[A-Z])?)", c)
                if not m:
                    continue
                regime = (ii or {}).get("commencement") or {}
                date, prov = evidence_time(evd, inst, m.group(1), regime.get("exceptions"))
                if date:
                    e["effective"] = date
                    e.setdefault("provenance", {})["time_evidence"] = prov
                    log.append({"event": e["id"], "instrument": inst, "carrier": c, "outcome": "time from evidence",
                                "date": date, "still_certain": e["certain"]})
                elif prov:
                    log.append({"event": e["id"], "instrument": inst, "carrier": c, "outcome": "evidence abstains",
                                "why": prov["why"]})
    if not use_inventory:
        return out, log, unmatched_ops
    # 2. the inventory
    results = {}
    for (inst, ins), evs in groups.items():
        ii = by_inst.get(inst)
        if ii and ii["decision"] and abtv is not None and mode in ("A", "B"):
            res, r = decision_result(evs, ii, abtv, mode)
            if res is None:
                for e in evs:
                    log.append({"event": e["id"], "instrument": inst, "outcome": "decision: " + r})
                continue
            results[(inst, ins)] = (res, evs, r)
            continue
        if not ii or ii["decision"]:
            for e in evs:
                log.append({"event": e["id"], "instrument": inst, "outcome": "not inventoried" if not ii else
                            "decision: time not in its words"})
            continue
        provs = {}
        for r in ii["provisions"]:
            provs.setdefault(r["key"], []).append(r)
        carriers = {carrier_of(e, inst, mode) for e in evs}
        if len(carriers) != 1 or None in carriers:
            for e in evs:
                log.append({"event": e["id"], "instrument": inst, "outcome": "carrier not unique"})
            continue
        key = carriers.pop()
        rs = provs.get(key) or []
        r = rs[0] if len(rs) == 1 else None
        res = {"key": key, "class": r["class"] if r else None, "events": {}, "complete": False}
        if r is None or r["class"] in ("transitional", "reference"):
            for e in evs:
                why = "no provision with that key cites the Mt." if r is None else f"class {r['class']} against a record"
                res["events"][e["id"]] = {"comp": None, "contra": ["class"] if r else [], "why": why}
            results[(inst, ins)] = (res, evs, r)
            continue
        if r["class"] == "unclassified" or not r.get("ops"):
            for e in evs:
                res["events"][e["id"]] = {"comp": None, "contra": [], "why": (r.get("uncertainty") or {}).get("code")}
            results[(inst, ins)] = (res, evs, r)
            continue
        time = dict(r.get("time") or {})
        if mode in ("A", "B") and evs and evs[0].get("provenance", {}).get("time_evidence") and time.get("kind") in (None, "conditional"):
            time = {"kind": "evidence", "date": evs[0]["effective"], "how": "evidence"}
        pairs, ue, uo = match_instruction(evs, r["ops"])
        res["complete"] = not ue and not uo
        for e in evs:
            if e["id"] in pairs:
                pk = pairs[e["id"]]
                op = r["ops"][pk] if not isinstance(pk, tuple) else dict(r["ops"][pk[1]], targets=ev_targets(e))
                comp, contra = components(e, op, time, mode)
            else:
                comp, contra = None, []
            res["events"][e["id"]] = {"comp": comp, "contra": contra}
        if uo:
            for k in uo:
                unmatched_ops.append({"instrument": inst, "provision": key, "op": r["ops"][k], "instruction": ins})
        res["unmatched_events"] = [e["id"] for e in ue]
        res["unmatched_ops"] = uo
        results[(inst, ins)] = (res, evs, r)
    # 3. decisions per event
    certain_now = {}
    for (inst, ins), (res, evs, r) in results.items():
        full = res["complete"] and all(x["comp"] and all(x["comp"].values()) for x in res["events"].values())
        res["full"] = full
        for e in evs:
            certain_now[e["id"]] = e["certain"]
    renum = {i["instrument"]: i.get("renumbering") for i in (inv or {}).get("inventory", [])}

    def resolvable(e, allow_instruction):
        if e["certain"]:
            return True
        bl = e.get("blockers") or []
        if len(bl) == 1 and bl[0]["code"] == "held:refused":
            return witnessed(e, allow_instruction) is None
        if len(bl) != 1 or bl[0]["code"] != "held:identity_verified":
            return False
        ev = bl[0].get("evidence") or {}
        allr = set(ev.get("all") or [])
        ok = RESOLVABLE | ({"pre_instruction"} if allow_instruction else set()) | compound(e) | repaired(e)
        v = ev.get("verify") or {}
        others = [k for k, x in v.items() if x != "confirmed" and not (k == "time" and x == "unread")]
        return allr <= ok and not ev.get("refusal") and not others and bool(e.get("effective")) and \
            time_witness(e) is None

    where = {}
    for (inst, ins), (res, evs, r) in results.items():
        for e in evs:
            where[e["id"]] = (res, r, by_inst.get(inst))

    def repaired(e):
        """PR: the payload repair hold falls when every inserted space is at a nested quotation
        boundary and the inventory's own reading equals the event's words (the instruction full)"""
        return {"pre_payload_repair"} if repairs is not None and repair_check(e, repairs) is None else set()

    def undated(e):
        """single-root time (§ 188): the verifier's `contradicted` time is no contrary date when its own
        reading of the clause the inventory dates the provision by has no date (time kind event or
        unread). The clause is matched by its opening words, uniquely; the verifier's clauses come
        from --verifier-clauses. A verifier clause with a date never yields."""
        if not verifier:
            return False
        res, r, ii = where.get(e["id"], (None, None, None))
        if not (r and ii and r.get("time_clause")):
            return False
        reg = ii.get("commencement") or {}
        cands = ([reg["general"]] if reg.get("general") else []) + list(reg.get("exceptions") or [])
        src = [c for c in cands if c.get("span") == r["time_clause"]]
        if len(src) != 1:
            return False
        key = re.sub(r"^(?:\d+(?:/[A-Z])?\.\s*§\s+)?(?:\(\d+[a-z]?\)\s+)?", "", ws(src[0]["text"]))[:40]
        vc = ((verifier.get("instruments") or {}).get(e.get("instrument")) or {}).get("clauses") or []
        hit = [c for c in vc if ws(c["text"]).startswith(key)]
        return len(key) >= 20 and len(hit) == 1 and hit[0]["kind"] in ("event", "unread") and not hit[0].get("date")

    def compound(e):
        """C71: the record's operation reading disagrees with the independent one (pre_semantics) only
        as a compound subtitle insertion's: the inventory reads it as one (F2-compound, its membership
        read from the payload) and it matches the event; the engine applies it with the membership
        semantics (memb). Any other disagreement is not resolved."""
        res = (where.get(e["id"]) or (None,))[0]
        x = (res or {}).get("events", {}).get(e["id"]) or {}
        op = (x.get("comp") or {}).get("op") or {}
        return {"pre_semantics"} if op.get("formula") == "F2-compound" and e.get("op") == "INSERT" else set()

    def witnessed(e, allow_instruction):
        """mechanism T: None when the act inventory is an independent witness of every component the
        verifier could not read, else why not. The record's refusal must name only unread components
        (`T_REFUSAL`), every other verdict confirmed; its other reasons only those the refusal causes
        (`T_REASONS`) or the record pipeline's own inventory (`RESOLVABLE`). The witness must be
        disjoint from the event's own claim: the inventory reads the same view (file), the
        instruction is complete and all four components equal the event's, and the time comes from
        a commencement clause outside the instruction itself, or from typed evidence of another
        instrument (never from the event's own date)."""
        ev = (e["blockers"][0].get("evidence") or {})
        ref = ev.get("refusal") or []
        if not ref or any(x not in T_REFUSAL for x in ref):
            return "refusal"
        need = {T_REFUSAL[x] for x in ref}
        v = ev.get("verify") or {}
        if any(v.get(k) != "unread" and not (k == "time" and v.get(k) == "contradicted" and undated(e)) for k in need):
            return "verdict"  # a refusal for a contradicted component is not supplied by a reading
        if any(x != "confirmed" and not (k == "time" and x == "unread") for k, x in v.items() if k not in need) or \
                any(v.get(k) != "confirmed" for k in ("instrument", "carrier", "operation")):
            return "verdict"
        allr = set(ev.get("all") or [])
        if not allr <= RESOLVABLE | T_REASONS | ({"pre_instruction"} if allow_instruction else set()) | compound(e) | \
                repaired(e):
            return "reasons"
        res, r, ii = where.get(e["id"], (None, None, None))
        if not (res and res.get("full") and r and ii):
            return "witness"
        if (e.get("provenance") or {}).get("file") != ii.get("file"):
            return "witness_view"
        return time_witness(e)

    def time_witness(e):
        """the time component's source is disjoint from the event's own claim (both paths)"""
        res, r, ii = where.get(e["id"], (None, None, None))
        if not res:
            return "witness"
        comp = res["events"][e["id"]]["comp"] or {}
        t = comp.get("time") or {}
        if t.get("kind") == "evidence":
            te = (e.get("provenance") or {}).get("time_evidence") or {}
            if not te.get("determination") or te.get("determination") == e.get("instrument") or \
                    te.get("file") == (e.get("provenance") or {}).get("file"):
                return "time_circular"
        elif t.get("kind") == "decision":
            # AB: the decision's own words, or Abtv. § 45 (1) (another instrument's view)
            if t.get("how") == "abtv_45_1":
                if not t.get("abtv") or t["abtv"].get("file") == (e.get("provenance") or {}).get("file"):
                    return "time_circular"
            elif t.get("how") not in ("stated_default", "explicit"):
                return "time"
        elif t.get("kind") in ("absolute", "relative") and t.get("how") in ("exception", "general"):
            cl, ch = r.get("time_clause"), r.get("chars")
            if not cl or not ch or not (cl[1] <= ch[0] or ch[1] <= cl[0]):
                return "time_circular"  # the instruction would date itself
        else:
            return "time"
        if not e.get("effective"):
            return "time"
        return None

    if mode in ("A", "B"):
        # fixpoint: pre_instruction falls only when the whole instruction ends certain
        changed = True
        decided = {}
        while changed:
            changed = False
            for (inst, ins), (res, evs, r) in results.items():
                if not res.get("full"):
                    continue
                if all(decided.get(e["id"]) or e["certain"] for e in evs):
                    continue
                base_ok = [resolvable(e, False) for e in evs]
                if all(base_ok):
                    for e in evs:
                        decided[e["id"]] = True
                    changed = True
                    continue
                if not renum.get(inst) and all(resolvable(e, True) for e in evs):
                    for e in evs:
                        decided[e["id"]] = True
                    changed = True
    for (inst, ins), (res, evs, r) in results.items():
        for e in evs:
            x = res["events"][e["id"]]
            ent = {"event": e["id"], "instrument": inst, "carrier": res["key"], "class": res["class"],
                   "complete": res["complete"], "contradicted": x.get("contra"),
                   "missing": sorted(k for k, v in (x["comp"] or {}).items() if v is None) if x["comp"] else None,
                   "was_certain": e["certain"]}
            if x.get("contra"):
                # an independent reading contradicts the event: held, typed
                e["certain"] = False
                e["inventory"] = {"class": res["class"] if res["class"] in ("amendment", "repeal", "commencement")
                                  else "unclassified", "provision": res["key"], "instrument": inst,
                                  "evidence": {k: (v if k not in x["contra"] else None) for k, v in (x["comp"] or
                                               {"op": None, "target": None, "payload": None, "time": None}).items()}}
                e["blockers"] = (e.get("blockers") or []) + [{"code": "inventory", "evidence": {
                    "class": res["class"], "provision": res["key"], "contradicted": x["contra"],
                    "typed": sorted({TYPED.get(k, "E") for k in x["contra"]})}}]
                ent["outcome"] = "held (contradiction)"
            elif mode in ("A", "B") and decided.get(e["id"]) and not e["certain"]:
                bl = e["blockers"][0]
                e["certain"] = True
                e["blockers"] = []
                e["inventory"] = {"class": res["class"], "provision": res["key"], "instrument": inst,
                                  "evidence": x["comp"]}
                e.setdefault("provenance", {})["inventory_resolution"] = {
                    "provision": res["key"], "instrument": inst,
                    "resolved": sorted(set((bl.get("evidence") or {}).get("all") or [])),
                    "components": ["op", "target", "payload", "time"], "instruction_complete": True}
                if bl["code"] == "held:refused":
                    # mechanism T: the inventory witnesses the components the verifier left unread
                    e["provenance"]["inventory_resolution"]["witness"] = {
                        "mechanism": "T", "refusal": sorted((bl.get("evidence") or {}).get("refusal") or []),
                        "supplied": sorted({T_REFUSAL[x] for x in (bl.get("evidence") or {}).get("refusal") or []}),
                        "time": (x["comp"] or {}).get("time"), "clause": r.get("time_clause") if r else None}
                ent["outcome"] = "certain"
            else:
                ent["outcome"] = "as given" if e["certain"] else "held (as given)"
                bl = e.get("blockers") or []
                if mode in ("A", "B") and not e["certain"] and len(bl) == 1 and bl[0]["code"] == "held:refused":
                    ent["witness_refused"] = witnessed(e, True)  # mechanism T: why the inventory witnesses nothing
                if mode in ("A", "B") and not e["certain"] and len(bl) == 1 and repairs is not None and \
                        "pre_payload_repair" in ((bl[0].get("evidence") or {}).get("all") or []):
                    ent["repair_refused"] = repair_check(e, repairs)  # mechanism PR: why the repair stays a hold
                if not e["certain"] and res.get("full") is False and x["comp"]:
                    ent["why_not"] = "instruction incomplete or a component missing"
            log.append(ent)
    # 4. operations read with no event: held UNKNOWN on the read target (modes A and B; in mode C
    # the ledger is adjudicated and the inventory adds no event: reported only)
    extra = []
    for u in (unmatched_ops if mode in ("A", "B") else []):
        ts = u["op"]["targets"]
        if addr_set(ts) is None:
            continue
        extra.append({"id": f"inventory:{u['instrument']}:{u['provision']}:{len(extra)}",
                      "instruction": f"inventory:{u['instrument']}:{u['provision']}", "op": "UNKNOWN",
                      "pre_commencement": False, "targets": ts, "scope": {"kind": "whole", "n": None},
                      "all_occurrences": False, "old": None, "new": None, "effective": None,
                      "promulgated": by_inst[u["instrument"]]["promulgated"], "instrument": u["instrument"],
                      "position": [0, 0], "certain": False,
                      "blockers": [{"code": "inventory_unmatched", "evidence": {
                          "provision": u["provision"], "op": u["op"]["op"], "typed": ["E", "C", "T"]}}],
                      "provenance": {"inventory": u["provision"], "instruction": u["instruction"]}})
    if extra:
        # position: next to the instruction's events
        pos = {e.get("instruction"): e.get("position") for e in out}
        for x in extra:
            x["position"] = pos.get(x["provenance"]["instruction"]) or [0, 0]
        out += extra
    return out, log, unmatched_ops


def cmd_annotate(a):
    for p in (a.index, a.events, a.events_out, a.manifest) + tuple(x for x in (a.inventory, a.evidence, a.driver_manifest) if x):
        guard(p)
    if a.mode in ("A", "B") and not a.allow_without_structural:
        refusal = structural_refusal(a.driver_manifest)
        if refusal:
            sys.exit("mt_act_inventory: " + refusal)
    inv = json.load(open(a.inventory, encoding="utf-8")) if a.inventory else None
    evd = json.load(open(a.evidence, encoding="utf-8")) if a.evidence else None
    abtv = json.load(open(guard(a.abtv), encoding="utf-8")) if a.abtv else None
    repairs = None
    if a.repairs:
        repairs = {"dir": guard(a.repairs), "index": {x["file"]: x for x in ST.load_index(a.index) if x.get("file")}}
    events = [json.loads(x) for x in open(a.events, encoding="utf-8") if x.strip()]
    verifier = json.load(open(guard(a.verifier_clauses), encoding="utf-8")) if a.verifier_clauses else None
    out, log, um = annotate(events, inv, a.mode, evd, use_inventory=not a.no_inventory, abtv=abtv, repairs=repairs,
                            verifier=verifier)
    with open(a.events_out, "w", encoding="utf-8") as f:
        for e in out:
            f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
    oc = {}
    for x in log:
        oc[x["outcome"]] = oc.get(x["outcome"], 0) + 1
    man = {"version": "cik-a3-p23-act-annotate/1", "mode": a.mode,
           "inputs": {k: {"path": os.path.realpath(p), "sha256": sha(p)} for k, p in
                      (("events", a.events), ("inventory", a.inventory), ("evidence", a.evidence), ("abtv", a.abtv),
                       ("verifier_clauses", a.verifier_clauses),
                       ("driver_manifest", a.driver_manifest)) if p},
           "tool_sha256": sha(__file__), "use_inventory": not a.no_inventory,
           "admissible": a.mode == "C" or not a.allow_without_structural,
           "repairs": {"path": os.path.realpath(a.repairs), "maps_used": repairs.get("used", {})} if repairs else None,
           "outcomes": oc, "events": log, "unmatched_operations": um,
           "output": {"path": os.path.realpath(a.events_out), "sha256": sha(a.events_out), "events": len(out)}}
    json.dump(man, open(a.manifest, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"outcomes": oc, "unmatched_operations": len(um)}, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("inventory")
    p.add_argument("--index", required=True)
    p.add_argument("--out", required=True)
    p = sp.add_parser("evidence")
    p.add_argument("--index", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--determination", default="H/2022/ME/30")
    p.add_argument("--corroboration", default="R/2022/KORM/181")
    p = sp.add_parser("abtv")
    p.add_argument("--index", required=True)
    p.add_argument("--out", required=True)
    p = sp.add_parser("annotate")
    p.add_argument("--index", required=True)
    p.add_argument("--inventory")
    p.add_argument("--evidence")
    p.add_argument("--events", required=True)
    p.add_argument("--mode", choices=("A", "B", "C"), required=True)
    p.add_argument("--events-out", required=True)
    p.add_argument("--manifest", required=True)
    p.add_argument("--driver-manifest")
    p.add_argument("--abtv", help="Abtv. § 45 evidence (the `abtv` command): dates Constitutional Court decisions")
    p.add_argument("--repairs", help="the extraction repair maps (mk/text-repair): resolves a payload repair hold "
                   "at nested quotation marks")
    p.add_argument("--verifier-clauses", help="the verifier's own clause readings (tools/mt_verifier_clauses.py)")
    p.add_argument("--no-inventory", action="store_true", help="the evidence only")
    p.add_argument("--allow-without-structural", action="store_true",
                   help="A/B without structural repeals or the guard: measurement only, not admissible")
    a = ap.parse_args()
    {"inventory": cmd_inventory, "evidence": cmd_evidence, "abtv": cmd_abtv, "annotate": cmd_annotate}[a.cmd](a)


if __name__ == "__main__":
    main()
