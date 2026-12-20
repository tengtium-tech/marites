---
id: DR-035
title: FR-BRK-004 and FR-CMN-001 are built and checked in M3, with the operations they refuse
status: Decided
date: 2026-12-20
---

Decided by the PO on 2026-12-20.

## Context

Milestone M2 owns FR-BRK-004 (degraded features) and FR-CMN-001 (features follow the provider capability matrix), with their cases TC-BRK-004 and TC-CMN-001, through its areas BRK and CMN. Both requirements are about refusing an operation on a queue:

- FR-BRK-004.AC1 requests a replay on a profile whose replay is degraded and expects `ERR-BRK-001`, then a peek on the same queue that succeeds.
- FR-CMN-001.AC1 requests an operation that the provider's capability row does not support. For RabbitMQ, every feature of the matrix is supported or conditional, so the case can only use a conditional feature whose condition fails, such as a peek on a queue that is not return-safe (DOC-VERIFY §4).

Peek, discard, replay and purge are built in M3. Until then they answer `ERR-CMN-002` to an allowed caller (DR-028 point 7), so neither case can pass in M2. M2 still builds preflight (FR-BRK-003) and reports each feature's state to clients (FR-CMN-002).

## Decision

1. **FR-BRK-004 and FR-CMN-001 move from M2 to M3**, as explicit requirements of M3, with their cases TC-BRK-004 and TC-CMN-001. M3 builds the operations, and the refusal of a degraded or unsupported feature with them.
2. **M2 still reports degraded and unsupported features.** FR-CMN-002 stays in M2: `getBrokerFeatures` and `getCapabilities` report each feature as available, degraded with its failing preflight check, or not supported, from M2 on. M3 makes the operations obey what they report.

## Consequences

- M2's recorded run can pass every case it owns; the cases that need a peek or a replay run in M3, where both exist.
- From M2 to M3, a client is told a feature is degraded, but the operation itself is not built yet, so nothing can act on it wrongly.
- M3 grows by two requirements and two cases.

## Alternatives rejected

- **Keep them in M2 and accept `not_run` until M3.** M2's "Done when" asks for `pass` on every case it owns; the milestone could not close.
- **Build the refusal in M2 before the operation.** A degraded replay would answer `ERR-BRK-001`, but AC1's peek still cannot succeed, so the case still fails, and the refusal would be built apart from the operation it guards.

## Affects

`delivery/milestones.yaml` (M3 gains FR-BRK-004, FR-CMN-001, TC-BRK-004 and TC-CMN-001). Version bump: minor (0.12.0).

## Supersedes (old set)

none
