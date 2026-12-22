---
id: DOC-ARCH
title: Architecture
version: 0.15.0
status: Decided
---

# Architecture

## Purpose

How a Marites variant is built, in terms that hold for every stack. The requirements say what Marites does; this doc says which parts do it, how they talk, where state lives, how failures are handled, how it is configured and deployed. Stack-specific choices (language, framework, libraries, versions) belong only in `variants/<name>.md`.

## Depends on

- DOC-CONV; DOC-GLOSSARY (mechanism terms are allowed here, §10 of the glossary)
- DOC-PRODUCT — stages; NG-001, NG-002, NG-010, NG-011
- DOC-REQ — every requirement and parameter
- DOC-DOMAIN — entities, stores, state machines, sequence of a recorded operation (§4), counting (§7), invariants
- DOC-PROVIDERS — capability rows and their `mechanism`, `reconcile`, permission table, `markerProperty`
- DOC-SECURITY — SEC controls, roles and channels
- DOC-API — the contract and its conventions
- DOC-UX — screens and routes
- DR-012 — capture records and base rollups
- DR-013 — report granularities and rollup tiers

## Facts owned here

- The components, entrypoints and how they communicate (§1, §2).
- The internal boundaries of a backend: ports and adapters (§3).
- How recorded operations are executed, rate-limited and reconciled (§4).
- How capture and counting are built (§5, §6).
- The stores' physical rules: database accounts, migrations, the archive adapter interface (§7).
- The configuration reference: every `MARITES_…` setting (§8).
- Deployment, health, metrics, logging, backup, restore and upgrade (§9 to §11).
- The assistant and MCP server design (§12).
- The frontend architecture rules (§13).
- The architecture choices and their status (§14).

---

## 1. Components

```
                 ┌─────────────── adopter's network ───────────────┐
 browser ──TLS──▶│ reverse proxy ──/──────▶ web (static files)      │
                 │               ──/api/──▶ api ─┐                  │
 MCP client ─TLS▶│               ──/mcp───▶ api  │                  │
                 │                               ├──▶ Marites database (PostgreSQL)
                 │                 worker ───────┤                  │
                 │                               ├──▶ message archive (optional)
                 │   api, worker ─────────────────────▶ brokers (RabbitMQ / Service Bus / Pub/Sub)
                 │   api (assistant) ──────────────────▶ AI provider (optional)
                 └─────────────────────────────────────────────────┘
```

| Component | Does | Holds state? |
|---|---|---|
| **web** | Serves the built frontend as static files. Talks only to `/api` | No |
| **api** | Serves `contract/openapi.yaml` under `/api/v1`, the MCP server under `/mcp`, and the assistant. Runs dry runs and peeks. Creates operation records; does not execute them | No (all state in the Marites database) |
| **worker** | Executes recorded operations; runs capture, counter sampling, rollup compaction, retention, reconciliation at start | No (all state in the Marites database) |
| **migrate** | Brings the Marites database schema up to the version the build needs; when MARITES_MASTER_KEY_PREVIOUS is set, re-encrypts every stored secret under MARITES_MASTER_KEY (SEC-012, DR-018); then exits (NFR-OPS-002) | No |
| **Marites database** | PostgreSQL. Every entity except ENT-ArchivedMessage (DOC-DOMAIN §2) | Yes |
| **message archive** | Optional; ENT-ArchivedMessage only | Yes |

## 2. Entrypoints and processes

- **One backend image** with four entrypoints: `api`, `worker`, `all` (api and worker in one process) and `migrate`. **One frontend image** with the static files.
- `api` and `worker` refuse to start when the schema is older than they need (NFR-OPS-002).
- **Several instances** of `api` may run behind the proxy; they share nothing but the Marites database.
- **Several instances** of `worker` may run. Work is divided by PostgreSQL advisory locks, so each item has one owner at a time:

