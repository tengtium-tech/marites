---
id: DOC-CONV
title: Conventions
version: 0.13.0
status: Decided
---

# Conventions

## Purpose

How the Marites spec is written, identified, checked and changed. Every other doc follows these rules. A reader who knows this doc can find, cite and trust any fact in the set.

## Depends on

Nothing. This doc is the root of the set.

## Facts owned here

- The terms used to talk about the spec itself (§1). Domain terms are owned by DOC-GLOSSARY.
- The file layout and which doc owns each machine-readable file (§2).
- The single-source rules (§3).
- The ID scheme and the area codes (§4).
- The status words and the evidence rule (§5).
- The use of normative keywords (§6).
- The templates for docs, requirements, parameters, decision records, open questions and test cases (§7).
- The writing rules (§8).
- Versioning and the change rule (§9).
- The checks `tools/specgen.py` performs (§10).

---

## 1. Spec terms

These terms describe the spec, not the product. They are defined here and nowhere else.

| Term | Meaning |
|---|---|
| **spec** | Everything in this repository except `generated/`. One version number covers all of it (§9). |
| **doc** | One Markdown file with the front matter of §7.1. |
| **item** | Anything with an ID from §4. An item has exactly one definition. |
| **owner doc** | The one doc that defines a fact. Every other doc refers to the fact by ID or link. |
| **requirement** | An FR or NFR item in DOC-REQ. It says WHAT the product does. |
| **acceptance criterion** | A Given/When/Then statement under one requirement. A test can pass or fail it. |
| **parameter** | A named number or limit (`PRM-…`) that a requirement uses. Its value is stated once. |
| **variant** | One implementation of the spec: one frontend paired with one backend, in one repository (DR-023). A variant pins one spec version and keeps its own documents in its repository: `docs/variant.md` and `docs/decisions/` (DR-025). |
| **conformance suite** | The language-neutral tests a variant must pass to be "done". Specified in DOC-VERIFY. |
| **generated content** | Anything `tools/specgen.py` writes. It is never edited by hand and does not count as a second statement of a fact. |

## 2. Layout

| Path | Contents | Owner doc |
|---|---|---|
| `README.md` | Reading order, doc map, ID index | generated |
| `00-conventions.md` … `10-verification.md` | The numbered docs, in dependency order | each doc itself |
| `decisions/DR-NNN-<slug>.md` | One decision record per file | the record itself |
| `model/state-machines.yaml` | States and allowed transitions | DOC-DOMAIN |
| `model/data/*.schema.json` | Schemas of stored records | DOC-DOMAIN |
| `model/providers.yaml` | Provider capability matrix and permission table | DOC-PROVIDERS |
| `model/roles.yaml` | Role → capability matrix | DOC-SECURITY |
| `contract/openapi.yaml` | The HTTP contract | DOC-API |
| `contract/errors.yaml` | The error catalogue | DOC-API |
| `design/README.md`, `design/screens/` | The design baseline: tokens and reference screen images (DR-021) | DOC-DESIGN |
| `DEVELOPER.md` | How a developer builds a variant from this spec (DR-019) | DOC-CONV |
| `delivery/milestones.yaml` | The milestones of the first variant (DR-019) | DOC-PRODUCT |
| `generated/` | Index, traceability tables, ID registry, milestone files | generated |
| `tools/specgen.py` | The generator and checker of §10 | DOC-CONV |
| `conformance/compose.yaml` | The reference compose setup and its profiles | DOC-VERIFY |
| `conformance/seed/` | The files the setup is seeded with | DOC-VERIFY |
| `conformance/run.py` | Runs the suite and writes the recorded run | DOC-VERIFY |
| `conformance/backend/` | The `backend-http` and `provider-integration` cases and the harness (Python) | DOC-VERIFY |
| `conformance/frontend/` | The `frontend-contract` and `frontend-e2e` cases (TypeScript) | DOC-VERIFY |

**CONV-001** — A doc MUST NOT be added, renamed or removed except by a decision record (§9).

## 3. Single source of truth

**CONV-002** — Each fact MUST be stated in exactly one owner doc. Other docs MUST refer to it by ID or link and MUST NOT restate it, paraphrased or not.

