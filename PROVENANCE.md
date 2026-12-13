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
| `Makefile`: warning flags | Xlm Rose `mk/toolchain.mk` | `3ddb521` | `-Wconversion` added; no MSVC branch yet |

Xlm Rose is Apache-2.0, as is Citation Kane. Its formal models of
`xlm_utf8_valid` (`formal/json`) were not copied. The strict JSON parser was
not copied either: C3 compiles the abbreviation table into the library
instead of loading it (design § 12, decision 6).
