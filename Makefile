# Citation Kane. C11 library, thin CLI, tests; Python standard-library tools.
#
#   make                 library (static and shared), CLI and tests
#   make check           unit tests, thread test, gold-set validation, generated table current
#   make gates           score the gold sets and fail below the 0.1.0 gates (design § 10)
#   make score           print the scores only (tools/score.py, full level)
#   make abi-check       public layouts and values against the ABI fixture; exported symbols
#   make install         PREFIX=/usr/local DESTDIR=; make uninstall removes it again
#   make install-check   stage an install and build C and C++ consumers against it
#   make lint            source boundaries (tools/lint.py) and formatting (tools/format.sh)
#   make sanitize        tests and scores under AddressSanitizer + UBSan (UBSan only with Apple clang)
#   make thread-sanitize the tests under ThreadSanitizer
#   make fuzz-smoke      both fuzz targets under the standalone mutation driver
#   make fuzz            both fuzz targets under libFuzzer (FUZZ_SECONDS each; clang)
#   make formal-check    the formal checks in formal/: CBMC and Lean, one job at a time
#   make seg-gold-check  the segmenter against its gold set (needs the local Magyar Közlöny archive)
#   make amend-gold-check the amending-provision gold set (verbatim texts need the local archive)
#   make abbrev-table    regenerate the compiled-in table from data/

include mk/toolchain.mk

PYTHON  ?= python3
BUILD   ?= build
CIK_VERSION := $(shell cat VERSION)
CPPFLAGS += -Iinclude $(HARDEN_CPPFLAGS)

# The single source inventory of the library.
LIB_SRC = src/core/foundation.c src/scan/abbrev.c src/scan/scan.c src/check/check.c \
          src/segment/segment.c src/quote/quote.c src/accept/accept.c src/addr/addr.c src/verify/verify.c src/verify/commence.c src/verify/scope.c src/verify/opdecide.c src/verify/bind.c src/verify/clauses.c src/verify/civil.c src/amend/amend.c src/core/sha256.c src/qualify/qualify.c src/qualify/qualify3.c src/payload/payload.c src/integrity/semantics.c src/integrity/inventory.c src/ingest/ingest.c src/ingest/view.c \
          src/apply/split.c src/apply/apply.c
LIB_OBJ = $(LIB_SRC:%.c=$(BUILD)/%.o)
LIB_HDR = include/cik.h src/core/internal.h src/scan/abbrev.h src/scan/abbrev_builtin.h \
          src/segment/segment.h src/quote/quote.h src/accept/accept.h src/addr/addr.h src/verify/verify.h src/core/sha256.h src/qualify/qualify.h src/qualify/qualify3.h src/payload/payload.h src/integrity/integrity.h src/ingest/ingest.h \
          src/apply/apply.h
STATIC  = $(BUILD)/libcik.a

# Shared library: ABI major $(ABI_MAJOR) (CIK_API_VERSION); exports exactly config/cik.exports.
# Version 2 (A2c.5 stage 3) adds issue segmentation and instrument views (cik_ing_*).
ABI_MAJOR = 2
ifeq ($(CIK_OS),darwin)
SHARED = $(BUILD)/libcik.dylib
SHARED_REAL = $(BUILD)/libcik.$(CIK_VERSION).dylib
SHARED_ABI = $(BUILD)/libcik.$(ABI_MAJOR).dylib
SHARED_EXPORTS = $(BUILD)/cik.exports.darwin
SHARED_FLAGS = -dynamiclib -Wl,-install_name,@rpath/libcik.$(ABI_MAJOR).dylib \
               -Wl,-exported_symbols_list,$(SHARED_EXPORTS)
