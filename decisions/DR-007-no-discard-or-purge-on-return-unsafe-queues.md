---
id: DR-007
title: Refuse discard and purge on queues where returning a message is unsafe, until measured
status: Decided
date: 2026-11-16
---

## Context

Discard and purge read a message, hold it, then remove it. If the hold fails after the read, the message must be given back to the queue. On a return-unsafe queue that may count towards the delivery limit and drop the message silently (OQ-018). DR-004 already refuses replay on such queues for the same reason.

## Decision

1. Peek, discard, replay and purge are all refused with `ERR-CAP-001` on every queue that `returnSafety` in `model/providers.yaml` marks as unsafe, until a measurement case in DOC-VERIFY passes and a later DR changes `returnSafety`.
2. The statement of FR-OPR-011 becomes:

> The system MUST refuse peek, discard, replay and purge on a queue where `model/providers.yaml` marks returning a message as unsafe.

3. FR-OPR-011.AC1 is replaced, and AC3 is added:

> - **FR-OPR-011.AC1** — Given a RabbitMQ quorum queue on which the provider row marks returning a message as unsafe, When Support requests a discard of any selection, including the head of the queue, Then the response is `ERR-CAP-001` and the queue is unchanged.
> - **FR-OPR-011.AC3** — Given the same queue, When an Admin requests a purge run, Then the response is `ERR-CAP-001` and the queue is unchanged.

4. In `model/providers.yaml`, PCAP-RMQ-discard, PCAP-RMQ-purge, PCAP-ASB-discard, PCAP-ASB-purge, PCAP-GPS-discard and PCAP-GPS-purge become `support: conditional`, with the condition "The queue is return-safe (DR-007)".

## Consequences

- On return-unsafe queues, v1 offers metadata, capture, counting and publish only, until measurement.
- Service Bus dead-letter subqueues stay fully usable. Purging an active Service Bus queue or subscription is not possible in v1.
- On Pub/Sub, discard and purge work on subscriptions without a dead-letter policy, which includes typical dead-letter subscriptions.
- No path in v1 can give a message back to a return-unsafe queue.

## Alternatives rejected

- **Allow, accepting one return on a failed hold.** It allows a silent loss, which the PO ruled out.
- **Allow purge only.** A failed hold during a purge has the same effect as during a discard.

## Affects

FR-OPR-011; PCAP-RMQ-discard; PCAP-RMQ-purge; PCAP-ASB-discard; PCAP-ASB-purge; PCAP-GPS-discard; PCAP-GPS-purge.

## Supersedes (old set)

none
