---
id: DOC-PROVIDERS
title: Providers
version: 0.11.0
status: Decided
---

# Providers

## Purpose

How each provider maps onto the domain: what Marites can do with it, how it counts, which broker permissions each feature needs, and the provider-specific shapes the rest of the spec refers to. A requirement says "where `model/providers.yaml` allows"; this is where that is decided.

## Depends on

- DOC-CONV — PCAP and PERM IDs (§4); mechanism terms are allowed here (DOC-GLOSSARY §10)
- DOC-GLOSSARY — terms
- DOC-PRODUCT — provider order (S1, S6, S7); non-goals NG-001, NG-002, NG-008
- DOC-REQ — the features and requirements these rows qualify
- DOC-DOMAIN — queue identity (§3), observed queue state (§5), reconciliation (§4), counting model (§7)

## Facts owned here

Everything in `model/providers.yaml`:
- the providers, their codes and stages;
- the features that can be on, degraded or not supported per broker profile;
- the dead-letter reasons and each provider's mapping to them;
- each provider's connection fields, kinds of secret, queue coordinates (with canonical form), destinations and provider message identifiers;
- the dead-letter queue rule and the "no dead-letter routing" rule per provider;
- the queue settings in the queue identity hash;
- which live metadata each provider reports;
- provider limits;
- **return safety**: which queues may have messages returned to them;
- the **capability matrix** (`PCAP-…`): support, conditions, the mechanism used, and what shows an effect after a restart;
- the **count sources** and exactness per provider and per count;
- the **permission table** (`PERM-…`): one preflight check per row, and the features each row degrades.

This prose doc owns nothing beyond explaining how to read the file.

---

## 1. How to read `model/providers.yaml`

| Section | Read it as |
|---|---|
| `capabilities` | One row per provider and feature. `support: conditional` means the feature works only where `condition` holds. Elsewhere the request is refused with `ERR-CAP-001` (FR-CMN-001). `needsReturn` says when the mechanism returns messages to the queue; with `returnSafety` it decides FR-OPR-011 |
| `mechanism` | How a variant performs the feature. These are binding, so that every variant has the same broker-side effect. Anything beyond them (libraries, threads, batching) is a variant's choice, guided by DOC-ARCH |
| `reconcile` | What a variant may treat as proof of an effect when it reconciles after a restart (DOC-DOMAIN §4). Absence of proof is `unresolved` |
| `counts` | The source and exactness of each count. `acceptedError` names the error the PO accepts, or the test case whose first recorded run sets it. The PO sets that value from the run, by a decision record |
| `permissions` | The permission table. Each row is one preflight check (FR-BRK-003). A failed row degrades exactly the features it lists (FR-BRK-004) |

## 2. Where providers differ most

Pointers only. The values are in the file.

| Topic | Compare |
|---|---|
| Peek | `PCAP-RMQ-peek`, `PCAP-ASB-peek`, `PCAP-GPS-peek`, and `returnSafety` |
| Capture of each kind of queue | `PCAP-*-capture` |
| Whether "not routed" can be reported | the `notes` of `PCAP-*-replay` and `PCAP-*-publish` |
| Where a replay goes | the `destination` of `PCAP-*-replay` |
| Exact and approximate counts | `counts` |

## 3. Measurements this file depends on

These rows are `Decided` on current knowledge, not `Verified`. Each becomes `Verified` only when its case in DOC-VERIFY passes. A measurement that contradicts a row changes it by a DR.

| Row or value | What must be measured |
|---|---|
| `returnSafety.rabbitmq` (quorum queues) | Whether reading and returning a message on a quorum queue counts towards its delivery limit and drops or dead-letters it, on RabbitMQ 3.13 and 4.x, with the dead-letter exchange set by argument and by policy |
| Every `acceptedError` | The real error of each approximate count against a known number of messages |
| PCAP-ASB-*, PCAP-GPS-* | That the Service Bus and Pub/Sub emulators behave like the real services for each row used in the conformance suite (TC-CMN-901; DOC-VERIFY §2, *Known risks*) |

## Open questions

None open.

Decision records approved with this doc: DR-003, DR-004, DR-005, DR-006, DR-007.

## Change log

| Version | Date | Change | Source |
|---|---|---|---|
| 0.1.0 | 2026-11-16 | First version, with DR-003 to DR-006 applied | Approved by the PO, 2026-11-16 |
| 0.1.0 | 2026-11-16 | Discard and purge rows made conditional on return safety (unreleased, no bump) | DR-007 |
| 0.1.0 | 2026-12-13 | `acceptedError` names the measuring case; open-questions references removed (unreleased, no bump) | DR-022 |
