---
id: DR-026
title: Operation records carry their trace id, and migrate needs the maintenance connection
status: Decided
date: 2026-12-19
---

## Context

Building the Marites database for the first variant showed two places where the spec disagrees with itself:

- DOC-ARCH §9.3 says an ENT-OperationRecord stores the trace id of the request that created it, but `OperationRecord` in `model/data/entities.schema.json` has no field for it, and the API does not return it.
- DOC-ARCH §8 requires MARITES_DATABASE_MAINTENANCE_URL for `worker` only. DOC-ARCH §7.1 has `migrate` create the grants and triggers of SEC-014 and SEC-015, and those name the maintenance account.

## Decision

Both were decided by the PO on 2026-12-19.

1. `OperationRecord` gains the required field `traceId`: 32 lowercase hexadecimal characters.
2. `Operation` in `contract/openapi.yaml` gains the required field `correlationId`, with the same value. FR-AUD-005 returns it, a new criterion checks it, and SCR-OPERATION shows it:

   > **FR-AUD-005.AC3** — Given a recorded operation started by a request, When its operation record is read, Then its correlation id equals the `Correlation-Id` header of the response to that request.

3. MARITES_DATABASE_MAINTENANCE_URL is required for `worker` and for `migrate`.

## Consequences

- An Admin who looks at an old operation can find its log lines.
- `migrate` receives the password of the maintenance account, although it uses only the account's name.
- The API changes before any variant serves operations, so no conforming variant is affected.

## Alternatives rejected

- **Store the trace id without returning it.** Finding the logs of an operation would need a query on the Marites database.
- **Do not store it.** After a worker restart, an operation could not be linked to the request that started it.
- **A separate setting for the maintenance account's name.** It would have to be kept equal to the account in the connection.

## Affects

ENT-OperationRecord; `contract/openapi.yaml` `Operation`; FR-AUD-005; TC-AUD-005; SCR-OPERATION; DOC-ARCH §8. Version bump: minor.

## Supersedes (old set)

none
