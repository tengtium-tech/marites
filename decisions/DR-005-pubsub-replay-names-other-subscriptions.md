---
id: DR-005
title: A Pub/Sub replay's dry run names every subscription that will receive the message
status: Decided
date: 2026-11-16
---

## Context

A Pub/Sub replay publishes to the original topic (PCAP-GPS-replay), so every subscription of that topic receives the message again, not only the one where it failed (OQ-017).

## Decision

Pub/Sub replay to the original topic is allowed. Its dry run names every subscription of the destination topic, so the human sees who will receive the message before typing the confirmation. Add to FR-OPR-001:

- **FR-OPR-001.AC3** — Given a Pub/Sub dead-letter queue whose original topic has three subscriptions, When Support dry-runs a replay of one message, Then the response names all three subscriptions as receivers of the replayed message.

## Consequences

- The dry-run response carries a list of receiving queues where the provider can list them. Its shape is owned by `contract/openapi.yaml`.
- The confirmation dialog shows that list (DOC-UX).

## Alternatives rejected

- **Allow Pub/Sub replay only to topics with one subscription.** Most topics that matter have several; the feature would rarely be usable.

## Affects

FR-OPR-001; PCAP-GPS-replay; DOC-UX (confirmation dialog); `contract/openapi.yaml` (dry-run response).

## Supersedes (old set)

none