| Work | Lock key | Effect |
|---|---|---|
| Executing recorded operations on a queue | the queue id | INV-007: one non-final operation per queue across all workers |
| Capturing a queue | the queue id, separate namespace | one consumer per shadow queue or shadow subscription |
| Counter sampling of a broker profile | the broker profile id | one sampler per broker |
| Compaction, retention, reconciliation | one fixed key each | one runner each |

A worker that loses its database connection loses its locks; another worker takes the work over, and reconciliation (§4.4) covers anything in flight.

## 3. Inside a backend: ports and adapters

The domain and application rules depend only on these ports. Each provider and each store is an adapter behind them.

| Port | Operations | Implemented by |
|---|---|---|
| `BrokerAdmin` | list queues and live metadata; read topology and policies; run preflight checks; declare and delete Marites-owned resources | one adapter per provider |
| `MessageReader` | peek (where allowed); read-and-hold a message; acknowledge; give back | one adapter per provider |
| `MessageSender` | send one message to a destination and wait for the broker's confirmation; report not routed where the provider can | one adapter per provider |
| `CaptureSource` | consume a shadow queue or shadow subscription; acknowledge after the count is committed | one adapter per provider |
| `CounterReader` | read the broker counters `model/providers.yaml` names as broker-reported | one adapter per provider |
| `ArchiveStore` | write a batch of archived messages; search; get one; delete older than a time; report size | one adapter per archive engine |
| `AiProvider` | send a conversation turn; stream the answer | one adapter per AI provider API |
| `Clock` | the current time | one |

**Rules**
- A broker call that only reads (listing queues and live metadata, reading topology and policies, preflight checks, broker-reported counts) is retried up to PRM-BROKER-READ-RETRIES times after a connection failure or a timeout. The first retry waits 200 ms, each later one waits twice as long, and each wait gets random jitter of up to half its length. All attempts together stay within MARITES_BROKER_TIMEOUT_SECONDS (DR-020).
- Each broker is read on its own. When one cannot be read, a list over several brokers answers with the others and names it (FR-BRK-005, DR-037).
- A call that changes broker state is never retried by the adapter: every send, acknowledgement, removal, declaration and deletion, and a peek, which takes messages and returns them. The *Timeouts* rule of §4.2 applies to these.
- What an adapter does on the broker is exactly the `mechanism` of its capability row in `model/providers.yaml`.
- An unsupported operation is declared by the adapter's capability row and refused before the port is called (FR-CMN-001). A port is never called "to see whether it works".
- No exception type of a broker client library crosses a port. Each adapter maps failures to: broker unreachable, credentials rejected, not permitted, not found, not routed, unconfirmed. The application maps these to error codes or per-message outcomes.

## 4. Recorded operations

### 4.1 From request to record (api)

1. The run request passes the checks of DOC-API §7, in that order.
2. In **one database transaction**: consume the confirmation token, insert the ENT-OperationRecord, its first ENT-OperationTransition (`pending`), its audit record (result `see_operation`), the ENT-IdempotencyEntry, and one ENT-MessageOutcomeEntry `pending` for each message in scope (none yet for a purge).
3. Commit, then respond `202`. If the commit fails: `ERR-OPR-007` and nothing else happened.
4. Notify workers (PostgreSQL `NOTIFY`). Workers also poll every few seconds, so a lost notification only delays the start.

### 4.2 Execution (worker)

A worker takes the queue's lock (§2), then processes messages one at a time:

| Step | Writes, each committed before the next step | Broker |
|---|---|---|
| 1. Read | — | read one message (capability `mechanism`) |
| 2. Match | outcome `skipped` (T02) if not found or hash differs | — |
| 3. Hold | ENT-HeldMessage and outcome `held` (T01), one transaction. On failure: outcome `failed` (T03), stop | if the hold fails: give the message back (only on a return-safe queue; DR-004, DR-007) |
| 4. Command | — | send (replay, publish) and wait for confirmation; or acknowledge (discard, purge) |
| 5. Result | outcome `succeeded`, `failed` or `unresolved` (T05–T07) | replay: acknowledge the source after a confirmed send, then record |

