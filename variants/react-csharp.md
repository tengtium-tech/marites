---
id: DOC-VARIANT-REACT-CSHARP
title: Variant — React frontend with C# backend
version: 0.1.0
status: Decided
---

# Variant — React frontend with C# backend

## Purpose

The first variant of Marites (DR-016): a React frontend and a C# backend in one repository, `marites-react-csharp` (DR-023). This doc records the stack, the exact versions, the layout, and the commands to build, run and test. It owns nothing about behaviour; behaviour is the spec's.

## Depends on

- DOC-CONV — layout, versioning and pinning rules (§2, §9)
- DOC-ARCH — components, entrypoints, ports, stores, configuration and the choices this variant meets (§1–§3, §7, §8, §9, §13, §14)
- DOC-VERIFY — the conformance suite and reference environment the variant is checked against (§1, §2, §10; DR-014)
- `contract/openapi.yaml` — the source of the generated frontend client and of the backend's served surface

## Facts owned here

- The spec version this variant pins.
- The stack, and the exact versions of the SDKs, runtimes, base images and key libraries.
- The repository layout and project structure.
- The build, run and test commands.
- The supported PostgreSQL major versions (DOC-ARCH §7.1).
- The metric names (DOC-ARCH §9.2).
- How this variant meets each choice in DOC-ARCH §14.

## 1. Pinned spec

| Item | Value |
|---|---|
| Spec version | `0.1.0` |
| How it is pinned | The repository has the spec repository as a git submodule at `spec/`, checked out at the tag `spec-v0.1.0`. Nothing from the spec is copied; the build reads `spec/contract/openapi.yaml` and `spec/model/` in place |
| Moving to a new spec version | Move the submodule to the new tag, regenerate, and pass that version's conformance suite (DR-014). A major bump means the variant must change to conform again (DOC-CONV §9) |

## 2. Repository

One repository, `marites-react-csharp` (DR-023). It builds two images, which meet only at `contract/openapi.yaml`:

| Folder | Holds | Image |
|---|---|---|
| `backend/` | The backend: `api`, `worker`, `all` and `migrate` (DOC-ARCH §2) | `marites-backend` |
| `frontend/` | The frontend: the static files of **web** (DOC-ARCH §1) | `marites-web` |

## 3. Versions

Every version below is the one to start from. Each is re-checked at the start of the milestone that first builds it, and a change is recorded in this doc's change log. *Evidence* names where the starting value came from; the earlier implementation is evidence of what built, not of what is right.

### 3.1 Backend

| Item | Version | Evidence |
|---|---|---|
| .NET SDK | `10.0.110`, `global.json` with `rollForward: latestPatch` | Q-08 (.NET 10). Runtime 10.0.10 matches EF Core 10.0.10 below. The earlier implementation's `global.json` pinned SDK `11.0.100` while targeting `net10.0`; that is not carried over |
| Target framework | `net10.0` | Q-08; earlier implementation |
| ASP.NET Core (minimal APIs, JWT bearer, OpenID Connect token validation) | `10.0.x`, same patch as the runtime | Shared framework |
| Entity Framework Core | `10.0.10` | Earlier implementation |
| Npgsql EF Core provider (`Npgsql.EntityFrameworkCore.PostgreSQL`) | the `10.0.x` line; exact patch chosen at S1 start | No evidence: the earlier implementation used SQLite, which the spec dropped (Q-19) |
| RabbitMQ client (`RabbitMQ.Client`) | `7.2.2` | Earlier implementation |
| Management HTTP API client | `HttpClient` with `System.Text.Json`; no extra library | Shared framework |
| Azure Service Bus (`Azure.Messaging.ServiceBus`) | chosen at S6 start | Not yet needed |
| Google Pub/Sub (`Google.Cloud.PubSub.V1`) | chosen at S7 start | Not yet needed |
| MCP server (`ModelContextProtocol.AspNetCore`) | chosen at S5 start | Not yet needed |
| Metrics (`OpenTelemetry.Extensions.Hosting`, `OpenTelemetry.Exporter.Prometheus.AspNetCore`) | chosen at S1 start | No evidence |
| JSON Schema validation (`JsonSchema.Net`) | `7.3.4` | Earlier implementation |
| YAML reading (`YamlDotNet`) | `16.3.0` | Earlier implementation; reads `spec/model/*.yaml` at build time |
| Unit and architecture tests | `xunit` `2.9.3`, `xunit.runner.visualstudio` `3.1.4`, `Microsoft.NET.Test.Sdk` `17.14.1`, `coverlet.collector` `6.0.4`, `TngTech.ArchUnitNET.xUnit` `0.13.5` | Earlier implementation |
| Base images | build: `mcr.microsoft.com/dotnet/sdk:10.0`; runtime: `mcr.microsoft.com/dotnet/aspnet:10.0`, both pinned by digest in the Dockerfile | Q-08 |