**CONV-003** — Shapes, enumerations, state lists, matrices and error codes MUST be stated only in the machine-readable file that owns them (§2). Prose MAY explain them, but MUST NOT copy their values.

**CONV-004** — Where two machine-readable files need the same values, one file owns them and specgen generates them into the other. Wire enumerations are owned by `model/*.yaml` and generated into `contract/openapi.yaml`. A generated fragment is marked `# generated from <file> — do not edit`.

**CONV-005** — Prose MUST NOT state a count or a list of items that can be derived from IDs ("the six checks", "FR-OPR-001 to FR-OPR-007"). Counts and lists appear only in `generated/`.

**CONV-006** — Working notes and the earlier spec set MUST NOT be cited as a source. A decision taken during the Phase 2 interview is cited by the item that now records it.

## 4. IDs

**CONV-007** — An ID MUST be defined exactly once, in the owner doc named below.

**CONV-008** — An ID MUST NOT be reused. A removed item keeps its ID and gets the lifecycle marker `Retired` (§5.3).

**CONV-009** — IDs MUST NOT be renumbered to close gaps.

| Kind | Format | Example | Defined in |
|---|---|---|---|
| Doc | `DOC-<SLUG>` | `DOC-REQ` | front matter of each doc |
| Conventions rule | `CONV-<NNN>` | `CONV-002` | DOC-CONV |
| Glossary term | the term itself, anchor `term-<kebab>` | *held message* | DOC-GLOSSARY |
| Stage | `S<n>` | `S1` | DOC-PRODUCT |
| Goal | `G-<n>` | `G-3` | DOC-PRODUCT |
| Non-goal | `NG-<NNN>` | `NG-003` | DOC-PRODUCT |
| Functional requirement | `FR-<AREA>-<NNN>` | `FR-OPR-004` | DOC-REQ |
| Non-functional requirement | `NFR-<AREA>-<NNN>` | `NFR-A11Y-001` | DOC-REQ |
| Acceptance criterion | `<requirement ID>.AC<n>` | `FR-OPR-004.AC2` | DOC-REQ, under its requirement |
| Parameter | `PRM-<NAME>` | `PRM-PURGE-MAX-MESSAGES` | DOC-REQ |
| Entity | `ENT-<Name>` | `ENT-OperationRecord` | DOC-DOMAIN |
| Invariant | `INV-<NNN>` | `INV-007` | DOC-DOMAIN |
| State machine | `SM-<NAME>` | `SM-OPERATION` | DOC-DOMAIN and `model/state-machines.yaml` |
| Transition | `SM-<NAME>.T<nn>` | `SM-OPERATION.T03` | `model/state-machines.yaml` |
| Provider capability row | `PCAP-<PROVIDER>-<capability>` | `PCAP-RMQ-peek` | `model/providers.yaml` |
| Permission row | `PERM-<PROVIDER>-<NNN>` | `PERM-RMQ-002` | `model/providers.yaml` |
| Access capability | a closed contract enum value | `operations.discard` | `model/roles.yaml` |
| Security control | `SEC-<NNN>` | `SEC-012` | DOC-SECURITY |
| Threat | `THR-<NNN>` | `THR-004` | DOC-SECURITY |
| API operation | OpenAPI `operationId`, lowerCamelCase | `discardMessages` | `contract/openapi.yaml` |
| Error code | `ERR-<AREA>-<NNN>` | `ERR-OPR-001` | `contract/errors.yaml` |
| Screen | `SCR-<NAME>` | `SCR-QUEUE` | DOC-UX |
| UX task | `UXT-<NNN>` | `UXT-012` | DOC-UX |
| Configuration setting | `MARITES_<NAME>` | `MARITES_MASTER_KEY_FILE` | DOC-ARCH |
| Decision record | `DR-<NNN>` | `DR-004` | `decisions/` |
| Test case | `TC-<AREA>-<NNN>` | `TC-OPR-012` | DOC-VERIFY |

Provider codes: `RMQ` RabbitMQ, `ASB` Azure Service Bus, `GPS` Google Pub/Sub.

**Area codes**, shared by FR, NFR, ERR and TC IDs:

