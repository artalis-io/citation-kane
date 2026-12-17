#!/usr/bin/env python3
"""Source boundary checks for Citation Kane (development tool; standard library only).

  lint.py [--root DIR] [--self-test]

Checks, on C code with comments and string literals removed:
- library (src/): no process termination, assertions or shell commands; no
  environment reads; no stdio (errors go through cik_fail); allocation only
  through the injected allocator (src/core/foundation.c owns the C library
  calls); no mutable file-scope state (statics must be const; the
  thread-local error text is the one exception); no POSIX-only functions
  (C11 and the platforms' C libraries only: strnlen, strdup and the like are
  missing from glibc under -std=c11);
- include/cik.h: self-contained, standard headers only;
- cli/: the public header, file_source.h and the C library only;
- the generated abbreviation table carries its banner.
Exit status 1 with one line per violation. --self-test plants each library
violation in a scratch text and requires the rule to report it.

Adapted from Xlm Rose tools/lint.py (3ddb521; see PROVENANCE.md).
"""

import argparse
import re
import sys
from pathlib import Path

TOKEN = re.compile(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|[^/"\']+|/', re.S)


def code_only(text):
    """Comments and literals become spaces (newlines kept for line numbers)."""
    out = []
    for t in TOKEN.findall(text):
        if t.startswith(("/*", "//", '"', "'")):
            out.append(re.sub(r"[^\n]", " ", t))
        else:
            out.append(t)
    return "".join(out)


def scan(rel, pattern, message, errors, text):
    code = code_only(text)
    for m in re.finditer(pattern, code, re.M):
        line = code.count("\n", 0, m.start()) + 1
        errors.append(f"{rel}:{line}: {message} ({m.group(0).strip()})")


# Library rules: (pattern, message, files exempt).
LIBRARY_RULES = [
    (r"\b(exit|_Exit|quick_exit|abort|assert|system|popen|getenv|secure_getenv|_wgetenv|_dupenv_s)\s*\(",
     "library code must return errors, not terminate, run commands or read the environment", ()),
    (r"\b(v?f?printf|puts|putchar|perror|fputs|fputc|putc|fwrite|fflush|fopen|freopen)\s*\(",
     "library code must not use stdio", ()),
    (r"(?<![\w.>])(malloc|calloc|realloc|free|strdup|strndup|aligned_alloc|posix_memalign)\s*\(",
     "allocate through the injected allocator (cik_malloc/cik_free)", ("src/core/foundation.c",)),
    (r"(?<![\w.>])(strnlen|strdup|strndup|strtok_r|strcasecmp|strncasecmp|strsep|strlcpy|strlcat|"
     r"memmem|stpcpy|bzero|bcopy|index|rindex)\s*\(",
     "not C11: missing under -std=c11 on glibc, or on Windows", ()),
    # A file-scope static that is not const and not a function (the last
    # character before '=' or ';' comes without an opening parenthesis).
    (r"^static\s+(?!const\b|inline\b)(?![^;=(]*\blast_error\b)[^;=(]*[;=]",
     "no mutable file-scope state (make it const)", ()),
]

# One planted violation per rule and variant; each must be reported.
PLANTED = [
    "void f(void) { exit(1); }", "void f(void) { abort(); }", "void f(void) { assert(0); }",
    "const char *f(void) { return getenv(\"X\"); }",
    "void f(void) { printf(\"x\"); }", "void f(void) { fprintf(stderr, \"x\"); }",
    "void f(void) { fputs(\"x\", stderr); }", "void f(void) { fwrite(\"x\", 1, 1, stdout); }",
    "void *f(void) { return malloc(1); }", "char *f(void) { return strdup(\"x\"); }",
    "size_t f(const char *s) { return strnlen(s, 4); }",
    "int f(const char *a) { return strcasecmp(a, a); }",
    "static int counter;", "static char table[4] = {0};", "static struct s *head = NULL;",
]


def library_errors(rel, text):
    errors = []
    for pattern, message, exempt in LIBRARY_RULES:
        if rel not in exempt:
            scan(rel, pattern, message, errors, text)
    return errors


def self_test():
    missed = [p for p in PLANTED if not library_errors("src/planted.c", p + "\n")]
    clean = ["static const int k = 1;", "static inline int f(void) { return 0; }",
             "static int f(void);", "static int g(int a) { return a; }",
             "static CIK_THREAD_LOCAL char last_error[512];",
             "int f(void) { return snprintf(b, 1, \"x\"); }",
             "void f(const csw *a) { cik_free(a, p); }", "size_t f(void) { return x.index(1); }"]
    wrong = [p for p in clean if library_errors("src/planted.c", p + "\n")]
    for p in missed:
        print(f"lint self-test: not reported: {p}")
    for p in wrong:
        print(f"lint self-test: wrongly reported: {p}")
    if missed or wrong:
        sys.exit(1)
    print(f"lint self-test: {len(PLANTED)} planted violations reported, {len(clean)} clean lines passed")


VERIFY_CALLS = {"cik_addr_parse", "cik_addr_format", "cik_addr_valid", "cik_label_cmp", "cik_addr_first_unit",
                "ca_is_container", "cik_addr_relation", "cik_addr_within", "cik_mul_overflow", "cik_realloc",
                "cik_free", "cik_malloc", "cik_calloc", "cik_fail", "cik_utf8_valid"}


def verify_errors(root):
    errors = []
    for p in sorted((root / "src/verify").glob("*.c")):
        text = p.read_text(encoding="utf-8")
        for m in re.finditer(r'#\s*include\s*([<"])([^>"]+)[>"]', text):
            if m.group(1) == '"' and m.group(2) != "verify.h":
                errors.append(f"src/verify/{p.name}: includes {m.group(2)}; the verifier includes only verify.h")
        code = code_only(text)
        defined = set(re.findall(r"^\w[\w\s\*]*?\b(\w+)\s*\([^;]*?\)\s*\{", code, re.M))
        for m in re.finditer(r"\b((?:cik|ca|seg|am|qt|ac)_\w+)\s*\(", code):
            name = m.group(1)
            if name in defined or name in VERIFY_CALLS or name.startswith("cik_vf_"):
                continue
            line = code.count("\n", 0, m.start()) + 1
            errors.append(f"src/verify/{p.name}:{line}: calls {name}, outside the verifier's allowed set")
    return errors


INTEGRITY_CALLS = VERIFY_CALLS | {"cik_vf_chain", "cik_vf_levels", "cik_vf_names"}


def integrity_errors(root):
    """A2c.6: the independent operation reading (src/integrity) shares with the parser only the
    text and the canonical address type: it includes only integrity.h and calls only the
    address functions and the independent verifier's designation chains."""
    errors = []
    for p in sorted((root / "src/integrity").glob("*.c")):
        text = p.read_text(encoding="utf-8")
        for m in re.finditer(r'#\s*include\s*([<"])([^>"]+)[>"]', text):
            if m.group(1) == '"' and m.group(2) != "integrity.h":
                errors.append(f"src/integrity/{p.name}: includes {m.group(2)}; only integrity.h")
        code = code_only(text)
        defined = set(re.findall(r"^\w[\w\s\*]*?\b(\w+)\s*\([^;]*?\)\s*\{", code, re.M))
        for m in re.finditer(r"\b((?:cik|ca|seg|am|qt|ac|q|pl)_\w+)\s*\(", code):
            name = m.group(1)
            if name in defined or name in INTEGRITY_CALLS or name.startswith("cik_sem_"):
                continue
            line = code.count("\n", 0, m.start()) + 1
            errors.append(f"src/integrity/{p.name}:{line}: calls {name}, outside the reading's allowed set")
    return errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    root = args.root
    errors = []
    lib = sorted(p for p in (root / "src").rglob("*") if p.suffix in (".c", ".h"))
    if not any(p.suffix == ".c" for p in lib):
        sys.exit("lint: no library sources found")
    for p in lib:
        rel = p.relative_to(root).as_posix()
        errors += library_errors(rel, p.read_text(encoding="utf-8"))

    header = root / "include/cik.h"
    for m in re.finditer(r'#\s*include\s*[<"]([^>"]+)[>"]', header.read_text(encoding="utf-8")):
        if m.group(1) not in ("stddef.h", "stdint.h"):
            errors.append(f"include/cik.h: public header includes {m.group(1)}")

    std = re.compile(r"[a-z0-9_]+\.h$")
    allowed = {"cik.h", "file_source.h"}
    for p in sorted((root / "cli").glob("*.[ch]")):
        for m in re.finditer(r'#\s*include\s*([<"])([^>"]+)[>"]', p.read_text(encoding="utf-8")):
            name = m.group(2)
            if m.group(1) == "<" and std.match(name):
                continue
            if name not in allowed:
                errors.append(f"cli/{p.name}: includes {name}; allowed: {', '.join(sorted(allowed))}")

    # A2c: the verifier is independent of the parser. src/verify/*.c includes
    # only its own header and the C library, and calls no reader of another
    # module: only the canonical address type (src/addr) and src/core's
    # allocation, error and overflow helpers (docs/design/a2c-evidence.md § 1).
    errors += verify_errors(root)
    errors += integrity_errors(root)

    gen = root / "src/scan/abbrev_builtin.h"
    if "Generated by tools/gen_abbrev_builtin.py" not in gen.read_text(encoding="utf-8")[:200]:
        errors.append("src/scan/abbrev_builtin.h: missing its generated banner")

    for e in errors:
        print(e)
    if errors:
        sys.exit(1)
    print(f"lint: {len(lib)} library files, boundaries passed")


if __name__ == "__main__":
    main()
