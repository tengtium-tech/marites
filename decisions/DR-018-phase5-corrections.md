---
id: DR-018
title: Corrections from the Phase 5 cross-doc review
status: Decided
date: 2026-12-12
---

## Context

The Phase 5 review read every doc against every other and found nine places where two `Decided` items disagree, or where a `Decided` item leaves a required step unstated. Each change below alters meaning, so it needs a DR (CONV-028). The spec is unreleased, so the version stays 0.1.0, as with DR-012 to DR-017.

## Decision

1. **Return-unsafe queues refuse only operations that return messages.** FR-OPR-011's statement becomes:

   > The system MUST refuse peek, discard, replay and purge on a queue where `model/providers.yaml` marks returning a message as unsafe, whenever that operation's capability row says it returns messages to the queue (`needsReturn`).

   Service Bus peek, which returns nothing, stays allowed.
2. **Refusals are audited.** FR-AUD-001's list of audited actions gains "a request refused because the role or channel lacks the access capability". This matches FR-IAM-003.AC2 and DOC-SECURITY §1.
3. **Captured counts recognise repeats by the ledger key.** The first row of the source table in DOC-DOMAIN §7.1 becomes: "Marites sees each message or event itself, through capture, and counts it once, recognising a repeat by its capture ledger key (DR-012)". DR-012 changed §7.4 but missed this row.
4. **The last Admin mapping is protected, not required on day one.** INV-011 becomes:

   > **INV-011** — Once an ENT-IdentityMapping with the role Admin exists, the last one MUST NOT be removed or given another role.

   A fresh installation has no mapping until the break-glass admin creates one.
5. **Archiving paused for size is an archiving state.** FR-STO-004.AC2 ends: "Then they are counted, not archived, and the archiving state of their queues is `paused_full`."
6. **Publish confirms by destination.** The typed confirmation of a publish is the destination name. The glossary row *typed confirmation* and FR-OPR-002 say so. FR-OPR-015 and INV-007 are about queues, and do not apply to a publish.
7. **`migrate` performs master-key rotation.** When MARITES_MASTER_KEY_PREVIOUS is set, `migrate` re-encrypts every stored secret under MARITES_MASTER_KEY before it exits (SEC-012). DOC-ARCH §1 and §8 say so. "Runs the rotation" in NFR-SEC-003.AC1 means running `migrate` with both keys supplied.
8. **RabbitMQ's in count names its one approximate case.** The note of `counts.rabbitmq.in` in `model/providers.yaml` adds: "A minute with two identical redelivered copies that carry no message id is marked approximate (DOC-ARCH §5.2)."
9. **Test cases may be table rows.** CONV-012 lets a test case listed as a table row in DOC-VERIFY take that doc's default status, and DOC-CONV §7.6 says such rows are allowed.

## Consequences

- No conformance case changes its expected result, except that a Service Bus peek on an active queue is expected to succeed (TC-MSG-001 at `provider-integration`), and each refused request now has one audit record (TC-AUD-001, TC-IAM-003).
- The variant implements rotation inside `migrate`.

## Alternatives rejected

- **B2: stop auditing refusals.** Refusals are what an investigator looks for first.
- **B4: seed an Admin mapping at install.** It would need an identity before anyone has signed in. The break-glass admin already covers the bootstrap.
- **B7: an API operation for rotation.** The previous key would have to reach the API process. `migrate` already runs once, before `api` and `worker`.

## Affects

FR-OPR-011; FR-AUD-001; DOC-DOMAIN §7.1; INV-011; FR-STO-004.AC2; *typed confirmation* (DOC-GLOSSARY); FR-OPR-002; DOC-ARCH §1, §8; NFR-SEC-003; `model/providers.yaml` `counts.rabbitmq.in`; CONV-012; DOC-CONV §7.6.

## Supersedes (old set)

none
