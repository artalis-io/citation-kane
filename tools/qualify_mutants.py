#!/usr/bin/env python3
"""Mutation tests of qualification: each one-line mutant of src/qualify/qualify.c or
src/core/sha256.c must make test/test_qualify.c fail.

Usage: qualify_mutants.py [--cc cc]

The library is compiled from a temporary copy of src/ and include/ with the mutant
applied; the unmutated copy must pass first. The mutants weaken the binding of an
identity witness to its record (witness reuse, each bound field, a stale index), the
separation of identity from application, a record's identity among its siblings, and the
digest itself. Python standard library only.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ["src/core/foundation.c", "src/scan/abbrev.c", "src/scan/scan.c", "src/check/check.c",
       "src/segment/segment.c", "src/quote/quote.c", "src/accept/accept.c", "src/addr/addr.c",
       "src/verify/verify.c", "src/verify/commence.c", "src/verify/scope.c", "src/verify/opdecide.c", "src/verify/bind.c",
       "src/verify/clauses.c", "src/verify/civil.c", "src/amend/amend.c", "src/core/sha256.c",
       "src/qualify/qualify.c"]
Q = "src/qualify/qualify.c"
H = "src/core/sha256.c"
MUTANTS = [
    ("witness reuse: record digest unchecked", "    if (memcmp(w->record, ids->record, 32) != 0)\n        r |= Q_WITNESS_RECORD;", "    ;", Q),
    ("text digest unchecked", "    if (memcmp(w->text, ids->text, 32) != 0)\n        r |= Q_WITNESS_TEXT;", "    ;", Q),
    ("place unchecked", "        r |= Q_WITNESS_PLACE;", "        ;", Q),
    ("instrument unchecked", "        r |= Q_WITNESS_INSTRUMENT;", "        ;", Q),
    ("stale index accepted", "        r |= Q_WITNESS_STALE;", "        ;", Q),
    ("own ambiguity ignored", "        if (w->own != Q_ID_UNIQUE)\n            r |= Q_OWN_NOT_UNIQUE;", "        ;", Q),
    ("own date ignored", "        r |= Q_OWN_DATE;", "        ;", Q),
    ("target keys unchecked", "                if (strncmp(w->targets[k].key, key, Q_KEY_MAX) != 0)\n                    r |= Q_TARGETS_DIFFER;\n                else ", "                ", Q),
    ("target ambiguity ignored", "                    r |= Q_TARGET_AMBIGUOUS;", "                    ;", Q),
    ("identity without a witness", "    if (!w)\n        r |= Q_NO_WITNESS;\n    else {\n        r |= bindings(w, own, ids, expected_index);", "    if (!w)\n        return (q_verdict){Q_IDENTITY, 0, 0};\n    else {\n        r |= bindings(w, own, ids, expected_index);", Q),
    ("identity without a witness (policy 2)", "    if (!w)\n        r |= Q_NO_WITNESS;\n    else if (w->version != 2)", "    if (!w)\n        return (q_verdict){Q_IDENTITY, 0, 0};\n    else if (w->version != 2)", Q),
    ("a refused record qualified", "    if (e->support != AM_SUPPORTED)\n        return v;", "    ;", Q),
    ("second-order applicable", "        r |= Q_PRE_SECOND_ORDER;", "        ;", Q),
    ("target commencement applicable", "        r |= Q_PRE_TARGET_COMMENCEMENT;", "        ;", Q),
    ("an incomplete group applicable", "        r |= Q_PRE_GROUP;", "        ;", Q),
    ("an open source applicable (A2c.5 stage 2)", "        r |= Q_PRE_SOURCE;", "        ;", Q),
    ("source conditions ignored", "    if (source)\n", "    if (0)\n", Q),
    # policy 2 (A2c.5 stage 3): strict identity, witness version 2, invalidation
    ("a version-1 witness accepted under policy 2", "        r |= Q_WITNESS_VERSION;", "        ;", Q),
    ("own partition unchecked", "        if (!x->partition || memcmp(w->partition, x->partition, 32) != 0)\n            r |= Q_WITNESS_PARTITION;", "        ;", Q),
    ("interval unchecked", "        r |= Q_WITNESS_INTERVAL;", "        ;", Q),
    ("own key evidence unchecked", "        if (w->own_evidence != Q_EV_INDEX_CONFIRMED || zero32(w->own_ref))\n            r |= Q_OWN_NOT_UNIQUE;", "        ;", Q),
    ("designation-only identity-qualifying", "        return Q_ID_DESIGNATION_ONLY;", "        return 0;", Q),
    ("an unestablished target identity-qualifying", "        return Q_TARGET_UNESTABLISHED;", "        return 0;", Q),
    ("a target's partition unchecked", "            r |= Q_WITNESS_PARTITION;\n    } else if", "            ;\n    } else if", Q),
    ("untrusted catalogue evidence accepted", "        if (!x->catalogue)\n            r |= Q_EVIDENCE_UNTRUSTED;", "        ;", Q),
    ("confirmed evidence without its reference", "    if (zero32(t->ref))\n        r |= Q_TARGET_UNKNOWN;", "    ;", Q),
    ("no verified partition treated as a verified source", "    if (!x->partition)\n        source |= Q_SRC_UNVERIFIED;", "    ;", Q),
    ("record digest blind to the group's completeness", "    put_u64(&s, e->group_incomplete);", "    ;", Q),
    ("siblings share a member", "            out->member++;", "            ;", Q),
    ("record digest blind to the verifier", "    put(&s, e->verify, sizeof e->verify);", "    ;", Q),
    ("record digest blind to the member", "    put_u64(&s, out->member);", "    ;", Q),
    ("record digest blind to the targets", "        put_str(&s, e->targets[k].from);", "        ;", Q),
    ("sha256 round constant", "0x428a2f98u", "0x428a2f99u", H),
    ("sha256 length padding", "    uint64_t bits = s->len * 8u;", "    uint64_t bits = s->len;", H),
]


def build_and_run(cc, tree):
    exe = tree / "t"
    srcs = [str(tree / s) for s in LIB] + [str(tree / "test" / "test_qualify.c")]
    r = subprocess.run([cc, "-std=c11", "-O1", "-I", str(tree / "include"), '-DCIK_VERSION_STRING="0"', *srcs,
                        "-o", str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        return "build failed: " + r.stderr[:400]
    return subprocess.run([str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace").returncode


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cc", default=os.environ.get("CC", "cc"))
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as d:
        tree = Path(d)
        for sub in ("src", "include", "test"):
            shutil.copytree(ROOT / sub, tree / sub)
        if build_and_run(a.cc, tree) != 0:
            sys.exit("qualify_mutants: the unmutated library fails test_qualify")
        survived = []
        for name, old, new, f in MUTANTS:
            path = tree / f
            orig = path.read_text(encoding="utf-8")
            if orig.count(old) != 1:
                sys.exit(f"qualify_mutants: mutant '{name}': its text occurs {orig.count(old)} times")
            path.write_text(orig.replace(old, new), encoding="utf-8")
            res = build_and_run(a.cc, tree)
            path.write_text(orig, encoding="utf-8")
            if isinstance(res, str):
                sys.exit(f"qualify_mutants: mutant '{name}': {res}")
            if res == 0:
                survived.append(name)
    if survived:
        sys.exit(f"qualify_mutants: {len(survived)} of {len(MUTANTS)} mutants survived: {survived}")
    print(f"qualify_mutants: {len(MUTANTS)}/{len(MUTANTS)} mutants rejected")


if __name__ == "__main__":
    main()
