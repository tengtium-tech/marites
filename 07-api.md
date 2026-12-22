---
id: DOC-API
title: API
version: 0.15.1
status: Decided
---

# API

## Purpose

The HTTP interface between every Marites frontend and every Marites backend. Any frontend works with any backend that implements this contract, and with nothing else. This doc states the conventions every operation follows. The operations, shapes and error codes are in the machine-readable files.

## Depends on

- DOC-CONV — single source (§3), generated content (CONV-004)
- DOC-GLOSSARY — terms
- DOC-REQ — every FR the operations serve; parameters
- DOC-DOMAIN — entities, state machines, observed queue state, append-only records
- DOC-PROVIDERS — provider shapes (connection, coordinates, destinations), features
- DOC-SECURITY — capabilities, channels, sessions, delegated credentials, SEC controls

## Facts owned here

- `contract/openapi.yaml`: every path, operation, parameter, request and response shape. Its enum blocks are generated (§9).
- `contract/errors.yaml`: every error code with its HTTP status, outcome, retryable flag, title and remedy, and the outcome values.
- The conventions in §1 to §9: base path and versioning, media types, authentication on the wire, idempotency, revisions, pagination, the dry-run/run pattern, errors, streaming.
- The API operation → capability map in `model/roles.yaml` `operations` (filled here; the file is owned by DOC-SECURITY).

---

## 1. Base path and versioning

- Every operation is under `/api/v1`.
- `info.version` in `contract/openapi.yaml` equals the spec version (DOC-CONV §9). A variant reports the version it implements in `getCapabilities.apiVersion`.
- A change that makes a conforming client or server non-conforming is a major version and a new base path (`/api/v2`).
- The connection and secret field names of each provider are generated enums in the contract (`RabbitmqConnectionField`, `RabbitmqSecretKind`, `RabbitmqBasicSecretField`); a provider's enums join with its stage (DR-039).

## 2. Media types and values

| Item | Rule |
|---|---|
| Request and response bodies | `application/json`, UTF-8 |
| Errors | `application/problem+json` (§8) |
| Assistant answers | `text/event-stream` (§9) |
| Times | RFC 3339 in UTC, with `Z` |
| Identifiers | UUIDs in lower-case hyphenated form |
| Bodies of messages | base64 of the exact bytes, with `bodyHash` (lower-case hex SHA-256), `sizeBytes` and `isText` |
| Absent values | Omitted, never `null`, unless a schema allows `null` explicitly |
| Unknown request fields | Refused with `ERR-CMN-001` |

## 3. Authentication on the wire

| Channel | Credential | State-changing requests also need |
|---|---|---|
| `ui` | The session cookie `marites_session` (SEC-003) | `X-CSRF-Token` with the value from the `Session` response (SEC-004) |
| `assistant`, `mcp` | `Authorization: Bearer <delegated credential>` (SEC-006) | nothing more |

- Sign-in: the web UI calls `listSignInOptions`, then `startSignIn` for a nonce, passes the nonce to the identity provider, and sends the returned ID token to `signIn` (SEC-001). Marites holds no client secret of an identity provider.
- How the web UI gets the ID token (DR-028):

  | Identity provider | How | Registered with the provider |
  |---|---|---|
  | Google | Google Identity Services: its own button, in a popup, with the nonce | The origin of MARITES_PUBLIC_URL, as an authorized JavaScript origin. For `localhost`, also `http://localhost`. No redirect URI |
  | Microsoft Entra ID | The authorization code flow with PKCE, run by the web UI, with the nonce. The answer comes back in the fragment of the address | `<MARITES_PUBLIC_URL>/sign-in`, as a redirect URI of the type single-page application |

- `getSession` returns the identity mapping's `displayName` and `email` whenever it has them, as they are now, not as they were at sign-in (DR-032). The break-glass admin has neither.
- A nonce is used once, and only for PRM-SIGN-IN-NONCE-MAX-AGE (ENT-SignInNonce; DR-030). The web UI discards every token it received as soon as `signIn` has answered.
- The sign-in operations are the only operations without an access capability (`signInOperations` in `model/roles.yaml`). Every other operation needs the capability mapped to it (SEC-005).

## 4. Idempotency

- Every operation whose path item in `contract/openapi.yaml` declares the `Idempotency-Key` parameter requires it. Without it: `ERR-CMN-008`.
- A key is stored with its principal, operation and a hash of the request (ENT-IdempotencyEntry) for PRM-IDEMPOTENCY-WINDOW.
- The same principal sending the same key and the same request gets the first response again, with the same status, and nothing is done twice (FR-OPR-014).
- The same key with a different request: `ERR-CMN-005`.
- Keys are per principal (SEC-019).
- Peek, preflight, dry runs and sign-in do not take a key: repeating them is harmless.

## 5. Revisions

- A mutable resource that can be edited by two people returns a strong `ETag` holding its revision.
- Every operation that declares `If-Match` requires it. Without it: `ERR-CMN-004`. With a stale revision: `ERR-CMN-006`, and nothing changes.
- A resource that its first change creates, such as a queue's ENT-QueueSetting, has revision `0` before it exists: its `ETag` is `"0"`, and that change is sent with `If-Match: "0"` (DR-037).

## 6. Pagination