Package versions live in one `Directory.Packages.props` (central package management), so each appears once.

### 3.2 Frontend

| Item | Version | Evidence |
|---|---|---|
| Node.js | `22.x` LTS, `engines: ">=22.18.0"` | Earlier implementation |
| React, React DOM | `19.3.1` | Q-08; earlier implementation |
| TypeScript | `5.9.3`, `strict: true` | Q-08; earlier implementation |
| Vite, `@vitejs/plugin-react` | `7.2.0`, `5.1.0` | Earlier implementation |
| Routing (`react-router-dom`) | `7.9.5` | Earlier implementation |
| Server state (`@tanstack/react-query`) | `5.107.1` | Earlier implementation |
| Client generator (`orval`, `fetch` client, single file) | `8.47.0` | Earlier implementation. Generates both the types and the calls, so the earlier `openapi-typescript` step is dropped |
| Styling | `tailwindcss` `3.4.17` | Earlier implementation |
| Base images | build: `node:22-alpine`; runtime: `nginx:1.27-alpine`, both pinned by digest | Earlier implementation |

### 3.3 Stores

| Store | Supported major versions |
|---|---|
| Marites database (PostgreSQL) | 17 and 18. Both run in the conformance `core` profile for this variant |
| Message archive, PostgreSQL adapter | 17 and 18, in the `archive` profile |

## 4. Layout

```
spec/                               submodule, tag spec-v0.1.0
backend/                            see §4.1
frontend/                           see §4.2
.github/workflows/                  CI: build both, run the conformance suite, hygiene check (DEVELOPER.md §5)
```

### 4.1 `backend/`

```
global.json
Directory.Packages.props
Marites.slnx
src/
  Marites.Domain/                   entities, invariants, state machines; no package references
  Marites.Application/              use cases and the ports of DOC-ARCH §3
  Marites.Infrastructure/           adapters, one folder per port implementation:
    Brokers/RabbitMq/                 BrokerAdmin, MessageReader, MessageSender, CaptureSource, CounterReader
    Database/                         EF Core context, migrations, repositories, advisory locks
    Archive/Postgres/                 ArchiveStore
    Ai/                               AiProvider
    Secrets/                          master-key encryption (SEC-010), _FILE settings
  Marites.Api/                      HTTP endpoints for contract/openapi.yaml, the assistant, /mcp
  Marites.Worker/                   operation execution, capture, sampling, compaction, retention, reconciliation
  Marites.Host/                     the one executable; selects api | worker | all | migrate
tests/
  Marites.UnitTests/
  Marites.ArchitectureTests/        enforces the dependency rules below
deploy/Dockerfile
```

**Dependency rules** (checked by `Marites.ArchitectureTests`): Domain references nothing. Application references Domain only. Infrastructure, Api and Worker reference Application. Only Host references Infrastructure. No broker client type appears outside `Infrastructure/Brokers` (DOC-ARCH §3 rules).

### 4.2 `frontend/`

```
package.json, package-lock.json
orval.config.mjs                    input: ../spec/contract/openapi.yaml
tsconfig.json                       strict
vite.config.ts
src/
  api/generated/                    orval output; not committed, generated before every build
  routes/                           one folder per screen of DOC-UX (SCR-…)
  components/
  auth/
deploy/Dockerfile, deploy/nginx.conf
```

## 5. Commands

Fetch the pinned spec once, from the repository root: `git submodule update --init`.

### 5.1 Backend

Run from `backend/`.

| Task | Command |
|---|---|
| Build | `dotnet build Marites.slnx -c Release` |
| Unit and architecture tests | `dotnet test Marites.slnx -c Release` |
| Apply migrations | `dotnet run --project src/Marites.Host -c Release -- migrate` |
| Run api and worker in one process | `dotnet run --project src/Marites.Host -c Release -- all` |
| Add a migration | `dotnet ef migrations add <NNNN>_<name> --project src/Marites.Infrastructure --startup-project src/Marites.Host` |
| Build the image | `docker build -f deploy/Dockerfile -t marites-backend:<version> .` |

Settings come from the environment exactly as DOC-ARCH §8 lists them; `_FILE` forms are read by a configuration source in `Infrastructure/Secrets`.

**Migrations.** EF Core orders migrations by their timestamp prefix, not by name. Each migration is named `<NNNN>_<name>` after EF's timestamp, and a unit test fails when the numbers do not increase in timestamp order, so the numbered, forward-only rule of DOC-ARCH §7.1 holds. The grants of SEC-014 and the triggers of SEC-015 are written in the migrations as SQL. A unit test compares the EF model with `../spec/model/data/entities.schema.json`.