else ifeq ($(CIK_OS),linux)
SHARED = $(BUILD)/libcik.so
SHARED_REAL = $(BUILD)/libcik.so.$(CIK_VERSION)
SHARED_ABI = $(BUILD)/libcik.so.$(ABI_MAJOR)
SHARED_EXPORTS = $(BUILD)/cik.map
# -z defs: no undefined symbols; dropped for sanitizer builds, whose runtime
# enters only at the executable's link.
SHARED_DEFS ?= -Wl,-z,defs
SHARED_FLAGS = -shared -Wl,-soname,libcik.so.$(ABI_MAJOR) -Wl,--version-script,$(SHARED_EXPORTS) $(SHARED_DEFS)
else
# MinGW-w64: libcik-$(ABI_MAJOR).dll with the import library libcik.dll.a.
SHARED = $(BUILD)/libcik-$(ABI_MAJOR).dll
SHARED_REAL = $(SHARED)
SHARED_ABI = $(SHARED)
IMPLIB = $(BUILD)/libcik.dll.a
SHARED_EXPORTS = $(BUILD)/cik.def
SHARED_FLAGS = -shared -Wl,--out-implib,$(IMPLIB) $(SHARED_EXPORTS)
endif
EXE = $(if $(filter windows,$(CIK_OS)),.exe)

PROGRAM = $(CC) $(CPPFLAGS) $(WARN) $(PROGRAM_CFLAGS) $(HARDEN_CFLAGS) $(CFLAGS)
LINK = $(PROGRAM_LDFLAGS) $(LDFLAGS)
TESTS = $(BUILD)/test_scan$(EXE) $(BUILD)/test_check$(EXE) $(BUILD)/test_threads$(EXE) \
        $(BUILD)/test_segment$(EXE) $(BUILD)/segment-dump$(EXE) $(BUILD)/amend-dump$(EXE) $(BUILD)/verify-dump$(EXE) $(BUILD)/quote-dump$(EXE) $(BUILD)/test_quote$(EXE) $(BUILD)/test_accept$(EXE) $(BUILD)/test_amend$(EXE) $(BUILD)/test_addr$(EXE) $(BUILD)/test_verify$(EXE) $(BUILD)/test_qualify$(EXE) $(BUILD)/test_integrity$(EXE) \
        $(BUILD)/test_ingest$(EXE) $(BUILD)/test_isolation$(EXE) $(BUILD)/ingest-dump$(EXE) \
        $(BUILD)/amend-apply$(EXE) $(BUILD)/test_apply$(EXE) $(BUILD)/iorder-perm$(EXE)

.PHONY: all check gates score gold gold-check abbrev-table abbrev-check abi-check structural-regression partial-regression install \
        uninstall install-check lint format sanitize thread-sanitize fuzz-smoke fuzz formal-check \
        seg-gold-check amend-gold-check amend-regression a2c-regress finder-gate clean

all: $(STATIC) $(sort $(SHARED) $(SHARED_ABI)) $(BUILD)/cik-scan$(EXE) $(TESTS)

$(BUILD)/%.o: %.c $(LIB_HDR) VERSION
	@mkdir -p $(dir $@)
	$(CC) $(CPPFLAGS) -DCIK_VERSION_STRING=\"$(CIK_VERSION)\" $(WARN) $(LIB_CFLAGS) \
	    $(HARDEN_CFLAGS) $(CFLAGS) -c $< -o $@

$(STATIC): $(LIB_OBJ)
	rm -f $@ && $(AR) rcs $@ $^

EXPORTS = $(shell sed -e '/^[[:punct:]]/d' config/cik.exports)
$(BUILD)/cik.map: config/cik.exports
	@mkdir -p $(BUILD)
	{ echo 'CIK_$(ABI_MAJOR) {'; echo '  global:'; for s in $(EXPORTS); do echo "    $$s;"; done; \
	  echo '  local: *;'; echo '};'; } > $@
$(BUILD)/cik.exports.darwin: config/cik.exports
	@mkdir -p $(BUILD)
	for s in $(EXPORTS); do echo "_$$s"; done > $@
$(BUILD)/cik.def: config/cik.exports
	@mkdir -p $(BUILD)
	{ echo 'LIBRARY $(notdir $(SHARED))'; echo 'EXPORTS'; \
	  for s in $(EXPORTS); do echo "    $$s"; done; } > $@

$(SHARED_REAL): $(LIB_OBJ) $(SHARED_EXPORTS)
	$(CC) $(SHARED_FLAGS) $(LDFLAGS) $(CFLAGS) $(LIB_OBJ) -o $@
ifneq ($(SHARED_REAL),$(SHARED))
$(SHARED_ABI) $(SHARED): $(SHARED_REAL)
	ln -sf $(notdir $<) $@