| Code | Area |
|---|---|
| `BRK` | Broker profiles and preflight |
| `QUE` | Queues and live metadata (Detect) |
| `MSG` | Viewing messages (Understand) |
| `OPR` | Peek, replay, discard, purge, publish (Act) |
| `AUD` | Audit records and operation records (Prove) |
| `CAP` | Capture and counting |
| `RPT` | Reporting |
| `STO` | Message archive |
| `IAM` | Identity and access |
| `AI` | Assistant and MCP |
| `CMN` | Cross-cutting behaviour |
| `SEC` | Security (NFR only) |
| `PERF` | Performance and capacity (NFR only) |
| `A11Y` | Accessibility (NFR only) |
| `OPS` | Installation and operation (NFR only) |
| `REL` | Reliability and data safety (NFR only) |

**CONV-010** — A new area code MUST be added to this table by a decision record before it is used.

**Old IDs.** The old spec's IDs (`ADR-…`, `DEC-…`, `FR-0nn`, `TC-0nn`, `ERR-…`) carry no meaning in this set. A decision record MAY name an old ID it replaces in its "Supersedes (old set)" line. **CONV-011** — An old ID MUST NOT appear anywhere else.

**How to reference.** Write the bare ID in plain text, for example "see FR-OPR-004". specgen checks that it resolves and turns it into a link in generated output. A doc can also write a Markdown link to the owner doc.

## 5. Status

### 5.1 Claim status

Every claim has exactly one of these statuses.

| Status | Meaning | Required evidence |
|---|---|---|
| `Proposed` | Written for review; not yet agreed | None |
| `Decided` | Agreed by the product owner | A source: the owner's approval of the doc in which it appears, or a DR |
| `Verified` | `Decided`, and shown to hold | `Verified-by:` naming one or more test cases whose latest recorded run passed (§10 check 4) |

**CONV-012** — Each doc's front matter MUST set a default status. Each requirement, parameter, decision record, test case and machine-readable row MUST state its own status, except that a test case listed as a table row in DOC-VERIFY takes that doc's default (DR-018). A rule with an ID (`CONV-…`, `SEC-…`, `INV-…`) and any other text takes the doc's default unless it states its own.

**CONV-013** — An item MUST NOT be `Verified` unless it names a test case with a recorded passing run.

**CONV-014** — The words *measured*, *tested*, *proven*, *confirmed* and *observed* MUST NOT describe behaviour of the product or of a broker, except in an item that is `Verified`.

### 5.2 Status of an open question

An open question is written in the *Open questions* section of the doc that owns the fact, with the IDs it touches. A decision record answers it and removes it from that section (CONV-026).

### 5.3 Lifecycle marker

`Retired` marks an item that no longer applies. It is not a claim status. A retired item keeps its ID, its last text, and a line `Retired by: DR-NNN · Replaced by: <ID or "none">`.

## 6. Normative keywords

**CONV-015** — The keywords `MUST`, `MUST NOT`, `SHOULD`, `SHOULD NOT` and `MAY` have the meanings in RFC 2119 and RFC 8174. They are normative only in upper case.

**CONV-016** — Normative keywords MUST appear only in requirement statements (DOC-REQ), in rules with an ID (such as `CONV-…`, `SEC-…`, `INV-…`) and in the conformance criteria of DOC-VERIFY. Elsewhere, text describes and links.

**CONV-017** — A requirement's priority MUST be the keyword its statement uses: `MUST` (required for its stage), `SHOULD` (required unless an OQ or DR records why not), or `MAY` (optional; the conformance suite does not require it).

**CONV-018** — Lower-case *must*, *should*, *shall* and *required* MUST NOT appear in DOC-REQ, because a reader cannot tell whether they are normative.

## 7. Templates

### 7.1 Doc

```markdown
---
id: DOC-<SLUG>
title: <Title>
version: <spec version>
status: Proposed | Decided
---

# <Title>

## Purpose
One to three sentences.

## Depends on
- DOC-… — what is used from it

## Facts owned here
- The kinds of fact this doc is the single source for.

## <Body sections>

## Open questions
Unknowns about this doc's facts, or "None open." A doc MUST NOT answer or assume an open question.

## Change log
| Version | Date | Change | Source (DR or approval) |
|---|---|---|---|
```

**CONV-019** — Every doc MUST begin, after the title, with the sections *Purpose*, *Depends on* and *Facts owned here*, in that order.