### 5.2 Frontend

Run from `frontend/`.

| Task | Command |
|---|---|
| Install | `npm ci` |
| Generate the client | `npm run generate` (runs `orval`) |
| Type-check | `npm run typecheck` (`tsc --noEmit`) |
| Build | `npm run build` (runs `generate` first) |
| Run against a backend | `npm run dev`, with `/api` proxied to the backend by `vite.config.ts` |
| Build the image | `docker build -f deploy/Dockerfile -t marites-web:<version> .` |

### 5.3 Conformance

The variant is done when both images pass the suite of the pinned spec version (DOC-VERIFY §10). The suite, its compose setup and its run commands are owned by DOC-VERIFY and live in `spec/conformance/` (DR-014). The variant's only part is to supply its two images under the variables that `conformance/compose.yaml` defines for the backend and the frontend under test.

DOC-VERIFY §3 *Clock control* uses MARITES_CLOCK_OFFSET_FILE (DR-017), read by the `Clock` adapter in `Marites.Infrastructure`.

## 6. Metrics

Served at `/metrics` on MARITES_ADMIN_LISTEN_ADDR (DOC-ARCH §9.2). Not part of the conformance contract in v1. No label carries a secret, a body or a message property (SEC-013).

| Metric | Type | Labels |
|---|---|---|
| `marites_http_requests_total` | counter | `operation` (the `operationId`), `status` |
| `marites_http_request_duration_seconds` | histogram | `operation` |
| `marites_operations_total` | counter | `kind` (replay, discard, purge, publish), `final_state` |
| `marites_operation_messages_total` | counter | `kind`, `outcome` |
| `marites_capture_messages_total` | counter | `provider` |
| `marites_capture_batch_seconds` | histogram | `provider` |
| `marites_broker_calls_total` | counter | `provider`, `port`, `result` (ok or the adapter failure class of DOC-ARCH §3) |
| `marites_worker_locks_held` | gauge | `work` (the work kinds of DOC-ARCH §2) |
| `marites_archive_bytes` | gauge | none |

## 7. How this variant meets DOC-ARCH §14

| Choice | How |
|---|---|
| A1 One backend image, four entrypoints | `Marites.Host` is the only executable; its first argument selects `api`, `worker`, `all` or `migrate`. One `marites-backend` image |
| A2 api creates records; worker executes them | `Marites.Api` creates the operation record in the request and returns; `Marites.Worker` picks up non-final records |
| A3 Advisory locks | `pg_try_advisory_lock` on a dedicated connection per lock in `Infrastructure/Database`, with the keys of DOC-ARCH §2 |
| A4 Minute granularity, three stored tiers | Rollup tables per tier in the Marites database; compaction in `Marites.Worker` |
| A5 Capture ledger | The ledger table of DR-012, written in the same transaction as the count, before the broker acknowledgement |
| A6 Settings from environment, secrets from files | .NET configuration from environment variables, the `_FILE` source, then MARITES_CONFIG_FILE, validated at startup |
| A7 MCP inside api | `ModelContextProtocol.AspNetCore` mapped at `/mcp` in `Marites.Api`; tools generated at build time from `spec/contract/openapi.yaml` |
| A8 Generated frontend client | `orval` output is the only way the frontend calls the API. The assistant's event stream (`sendAssistantMessage`) is read with the generated request and response types and one stream reader, because the generated `fetch` client returns whole bodies |

## 8. Differences from the design baseline

The frontend starts from DOC-DESIGN. Each place it differs is listed here with its reason, when it is built (DR-021).

| Screen or token | Difference | Reason |
|---|---|---|
| — | none yet | — |

## Open questions

None open.

## Change log

| Version | Date | Change | Source |
|---|---|---|---|
| 0.1.0 | 2026-12-12 | First version, with DR-016 | Approved by the PO, 2026-12-12 |
| 0.1.0 | 2026-12-12 | Clock control points at MARITES_CLOCK_OFFSET_FILE | DR-017 |
| 0.1.0 | 2026-12-12 | Patch: evidence word removed (wording only, found by `tools/specgen.py`) | Patch, no DR needed |
| 0.1.0 | 2026-12-13 | §8 *Differences from the design baseline* added (unreleased, no bump) | DR-021 |
| 0.1.0 | 2026-12-13 | Open questions section: references to the retired register removed (unreleased, no bump) | DR-022 |
| 0.1.0 | 2026-12-13 | Renamed from `csharp-react.md`; one repository `marites-react-csharp` with `backend/` and `frontend/` (§2, §4, §5) (unreleased, no bump) | DR-023 |