endif

$(BUILD)/cik-scan$(EXE): cli/cik_scan.c cli/file_source.c cli/file_source.h $(STATIC)
	$(PROGRAM) cli/cik_scan.c cli/file_source.c $(STATIC) $(LINK) -o $@

$(BUILD)/test_scan$(EXE): test/test_scan.c $(STATIC)
	$(PROGRAM) -DCIK_EXPECT_VERSION=\"$(CIK_VERSION)\" $< $(STATIC) $(LINK) -o $@

$(BUILD)/test_check$(EXE): test/test_check.c cli/file_source.c cli/file_source.h $(STATIC)
	$(PROGRAM) test/test_check.c cli/file_source.c $(STATIC) $(LINK) -o $@

$(BUILD)/test_segment$(EXE): test/test_segment.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

# Version 2 development driver (internal header; not installed).
$(BUILD)/segment-dump$(EXE): test/segment_dump.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

$(BUILD)/verify-dump$(EXE): test/verify_dump.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

$(BUILD)/amend-dump$(EXE): test/amend_dump.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

# A3 Phase 2: the experimental reconstruction engine's driver (internal header; not installed).
$(BUILD)/amend-apply$(EXE): test/amend_apply.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

# A3 Phase 2.3 (perm): the exhaustive ordering harness (includes the engine and the driver's
# loaders; a development tool, not part of libcik).
$(BUILD)/iorder-perm$(EXE): test/iorder_perm.c test/amend_apply.c src/apply/apply.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

$(BUILD)/test_apply$(EXE): test/test_apply.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

$(BUILD)/test_quote$(EXE): test/test_quote.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

$(BUILD)/test_verify$(EXE): test/test_verify.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

$(BUILD)/test_addr$(EXE): test/test_addr.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

$(BUILD)/test_accept$(EXE): test/test_accept.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

$(BUILD)/quote-dump$(EXE): test/quote_dump.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

$(BUILD)/test_amend$(EXE): test/test_amend.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

$(BUILD)/test_qualify$(EXE): test/test_qualify.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

$(BUILD)/test_integrity$(EXE): test/test_integrity.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

$(BUILD)/test_ingest$(EXE): test/test_ingest.c test/view_check.h $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

$(BUILD)/test_isolation$(EXE): test/test_isolation.c $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

# A2c.5 corpus driver (internal header; not installed).
$(BUILD)/ingest-dump$(EXE): test/ingest_dump.c test/view_check.h $(STATIC)
	$(PROGRAM) $< $(STATIC) $(LINK) -o $@

$(BUILD)/test_threads$(EXE): test/test_threads.c cli/file_source.c cli/file_source.h $(STATIC)
	$(PROGRAM) test/test_threads.c cli/file_source.c $(STATIC) $(LINK) $(THREAD_LIBS) -o $@

# ---- gold sets (C0) -----------------------------------------------------------

$(BUILD)/gold:
	mkdir -p $@

$(BUILD)/gold/edge_cases.jsonl: test/gold/edge_cases.marked.jsonl tools/mark_gold.py | $(BUILD)/gold
	$(PYTHON) -I tools/mark_gold.py $< --out $@

$(BUILD)/gold/synthetic.jsonl: tools/synth_citations.py | $(BUILD)/gold
	$(PYTHON) -I tools/synth_citations.py --out $@

gold: $(BUILD)/gold/edge_cases.jsonl $(BUILD)/gold/synthetic.jsonl

gold-check: gold
	$(PYTHON) -I tools/check_gold.py $(BUILD)/gold/edge_cases.jsonl \
	    $(BUILD)/gold/synthetic.jsonl test/gold/mk_sample.jsonl

# ---- abbreviation table (C3) ----------------------------------------------------
# The compiled-in table is generated from data/abbreviations.json and committed;
# abbrev-check fails when it is out of date.

abbrev-table:
	$(PYTHON) -I tools/gen_abbrev_builtin.py data/abbreviations.json src/scan/abbrev_builtin.h

abbrev-check:
	$(PYTHON) -I tools/gen_abbrev_builtin.py --check data/abbreviations.json src/scan/abbrev_builtin.h