**CONV-020** — A doc MUST NOT refer to a doc that comes later in the numbered order, except by an ID that the later doc will define. Such forward references are listed by specgen until they resolve.

### 7.2 Requirement

```markdown
### FR-<AREA>-<NNN> — <short title>
Status: Proposed · Priority: MUST · Stage: S<n> · Goals: G-<n>[, G-<n>] · Source: <DR-NNN | approval>
Parameters: PRM-… (or "none")

<One sentence: The system MUST …>

- **FR-<AREA>-<NNN>.AC1** — Given <state>, When <action>, Then <observable result>.
- **FR-<AREA>-<NNN>.AC2** — …
```

An NFR uses the same template with `NFR-` in place of `FR-`.

**CONV-031** — Every requirement MUST have at least one acceptance criterion. Every acceptance criterion MUST be covered by at least one test case in DOC-VERIFY.

### 7.3 Parameter

```markdown
| PRM-<NAME> | <meaning> | <default> | <allowed range or hard maximum> | <unit> | Status |
```

### 7.4 Decision record

```markdown
---
id: DR-<NNN>
title: <decision in a few words>
status: Proposed | Decided
date: YYYY-MM-DD
---

## Context
## Decision
## Consequences
## Alternatives rejected
## Affects
IDs whose text depends on this decision.
## Supersedes (old set)
Old IDs this replaces, or "none".
```

### 7.5 (Removed)

The open-question row format was removed with the register (DR-022). The number is kept so that later section numbers do not change.

### 7.6 Test case (in DOC-VERIFY)

A case is written either in this form or as one row of a DOC-VERIFY table with the same information (ID, title, level, covers, environment, notes). A row takes the doc's default status (CONV-012, DR-018).

```markdown
### TC-<AREA>-<NNN> — <short title>
Status: Proposed · Level: backend-http | provider-integration | frontend-contract | frontend-e2e
Covers: <acceptance criterion IDs>
Environment: <reference compose profile>

- Given …
- When …
- Then … (pass condition, observable)
```

## 8. Writing rules

**CONV-021** — A requirement MUST say WHAT the product does. It MUST NOT name a component, library, framework, table, class or protocol mechanism unless that name is part of the observable interface (such as an HTTP status, an error code or an `operationId`).

**CONV-022** — Implementation choices MUST appear only in DOC-ARCH and decision records.

**CONV-023** — A domain term MUST be used exactly as DOC-GLOSSARY spells it. A synonym listed there as banned MUST NOT be used.

**CONV-024** — A number that limits behaviour (a cap, a timeout, a retention period) MUST be a parameter. Requirements and criteria MUST refer to it by `PRM-` ID and MUST NOT repeat its value.

**CONV-025** — An acceptance criterion MUST name a concrete starting state, one action, and an outcome that a test can observe (an API response, an error code, broker state, or a stored record). "Works correctly", "is fast" and "is user-friendly" are not outcomes.

**CONV-026** — Where the spec does not know an answer, it MUST say so in the *Open questions* section of the doc that owns the fact, and the answer MUST be decided by a decision record. It MUST NOT assume an answer silently.

**CONV-027** — Each item states one thing. If an acceptance criterion needs two unrelated outcomes, split it into two criteria.

## 9. Versioning and change

- **One version number** (semantic versioning) covers the whole spec. It equals `info.version` in `contract/openapi.yaml`. Each doc's front matter carries it.
- **A variant pins one spec version.** It does not copy any doc.

**CONV-028** — A `Decided` item MUST change only through a new decision record that names every ID it changes, together with a version bump.

| Bump | When |
|---|---|
| Major | A variant that conformed before must change to conform again |
| Minor | New items or optional behaviour; existing conforming variants still conform |
| Patch | Wording only, with no change in meaning. Needs no DR |

**CONV-029** — A `Proposed` item MAY be edited in place until it is `Decided`.

**CONV-030** — Every released version MUST be tagged in the spec repository, and its `generated/` output MUST be committed with it.

## 10. specgen checks

`tools/specgen.py` builds `generated/` and fails CI when a check fails. Each check enforces the rule named.

