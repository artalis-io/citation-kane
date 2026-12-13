# Provenance of copied code

Code copied from sibling projects, with the source revision and the changes
made. Decided on 2026-12-12 (design § 12): copy with the source recorded,
no shared library until a third sibling needs the same code.

| File here | Copied from | Revision | Changes |
| --- | --- | --- | --- |
| `src/core/foundation.c`: `cik_fail`, `cik_clear_error`, `cik_last_error`, `cik_status_string` | Xlm Rose `src/core/foundation.c` (errors) | `3ddb521` | renamed `xlm_` → `cik_`; status names for Citation Kane's own codes |
| `src/core/foundation.c`: `cik_alloc_init`, `cik_malloc`, `cik_calloc`, `cik_realloc`, `cik_free`, `cik_mul_overflow` | Xlm Rose `src/core/foundation.c` (allocation) | `3ddb521` | renamed only |
| `src/core/foundation.c`: `cik_utf8_valid` | Xlm Rose `src/core/bounds.c` (`xlm_utf8_valid`) | `3ddb521` | renamed only |
| `src/core/internal.h`: the declarations above, `CIK_PRINTF` | Xlm Rose `src/core/internal.h` | `3ddb521` | renamed; arena, mapping, SHA-256 and logging not copied |
| `include/cik.h`: `cik_allocator`, `cik_status` pattern, `struct_size` versioning | Xlm Rose `include/xlm.h` | `3ddb521` | renamed; Citation Kane's own status codes |
| `mk/toolchain.mk` | Xlm Rose `mk/toolchain.mk` | `3ddb521` | renamed; GCC-style drivers only (no MSVC branch); no floating-point policy; `-Wconversion` added; Apple clang detection |
| `Makefile`: shared library, export maps, install, `install-check`, `abi-check` rules | Xlm Rose `Makefile` | `3ddb521` | renamed; no MSVC, CUDA or amalgamation paths |
| `tools/check_abi.py`, `tools/check_exports.py` | Xlm Rose, same paths | `3ddb521` | renamed `xlm_` → `cik_` |
| `tools/lint.py` | Xlm Rose `tools/lint.py` | `3ddb521` | renamed; FMA and engine rules dropped; a rule against non-C11 library calls added |
| `tools/format.sh`, `.clang-format` | Xlm Rose, same paths | `3ddb521` | clang-format pinned to 22.1.8 instead of 18.1.8 |
| `test/abi_contract.c`, `test/installed_consumer.c` | Xlm Rose, same paths | `3ddb521` | the probe's body generated from `include/cik.h`; the consumer scans and checks instead of loading a model |
| `tools/formal.py`, `formal/tools.json`, the `formal/` layout | Xlm Rose `tools/formal.py`, `formal/tools.json`, `formal/README.md` | `3ddb521` | rewritten smaller: source-map review, CBMC checks per area, Lean tables and proofs, `--fetch`; no TLC, mutants or checked builds yet; the Lean and CBMC pins kept |
| `.github/workflows/ci.yml` | Xlm Rose `.github/workflows/ci.yml` | `3ddb521` | the host, sanitizer, TSan, lint and Windows MinGW jobs, with the same action pins; no model, CUDA or MSVC jobs; a CBMC job |

Xlm Rose is Apache-2.0, as is Citation Kane. Its formal models of
`xlm_utf8_valid` (`formal/json`) were not copied. The strict JSON parser was
not copied either: C3 compiles the abbreviation table into the library
instead of loading it (design § 12, decision 6).
