---
id: DR-037
title: Listing queues across several brokers, the revision of a queue without a setting, and how TC-BRK-005 makes a broker unreachable
status: Decided
date: 2026-12-20
---

Decided by the PO on 2026-12-20. Applied in 0.14.0.

## Context

M2.5 builds FR-QUE-001 to 005 and FR-BRK-005. Five things are not yet decided:

- **An unreachable broker in a list of all queues.** `listQueues` without `brokerId` reads every broker. DOC-UX §3 says an unreachable broker's queues are left out and a notice names the broker (FR-BRK-005). `QueuePage` has no field that says which brokers were left out, so the screen cannot name them.
- **Finding a queue by id.** A queue id is a hash (DOC-DATA §3), so it does not say which broker holds the queue. When the queue has no setting and one broker cannot be reached, Marites cannot tell "not found" from "on the broker it cannot reach".
- **The revision of a queue without a setting.** `setDeadLetterOverride` requires `If-Match` (DOC-API §5). The revision lives in ENT-QueueSetting, which exists only once a queue has an override, capture or archiving. No revision is defined for the first change.
- **`displayName`, `search` and the order of the list.** `Queue.displayName` is required, and `listQueues` has a `search` parameter. Neither is defined. The order matters for paging (DOC-API §6).
- **TC-BRK-005 is marked `core, faults`.** The `faults` profile arrives in M3 (DR-034). Stopping a broker's container makes it unreachable without the fault proxy.

## Decision

1. **`QueuePage` gains `unavailableBrokers`**: one entry for each broker profile whose queues were left out, each with `brokerId` and `code`.
   - The code is `ERR-BRK-002` for a broker that cannot be reached, `ERR-BRK-004` for rejected credentials, or `ERR-BRK-005` for a profile in `credentials_required`.
   - The list holds the queues of every other broker, and answers `200`.
   - With `brokerId`, a broker that cannot be read answers its own error instead, as FR-BRK-005.AC1 says.
2. **`getQueue` looks for the queue** on the broker its setting names, if it has one. Otherwise it looks on every broker.
   - If no broker holds the queue and one or more could not be read, the answer is `ERR-BRK-002`.
   - If every broker was read, the answer is `ERR-CMN-002`.
3. **A queue without a setting has revision `0`.** `getQueue` returns the `ETag` `"0"`, and `Queue.revision` stays absent.
   - The first change is sent with `If-Match: "0"` and creates the setting at revision 1.
   - Clearing the last override, capture or archiving removes the setting, as ENT-QueueSetting says, so the queue is back to `0`.
4. **`displayName` is the queue's name.** `model/providers.yaml` states it for each provider (RabbitMQ: `queue`).
   - `search` keeps the queues whose `displayName` contains the text, ignoring case.
   - The list is ordered by broker profile name, then `displayName`, then queue id. A cursor names the last item of the page.
   - A queue created or deleted during a traversal may or may not appear in it. Every other queue appears exactly once.
5. **TC-BRK-005 runs in `core`.** The suite stops one RabbitMQ container and starts it again afterwards. Its profiles become `core`.

## Consequences

- The queue screen can show the partial state of DOC-UX §3 from one request.
- A client always has a revision to send, including for a queue Marites has never changed.
- Removing the last setting brings a queue back to revision `0`. A client that read revision `0` before a setting was made and then cleared succeeds, because the queue is as it read it.
- TC-BRK-005 needs no fault proxy. Stopping a container is a harder failure than the proxy's: it refuses connections rather than delaying them.

## Alternatives rejected

- **Fail the whole list when one broker cannot be read.** One broken broker would hide every other broker's queues, which FR-BRK-005 forbids.
- **Leave unreadable brokers out without saying so.** The screen could not tell an empty broker from an unreachable one.
- **Put the broker profile id in the queue id.** It changes DOC-DATA §3, and every queue id would change.
- **Make `revision` always present, with a minimum of `0`.** It changes `Queue` and ENT-QueueSetting for what the `ETag` already carries.
- **Keep TC-BRK-005 for M3 with the fault proxy.** M2's goal is several brokers at once, and the case needs nothing the proxy adds.

## Affects

- `contract/openapi.yaml`: `QueuePage.unavailableBrokers`.
- `07-api.md` §5: a resource that is created by its first change has revision `0`.
- `04-domain-and-data.md` ENT-QueueSetting and §3: revision `0` without a setting.
- `model/providers.yaml`: `displayName` for each provider.
- `10-verification.md`: TC-BRK-005's profiles become `core`.
- `09-architecture.md` §3: `listQueues` reads each broker on its own and collects the failures.

Version bump: minor (0.14.0).

## Supersedes (old set)

Nothing.
