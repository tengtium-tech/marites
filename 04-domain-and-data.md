---
id: DOC-DOMAIN
title: Domain and data
version: 0.14.0
status: Decided
---

# Domain and data

## Purpose

The things Marites keeps track of, the rules that always hold between them, how they change state, where each one is stored, and how long it is kept. DOC-REQ says what the product does. This doc gives the model that every variant stores and reasons about in the same way.

## Depends on

- DOC-CONV — ID kinds ENT, INV, SM (§4); machine-readable ownership (§2, §3)
- DOC-GLOSSARY — every term used here
- DOC-PRODUCT — stages
- DOC-REQ — requirements and parameters this model serves

**Forward references** (CONV-020): `model/providers.yaml` (DOC-PROVIDERS) owns provider coordinates, connection shapes and dead-letter reasons; `model/roles.yaml` (DOC-SECURITY) owns roles, channels and access capabilities; `contract/errors.yaml` (DOC-API) owns error codes.

## Facts owned here

- The entities and their fields: `model/data/entities.schema.json`.
- The state machines, their states and their allowed transitions: `model/state-machines.yaml`.
- Which store holds each entity, and the boundary between the Marites database and the message archive (§2).
- How a queue id is derived (§3).
- How a recorded operation is held, recorded and resolved, including the append-only model (§4).
- What a confirmation token's observed queue state is (§5).
- How held messages become audit evidence, and when they are deleted (§6).
- The counting model: the source of each count, the unaccounted formula, how events are assigned to periods, and how rollups combine (§7).
- The invariants (§8).
- Which retention rule applies to each entity (§9).

---

## 1. Entities

The fields of every entity are in `model/data/entities.schema.json`, under the definition named in the table. This doc does not list fields.

| Entity | Schema definition | Store | Written as | What it is |
|---|---|---|---|---|
| ENT-IdentityMapping | `IdentityMapping` | Marites database | mutable | One identity mapping |
| ENT-Session | `Session` | Marites database | mutable | One session |
| ENT-SignInNonce | `SignInNonce` | Marites database | mutable | One nonce issued by `startSignIn`, kept as a hash (DR-030) |
| ENT-DelegatedCredential | `DelegatedCredential` | Marites database | mutable | One delegated credential |
| ENT-BrokerProfile | `BrokerProfile` | Marites database | mutable | One broker profile, with its secret encrypted or as a secret reference |
| ENT-PreflightResult | `PreflightResult` | Marites database | mutable | The latest preflight of one broker profile |
| ENT-QueueSetting | `QueueSetting` | Marites database | mutable | What Marites has been told about one queue: dead-letter override, capture, archiving. Queues themselves are read live. A queue without one has revision `0` (DR-037) |
| ENT-PeekSelection | `PeekSelection` | Marites database | insert-only | What one peek showed of one message, without its body |
| ENT-ConfirmationToken | `ConfirmationToken` | Marites database | mutable (state only) | One confirmation token |
| ENT-OperationRecord | `OperationRecord` | Marites database | append-only | One recorded operation |
| ENT-OperationTransition | `OperationTransition` | Marites database | append-only | One change of an operation record's state |
| ENT-MessageOutcomeEntry | `MessageOutcomeEntry` | Marites database | append-only | One change of one message's per-message outcome |
| ENT-HeldMessage | `HeldMessage` | Marites database | insert-only | One held message |
| ENT-AuditRecord | `AuditRecord` | Marites database | insert-only | One audit record |
| ENT-IdempotencyEntry | `IdempotencyEntry` | Marites database | insert-only | The first result of a request with an idempotency key |
| ENT-Rollup | `Rollup` | Marites database | mutable (INV-009) | Counts for one queue, period and granularity |
| ENT-CaptureLedgerEntry | `CaptureLedgerEntry` | Marites database | insert-only | One observed event, kept to recognise a repeat (DR-012) |
| ENT-CounterSample | `CounterSample` | Marites database | insert-only | One reading of one broker counter for one queue (DR-012) |
| ENT-Setting | `Setting` | Marites database | mutable | One Admin-settable parameter or installation setting |
| ENT-ArchiveSettings | `ArchiveSettings` | Marites database | mutable | Whether the message archive is on, and how to reach it |
| ENT-AiSettings | `AiSettings` | Marites database | mutable | Whether the assistant is on, and how to reach the AI provider |
| ENT-ArchivedMessage | `ArchivedMessage` | message archive | insert-only | One archived message |

**Write modes.**
- *Mutable*: fields may be updated.
- *Insert-only*: a record is never updated after it is written. It is deleted only by the rule in §9.
- *Append-only*: as insert-only, and the record's current state is computed from the entries appended to it, never stored by overwriting.

## 2. The two stores