- A list that can grow without bound returns a `Page`: `items` and, when more exist, `nextCursor`.
- The client passes `nextCursor` back as `cursor`. Cursors are opaque and stable for at least PRM-IDEMPOTENCY-WINDOW.
- `limit` defaults to the value in `contract/openapi.yaml` and never exceeds its maximum.
- Every item appears exactly once across the pages of one traversal (FR-AUD-005.AC2).
- `listQueues` reads queues live. It is ordered by broker profile name, then `displayName`, then queue id; `search` keeps the queues whose `displayName` contains the text, ignoring case. A queue created or deleted during a traversal may or may not appear in it (DR-037).
- `listQueues` without `brokerId` leaves out the queues of a broker it cannot read and names that broker in `unavailableBrokers`. With `brokerId`, it answers that broker's error. `getQueue` looks on the broker its setting names, or else on every broker: when none holds the queue and one could not be read, it answers `ERR-BRK-002`, otherwise `ERR-CMN-002` (FR-BRK-005, DR-037).

## 7. Recorded operations: dry run, then run

Each recorded operation has two operations: `dryRun<Kind>` and `run<Kind>`.

1. **Dry run.** The client sends the parameters. The server reads the queue, changes nothing, and returns a `DryRunResult`: the exact messages (or, for a purge, depth and caps), warnings, what to type, whether the broker is a production broker, and on the `ui` channel a confirmation token (FR-OPR-001, SEC-008).
2. **Run.** The client sends the same parameters plus `confirmationToken`, `typedConfirmation` and, for a production broker, `environmentConfirmation`, with an `Idempotency-Key`.
3. **Response.** `202` with the `Operation` and a `Location` header. The operation record already exists (FR-OPR-005). Processing continues after the response.
4. **Progress.** The client reads `getOperation` until the state is final (`model/state-machines.yaml` SM-OPERATION), and `listMessageOutcomes` for per-message outcomes.

A run that the server refuses before creating the operation record answers with an error (§8) and touches nothing. Once the record exists, every later problem is reported in the record, never as an error response. An `unresolved` outcome is therefore never an error response, and never retryable.

The order of checks on a run, each refusing with nothing changed:

| Check | Error |
|---|---|
| Credential, capability, channel | `ERR-IAM-001`, `ERR-IAM-002`, `ERR-IAM-003` |
| Request shape and parameter limits | `ERR-CMN-001`, `ERR-OPR-003` |
| Idempotency key | `ERR-CMN-008`, `ERR-CMN-005` (a repeat returns the first response) |
| Feature for this broker profile and queue | `ERR-BRK-001`, `ERR-BRK-005`, `ERR-CAP-001` |
| Another recorded operation on the queue | `ERR-OPR-002` |
| Confirmation token | `ERR-OPR-005` |
| Typed confirmation | `ERR-OPR-001` |
| Queue identity hash | `ERR-OPR-006` |
| Selection still valid | `ERR-OPR-010` |
| Record and audit record stored | `ERR-OPR-007`, `ERR-CMN-007` |

## 8. Errors

- Every error response is an RFC 9457 problem with the fields of `Problem` in `contract/openapi.yaml`.
- `code` is one of `contract/errors.yaml`. `status`, `outcome` and `retryable` equal that code's row (FR-CMN-003).
- `type` is `https://marites.example/errors/<code>`. `title` is the row's title. `detail` is free text for people; clients never parse it.
- Clients branch on `code` only.
- A `retryable` response with status 429 or 503 carries `Retry-After`.
- Any operation can answer `ERR-CMN-009` when the caller passes its request rate limit (SEC-022).
- Any operation can answer `ERR-CMN-010` when Marites itself fails. The response says nothing about the cause; the log does, under the same correlation id.
- Every response, errors included, carries `Cache-Control: no-store` (SEC-021).
- An error code with status `none` in `contract/errors.yaml` appears only in a per-message outcome (`MessageOutcomeEntry.errorCode`), never as a response.
- A response never contains a secret (SEC-013).

## 9. Streaming and generated content

**Assistant answers.** `sendAssistantMessage` answers `200` with `text/event-stream`. Each event's name is an `AssistantEvent.kind` and its data is the JSON of that event. The stream ends with exactly one `done` or `error` event. A `proposal` event never carries a confirmation token: the web UI runs its own dry run on the `ui` channel (FR-AI-003).

**Generated enum blocks.** Blocks in `contract/openapi.yaml` marked `generated from <file>#<path>` are written by `tools/specgen_enums.py` from the named file. Run it after changing a source file; `--check` fails when a block is out of date. Values are never edited in `contract/openapi.yaml` by hand (CONV-004).

**Generated clients.** Every frontend variant uses a client generated from `contract/openapi.yaml` (decided by the PO, 2026-11-16; recorded for variants in DOC-ARCH).

## Open questions

None open. No operation resolves an unresolved outcome (NG-014).

## Change log

| Version | Date | Change | Source |
|---|---|---|---|
| 0.1.0 | 2026-11-16 | First version | Approved by the PO, 2026-11-16 |
| 0.1.0 | 2026-12-12 | Patch: a hand-written count removed from §3 (wording only, Phase 5 review) | Patch, no DR needed |
| 0.1.0 | 2026-12-13 | §8: rate-limit error and no-store (SEC-021, SEC-022) (unreleased, no bump) | DR-020 |
| 0.1.0 | 2026-12-13 | Open questions section: references to the retired register removed (unreleased, no bump) | DR-022 |
| 0.4.0 | 2026-12-19 | §8: ERR-CMN-010 for an unexpected failure | DR-027 |
| 0.5.0 | 2026-12-19 | §3: how the web UI gets an ID token; `SignInOptions` gains `authorityUrl` | DR-028 |
| 0.7.0 | 2026-12-19 | §3: how long a nonce lives | DR-030 |
| 0.9.0 | 2026-12-20 | §3: the name and email in `getSession` | DR-032 |
| 0.14.0 | 2026-12-20 | §5: revision `0` before a resource's first change; §6: the order, search and unreachable brokers of `listQueues`, and how `getQueue` finds a queue | DR-037 |
| 0.15.0 | 2026-12-22 | §1: the field names of each provider are generated enums | DR-039 |