# ---- checks -----------------------------------------------------------------------

check: all gold-check abbrev-check
	$(BUILD)/test_scan
	$(BUILD)/test_check test/fixtures/check_source.tsv
	$(BUILD)/test_threads test/fixtures/check_source.tsv
	$(BUILD)/test_segment
	$(BUILD)/test_quote
	$(BUILD)/test_accept
	$(BUILD)/test_addr
	$(BUILD)/test_verify
	$(PYTHON) -I tools/verify_mutants.py
	$(PYTHON) -I tools/subject_mutants.py
	$(PYTHON) -I tools/accept_mutants.py
	$(BUILD)/test_amend
	$(BUILD)/test_qualify
	$(BUILD)/test_integrity
	$(BUILD)/test_ingest
	$(BUILD)/test_isolation
	$(PYTHON) -I tools/qualify_mutants.py
	$(PYTHON) -I tools/amend_mutants.py
	$(BUILD)/test_apply
	$(PYTHON) -I tools/apply_mutants.py
	$(PYTHON) -I tools/test_ledger_integrity.py
	$(PYTHON) -I tools/test_formal_shards.py
	$(PYTHON) -I tools/mt_scope_census.py --self-test
	$(PYTHON) -I tools/mt_p22_consensus.py --self-test
	$(PYTHON) -I tools/a3_structural.py --self-test
	$(PYTHON) -I tools/a3_conservation.py --self-test --engine $(BUILD)/amend-apply$(EXE)
	$(PYTHON) -I tools/mt_p23_order.py --self-test --engine $(BUILD)/amend-apply$(EXE)
	$(PYTHON) -I tools/a3_engine_config.py --self-test --engine $(BUILD)/amend-apply$(EXE)
	$(PYTHON) -I tools/a3_engine_config.py --scratch-control
	$(PYTHON) -I tools/a3_conservation.py --guard-tests --engine $(BUILD)/amend-apply$(EXE)
	$(PYTHON) -I tools/a3_structural_regression.py --check-fixture test/fixtures/a3-structural-regression.json
	$(PYTHON) -I tools/a3_partial_regression.py --check-fixture test/fixtures/a3-partial-regression.json
	$(PYTHON) -I tools/a3_noact_audit.py --self-test
	$(PYTHON) -I tools/a3_noact_audit.py --check-target-fixture test/fixtures/a3-target-context-regression.json
	$(PYTHON) -I tools/find_amendments.py --self-test --scanner $(BUILD)/cik-scan$(EXE) --quote-dump $(BUILD)/quote-dump$(EXE)
	$(PYTHON) -I tools/amend_score.py --self-test
	$(PYTHON) -I tools/a2b_measure.py --self-test
	$(PYTHON) -I tools/qualification_audit_score.py --self-test
	$(PYTHON) -I tools/mt_ledger_records.py --self-test
	$(PYTHON) -I tools/mt_ledger_primary.py --self-test --engine $(BUILD)/amend-apply$(EXE)
	$(PYTHON) -I tools/mt_ledger_correct.py --self-test
	$(PYTHON) -I tools/ledger_primary_mutants.py --cc "$(CC)" --exe "$(EXE)"
	$(PYTHON) -I tools/grp_mutants.py
	$(PYTHON) -I tools/mt_p23_isol.py --self-test --engine $(BUILD)/amend-apply$(EXE)
	$(PYTHON) -I tools/test_mth_inventory.py
	$(PYTHON) -I tools/a3_pdf_glyphs.py --self-test
	$(PYTHON) -I tools/a3_payload_geometry.py --self-test
	$(PYTHON) -I tools/payload_geometry_mutants.py
	$(PYTHON) -I tools/test_act_inventory.py
	$(PYTHON) -I tools/mech_mutants.py
	$(PYTHON) -I tools/mt_verifier_clauses.py --self-test
	$(PYTHON) -I tools/mt_p22_held_force_check.py --self-test
	$(PYTHON) -I tools/mt_p22_precommence_check.py --self-test
	$(PYTHON) -I tools/mt_p22_silent_recheck.py --self-test
	$(PYTHON) -I tools/mt_p23_dep.py --self-test
	$(PYTHON) -I tools/mt_p23_ws_census.py --self-test
	$(PYTHON) -I tools/mt_p23_cgran.py --self-test
	$(PYTHON) -I tools/mt_p23_grp.py --self-test
	$(PYTHON) -I tools/a3_payload_lines.py --self-test
	$(PYTHON) -I tools/mt_p22_commencement_check.py --self-test
	$(PYTHON) -I tools/a3_run_guard_check.py --lint-self-test --lint
	$(PYTHON) -I tools/a3_guarded_exec.py --self-test
	$(PYTHON) -I tools/a3_run_guard_check.py --controls --engine $(BUILD)/amend-apply$(EXE)
	$(PYTHON) -I tools/a3_run_guard_check.py --mutants --engine $(BUILD)/amend-apply$(EXE)
	$(PYTHON) -I tools/iorder_perm.py --self-test --engine $(BUILD)/iorder-perm$(EXE)

