---
id: DR-022
title: Retire the open-questions register
status: Decided
date: 2026-12-13
---

## Context

`open-questions.md` (DOC-OQ) collected the unknowns found while the spec was written. Of its 25 entries, 22 are answered, and each answer already lives in a doc, a model file or a decision record. The 3 still open are not questions for the PO to answer on paper: two can only be settled by test runs against real brokers, and one is already decided for v1. The PO wants the published spec to hold decisions only, not the record of how they were gathered (PO decision, 2026-12-13).

CONV-026 and DOC-CONV §7.5 make the register part of the spec, and `tools/specgen.py` checks it (check 9) and lists open entries on the milestone pages, so it cannot simply be deleted.

## Decision

1. Remove `open-questions.md` and the `OQ-` ID type: the layout row in DOC-CONV §2, the ID row in §3 and the row format in §7.5.
2. Replace CONV-026:

   > **CONV-026** — Where the spec does not know an answer, it MUST say so in the *Open questions* section of the doc that owns the fact, and the answer MUST be decided by a decision record. It MUST NOT assume an answer silently.

   Each doc keeps its *Open questions* section. It reads "None open." unless an unknown is found later.
3. Each reference to an answered entry is replaced by the item that holds its answer, from the table below. A sentence that only says an entry was answered is removed.
4. The three open entries move:
   - **OQ-003, accepted count error.** Each `acceptedError: "OQ-003"` in `model/providers.yaml` becomes the case that measures it: `"set from TC-CAP-901"` (RabbitMQ), `"set from TC-CAP-902"` (Service Bus) or `"set from TC-CAP-903"` (Pub/Sub). DOC-PROVIDERS §3 says the PO sets each value from the first recorded run of that case, by a decision record. The cases are already in M4, M8 and M9.
   - **OQ-004, emulator fidelity.** A *Known risks* list in DOC-VERIFY §2 states the risk, with TC-CMN-901 as the case that detects it.
   - **OQ-013, resolving an unresolved outcome later.** A new non-goal in DOC-PRODUCT:

     | ID | Status | Non-goal |
     |---|---|---|
     | NG-014 | Decided | Recording later what a user found on the broker for a message whose outcome is `unresolved`. An unresolved outcome is final (DR-022) |

5. `tools/specgen.py` drops check 9, the `OQ-` owner and the milestone section *Open questions that touch this milestone*; the README link to the register is removed. `generated/` is rebuilt.

### Where each answered entry now lives

| Entry | Answer held by |
|---|---|
| OQ-001 | `model/roles.yaml` |
| OQ-002 | DOC-REQ §1 |
| OQ-005 | DOC-REQ §1 |
| OQ-006 | DOC-DOMAIN §6 |
| OQ-007 | `tools/specgen.py` |
| OQ-008 | DR-008 |
| OQ-009 | DR-013 |
| OQ-010 | DOC-PRODUCT §3 |
| OQ-011 | FR-MSG-001, FR-OPR-009, FR-OPR-010, FR-OPR-011 |
| OQ-012 | FR-IAM-006.AC2; DOC-VERIFY §2 |
| OQ-014 | DR-006 |
| OQ-015 | DR-004 |
| OQ-016 | DR-003 |
| OQ-017 | DR-005 |
| OQ-018 | DR-007 |
| OQ-019 | `model/roles.yaml`; SEC-007 |
| OQ-020 | DR-010 |
| OQ-021 | DR-010 |
| OQ-022 | DR-009 |
| OQ-023 | DR-015 |
| OQ-024 | DOC-VERIFY §2 |
| OQ-025 | DR-017 |

Decision records DR-001 to DR-021 keep their text, including the OQ IDs in their *Context*: they record what was asked at the time, and this table resolves those IDs.

## Consequences

- The published spec holds decisions only. Nothing in it points at a register.
- A later unknown is written where it belongs and closed by a decision record, the same way every other change is made.
- The accepted count errors stay unset until the measurement cases run; the spec says which case sets each one.

## Alternatives rejected

- **Keep the register.** It reads as requirements-gathering notes, and 22 of its 25 entries only point elsewhere.
- **Delete the file and leave the IDs.** Over a hundred references would point at nothing and specgen would fail.
- **Keep the register outside the published repository.** The spec would still cite IDs a reader cannot look up.

## Affects

DOC-CONV §2, §3, §7.5, CONV-026, *Open questions*; DOC-GLOSSARY, DOC-PRODUCT (NG-014), DOC-REQ, DOC-DOMAIN, DOC-PROVIDERS, DOC-SECURITY, DOC-API, DOC-UX, DOC-ARCH, DOC-VERIFY (*Known risks*): references and *Open questions* sections; `model/providers.yaml`; `model/roles.yaml`; `variants/react-csharp.md`; `tools/specgen.py`; `tools/specgen_enums.py`; DOC-OQ (removed); `generated/`.

## Supersedes (old set)

None.
