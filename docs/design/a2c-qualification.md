# A2c qualification: structural, identity and application levels

Status: step 4, 2026-12-15. Code: `src/qualify/qualify.{h,c}` and
`src/core/sha256.c`. Tests: `test/test_qualify.c` and
`tools/qualify_mutants.py`. Provider: `tools/identity_witness.py`.

## Levels

| Level | Meaning | Established by |
| --- | --- | --- |
| `refused` | the kernel refused the record | the kernel |
| `structurally_verified` | the kernel accepted it on the verifier's confirmations: the text was read right, as far as the text alone can tell | the parser, the verifier and the kernel |
| `identity_verified` | and the instrument keys the record uses name one instrument each, in the index the consumer trusts | an identity witness bound to this exact record |
| `qualified_for_application` | and nothing the record depends on is still open | the record's own fields (below) |

**A record without a valid witness is at most `structurally_verified`.** No
consumer may treat a structural record as identity-qualified or
application-qualified. `cik_q_qualify` is the only place these levels are
decided.

**Identity is not reconstruction readiness.** `qualified_for_application`
is withheld, and the record stays `identity_verified`, when any of these is
open:
- the change takes effect with its target's commencement
  (`Q_PRE_TARGET_COMMENCEMENT`);
- it amends an amending provision (a second-order amendment,
  `Q_PRE_SECOND_ORDER`; see sn-033);
- it acts on a division the grammar cannot hold (`Q_PRE_DIVISION`);
- it has no calendar time (`Q_PRE_TIME`).

A3 adds its own reconstruction preconditions on top of these. They do not
replace any of them.

## Identities

| Identity | What it is | Shared by |
| --- | --- | --- |
| source occurrence | the text's SHA-256 and the carrier's byte span | every record of one carrier |
| amendment group | the occurrence and the instruction it was expanded from (`source_operation`) | the records of one instruction |
| amendment record | the group, the record's position in it (`member`), and the record digest | one record only |

**The record digest** is a SHA-256 over every field acceptance decided on,
each field length-prefixed:
- the instrument key and text digest;
- span, group and member;
- carrier, operation and targets;
- division, instruction-of-instruction and sentences;
- the bytes of every text field, with its excluded spans;
- commencement and execution;
- support, refusal and the verifier's statuses;
- corrections, with the proposal's values.

Sibling records share the occurrence and the group, never the record.
Two records alike in every field but their member still differ (tested).
A record a new build reads differently gets a new digest.

## The identity witness

A witness is issued outside the library and is bound to:
- the source occurrence: the text digest, the span, the group and the
  member;
- the canonical key of the instrument the text is;
- the SHA-256 of the index the provider used;
- the resolution outcome: the status of the instrument's own key (`UNIQUE`,
  `AMBIGUOUS`, `UNKNOWN`), whether the index's date agrees with the text's
  heading, and per target its instrument key and status (`UNIQUE`,
  `AMBIGUOUS`, `OUTSIDE` the index's coverage, `UNKNOWN`);
- the record digest it was issued for.

**When the library rejects a witness** (`cik_q_qualify`). The record keeps
`structurally_verified`, with the reason, if any of these holds:
- the witness was issued for another record (a reused witness): the record
  digest differs;
- it is for another text, another span, group or member, or another
  instrument key;
- it was issued against another index than the one the consumer passes as
  expected (a stale witness);
- the own key is not unique, or the date disagrees;
- its target keys are not the record's;
- a target key is ambiguous or unknown.

A target `OUTSIDE` the index's coverage (an act before 2009, an EU act,
the Fundamental Law) is identified by its designation alone. It does not
block identity, and the witness records the status.

## The witness provider's trusted responsibilities

The library cannot check these; a provider must establish them:
1. **The index is the one named.** The digest it writes is the SHA-256 of
   the exact index file it read.
2. **The own key's status is right.** A key the index gives to two distinct
   instruments is `AMBIGUOUS`; a republication of one instrument (the same
   heading twice) is `UNIQUE`. The distinct-instrument collisions are the
   ones `tools/index_check.py` lists.
3. **The date check is the heading's own date** against the index's.
4. **Target statuses come from the same index, and `OUTSIDE` is used only
   where the index cannot hold the key.**
5. **One witness per record, never shared:** it copies the record's
   identities from the library's own output, never constructs them.

`tools/identity_witness.py` is the corpus's provider.

## Hull integration (required)

1. **Hull keeps the index.** It computes the index's SHA-256 at load time.
   That digest is the `expected_index` Hull passes to the library for every
   qualification. A witness from an older index is then stale and
   qualifies nothing.
2. **Hull runs the parser, verifier and kernel**, then issues a witness for
   each accepted record from its index. It follows the responsibilities
   above, using the identities the library returned.
3. **Hull qualifies every record with `cik_q_qualify`** and stores the
   level and the reasons with the record and its identities.
4. **Only `qualified_for_application` records may enter reconstruction.**
   `identity_verified` records with preconditions wait; `structurally_verified`
   records are shown as extracted, never applied.
5. **The occurrence and the group are kept with each record**, so that
   reconstruction can apply a group's records atomically and refuse a group
   whose records are not all qualified.
6. **On an index change, every witness is re-issued.** On a new library
   build, re-qualification shows which records changed: their digests
   differ.

Until Hull does this, the corpus pipeline is the reference integration:
1. `tools/corpus_run.py` without witnesses;
2. `tools/identity_witness.py` issues the witnesses;
3. `tools/corpus_run.py --witnesses` qualifies every record.