SCORE_SETS = $(BUILD)/gold/synthetic.jsonl $(BUILD)/gold/edge_cases.jsonl test/gold/mk_sample.jsonl
SCORE_LEVEL ?= full
score: $(BUILD)/cik-scan$(EXE) gold
	$(PYTHON) -I tools/score.py --scanner $(BUILD)/cik-scan$(EXE) --level $(SCORE_LEVEL) $(SCORE_SETS)

# The 0.1.0 gates of design § 10, per set.
gates: $(BUILD)/cik-scan$(EXE) gold
	$(PYTHON) -I tools/score.py --scanner $(BUILD)/cik-scan$(EXE) --gates $(SCORE_SETS)

# Segmentation gold (version 2, A1): needs the fetched Magyar Közlöny issues
# (~/artalis.io/data/citation-kane; tools/mk_fetch.py, mk_text.py --raw,
# mk_instruments.py), so it runs locally, not in CI.
seg-gold-check: $(BUILD)/segment-dump$(EXE)
	$(PYTHON) -I tools/seg_gold.py --check --dump $(BUILD)/segment-dump$(EXE)

# Amending-provision gold (version 2, A0): the format always; the verbatim
# check of every quoted text against the archive where it is present.
# The A2 reserve as a permanent regression suite (A2b): development data since
# 2026-12-15, schema 2 labels; needs the local archive (CIK_DATA).
CIK_DATA ?= $(HOME)/artalis.io/data/citation-kane
amend-regression: $(BUILD)/amend-dump$(EXE)
	rm -rf $(BUILD)/amend-regression
	$(PYTHON) -I tools/reserve_eval.py --data $(CIK_DATA) --dump $(BUILD)/amend-dump$(EXE) \
	    --labels $(CIK_DATA)/eval/reserve-a2/labels-final-alt-old-text.jsonl --out $(BUILD)/amend-regression
	$(PYTHON) -I tools/a2b_measure.py $(BUILD)/amend-regression/predictions.jsonl \
	    --gold $(CIK_DATA)/eval/reserve-a2/labels-final-alt-old-text.jsonl --require-no-incorrect

# A3 Phase 2.2: the frozen structural-repeal population (other acts; labels only, never
# applied) against a fresh extraction from the local archive (CIK_DATA), mode A records.
structural-regression:
	$(PYTHON) -I tools/a3_structural_regression.py --corpus --fixture test/fixtures/a3-structural-regression.json \
	    --index $(CIK_DATA)/eval/a2c6/devq/views/mk/instruments/index.jsonl \
	    --records $(CIK_DATA)/eval/a2c6/final/run/records.jsonl

# A3 Phase 2.2: the 23 partial-extraction instructions (--guard-partial) against a fresh driver run.
partial-regression:
	$(PYTHON) -I tools/a3_partial_regression.py --corpus --fixture test/fixtures/a3-partial-regression.json \
	    --index $(CIK_DATA)/eval/a2c6/devq/views/mk/instruments/index.jsonl \
	    --mt-view $(CIK_DATA)/eval/a2c6/devq/views/mk/instruments/2012-002/01.txt \
	    --records $(CIK_DATA)/eval/a2c6/final/run/records.jsonl