| # | Check | Enforces |
|---|---|---|
| 1 | Every ID is defined once, and every reference resolves (or is a listed forward reference) | CONV-007, CONV-020 |
| 2 | Every requirement has at least one acceptance criterion; every criterion is covered by at least one test case | CONV-031 |
| 3 | Normative keywords are upper case and appear only where CONV-016 allows | CONV-015, CONV-016, CONV-017, CONV-018 |
| 4 | `Verified` items name a test case whose latest recorded run passed | CONV-013 |
| 5 | Banned synonyms from DOC-GLOSSARY do not appear | CONV-023 |
| 6 | No hand-written counts or ranges of IDs in prose | CONV-005 |
| 7 | Generated fragments match their source files | CONV-004 |
| 8 | Each doc starts with Purpose, Depends on and Facts owned here | CONV-019 |
| 9 | Removed with the open-questions register | DR-022 |
| 10 | Old-set IDs appear only in "Supersedes (old set)" lines | CONV-011 |
| 11 | Evidence words appear only in `Verified` items | CONV-014 |
| 12 | Every requirement names at least one goal, and every goal is served by at least one requirement | DR-001 |
| 13 | Every UX task names at least one screen and one requirement, and is covered by at least one frontend end-to-end test case | DR-011 |
| 14 | Every requirement, security control, UX task and test case belongs to exactly one milestone | DR-019 |

**Contract check.** Besides specgen, the spec repository's CI compares `contract/openapi.yaml` with the one at the previous spec release tag. A breaking change fails the build unless the change log of DOC-API names the DR that allows it. The current tool is oasdiff; changing the tool needs no DR. This runs in the spec repository only and is not a conformance case (DR-020).

Outputs: `README.md` (reading order and doc map, built from each doc's front matter and *Facts owned here*), `generated/traceability.md` (requirement → design → test case), `generated/id-registry.json`, `generated/milestones/` (one file per milestone, DR-019).

## Open questions

None open.

## Change log

| Version | Date | Change | Source |
|---|---|---|---|
| 0.1.0 | 2026-11-16 | First version, from the approved Phase 3 plan | Approved by the PO, 2026-11-16 |
| 0.1.0 | 2026-11-16 | Goal IDs, the `Goals:` field and check 12 added (unreleased, no bump) | DR-001 |
| 0.1.0 | 2026-11-16 | UX task IDs and check 13 added (unreleased, no bump) | DR-011 |
| 0.1.0 | 2026-11-16 | `conformance/` added to the layout (unreleased, no bump) | DR-014 |
| 0.1.0 | 2026-12-12 | Patch: example screen ID is SCR-QUEUE; two non-rule keywords made descriptive; an ID range written out (wording only, found by `tools/specgen.py`) | Patch, no DR needed |
| 0.1.0 | 2026-12-12 | Patch: open-questions section brought up to date (wording only, Phase 5 review) | Patch, no DR needed |
| 0.1.0 | 2026-12-12 | CONV-012 and §7.6 allow test cases as table rows (unreleased, no bump) | DR-018 |
| 0.1.0 | 2026-12-12 | `DEVELOPER.md`, `delivery/milestones.yaml` and check 14 added (unreleased, no bump) | DR-019 |
| 0.1.0 | 2026-12-13 | §10 contract check in the spec repository's CI (unreleased, no bump) | DR-020 |
| 0.1.0 | 2026-12-13 | `design/` added to the layout (unreleased, no bump) | DR-021 |
| 0.1.0 | 2026-12-13 | Open-questions register and `OQ-` IDs removed; CONV-026 reworded; §7.5 and check 9 removed (unreleased, no bump) | DR-022 |
| 0.1.0 | 2026-12-13 | Patch: *spec* and CONV-006 no longer name local folders; the local-notes row removed from the layout (wording only) | Patch, no DR needed |
| 0.1.0 | 2026-12-13 | Patch: `CODER.md` renamed `DEVELOPER.md`; §5.2 and the doc template describe open questions without the retired register (wording only) | Patch, no DR needed |
| 0.1.0 | 2026-12-13 | *variant* is one frontend paired with one backend in one repository (unreleased, no bump) | DR-023 |
| 0.2.0 | 2026-12-19 | §2 the `variants/` row removed; *variant* keeps its documents in its own repository | DR-025 |
| 0.4.0 | 2026-12-19 | §2: `conformance/run.py` and `conformance/seed/` added to the layout | DR-027 |
