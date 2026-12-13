---
id: DR-020
title: Production API practices — caching, rate limits, tracing, read retries, contract check
status: Decided
date: 2026-12-13
---

## Context

The PO compared the spec with a list of production API practices. Most were already decided: sign-in through the identity providers (DR-015), RFC 9457 errors (DOC-API §8), idempotency keys (DOC-API §4, SEC-019), the `/api/v1` base path (DOC-API §1), cursor pagination and revisions (DOC-API §5, §6), a broker-call timeout (DOC-ARCH §4.2), JSON logs, a correlation id and metrics (DOC-ARCH §9). Four gaps remain:

1. Nothing stops a browser or proxy from keeping a copy of a response, and responses carry bodies and audit data.
2. Only failed break-glass sign-ins are limited (ERR-IAM-006). An MCP client in a loop can make unlimited calls.
3. A request cannot be followed from api to worker to broker except by searching logs.
4. A short broker hiccup fails a read that would have worked a moment later, and nothing catches a breaking change to `contract/openapi.yaml` before a variant does.

The spec stays stack-neutral: this DR says what every variant does and which cases check it. Each variant picks its own libraries and records them in its variant doc.

The PO also kept the repository layout of `variants/csharp-react.md`: one repository for the spec, one per backend and one per frontend, each code repository holding the spec as a submodule at `spec/` (2026-12-13). This DR changes nothing there.

## Decision

### 1. No caching of API responses (new control)

Add to DOC-SECURITY §2, *Transport and the web UI*:

> **SEC-021 — No caching of API responses.** Every response on `/api/` and `/mcp`, errors included, MUST carry `Cache-Control: no-store`.
> *Check:* a successful response, an error response and a sign-in response each carry `Cache-Control: no-store`.

### 2. Request rate limits (new control, parameter and error code)

Add to DOC-SECURITY §2, *Identity*:

> **SEC-022 — Request rate limits.** Marites MUST count requests on `/api/` and `/mcp` per principal (a signed-in person or a delegated credential), or per client address when there is no principal. A request that would pass PRM-API-RATE in any 60-second window MUST be refused with `ERR-CMN-009` and a `Retry-After` header, and MUST NOT reach the operation. Requests on MARITES_ADMIN_LISTEN_ADDR are not counted.
> *Check:* a principal that sends more than PRM-API-RATE requests in 60 seconds gets `ERR-CMN-009` with `Retry-After`; a second principal at the same time is not refused.

- Add to DOC-REQ §1: `PRM-API-RATE` — highest number of requests one principal or client address may make in any 60 seconds; default 600; range 60–6000; unit requests per minute; Admin-settable: yes.
- Add to `contract/errors.yaml`: `ERR-CMN-009` — status 429, outcome `too_many`, retryable `true`, title "Too many requests", remedy "Wait for the time in Retry-After, then try again."
- Every operation in `contract/openapi.yaml` lists a `429` response with the `Problem` schema.
- The count is kept per api process. The reference setup runs one api process; DOC-ARCH §9.1 notes that with *n* api processes the effective limit is *n* times the parameter.
- ERR-IAM-006 for failed break-glass sign-ins is unchanged and is checked first.

### 3. Trace context (DOC-ARCH §9.3)

Add to DOC-ARCH §9.3:
- The api continues the W3C trace context of a request's `traceparent` header, or starts a new trace when there is none or it is not valid.
- The correlation id is the trace id (32 lowercase hexadecimal characters), so `Correlation-Id` and the logs name the same trace.
- An ENT-OperationRecord stores the trace id of the request that created it. The worker continues that trace for every broker call of the operation.
- When MARITES_OTLP_ENDPOINT is set, spans are exported there over OTLP. When it is unset, no spans are exported; the correlation id still works.

Add to DOC-ARCH §8: `MARITES_OTLP_ENDPOINT` — OTLP endpoint for trace export; default unset; required: no.

Add to DOC-VERIFY §8:

| ID | Title | Level | Covers | Profile | Steps and pass rule |
|---|---|---|---|---|---|
| TC-CMN-906 | Trace context is continued | backend-http | DOC-ARCH §9.3 | core | Send a request with a valid `traceparent`, then one without. **Passes** when the first response's `Correlation-Id` equals the trace id sent, and the second is 32 lowercase hexadecimal characters. |

### 4. Retries for read-only broker calls (DOC-ARCH §4.2, §3)

Add to DOC-ARCH §3, after the port table:
- A broker call that only reads (listing queues and live metadata, reading topology and policies, preflight checks, broker-reported counts) is retried up to PRM-BROKER-READ-RETRIES times after a connection failure or a timeout, waiting 200 ms before the first retry and doubling each time, with random jitter of up to half the wait. All attempts together stay within MARITES_BROKER_TIMEOUT_SECONDS.
- A call that changes broker state is never retried by the adapter. This includes every send, acknowledgement, removal, declaration and deletion, and a peek, which takes messages and returns them. The *Timeouts* rule of §4.2 is unchanged.

Add to DOC-REQ §1: `PRM-BROKER-READ-RETRIES` — retries of one read-only broker call; default 2; range 0–5; unit retries; Admin-settable: no.

Add to DOC-VERIFY §8:

| ID | Title | Level | Covers | Profile | Steps and pass rule |
|---|---|---|---|---|---|
| TC-CMN-907 | Read-only broker calls survive a short outage | provider-integration | DOC-ARCH §3 | faults | Drop the broker connection once, then list queues. Then drop it once during a discard. **Passes** when the list answers 200, and the discard's message outcome is `unresolved` with the message still on the queue. |

### 5. Contract check in the spec repository (DOC-CONV §10)

Add to DOC-CONV §10: the spec repository's CI compares `contract/openapi.yaml` with the one at the previous spec release tag. A breaking change fails the build unless the change log of DOC-API names the DR that allows it. The current tool is oasdiff; changing the tool needs no DR. This runs in the spec repository only and is not a conformance case.

### 6. Milestones

In `delivery/milestones.yaml`: SEC-021 and SEC-022 go to M1; TC-CMN-906 to M0; TC-CMN-907 to M2. The M0 goal adds "the spec repository's CI runs specgen and the contract check".

## Consequences

- Every variant sends `no-store`, limits requests, continues trace context and retries reads in the same way, and the same cases prove it.
- An adopter who runs several api processes behind a load balancer gets a looser limit, stated in DOC-ARCH §9.1.
- Tracing costs nothing until an Admin sets MARITES_OTLP_ENDPOINT.

## Alternatives rejected

- **Rate limits counted in the Marites database or Redis.** Exact across api processes, but adds a store or load on the database for every request. The reference setup runs one api process.
- **Retrying every broker call.** A retried send or acknowledgement can duplicate or lose a message, which breaks INV-001 and INV-002.
- **Leaving tracing to each variant.** Variants would name traces differently, and the correlation id a user quotes would not match across backends.
- **Naming libraries in the spec.** The spec is stack-neutral (Q-07); libraries go in the variant doc.

## Affects

DOC-SECURITY §2; DOC-REQ §1; DOC-API §8; DOC-ARCH §3, §8, §9.1, §9.3; DOC-VERIFY §6, §8; DOC-CONV §10; `contract/errors.yaml`; `contract/openapi.yaml`; `delivery/milestones.yaml`.

## Supersedes (old set)

none