# A2c: the previously observed critical errors (test/regress/), against a run of
# this build on the A2b reserve (development data); needs the local archive.
a2c-regress: $(BUILD)/amend-dump$(EXE)
	rm -rf $(BUILD)/a2c-regress
	$(PYTHON) -I tools/reserve_b_eval.py --packets $(CIK_DATA)/eval/reserve-a2b-labels/packets.json \
	    --labels $(CIK_DATA)/eval/reserve-a2b-labels/labels-final.jsonl --dump $(BUILD)/amend-dump$(EXE) \
	    --out $(BUILD)/a2c-regress --max-rank 314 > /dev/null
	$(PYTHON) -I tools/a2c_regress.py test/regress/a2b-heldout-47.json $(BUILD)/a2c-regress/predictions.jsonl \
	    --gold $(CIK_DATA)/eval/reserve-a2b-labels/labels-final.jsonl

amend-gold-check:
	$(PYTHON) -I tools/amend_gold.py test/gold/amendments.jsonl

# ---- ABI, exports, install (C5) -------------------------------------------------------

$(BUILD)/abi_contract$(EXE): test/abi_contract.c include/cik.h
	@mkdir -p $(BUILD)
	$(PROGRAM) $< $(LINK) -o $@

# Public layouts and values against test/fixtures/abi-$(ABI_MAJOR).json; exported symbols
# against config/cik.exports.
abi-check: $(BUILD)/abi_contract$(EXE) $(STATIC) $(SHARED_REAL)
	$(BUILD)/abi_contract > $(BUILD)/abi-current.json
	$(PYTHON) -I tools/check_abi.py test/fixtures/abi-$(ABI_MAJOR).json $(BUILD)/abi-current.json include/cik.h
	$(PYTHON) -I tools/check_exports.py --os $(CIK_OS) include/cik.h config/cik.exports \
	    $(STATIC) $(SHARED_REAL)

PREFIX ?= /usr/local
LIBDIR ?= $(PREFIX)/lib
INCLUDEDIR ?= $(PREFIX)/include
BINDIR ?= $(PREFIX)/bin
PKGCONFIGDIR ?= $(LIBDIR)/pkgconfig
# pkg-config paths relative to ${prefix} when they lie under it (relocatable).
pc_path = $(if $(filter $(PREFIX)/%,$(1)),$${prefix}$(patsubst $(PREFIX)%,%,$(1)),$(1))

$(BUILD)/cik.pc: config/cik.pc.in VERSION
	@mkdir -p $(BUILD)
	sed -e 's|@PREFIX@|$(PREFIX)|' -e 's|@LIBDIR@|$(call pc_path,$(LIBDIR))|' \
	    -e 's|@INCLUDEDIR@|$(call pc_path,$(INCLUDEDIR))|' -e 's|@VERSION@|$(CIK_VERSION)|' $< > $@

install: all $(BUILD)/cik.pc
	mkdir -p $(DESTDIR)$(INCLUDEDIR) $(DESTDIR)$(LIBDIR) $(DESTDIR)$(BINDIR) $(DESTDIR)$(PKGCONFIGDIR)
	cp include/cik.h $(DESTDIR)$(INCLUDEDIR)/
	cp $(STATIC) $(DESTDIR)$(LIBDIR)/
ifeq ($(CIK_OS),windows)
	cp $(SHARED) $(DESTDIR)$(BINDIR)/
	cp $(IMPLIB) $(DESTDIR)$(LIBDIR)/
else
	cp $(SHARED_REAL) $(DESTDIR)$(LIBDIR)/
	ln -sf $(notdir $(SHARED_REAL)) $(DESTDIR)$(LIBDIR)/$(notdir $(SHARED_ABI))
	ln -sf $(notdir $(SHARED_REAL)) $(DESTDIR)$(LIBDIR)/$(notdir $(SHARED))
endif
	cp $(BUILD)/cik-scan$(EXE) $(DESTDIR)$(BINDIR)/
	cp $(BUILD)/cik.pc $(DESTDIR)$(PKGCONFIGDIR)/

uninstall:
	rm -f $(DESTDIR)$(INCLUDEDIR)/cik.h $(DESTDIR)$(LIBDIR)/$(notdir $(STATIC)) \
	    $(DESTDIR)$(PKGCONFIGDIR)/cik.pc $(DESTDIR)$(BINDIR)/cik-scan$(EXE)
