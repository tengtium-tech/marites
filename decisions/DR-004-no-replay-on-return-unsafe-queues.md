---
id: DR-004
title: Refuse replay on queues where returning a message is unsafe, until measured
status: Decided
date: 2026-11-16
---

## Context

A replay whose send fails must give the source message back to its dead-letter queue. On a queue that `model/providers.yaml` marks as return-unsafe (for example a RabbitMQ quorum queue), giving it back may count towards the delivery limit and drop or dead-letter the message. FR-OPR-011.AC2 allowed a head-of-queue replay on such queues on the assumption that nothing is given back, which is false when a send fails (OQ-015).

## Decision

1. Replay is refused with `ERR-CAP-001` on every queue that `returnSafety` marks as unsafe, until the quorum measurement case in DOC-VERIFY passes and a later DR changes `returnSafety`. This is the same rule that already applies to peek.
2. FR-OPR-011.AC2 is replaced by:
   - **FR-OPR-011.AC2** — Given a RabbitMQ quorum queue on which the provider row marks returning a message as unsafe, When Support requests a replay of any selection, including the first *n* messages, Then the response is `ERR-CAP-001` and the queue is unchanged.
3. In `model/providers.yaml`, the `condition` of PCAP-RMQ-replay and PCAP-GPS-replay becomes "The dead-letter queue is return-safe". PCAP-ASB-replay is unaffected, because dead-letter subqueues are return-safe.

## Consequences

- On RabbitMQ quorum dead-letter queues, v1 offers metadata, capture and counting, but no replay, until measurement.
- Discard and purge have the same exposure when a hold fails after the message was read. That is raised separately as OQ-018 and not decided here.

## Alternatives rejected

- **Give it back and warn in the dry run.** A warning does not stop a silent loss.
- **Keep the source unacknowledged until a user decides.** It adds a waiting state, and a lost connection gives the message back anyway.

## Affects

FR-OPR-011; PCAP-RMQ-replay; PCAP-GPS-replay.

## Supersedes (old set)

none
