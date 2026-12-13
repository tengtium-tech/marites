---
id: DR-003
title: Report the unaccounted count when expired-or-dropped is unavailable
status: Decided
date: 2026-11-16
---

## Context

DOC-DOMAIN §7.2 says that when any term of the unaccounted formula is `unavailable`, the unaccounted count is `unavailable` too. `model/providers.yaml` shows that no provider reports the expired-or-dropped count. Under the current rule, the unaccounted count could therefore never be reported, which defeats the PO's decision that unaccounted messages are always shown, never hidden.

DOC-DOMAIN is `Decided`, so the rule changes only by a decision record (CONV-028).

## Decision

Replace the second bullet of DOC-DOMAIN §7.2 with:

> - When the expired-or-dropped count is `unavailable` and every other term is available, the unaccounted count is computed with expired-or-dropped as zero, and is marked **"includes expired-or-dropped"**. When any other term is `unavailable`, the unaccounted count is `unavailable`.

Add `includesExpiredOrDropped` (boolean) to the `Count` definition in `model/data/entities.schema.json`, used only on the unaccounted count.

## Consequences

- The unaccounted count is reported for every provider.
- A Viewer sees that the figure may include expired or dropped messages, and is not told they are an error.
- On RabbitMQ, a queue with a dead-letter exchange reports expired messages in its dead-lettered count anyway, so the label matters only for queues without one.
- FR-CAP-003.AC1 cannot pass as written, because it expects an expired-or-dropped count of 50 that no provider reports. This DR also replaces it with: *Given a captured RabbitMQ queue in one period, When 1 000 messages are published, 700 acknowledged by a consumer and 100 dead-lettered, Then the counts are in 1 000, out 700, dead-lettered 100, depth change 200, and unaccounted 0 marked "includes expired-or-dropped".*

## Alternatives rejected

- **Keep the rule.** The unaccounted count would never appear.
- **Work out expired messages from depth and age.** It cannot be checked, and would present a guess as a count.

## Affects

DOC-DOMAIN §7.2; `model/data/entities.schema.json` (`Count`); FR-CAP-003; INV-008.

## Supersedes (old set)

none