ifeq ($(CIK_OS),windows)
	rm -f $(DESTDIR)$(BINDIR)/$(notdir $(SHARED)) $(DESTDIR)$(LIBDIR)/$(notdir $(IMPLIB))
else
	rm -f $(addprefix $(DESTDIR)$(LIBDIR)/,$(notdir $(SHARED_REAL) $(SHARED_ABI) $(SHARED)))
endif

# Stage an install, then build test/installed_consumer.c as C11 and C++
# against the staged header only, linked statically and against the shared
# library (on Windows through the import library, with CIK_SHARED so the
# header declares the functions dllimport), and through pkg-config; run each.
STAGE = $(CURDIR)/$(BUILD)/stage
SLIB = $(STAGE)/usr/local/lib
SINC = -I$(STAGE)/usr/local/include -DCIK_EXPECT_VERSION=\"$(CIK_VERSION)\"
PKG_CONFIG ?= pkg-config
install-check:
	rm -rf $(STAGE)
	$(MAKE) install DESTDIR=$(STAGE) PREFIX=/usr/local
	$(CONSUMER_C) $(SINC) test/installed_consumer.c $(SLIB)/libcik.a -o $(BUILD)/installed-static
	$(BUILD)/installed-static
	$(CONSUMER_CXX) $(SINC) test/installed_consumer.c -x none $(SLIB)/libcik.a -o $(BUILD)/installed-cxx
	$(BUILD)/installed-cxx
ifeq ($(CIK_OS),windows)
	$(CONSUMER_C) -DCIK_SHARED $(SINC) test/installed_consumer.c $(SLIB)/$(notdir $(IMPLIB)) \
	    -o $(BUILD)/installed-shared
	PATH="$(STAGE)/usr/local/bin:$$PATH" $(BUILD)/installed-shared
else
	$(CONSUMER_C) $(SINC) test/installed_consumer.c -L$(SLIB) -Wl,-rpath,$(SLIB) -lcik \
	    -o $(BUILD)/installed-shared
	$(BUILD)/installed-shared
endif
	@if command -v $(PKG_CONFIG) >/dev/null 2>&1; then \
	    flags=$$(PKG_CONFIG_PATH=$(SLIB)/pkgconfig $(PKG_CONFIG) \
	        --define-variable=prefix=$(STAGE)/usr/local --cflags --libs cik) && \
	    echo "pkg-config: $$flags" && \
	    $(CONSUMER_C) -DCIK_EXPECT_VERSION=\"$(CIK_VERSION)\" test/installed_consumer.c $$flags \
	        $(if $(filter windows,$(CIK_OS)),-static,-Wl,-rpath,$(SLIB)) -o $(BUILD)/installed-pkgconfig && \
	    $(BUILD)/installed-pkgconfig; \
	else echo "pkg-config: skipped (not installed)"; fi

# ---- lint -----------------------------------------------------------------------------

lint:
	$(PYTHON) -I tools/lint.py --self-test
	$(PYTHON) -I tools/lint.py
	$(PYTHON) -I tools/a3_run_guard_check.py --lint
	tools/format.sh --check

format:
	tools/format.sh

# ---- sanitizers and fuzzing -------------------------------------------------------------
# Apple clang's AddressSanitizer hangs at start-up on macOS 26 (even an empty
# program), so with Apple clang sanitize uses UBSan alone; Homebrew LLVM's
# clang runs the full set on macOS (CC=$(brew --prefix llvm)/bin/clang).

SAN_ASAN = $(if $(CIK_APPLE_CLANG),,address,)
SAN = -fsanitize=$(SAN_ASAN)undefined -fno-sanitize-recover=all -fno-omit-frame-pointer
# The corpus-wide finder gate (A0/A2): every loss against the frozen finder
# must be explained in test/finder/explained-*.jsonl. Needs the archive
# (DATA, default ~/artalis.io/data/citation-kane); about 40 minutes on 4 cores.
FINDER_EXPLAINED ?= $(lastword $(sort $(wildcard test/finder/explained-*.jsonl)))
finder-gate: $(BUILD)/cik-scan$(EXE) $(BUILD)/quote-dump$(EXE)
	$(PYTHON) -I tools/finder_diff.py --scanner $(BUILD)/cik-scan$(EXE) --quote-dump $(BUILD)/quote-dump$(EXE) \
	    --explained $(FINDER_EXPLAINED) \
	    --out $(BUILD)/finder-diff.jsonl