| Store | Required | Holds | Never holds |
|---|---|---|---|
| **Marites database** | Always | Every entity in §1 except ENT-ArchivedMessage | The body of any captured message |
| **message archive** | Only when an Admin turns it on (FR-STO-001) | ENT-ArchivedMessage | Anything else |

The only bodies in the Marites database are those of held messages (§6). A captured message's body goes to the message archive or nowhere (INV-001).

No record in one store refers to a record in the other through a database constraint. ENT-ArchivedMessage refers to a queue by queue id, and a queue id is derived, not stored (§3), so the archive can be read without the Marites database.

## 3. Queue identity

A queue id is a UUID version 5 (RFC 9562), computed as:

- **namespace**: `98c603a4-e603-4aed-83e2-2e115bbb37b7`
- **name**: the UTF-8 bytes of `<broker profile id>` + `"\n"` + `<provider>` + `"\n"` + `<canonical coordinates>`, where:
  - the broker profile id is the lower-case hyphenated form;
  - the provider is its value in `model/providers.yaml`;
  - the canonical coordinates are the provider's queue address in the canonical form that `model/providers.yaml` defines for that provider.

Consequences:
- The same queue on the same broker profile always has the same queue id, across reads and restarts and whether or not capture is on (FR-QUE-002).
- Deleting a broker profile and creating a new one for the same broker gives every queue a new queue id. Settings, rollups and records of the old ids are not carried over.

## 4. Recorded operations

A recorded operation moves through three state machines.

| State machine | What it tracks |
|---|---|
| SM-CONFIRMATION-TOKEN | The dry run's token, from issue until it is used or expires |
| SM-OPERATION | The operation record as a whole |
| SM-MESSAGE-OUTCOME | Each message in the operation's scope |

**Order of events.** For each recorded operation, these hold in this order. The steps are what must be true, not how a variant implements them (DOC-ARCH owns that).

1. A dry run issues a confirmation token (SM-CONFIRMATION-TOKEN initial state) that records the observed queue state (§5).
2. The confirmed request consumes the token (SM-CONFIRMATION-TOKEN.T01). The operation record and the operation's audit record (result `see_operation`) are created in the same step. If either cannot be created, the token is not consumed and no message is touched (FR-OPR-005). The audit record is written once; the operation's result is read from its operation record.
3. Each message in scope starts as `pending`. A purge's scope is "the messages the run reads", up to the purge parameters.
4. For each message, in turn:
   - it is found and checked against the observed body hash, or skipped (SM-MESSAGE-OUTCOME.T02);
   - it is held (T01), which stores its audit evidence (§6); or the hold fails (T03), which stops the operation;
   - the broker command is issued, and its outcome becomes `succeeded`, `failed` or `unresolved` (T05–T07).
5. When processing ends, every message still `pending` becomes `not_attempted` (T04), and the operation record takes the final state whose guard matches (SM-OPERATION.T03–T06).

**Evidence before effect.** Step 4 stores audit evidence before the broker removes or sends anything. A body is therefore never lost silently: either it is in the audit evidence, or the message is still on the broker (INV-002).

**Reconciliation.** When Marites starts, every operation record in `pending` or `running` is reconciled:
- `pending` becomes `failed` (SM-OPERATION.T02);
- each `held` message is checked on the broker. If the effect is shown to have happened, it becomes `succeeded`; if it is shown not to have happened, `failed`; otherwise `unresolved`;
- each `pending` message becomes `not_attempted`;
- the operation record then takes its final state.

Which provider facts make an effect "shown" is owned by `model/providers.yaml`.

**Append-only.** An operation record's state, its counts and each message's current outcome are computed from its transitions (ENT-OperationTransition) and outcome entries (ENT-MessageOutcomeEntry). Nothing is overwritten. The counts reported by FR-AUD-005 are:

| Count | Computed as |
|---|---|
| total | messages in scope (purge: messages the run read) |
| succeeded, failed, skipped, unresolved | messages whose current outcome is that value |
| remaining | messages whose current outcome is `not_attempted`, plus, for a purge, `remainingInQueue` from the final transition |

**An unresolved outcome is final** (NG-014).

## 5. Observed queue state

A confirmation token is bound to the state its dry run observed (FR-OPR-003). That state is `ObservedQueueState` in the schema:

| Part | Purge | Replay, discard | Publish |
|---|---|---|---|
| Queue identity hash (queue identity, plus the queue settings that change which operations are safe, as `model/providers.yaml` lists them) | compared | compared | compared (for the destination) |
| The exact messages the operation will act on, by Marites message id, provider message identifier and body hash | not recorded | recorded | not recorded |
| Depth | recorded, not compared | recorded, not compared | not recorded |

