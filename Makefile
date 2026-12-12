# Cite Swayze. The library does not exist yet (milestone C1); C0 provides the
# gold sets and their checks. Python standard library only.

PYTHON ?= python3
BUILD  ?= build

GOLD_SOURCES = test/gold/edge_cases.marked.jsonl test/gold/mk_sample.jsonl

.PHONY: all gold gold-check clean

all: gold-check

$(BUILD)/gold:
	mkdir -p $@

$(BUILD)/gold/edge_cases.jsonl: test/gold/edge_cases.marked.jsonl tools/mark_gold.py | $(BUILD)/gold
	$(PYTHON) -I tools/mark_gold.py $< --out $@

$(BUILD)/gold/synthetic.jsonl: tools/synth_citations.py | $(BUILD)/gold
	$(PYTHON) -I tools/synth_citations.py --out $@

gold: $(BUILD)/gold/edge_cases.jsonl $(BUILD)/gold/synthetic.jsonl

gold-check: gold
	$(PYTHON) -I tools/check_gold.py $(BUILD)/gold/edge_cases.jsonl $(BUILD)/gold/synthetic.jsonl test/gold/mk_sample.jsonl

clean:
	rm -rf $(BUILD)