sanitize:
	$(MAKE) BUILD=$(BUILD)/san HARDEN=0 SHARED_DEFS= CFLAGS="-O1 -g $(SAN)" check score

thread-sanitize:
	$(MAKE) BUILD=$(BUILD)/tsan HARDEN=0 SHARED_DEFS= CFLAGS="-O1 -g -fsanitize=thread -fno-omit-frame-pointer" check

FUZZ_SRC = $(LIB_SRC) -DCIK_VERSION_STRING=\"$(CIK_VERSION)\"
fuzz-smoke:
	@mkdir -p $(BUILD)/fuzz
	$(CC) $(CPPFLAGS) $(WARN) -O1 -g $(SAN) fuzz/fuzz_scan.c fuzz/standalone.c $(FUZZ_SRC) \
	    -o $(BUILD)/fuzz/fuzz_scan
	$(BUILD)/fuzz/fuzz_scan 200000 test/gold/mk_sample.jsonl test/gold/edge_cases.marked.jsonl
	$(CC) $(CPPFLAGS) $(WARN) -O1 -g $(SAN) fuzz/fuzz_check.c fuzz/standalone.c $(FUZZ_SRC) \
	    -o $(BUILD)/fuzz/fuzz_check
	$(BUILD)/fuzz/fuzz_check 200000 test/fixtures/check_source.tsv test/gold/edge_cases.marked.jsonl
	$(CC) $(CPPFLAGS) $(WARN) -O1 -g $(SAN) fuzz/fuzz_segment.c fuzz/standalone.c $(FUZZ_SRC) \
	    -o $(BUILD)/fuzz/fuzz_segment
	$(BUILD)/fuzz/fuzz_segment 200000 test/gold/mk_sample.jsonl test/gold/edge_cases.marked.jsonl

# libFuzzer (clang with -fsanitize=fuzzer: Linux clang, Homebrew LLVM on macOS).
# The seeds are written into a corpus directory per target; FUZZ_SECONDS each.
FUZZ_SECONDS ?= 60
FUZZ_FLAGS = -fsanitize=fuzzer,address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer
fuzz:
	@mkdir -p $(BUILD)/libfuzzer/scan $(BUILD)/libfuzzer/check
	$(CC) $(CPPFLAGS) $(WARN) -O1 -g $(FUZZ_FLAGS) fuzz/fuzz_scan.c $(FUZZ_SRC) -o $(BUILD)/libfuzzer/fuzz_scan
	$(CC) $(CPPFLAGS) $(WARN) -O1 -g $(FUZZ_FLAGS) fuzz/fuzz_check.c $(FUZZ_SRC) -o $(BUILD)/libfuzzer/fuzz_check
	$(PYTHON) -I tools/fuzz_seeds.py $(BUILD)/libfuzzer/scan test/gold/mk_sample.jsonl test/gold/edge_cases.marked.jsonl
	$(PYTHON) -I tools/fuzz_seeds.py $(BUILD)/libfuzzer/check test/fixtures/check_source.tsv
	LSAN_OPTIONS=suppressions=fuzz/lsan.supp $(BUILD)/libfuzzer/fuzz_scan -max_total_time=$(FUZZ_SECONDS) -max_len=4096 -print_final_stats=1 \
	    $(BUILD)/libfuzzer/scan
	LSAN_OPTIONS=suppressions=fuzz/lsan.supp $(BUILD)/libfuzzer/fuzz_check -max_total_time=$(FUZZ_SECONDS) -max_len=4096 -print_final_stats=1 \
	    $(BUILD)/libfuzzer/check

# ---- formal -----------------------------------------------------------------------------

# FORMAL_ARGS: --area A, --skip A, --only CHECK (tools/formal.py).
formal-check:
	$(PYTHON) -I tools/formal.py $(FORMAL_ARGS)

clean:
	rm -rf $(BUILD)