- **Rate.** Replay paces sends so that no 60-second window exceeds the requested rate (FR-OPR-007.AC4). Pacing is done in the worker, not by the broker.
- **Purge caps.** A purge run counts messages and body bytes and stops before the message that would pass either cap (FR-OPR-012).
- **Marker property.** Every send adds `markerProperty` with the operation id and copies every other property unchanged (FR-OPR-018).
- **End.** Remaining `pending` outcomes become `not_attempted`; the final ENT-OperationTransition is appended by the guard of SM-OPERATION.
- **Timeouts.** A broker call that gets no answer within the adapter's timeout is "unconfirmed": the message's outcome is `unresolved`, and processing stops so that nothing more is risked on a broker that is not answering.

### 4.3 Concurrency guard

The queue lock is taken before step 1 and held until the final transition. A second operation on the queue cannot pass the DOC-API check (`ERR-OPR-002`) because a non-final record exists, and could not run anyway because the lock is held.

### 4.4 Reconciliation

When a worker starts, and whenever it takes over a queue lock from a lost worker, it reconciles every operation record on that queue that is in `pending` or `running`, exactly as DOC-DOMAIN §4 states, using the `reconcile` rule of the provider row. It never resends a message during reconciliation.

## 5. Capture

### 5.1 Lifecycle