- If the queue identity hash differs when the token is used, the request is refused with `ERR-OPR-006` and nothing changes.
- A recorded message that is missing, or whose body hash differs, is not a mismatch of the whole token. That message alone is skipped (FR-OPR-009.AC2).
- A replay of "the first *n* messages" records those *n* messages at the dry run, and acts on exactly them.

## 6. Held messages and audit evidence

ENT-HeldMessage is the only place a body is stored in the Marites database. The same record serves two purposes:

| Per-message outcome | The held message is | Deleted |
|---|---|---|
| `succeeded` | audit evidence | with its audit record, at PRM-AUDIT-RETENTION |
| `unresolved` | audit evidence (the effect may have happened) | with its audit record, at PRM-AUDIT-RETENTION |
| `failed` after being held | not evidence (the message is still on the broker) | when its operation record reaches a final state |

Held messages with any other outcome do not exist, because a message is held only on SM-MESSAGE-OUTCOME.T01.

For a replay with an edit, the held message keeps the body before the edit as `body` and the body after as `editedBody`. For a publish, `body` is the body sent.

*One record, not two (PO decision, 2026-11-16).*

## 7. Counting

### 7.1 Sources

Each count in a rollup comes from one of two kinds of source. Which source each provider uses for each count, and whether that makes it exact or approximate, is owned by `model/providers.yaml`.

| Source | Meaning |
|---|---|
| observed | Marites sees each message or event itself, through capture, and counts it once, recognising a repeat by its capture ledger key (DR-012, DR-018) |
| broker-reported | Marites reads a counter the broker keeps and counts the difference between two readings |

Operator-sent and operator-removed counts are always **observed**, from per-message outcomes with the value `succeeded`. Capture recognises an operator-sent message by the marker property every sent message carries (DR-006, FR-OPR-018), and does not add it to the in count:
- A succeeded replay adds one to the operator-sent count of the queue the destination delivered to, if that queue is captured, and one to the operator-removed count of the dead-letter queue it came from. (DR-002.)
- A succeeded publish adds one to the operator-sent count of each captured queue the destination delivered to.
- A succeeded discard or purge adds one to the operator-removed count of its queue.

### 7.2 The unaccounted count

For one queue and one period:

> **unaccounted** = (**in** + **operator-sent**) − (**out** + **dead-lettered** + **expired-or-dropped** + **operator-removed** + **depth change**)

- It is stored and reported as computed, including when it is negative.
- When the expired-or-dropped count is `unavailable` and every other term is available, the unaccounted count is computed with expired-or-dropped as zero, and is marked **"includes expired-or-dropped"**. When any other term is `unavailable`, the unaccounted count is `unavailable`. (DR-003)
- When any term is approximate, the unaccounted count is approximate, and its error range is the sum of the terms' error ranges.

### 7.3 Assigning events to periods

- An **observed** event belongs to the period that contains the moment Marites observed it.
- A **broker-reported** count for a period is the difference between the readings nearest to its start and end. Readings are taken at least once per smallest stored granularity.
- **Depth change** is the depth reading nearest the end minus the reading nearest the start.

Because observation and broker counters are read at different moments, a message can fall into a different period in two counts. The resulting difference shows up in the unaccounted count of both periods and cancels out over the two. Each provider's error range in `model/providers.yaml` covers this.

### 7.4 Rollups and granularities

- Rollups at the **smallest stored granularity** are built by adding each observed event, in the same transaction that stores its ENT-CaptureLedgerEntry, so an event is added at most once. Broker-reported terms of a smallest-granularity rollup are replaced from ENT-CounterSample differences (DR-012).
- Every **coarser** rollup is recomputed from the smaller rollups it contains and replaces the stored one; it is never incremented (INV-009). The stored tiers are in DOC-ARCH §6; the offered granularities are the `Granularity` values (DR-013).
- `capturedSeconds` records how much of each period capture was `live`. A period with less than its full length is incomplete, and a period with none has no data (FR-RPT-003).

## 8. Invariants

Status: Decided (doc default).

**INV-001** — The Marites database MUST NOT hold the body of a captured message. Only ENT-HeldMessage holds bodies there.

**INV-002** — A message MUST NOT be removed from a queue, or sent to a destination, by a recorded operation unless its ENT-HeldMessage and its audit evidence are durably stored first.

**INV-003** — An ENT-OperationRecord MUST exist before any ENT-MessageOutcomeEntry or ENT-HeldMessage that refers to it.

**INV-004** — A Marites message id MUST be unique within the installation, and MUST NOT be derived from the body alone.

**INV-005** — Records whose write mode is insert-only or append-only (§1) MUST NOT be updated, and MUST be deleted only by the rule in §9.

**INV-006** — A confirmation token MUST be consumed at most once, MUST be issued only to a request on the `ui` channel, and MUST be consumed only by a request from the same principal on the `ui` channel.

