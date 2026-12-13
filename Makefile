# Citation Kane. C11 library, thin CLI, tests; Python standard-library tools.
#
#   make              library, CLI and tests
#   make check        unit tests and gold-set validation
#   make score        score the scanner on the gold sets (tools/score.py, full level)
#   make abbrev-table regenerate the compiled-in abbreviation table from data/
#   make sanitize     the tests and a scoring run under sanitizers (UBSan on macOS)
#   make fuzz-smoke   the scanner under random and mutated input, with and without context and date;
#                     the check's quote matching against hostile sources

CC      ?= cc
PYTHON  ?= python3
BUILD   ?= build
CFLAGS  ?= -O2 -g
WARN     = -std=c11 -Wall -Wextra -pedantic -Werror -Wshadow -Wstrict-prototypes \
           -Wmissing-prototypes -Wconversion -Wno-sign-conversion
CPPFLAGS += -Iinclude
LIB_CFLAGS = -fPIC -fvisibility=hidden

# The single source inventory of the library.
LIB_SRC = src/core/foundation.c src/scan/abbrev.c src/scan/scan.c src/check/check.c
LIB_OBJ = $(LIB_SRC:%.c=$(BUILD)/%.o)
LIB     = $(BUILD)/libcik.a

.PHONY: all check gold gold-check abbrev-table abbrev-check score sanitize fuzz-smoke clean

all: $(LIB) $(BUILD)/cik-scan $(BUILD)/test_scan $(BUILD)/test_check

$(BUILD)/%.o: %.c include/cik.h src/core/internal.h src/scan/abbrev.h src/scan/abbrev_builtin.h
	@mkdir -p $(dir $@)
	$(CC) $(CPPFLAGS) $(WARN) $(CFLAGS) $(LIB_CFLAGS) -c $< -o $@

$(LIB): $(LIB_OBJ)
	rm -f $@ && $(AR) rcs $@ $^

$(BUILD)/cik-scan: cli/cik_scan.c cli/file_source.c cli/file_source.h $(LIB)
	$(CC) $(CPPFLAGS) $(WARN) $(CFLAGS) cli/cik_scan.c cli/file_source.c $(LIB) -o $@

$(BUILD)/test_scan: test/test_scan.c $(LIB)
	$(CC) $(CPPFLAGS) $(WARN) $(CFLAGS) $< $(LIB) -o $@

$(BUILD)/test_check: test/test_check.c cli/file_source.c cli/file_source.h $(LIB)
	$(CC) $(CPPFLAGS) $(WARN) $(CFLAGS) test/test_check.c cli/file_source.c $(LIB) -o $@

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

SCORE_LEVEL ?= full
score: $(BUILD)/cik-scan gold
	$(PYTHON) -I tools/score.py --scanner $(BUILD)/cik-scan --level $(SCORE_LEVEL) \
	    $(BUILD)/gold/synthetic.jsonl $(BUILD)/gold/edge_cases.jsonl test/gold/mk_sample.jsonl

# AddressSanitizer hangs at start-up on macOS 26 with Apple clang 17 (even an
# empty program), so on Darwin the sanitizer builds use UBSan; the fuzz target
# adds its own redzone allocator on every platform.
ifeq ($(shell uname -s),Darwin)
SAN = -fsanitize=undefined -fno-sanitize-recover=all -fno-omit-frame-pointer
else
SAN = -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer
endif
sanitize:
	$(MAKE) BUILD=$(BUILD)/san CFLAGS="-O1 -g $(SAN)" check score

fuzz-smoke:
	@mkdir -p $(BUILD)/fuzz
	$(CC) $(CPPFLAGS) $(WARN) -O1 -g $(SAN) fuzz/fuzz_scan.c fuzz/standalone.c $(LIB_SRC) \
	    -o $(BUILD)/fuzz/fuzz_scan
	$(BUILD)/fuzz/fuzz_scan 200000 test/gold/mk_sample.jsonl test/gold/edge_cases.marked.jsonl
	$(CC) $(CPPFLAGS) $(WARN) -O1 -g $(SAN) fuzz/fuzz_check.c fuzz/standalone.c $(LIB_SRC) \
	    -o $(BUILD)/fuzz/fuzz_check
	$(BUILD)/fuzz/fuzz_check 200000 test/fixtures/check_source.tsv test/gold/edge_cases.marked.jsonl

clean:
	rm -rf $(BUILD)
