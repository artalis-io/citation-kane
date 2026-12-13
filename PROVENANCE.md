# Provenance of copied code

Code copied from sibling projects, with the source revision and the changes
made. Decided on 2026-12-12 (design § 12): copy with the source recorded,
no shared library until a third sibling needs the same code.

| File here | Copied from | Revision | Changes |
| --- | --- | --- | --- |
| `src/core/foundation.c`: `csw_fail`, `csw_clear_error`, `csw_last_error`, `csw_status_string` | Xlm Rose `src/core/foundation.c` (errors) | `3ddb521` | renamed `xlm_` → `csw_`; status names for Cite Swayze's own codes |
| `src/core/foundation.c`: `csw_alloc_init`, `csw_malloc`, `csw_calloc`, `csw_realloc`, `csw_free`, `csw_mul_overflow` | Xlm Rose `src/core/foundation.c` (allocation) | `3ddb521` | renamed only |
| `src/core/foundation.c`: `csw_utf8_valid` | Xlm Rose `src/core/bounds.c` (`xlm_utf8_valid`) | `3ddb521` | renamed only |
| `src/core/internal.h`: the declarations above, `CSW_PRINTF` | Xlm Rose `src/core/internal.h` | `3ddb521` | renamed; arena, mapping, SHA-256 and logging not copied |
| `include/csw.h`: `csw_allocator`, `csw_status` pattern, `struct_size` versioning | Xlm Rose `include/xlm.h` | `3ddb521` | renamed; Cite Swayze's own status codes |
| `Makefile`: warning flags | Xlm Rose `mk/toolchain.mk` | `3ddb521` | `-Wconversion` added; no MSVC branch yet |

Xlm Rose is Apache-2.0, as is Cite Swayze. Its formal models of
`xlm_utf8_valid` (`formal/json`) were not copied. The strict JSON parser was
not copied either: C3 compiles the abbreviation table into the library
instead of loading it (design § 12, decision 6).
