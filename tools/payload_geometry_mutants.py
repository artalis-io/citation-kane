#!/usr/bin/env python3
"""Mutants of the payload-geometry reading (A3 Phase 2.3a, docs/a3/mt-p23-mth.md): each mutant
weakens one abstention or decision of tools/a3_payload_geometry.py or of the inventory's use of
it (tools/mt_mth_inventory.py); the self-tests (tools/a3_payload_geometry.py --self-test,
tools/test_mth_inventory.py) must reject every one. Runs on temporary copies; nothing in the tree
changes. Python standard library only.

  tools/payload_geometry_mutants.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
GEOM = "a3_payload_geometry.py"
INV = "mt_mth_inventory.py"
MUTANTS = [
    ("ambiguous-gap-decided", GEOM, 'd["decision"] = "ambiguous"\n', 'd["decision"] = "space"\n'),
    ("ambiguous-gap-not-abstaining", GEOM, 'abstain = abstain or f"page {page}: gap', 'abstain = abstain and f"page {page}: gap'),
    ("uncalibrated-accepted", GEOM, '"calibrated": bool(n) and band / n <= VALLEY_MAX', '"calibrated": True'),
    ("unsupported-page-ignored", GEOM, 'abstain = abstain or f"page {page}: {issue.glyphs.get(page)}"', 'pass'),
    ("boundary-unchecked", GEOM, 'if not (ok and gl):', 'if False:'),
    ("line-structure-unchecked", GEOM, 'if len(cand) != 1:', 'if not cand:'),
    ("missing-space-dropped", GEOM, 'newtext[v2 - b] = " " + view[v2]', 'pass'),
    ("repair-refuted-kept", GEOM, '                for v in range(v1 + 1, v2):\n                    newtext[v - b] = None\n', ''),
    ("geometry-without-establishment", INV, 'if not g.get("established"):', 'if False:'),
    ("geometry-other-span", INV, 'list(g.get("span") or []) != list(pe["payload"]["span"])', 'False'),
    ("geometry-non-space-change", INV, 'if "".join(g["recovered_ws"].split()) != "".join(g["original_ws"].split()):', 'if False:'),
    ("repair-resolved-without-geometry", INV, 'resolvable = INV_REASONS | (GEOM_REASONS if g else set())',
     'resolvable = INV_REASONS | GEOM_REASONS'),
    ("recovered-payload-not-applied", INV, '                    e["new"] = g["recovered_ws"]\n', ''),
]
TESTS = [[GEOM, "--self-test"], ["test_mth_inventory.py"]]


def run_tests(tools):
    for t in TESTS:
        r = subprocess.run([sys.executable, "-I", os.path.join(tools, t[0]), *t[1:]], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            return False
    return True


def copy_tree(root):
    tools = os.path.join(root, "tools")
    os.makedirs(tools)
    for x in os.listdir(HERE):
        if x.endswith(".py"):
            shutil.copy(os.path.join(HERE, x), tools)
    shutil.copytree(os.path.join(os.path.dirname(HERE), "test", "fixtures"), os.path.join(root, "test", "fixtures"))
    return tools


def main():
    with tempfile.TemporaryDirectory() as root:
        if not run_tests(copy_tree(root)):
            sys.exit("payload_geometry_mutants: the unmutated copy fails its self-tests")
    survived = []
    for name, f, old, new in MUTANTS:
        with tempfile.TemporaryDirectory() as root:
            tools = copy_tree(root)
            p = os.path.join(tools, f)
            src = open(p, encoding="utf-8").read()
            if src.count(old) != 1:
                sys.exit(f"payload_geometry_mutants: {name}: anchor not unique ({src.count(old)})")
            open(p, "w", encoding="utf-8").write(src.replace(old, new))
            killed = not run_tests(tools)
            print(f"{name}: {'rejected' if killed else 'SURVIVED'}")
            if not killed:
                survived.append(name)
    if survived:
        sys.exit(f"payload_geometry_mutants: {len(survived)} survived: {survived}")
    print(f"payload_geometry_mutants: {len(MUTANTS)}/{len(MUTANTS)} rejected")


if __name__ == "__main__":
    main()