- **On** (FR-CAP-001): the worker declares the shadow queue or shadow subscription the capability row names, with the bindings or filter copied from the captured queue, `x-max-length`/`x-message-ttl` (or the provider's equivalent) from MARITES_SHADOW_MAX_MESSAGES and MARITES_SHADOW_TTL_SECONDS, and a second one for the dead-letter destination where the row says so. Then capture state `starting`.
- **Bindings change:** the worker re-reads the captured queue's bindings every PRM-COUNTER-SAMPLE-INTERVAL and mirrors added and removed bindings.
- **Off:** the worker deletes the shadow resources, then capture state `off`.
- **Name prefix:** `marites.` on RabbitMQ, `marites-` on Service Bus and Pub/Sub. Marites never changes a resource without the prefix (NG-002).

### 5.2 Counting one observed message

For each message the `CaptureSource` delivers:

1. Compute the ledger key: queue id plus the provider message identifier field the provider row names.
   - **RabbitMQ:** a shadow copy delivered for the first time (not marked redelivered) is new by definition and is counted without a ledger lookup. A redelivered copy is looked up by message id; without a message id, by body hash, routing key and message properties. Two identical redelivered copies without a message id cannot be told apart, so the in count of that minute is marked approximate.
2. If the message carries `markerProperty`: it counts as **operator-sent**, otherwise as **in**. A copy on the dead-letter shadow whose dead-letter record names this queue counts as **dead-lettered**.
3. In one transaction: insert the ENT-CaptureLedgerEntry (a duplicate key means "already counted": skip to step 5), add one to the right count of the smallest-granularity rollup for the current minute, and, when archiving is on and the archive is not paused, queue the body for the archive writer.
4. Commit.
5. Acknowledge the shadow copy.

A crash between 4 and 5 redelivers the copy; the ledger makes the second delivery a no-op (FR-CAP-009). Archive writes are batched and do not block counting; a failed archive write sets archiving `paused_unreachable` and drops the body, never the count (FR-STO-002.AC2).

### 5.3 Broker-reported counts

Every PRM-COUNTER-SAMPLE-INTERVAL the sampler reads, for each captured queue, the counters `model/providers.yaml` names (and depth) and stores ENT-CounterSample. It replaces the broker-reported terms of each smallest-granularity rollup from the differences of the samples nearest its start and end, minus Marites's own acknowledgements in that minute (from per-message outcomes).

### 5.4 Capture state

The sampler compares the broker's own in counter with capture progress. No progress for PRM-CAPTURE-STALE-AFTER while the broker counter rises → `stale` (SM-CAPTURE.T03). The difference also appears in the unaccounted count, so shadow-queue overflow is visible rather than silent.

## 6. Rollups

- **Smallest stored granularity: one minute.** Built by §5.2 and §5.3 (DR-012).
- **Stored tiers (DR-013):** minute rollups kept PRM-MINUTE-ROLLUP-RETENTION; hour rollups kept PRM-HOUR-ROLLUP-RETENTION; day rollups kept PRM-ROLLUP-RETENTION. Week, month, quarter and year are computed from day rollups when read. Minutes are internal and not offered by the API.
- **Compaction:** once a period of the next tier is complete, the compactor computes it from the smaller rollups it contains and writes it in one transaction (INV-009). Running it twice writes the same values.
- `capturedSeconds` is the sum over the smaller rollups; a minute counts as captured when capture state was `live` for it.

## 7. Stores

### 7.1 Marites database

- PostgreSQL. The supported major versions are pinned in each variant doc and tested by the conformance suite.
- **Accounts** (SEC-014): `service`, `migration`, `maintenance`. Each comes from its own setting (§8). The migration step creates the grants and triggers of SEC-014 and SEC-015.
- **Schema:** each variant writes its own migrations, which carry exactly the information of `model/data/entities.schema.json`. Migrations are forward-only and numbered; a release includes every migration since the previous one.
- **Bodies:** ENT-HeldMessage bodies are stored as binary columns. They are never compressed in a way that changes their bytes as read back.
- **Time:** all timestamps are stored in UTC.

### 7.2 Message archive

- Behind `ArchiveStore` (§3). v1 has one adapter: **PostgreSQL**, in a database the adopter supplies (FR-STO-001), never the Marites database.
- The PostgreSQL adapter partitions archived messages by day and deletes by dropping whole partitions older than PRM-ARCHIVE-RETENTION.
- Size for PRM-ARCHIVE-MAX-BYTES is the total size of the adapter's tables, read every PRM-COUNTER-SAMPLE-INTERVAL.
- Each further adapter (Beyond v1) states its own capability notes and has its own conformance cases.

## 8. Configuration reference

Settings come from environment variables. A setting marked *secret* comes from a file named by its `_FILE` form, or, where SEC-011 allows, from the variable itself; the file form is preferred. A non-secret setting may also come from the file named by MARITES_CONFIG_FILE, where the environment wins.

| Setting | Meaning | Default | Secret |
|---|---|---|---|
| MARITES_DATABASE_URL | Connection to the Marites database for the `service` account | — (required) | yes |
| MARITES_DATABASE_MIGRATION_URL | Connection for the `migration` account; used only by `migrate` | — (required for `migrate`) | yes |
| MARITES_DATABASE_MAINTENANCE_URL | Connection for the `maintenance` account; used by retention, and by `migrate` to grant the account its rights | — (required for `worker` and `migrate`) | yes |
| MARITES_MASTER_KEY | The master key, 32 bytes, base64 | — (required) | yes |
| MARITES_MASTER_KEY_PREVIOUS | The previous master key, during rotation. When set, `migrate` re-encrypts every stored secret under MARITES_MASTER_KEY (SEC-012, DR-018) | none | yes |
| MARITES_BREAK_GLASS_SECRET | The break-glass secret; break-glass is off when unset (FR-IAM-006) | none | yes |
| MARITES_LISTEN_ADDR | Address of the API and MCP listener | `0.0.0.0:8080` | no |
| MARITES_ADMIN_LISTEN_ADDR | Address of the health and metrics listener | `127.0.0.1:9090` | no |
| MARITES_PUBLIC_URL | The URL users reach Marites at; used for cookies and redirects | — (required) | no |
| MARITES_TRUSTED_PROXIES | Addresses or CIDR ranges whose forwarding headers are trusted (SEC-016) | none | no |
| MARITES_TLS_CERT_FILE, MARITES_TLS_KEY_FILE | Serve TLS directly instead of behind a proxy | none | key: yes |
| MARITES_GOOGLE_ENABLED | Offer Google sign-in | `false` | no |
| MARITES_GOOGLE_CLIENT_ID | Google OAuth client id | — (required when enabled) | no |
| MARITES_ENTRA_ENABLED | Offer Microsoft Entra ID sign-in | `false` | no |
| MARITES_ENTRA_TENANT_ID, MARITES_ENTRA_CLIENT_ID | Entra tenant and application | — (required when enabled) | no |
| MARITES_GOOGLE_ISSUER | The issuer Google ID tokens must carry (SEC-001; DR-015) | `https://accounts.google.com` | no |
| MARITES_GOOGLE_JWKS_URL | Where Google's signing keys are read (DR-015) | `https://www.googleapis.com/oauth2/v3/certs` | no |
| MARITES_ENTRA_AUTHORITY_URL | The Entra authority; issuer and keys are read from its OpenID configuration for the tenant (DR-015). The frontend image reads this setting too, with the same default, to allow the page to call that address (DR-028) | `https://login.microsoftonline.com` | no |
| MARITES_CONFIG_FILE | YAML file of non-secret settings and broker profile definitions with secret references (DR-010) | none | no |
| MARITES_SHADOW_MAX_MESSAGES | Length cap of each shadow queue or subscription | `100000` | no |
| MARITES_SHADOW_TTL_SECONDS | Time to live of each shadow copy; must be less than PRM-CAPTURE-LEDGER-WINDOW | `3600` | no |
| MARITES_BROKER_TIMEOUT_SECONDS | Adapter timeout for one broker call (§4.2) | `30` | no |
| MARITES_LOG_LEVEL | `error`, `warn`, `info`, `debug` | `info` | no |
| MARITES_OTLP_ENDPOINT | OTLP endpoint that trace spans are exported to (§9.3). Unset: no spans are exported | unset | no |
| MARITES_CLOCK_OFFSET_FILE | File holding a whole, non-negative number of seconds the `Clock` port adds to real time, read again on every `Clock` read. Conformance suite only; leave unset in production. When set, a warning naming it and the offset is logged at every start; a missing or invalid file later keeps the last valid offset and logs an error (DR-017) | none | no |

- Admin-settable parameters (DOC-REQ §1) are stored in ENT-Setting and changed through the API, not here.
- A secret given as a literal in MARITES_CONFIG_FILE stops startup with a message naming the setting (NFR-SEC-002.AC1).
- At startup Marites validates every setting and refuses to start with a message naming the first invalid one.

### 8.1 Form of the values

- **An empty variable is unset.**
- **Secret files.** When both a secret variable and its `_FILE` form are set, the file is used. Line ends at the end of the file are not part of the secret. An unreadable or empty file stops startup.
- **Database connections** are URLs: `postgresql://<account>:<password>@<host>:<port>/<database>`, with reserved characters percent-encoded. `postgres://` means the same. Two connections that name the same account stop startup (SEC-014).
- **Lists**, such as MARITES_TRUSTED_PROXIES, are separated by commas. Spaces around an entry are ignored.
- **MARITES_CONFIG_FILE** is one YAML mapping. Each key is the name of a non-secret setting, and each value is written as it would be in the environment. One more key, `brokerProfiles`, holds a list: each entry has the fields of `CreateBrokerProfile` in `contract/openapi.yaml`, and its `secret` has a `reference`, never `values`.
- **A secret reference file** holds a YAML mapping whose keys are exactly the fields of the secret kind (`model/providers.yaml`), each value a string; JSON is accepted. It is read at each use, so rewriting it changes the secret without a call to Marites. A reference that cannot be read, or does not hold exactly those fields, is refused by the API with `ERR-BRK-003`, and later puts its profile in `credentials_required` (DR-036).
- **Broker profiles from the file are applied by `migrate`**, not by `api` or `worker`, and `migrate` calls no broker (DR-036):
  - A profile is matched by name. A missing one is created `unchecked`; for one that exists, its environment, connection, secret kind and reference are set to the file's values when they differ.
  - A profile removed from the file is not deleted.
  - An Admin may change or delete such a profile through the API; the next `migrate` puts the file's values back, and re-creates it if it was deleted.
  - Each change is audited as `broker_profile_change` by the principal `system` on the channel `config`.
- **What stops startup in that file:** a secret setting in either of its forms, a key that is not a setting or `brokerProfiles`, a key given twice, and a broker profile with `values`. The message names the key or the broker profile.
- **No value in a message.** A startup message names the setting and what it must be, and never repeats the value (SEC-013).

```yaml
MARITES_LOG_LEVEL: info
MARITES_TRUSTED_PROXIES: 10.0.0.0/8, 192.0.2.7
brokerProfiles:
  - name: orders
    provider: rabbitmq
    environment: prod
    connection: {amqpUri: "amqps://mq.example:5671", managementUri: "https://mq.example:15671", vhost: "/"}
    secret: {kind: basic, reference: "file:/run/secrets/orders"}
```

## 9. Deployment, health and observability

### 9.1 Deployment

- Supported topology: the reverse proxy terminates TLS and routes `/` to **web**, `/api/` and `/mcp` to **api**. **worker** has no inbound traffic. **migrate** runs before each upgrade.
- The reference compose setup (owned by DOC-VERIFY) is the supported way to run Marites for evaluation and development (NFR-OPS-001).
- Request rate limits (SEC-022) are counted in each api process. The reference setup runs one api process; with *n* api processes behind a load balancer the effective limit is *n* times PRM-API-RATE.

### 9.2 Health and metrics

On MARITES_ADMIN_LISTEN_ADDR only, never on the user listener:

| Path | Answers 200 when |
|---|---|
| `/health/live` | the process is running |
| `/health/ready` | the Marites database is reachable and its schema is current |
| `/metrics` | always; Prometheus text format |

Metrics never carry a secret, a body or a message property in a label (SEC-013). The metric names are listed in the variant doc and are not part of the conformance contract in v1.

### 9.3 Logging

- One JSON object per line, with time, level, component, correlation id, principal id and operation id where known.
- Never a secret, a body, a message property value or an ID token (SEC-013).
- Every API response carries its correlation id in a `Correlation-Id` header, so a user can quote it to an Admin.
- The api continues the W3C trace context of a request's `traceparent` header, or starts a new trace when the header is missing or not valid. The correlation id is the trace id, 32 lowercase hexadecimal characters.
- An ENT-OperationRecord stores the trace id of the request that created it. The worker continues that trace for every broker call of the operation.
- When MARITES_OTLP_ENDPOINT is set, spans are exported there over OTLP. When it is unset, no spans are exported and the correlation id still works.

## 10. Backup and restore

- **Back up:** the Marites database (with the database's own tools) and the master key, kept apart. The message archive is the adopter's database and the adopter's backup.
- **Restore:** restore the database, supply the master key, run `migrate`, start `worker` (which reconciles), start `api` (NFR-OPS-003).
- **Without the master key:** start anyway; every stored secret is reported as needing to be entered again (NFR-SEC-004).

## 11. Upgrade and rollback

- Upgrade: run the new `migrate`, then replace `worker` and `api`. A release's migrations keep the previous release's `api` and `worker` working, so instances can be replaced one at a time.
- Rollback: run the previous release's images against the migrated database. Migrations that remove anything are released only in the version after the one that stops using it.

## 12. Assistant and MCP server

- **Assistant.** Runs inside `api`. For each conversation the api issues the user a short-lived delegated credential on the `assistant` channel (SEC-006), and the assistant calls the API with it, through the same handlers as any client. Tools offered to the AI provider: the read operations and the dry-run operations the credential's capabilities allow. The run operations are not offered (FR-OPR-004). A prepared operation is returned to the web UI as a `proposal` event (DOC-API §9).
- **Broker data to the AI provider.** Data read from a broker is wrapped as quoted tool output, separate from instructions (SEC-018). Bodies are removed unless body sharing is on (FR-AI-007).
- **MCP server.** Served by `api` at `/mcp` over the MCP streamable HTTP transport, authenticated with a delegated credential on the `mcp` channel. Each MCP tool corresponds to one API operation the credential may call, with the same rules. Tools are generated from `contract/openapi.yaml`.

## 13. Frontend

- The frontend calls the API only through a client generated from `contract/openapi.yaml`. A renamed contract field must break the frontend build (decided by the PO, 2026-11-16).
- It implements the routes and screens of DOC-UX and no others.
- It holds no business rule the server does not also enforce. Client-side checks (typed confirmation matching, parameter ranges) are conveniences.
- It keeps no secret and stores no body in browser storage.

## 14. Choices

| # | Choice | Status | Why | Rejected |
|---|---|---|---|---|
| A1 | One backend image, four entrypoints | Decided (PO, 2026-11-16) | One artefact to version and ship | One image per entrypoint |
| A2 | api creates records; worker executes them | Decided (PO, 2026-11-16) | A request never waits for a long replay; a restart of api never interrupts one | Execute inside the request |
| A3 | PostgreSQL advisory locks to divide work | Decided (PO, 2026-11-16) | No extra coordinator; locks vanish with the connection | A separate lock service |
| A4 | One-minute smallest granularity, three stored tiers | Decided (PO, 2026-11-16; DR-013) | Bounded storage per queue; any report from minute to year | Store only days (loses the "last hour" view) |
| A5 | Capture ledger keyed by provider identity (DR-012) | Decided (PO, 2026-11-16) | Exact counts across redeliveries and restarts | In-memory counting |
| A6 | Settings from environment, secrets preferably from files | Decided (PO, 2026-11-16; SEC-011) | Works with every container platform | A settings service |
| A7 | MCP over streamable HTTP inside api | Decided (PO, 2026-11-16) | One listener, one auth path | A separate MCP process |
| A8 | Generated frontend client | Decided (PO, 2026-11-16) | Contract drift breaks the build | Hand-written calls |

## Open questions

None.

Decision records approved with this doc: DR-012, DR-013.

## Change log

| Version | Date | Change | Source |
|---|---|---|---|
| 0.1.0 | 2026-11-16 | First version, with DR-012 and DR-013 applied | Approved by the PO, 2026-11-16 |
| 0.1.0 | 2026-11-16 | Three identity-provider endpoint settings (unreleased, no bump) | DR-015 |
| 0.1.0 | 2026-12-12 | MARITES_CLOCK_OFFSET_FILE setting (unreleased, no bump) | DR-017 |
| 0.1.0 | 2026-12-12 | `migrate` performs master-key rotation (§1, §8) (unreleased, no bump) | DR-018 |
| 0.1.0 | 2026-12-13 | §3 read-only broker calls retried; §8 MARITES_OTLP_ENDPOINT; §9.1 rate limit per process; §9.3 trace context (unreleased, no bump) | DR-020 |
| 0.1.0 | 2026-12-13 | Open questions section: references to the retired register removed (unreleased, no bump) | DR-022 |
| 0.2.0 | 2026-12-19 | §8.1 *Form of the values*; one open question on broker profiles from MARITES_CONFIG_FILE | DR-024 |
| 0.3.0 | 2026-12-19 | §8 MARITES_DATABASE_MAINTENANCE_URL is required for `migrate` | DR-026 |
| 0.5.0 | 2026-12-19 | §8: the frontend image reads MARITES_ENTRA_AUTHORITY_URL | DR-028 |
| 0.13.0 | 2026-12-20 | §8.1: the secret reference file, and broker profiles from MARITES_CONFIG_FILE applied by `migrate`; the open question is closed | DR-036 |
| 0.14.0 | 2026-12-20 | §3: a list over several brokers reads each on its own | DR-037 |
