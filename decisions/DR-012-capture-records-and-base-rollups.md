---
id: DR-012
title: Capture keeps a dedupe ledger and counter samples; base rollups are built by increments
status: Decided
date: 2026-11-16
---

## Context

DOC-ARCH designs capture so that counts stay exact across restarts and redeliveries (FR-CAP-004, FR-CAP-009) at PRM-CAPTURE-RATE. Two things the design needs are not in DOC-DOMAIN, which is `Decided` (CONV-028):

1. **Stored records.** Capture must remember which messages it has already counted (a redelivered shadow copy, or a Pub/Sub duplicate, must not be counted twice), and it must keep the broker counter readings that broker-reported counts are differences of (DOC-DOMAIN §7.3).
2. **How base rollups are written.** DOC-DOMAIN §7.4 and INV-009 say a rollup is "replaced, never incremented" and can be "recomputed from its sources". At PRM-CAPTURE-RATE, keeping every observed event as a source would store hundreds of millions of rows per day. The smallest-granularity rollup therefore has to be built by adding each event as it is observed.

## Decision

1. Add two entities to DOC-DOMAIN §1 and `model/data/entities.schema.json`:

| Entity | Store | Written as | What it is |
|---|---|---|---|
| ENT-CaptureLedgerEntry | Marites database | insert-only | One observed event (a message entering a captured queue, or one dead-lettering), keyed by queue id and the provider message identifier, kept for PRM-CAPTURE-LEDGER-WINDOW so that a repeat is recognised |
| ENT-CounterSample | Marites database | insert-only | One reading of one broker counter for one queue, with its time |

2. Add two parameters to DOC-REQ §1:

| ID | Meaning | Default | Range or hard maximum | Unit | Admin-settable | Status | Source |
|---|---|---|---|---|---|---|---|
| PRM-CAPTURE-LEDGER-WINDOW | How long capture remembers an observed event to recognise a repeat | 24 | 1–168 | hours | no | Decided | DR-012 |
| PRM-COUNTER-SAMPLE-INTERVAL | How often broker counters are read for each captured queue | 60 | 15–300 | seconds | no | Decided | DR-012 |

3. Replace the last bullet of DOC-DOMAIN §7.4 and the text of INV-009 with:

> - Rollups at the **smallest stored granularity** are built by adding each observed event, in the same transaction that stores its ENT-CaptureLedgerEntry, so an event is added at most once. Broker-reported terms of a smallest-granularity rollup are replaced from ENT-CounterSample differences.
> - Every **coarser** rollup is recomputed from the smaller rollups it contains and replaces the stored one; it is never incremented.

> **INV-009** — A rollup at any granularity coarser than the smallest MUST equal the sum of the rollups of the smaller periods it contains. An observed event MUST be added to the smallest-granularity rollup at most once, in the same transaction as its ENT-CaptureLedgerEntry.

4. Retention (DOC-DOMAIN §9): ENT-CaptureLedgerEntry older than PRM-CAPTURE-LEDGER-WINDOW, and ENT-CounterSample older than the smallest granularity's retention, are deleted.

## Consequences

- A repeat that arrives after PRM-CAPTURE-LEDGER-WINDOW would be counted again. The window must exceed the longest time a shadow copy can wait (its TTL in DOC-ARCH). The ledger is the one place where exactness has a stated time bound.
- Recomputing a smallest-granularity rollup from scratch is not possible once the ledger window has passed. A defect in the increment path cannot be repaired for older periods; INV-008 and the conformance cases are the guard.

## Alternatives rejected

- **Keep every observed event.** Exact and recomputable, but storage grows with traffic, not with time.
- **Count in memory and write the totals out periodically.** A crash loses the counts not yet written, which FR-CAP-009 forbids.

## Affects

DOC-DOMAIN §1, §7.4, §9, INV-009; `model/data/entities.schema.json`; DOC-REQ §1; FR-CAP-004; FR-CAP-009; DOC-ARCH §6.

## Supersedes (old set)

none