**INV-007** — Each queue MUST have at most one ENT-OperationRecord in a non-final state. A publish acts on no queue and is not counted here (DR-018).

**INV-008** — For every rollup, the unaccounted count MUST equal the formula of §7.2 applied to its other counts.

**INV-009** — A rollup at any granularity coarser than the smallest MUST equal the sum of the rollups of the smaller periods it contains. An observed event MUST be added to the smallest-granularity rollup at most once, in the same transaction as its ENT-CaptureLedgerEntry. (DR-012)

**INV-010** — A queue id MUST be computed only by §3.

**INV-011** — Once an ENT-IdentityMapping with the role Admin exists, the last one MUST NOT be removed or given another role. (DR-018)

**INV-012** — The pair (identity provider, subject) MUST be unique among ENT-IdentityMapping records.

**INV-013** — A secret MUST be stored only as ciphertext under the master key, or as a secret reference.

**INV-014** — An audit record, its operation record, the operation's transitions, outcome entries and held messages MUST be deleted together, never separately, except for held messages deleted under §6.

## 9. Retention

| Entity | Deleted when | Rule |
|---|---|---|
| ENT-AuditRecord, with ENT-OperationRecord, ENT-OperationTransition, ENT-MessageOutcomeEntry and evidence ENT-HeldMessage | older than PRM-AUDIT-RETENTION, measured from the audit record's time | INV-014 |
| ENT-HeldMessage that is not evidence | its operation record reaches a final state | §6 |
| ENT-PeekSelection | past its `expiresAt` (PRM-SELECTION-LIFETIME) | — |
| ENT-ConfirmationToken | consumed or expired, and older than PRM-IDEMPOTENCY-WINDOW | — |
| ENT-IdempotencyEntry | past its `expiresAt` (PRM-IDEMPOTENCY-WINDOW) | — |
| ENT-Session | ended, expired or revoked, and older than PRM-SESSION-MAX-AGE | — |
| ENT-SignInNonce | used or expired, and older than PRM-SIGN-IN-NONCE-MAX-AGE | DR-030 |
| ENT-DelegatedCredential | revoked or expired, and older than PRM-DELEGATED-CREDENTIAL-MAX-AGE | — |
| ENT-Rollup | its period ended more than its tier's retention ago: PRM-MINUTE-ROLLUP-RETENTION, PRM-HOUR-ROLLUP-RETENTION or PRM-ROLLUP-RETENTION (DR-013) | — |
| ENT-CaptureLedgerEntry | older than PRM-CAPTURE-LEDGER-WINDOW | DR-012 |
| ENT-CounterSample | older than PRM-MINUTE-ROLLUP-RETENTION | DR-012 |
| ENT-ArchivedMessage | captured more than PRM-ARCHIVE-RETENTION ago | — |
| ENT-QueueSetting | its broker profile is deleted | — |
| ENT-PreflightResult | replaced by a new run, or its broker profile is deleted | — |
| ENT-IdentityMapping, ENT-BrokerProfile, ENT-Setting, ENT-ArchiveSettings, ENT-AiSettings | an Admin deletes them | INV-011 |

Deleting a broker profile does not delete audit records or operation records about it. They keep its id.

## Open questions

None open.

Decision records approved with this doc: DR-002 (replay removal counts as operator-removed).

## Change log

| Version | Date | Change | Source |
|---|---|---|---|
| 0.1.0 | 2026-11-16 | First version | Approved by the PO, 2026-11-16 |
| 0.1.0 | 2026-11-16 | §7.1 marker property; §7.2 unaccounted with unavailable expired-or-dropped (unreleased, no bump) | DR-003, DR-006 |
| 0.1.0 | 2026-11-16 | §1, §7.4, §9 and INV-009 changed (unreleased, no bump) | DR-012, DR-013 |
| 0.1.0 | 2026-12-12 | Patch: open-questions section brought up to date (wording only, Phase 5 review) | Patch, no DR needed |
| 0.1.0 | 2026-12-12 | §7.1 first count-source row; INV-011; INV-007 note on publish (unreleased, no bump) | DR-018 |
| 0.1.0 | 2026-12-13 | Unresolved outcome is final per NG-014; open-questions references removed (unreleased, no bump) | DR-022 |
| 0.3.0 | 2026-12-19 | ENT-OperationRecord holds its trace id | DR-026 |
| 0.7.0 | 2026-12-19 | §1, §9: ENT-SignInNonce | DR-030 |
| 0.8.0 | 2026-12-19 | AuditAction gains `access_refused` | DR-031 |
| 0.13.0 | 2026-12-20 | ENT-BrokerProfile gains `secretKind`; a principal may be `system`, on the audit-only channel `config` | DR-036 |
| 0.14.0 | 2026-12-20 | A queue without an ENT-QueueSetting has revision `0` | DR-037 |
