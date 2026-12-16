/* Citation Kane: ABI contract probe (make abi-check).
 *
 * Prints the layout of every public struct and the value of every public
 * constant as JSON. tools/check_abi.py compares it with test/fixtures/abi-<major>.json:
 * any difference is an ABI change and needs a new fixture and API version.
 * The fixture is for 64-bit targets (LP64 and LLP64 agree on these types).
 * Adapted from Xlm Rose test/abi_contract.c (see PROVENANCE.md). */
#include <cik.h>

#include <stddef.h>
#include <stdio.h>

static int first = 1;

static void put(const char *key, unsigned long long value) {
    printf("%s\n  \"%s\": %llu", first ? "{" : ",", key, value);
    first = 0;
}

#define SIZE(t) put("sizeof " #t, sizeof(t))
#define OFF(t, m) put("offsetof " #t "." #m, offsetof(t, m))
#define VALUE(c) put(#c, (unsigned long long)(c))

/* a string constant (its characters are plain ASCII: no escaping needed) */
static void put_string(const char *key, const char *value) {
    printf("%s\n  \"%s\": \"%s\"", first ? "{" : ",", key, value);
    first = 0;
}

#define STRING(c) put_string(#c, c)

int main(void) {
    size_t pointer = sizeof(void *), size = sizeof(size_t);
    if (pointer != 8 || size != 8) {
        fprintf(stderr, "abi_contract: the fixture covers 64-bit targets only\n");
        return 2;
    }
    SIZE(cik_status);
    SIZE(cik_citation_status);
    SIZE(cik_basis);
    SIZE(cik_existence);
    SIZE(cik_verdict_kind);
    SIZE(cik_unchecked_reason);

    SIZE(cik_allocator);
    OFF(cik_allocator, struct_size);
    OFF(cik_allocator, context);
    OFF(cik_allocator, allocate);
    OFF(cik_allocator, reallocate);
    OFF(cik_allocator, release);

    SIZE(cik_abbreviation);
    OFF(cik_abbreviation, abbreviation);
    OFF(cik_abbreviation, instrument);
    OFF(cik_abbreviation, valid_from);
    OFF(cik_abbreviation, valid_to);

    SIZE(cik_options);
    OFF(cik_options, struct_size);
    OFF(cik_options, api_version);
    OFF(cik_options, allocator);
    OFF(cik_options, abbreviations);
    OFF(cik_options, abbreviation_count);
    OFF(cik_options, abbreviation_flags);

    SIZE(cik_scan_options);
    OFF(cik_scan_options, struct_size);
    OFF(cik_scan_options, instrument);
    OFF(cik_scan_options, date);

    SIZE(cik_target);
    OFF(cik_target, from);
    OFF(cik_target, to);

    SIZE(cik_citation);
    OFF(cik_citation, struct_size);
    OFF(cik_citation, start);
    OFF(cik_citation, end);
    OFF(cik_citation, status);
    OFF(cik_citation, target_count);
    OFF(cik_citation, targets);
    OFF(cik_citation, reading_count);
    OFF(cik_citation, basis);

    SIZE(cik_provision);
    OFF(cik_provision, struct_size);
    OFF(cik_provision, existence);
    OFF(cik_provision, in_force_from);
    OFF(cik_provision, in_force_to);
    OFF(cik_provision, text);
    OFF(cik_provision, text_length);

    SIZE(cik_source);
    OFF(cik_source, struct_size);
    OFF(cik_source, user);
    OFF(cik_source, lookup);

    SIZE(cik_verdict);
    OFF(cik_verdict, struct_size);
    OFF(cik_verdict, verdict);
    OFF(cik_verdict, reason);
    OFF(cik_verdict, target);
    OFF(cik_verdict, range_end);
    OFF(cik_verdict, in_force_from);
    OFF(cik_verdict, in_force_to);
    OFF(cik_verdict, quote_offset);
    OFF(cik_verdict, text_offset);

    VALUE(CIK_OK);
    VALUE(CIK_ERROR_INVALID_ARGUMENT);
    VALUE(CIK_ERROR_OUT_OF_MEMORY);
    VALUE(CIK_ERROR_LIMIT);
    VALUE(CIK_ERROR_INTERNAL);
    VALUE(CIK_RESOLVED);
    VALUE(CIK_PARTIAL);
    VALUE(CIK_AMBIGUOUS);
    VALUE(CIK_UNRESOLVED);
    VALUE(CIK_BASIS_NONE);
    VALUE(CIK_BASIS_WRITTEN);
    VALUE(CIK_BASIS_TABLE);
    VALUE(CIK_BASIS_DEFINITION);
    VALUE(CIK_BASIS_CONTEXT);
    VALUE(CIK_BASIS_CARRIED);
    VALUE(CIK_SOURCE_FOUND);
    VALUE(CIK_SOURCE_NOT_FOUND);
    VALUE(CIK_SOURCE_NO_DATA);
    VALUE(CIK_VALID);
    VALUE(CIK_NO_SUCH_PROVISION);
    VALUE(CIK_NOT_IN_FORCE);
    VALUE(CIK_QUOTE_MISMATCH);
    VALUE(CIK_UNCHECKED);
    VALUE(CIK_CHECKED);
    VALUE(CIK_REASON_NOT_RESOLVED);
    VALUE(CIK_REASON_AMBIGUOUS);
    VALUE(CIK_REASON_NO_DATA);
    VALUE(CIK_REASON_NO_TEXT);
    VALUE(CIK_REASON_RANGE);
    VALUE(CIK_API_VERSION);
    VALUE(CIK_ABBREVIATIONS_NO_BUILTIN);
    VALUE(CIK_MAX_TEXT_BYTES);
    VALUE(CIK_MAX_QUOTE_BYTES);

    /* API version 2: issue segmentation and instrument views */
    SIZE(cik_region_class);
    SIZE(cik_ing_region);
    OFF(cik_ing_region, struct_size);
    OFF(cik_ing_region, start);
    OFF(cik_ing_region, end);
    OFF(cik_ing_region, region_class);
    OFF(cik_ing_region, evidence);
    OFF(cik_ing_region, unresolved);
    OFF(cik_ing_region, page);
    OFF(cik_ing_region, key);
    VALUE(CIK_REGION_INSTRUMENT);
    VALUE(CIK_REGION_CONTENTS);
    VALUE(CIK_REGION_PART);
    VALUE(CIK_REGION_FURNITURE);
    VALUE(CIK_REGION_EDITORIAL);
    VALUE(CIK_REGION_OTHER);
    VALUE(CIK_REGION_UNRESOLVED);
    VALUE(CIK_EVIDENCE_CONTENTS);
    VALUE(CIK_EVIDENCE_HEADING);
    VALUE(CIK_EVIDENCE_PAGE);
    VALUE(CIK_EVIDENCE_SIGNATURE);
    VALUE(CIK_EVIDENCE_NUMBERING);
    VALUE(CIK_UNRESOLVED_NO_ENTRY);
    VALUE(CIK_UNRESOLVED_NO_HEADING);
    VALUE(CIK_UNRESOLVED_NO_STRUCTURE);
    VALUE(CIK_UNRESOLVED_AMBIGUOUS);
    VALUE(CIK_UNRESOLVED_ANNEX);
    VALUE(CIK_UNRESOLVED_UNCLASSIFIED);
    VALUE(CIK_UNRESOLVED_NO_CONTENTS);
    VALUE(CIK_WITNESS_VERSION);
    STRING(CIK_SEGMENTATION_VERSION);
    STRING(CIK_VIEW_VERSION);
    STRING(CIK_QUALIFICATION_POLICY);
    printf("\n}\n");
    return 0;
}
