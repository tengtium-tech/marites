---
id: DOC-VERIFY
title: Verification
version: 0.15.1
status: Decided
---

# Verification

## Purpose

How a variant proves it implements the spec. This doc defines the conformance suite: its levels, its environments, every test case, how a run is recorded, and when a stage, a variant and an item count as done. An item becomes `Verified` only through a recorded passing run of a case listed here (CONV-013).

## Depends on

- DOC-CONV — TC IDs, test-case template (§7.6), CONV-013, CONV-031, specgen checks
- DOC-GLOSSARY — terms
- DOC-PRODUCT — stages and when a stage is complete (§3)
- DOC-REQ — every acceptance criterion and parameter
- DOC-DOMAIN, DOC-PROVIDERS, DOC-SECURITY, DOC-API, DOC-UX, DOC-ARCH — the items the cases check
- DR-014 — the `conformance/` folder
- DR-015 — identity-provider endpoint settings

## Facts owned here

- The levels of the conformance suite and what each may touch (§1).
- The reference environment and its profiles, including the reference compose setup (§2).
- The harness the cases rely on (§3).
- How cases run across providers (§4).
- Every test case (`TC-…`) and what it covers (§5, §6, §7, §8).
- The format of a recorded run (§9).
- The definition of done for a stage and for a variant (§10).

---

## 1. Levels

| Level | Runs against | May touch | Written in |
|---|---|---|---|
| `backend-http` | A backend variant, through `contract/openapi.yaml` only | The API; the reference environment's brokers and databases, to set up and to observe | the backend suite (DR-014) |
| `provider-integration` | As `backend-http`, once per provider (§4) | As `backend-http` | the backend suite |
| `frontend-contract` | A frontend variant's build | Its generated client and the contract | the frontend suite (DR-014) |
| `frontend-e2e` | A frontend variant in a browser, paired with a conforming backend | The browser only, plus the reference environment to set up | the frontend suite |

**Black box.** No case reads a backend's code, logs it does not expose, or its database, except where a criterion says so (for example FR-AUD-003.AC2 and NFR-SEC-001.AC2, which inspect the Marites database directly). A case that needs internal state is a sign that the criterion is wrong, and is raised as an open question.

## 2. Reference environment

The reference compose setup is `conformance/compose.yaml` (DR-014). Profiles:

| Profile | Adds | Used by |
|---|---|---|
| `core` | Marites database (PostgreSQL); RabbitMQ 3.13.x and RabbitMQ 4.x, each with the management plugin; a mock OpenID provider standing in for Google and for Microsoft Entra ID; the backend under test (`migrate`, then `all`); the frontend under test; a gateway, the reverse proxy of DOC-ARCH §9.1 and the only trusted proxy | every case |
| `archive` | A second PostgreSQL as the message archive | archive cases |
| `faults` | A fault proxy between the backend and each broker and the Marites database, able to delay, drop and cut connections and to hold back broker confirmations | cases marked *faults* |
| `ai` | A scripted stub AI provider that returns fixed answers and records every request it receives; an MCP test client | assistant cases |
| `asb` | The Azure Service Bus emulator | S6 |
| `gps` | The Google Pub/Sub emulator | S7 |

- A service or a seed joins `conformance/compose.yaml` with the first case that uses it (DR-027), so the file can hold less than this section lists.
- The backend image takes the entrypoint of DOC-ARCH §2 as its argument. The frontend image serves on port 8080.
- Ports are published on the local machine only. The backend is also published past the gateway, so that a case can be a client that is not a trusted proxy (SEC-016).
- Every image is pinned to an exact tag in `conformance/compose.yaml`. The tags are chosen when the suite is first built (the first milestone) and recorded there; this doc names only the version lines.
- The setup seeds: a break-glass secret (FR-IAM-006), a minimal-permission broker user per provider holding exactly the permission table rows (SEC-020), one broker user missing each row in turn (FR-BRK-003.AC2), and one identity in the mock OpenID provider per role.
- The backend under test points MARITES_GOOGLE_ISSUER, MARITES_GOOGLE_JWKS_URL and MARITES_ENTRA_AUTHORITY_URL at the mock OpenID provider (DR-015). Nothing else differs from a production build.
- The mock OpenID provider is part of the suite, in `conformance/mock-openid/`. It serves a Google issuer and a Microsoft Entra ID authority `<authority>/<tenant>/v2.0`, each with its OpenID configuration and keys. Its signing key is a public test key in `conformance/seed/`, so a case signs the ID tokens it needs, and signs a token with a bad signature with another key. Its identities, one per role and the same for both identity providers, are in `conformance/seed/identities.json`. The frontend cases answer the browser's requests to its Microsoft Entra ID authority themselves: the OpenID configuration, the authorization endpoint and the token endpoint. They sign the ID token with the same key, and refuse a request that is not the one DOC-API §3 describes: response type `code`, the answer in the fragment, the redirect URI `<MARITES_PUBLIC_URL>/sign-in`, a `state`, a nonce, and an S256 code challenge that the code verifier matches (DR-032).
- Besides `backend`, these backends run the entrypoint `api` on the same Marites database, behind the gateway: `backend-no-identity-provider`, with both identity providers disabled, on gateway port 8081, `backend-no-break-glass`, with no break-glass secret, on gateway port 8082 (DR-029), `backend-no-google`, with Google disabled, on gateway port 8083, and `backend-no-entra`, with Microsoft Entra ID disabled, on gateway port 8084 (DR-032), and `backend-other-master-key`, with another master key and no previous key, on gateway port 8085 (DR-038). The gateway serves the web UI on each of these ports too. A case uses `backend-other-master-key` only for broker profiles it created itself, deletes them before it ends, and never lists queues through it.
- Every backend sets MARITES_CLOCK_OFFSET_FILE to one shared file, which `conformance/run.py` creates with `0`. A case only raises the offset, by adding to its current value; it never lowers it (DR-029).
- The frontend cases replace the script of Google Identity Services with a stand-in that returns an ID token of the mock, because that script always talks to Google. Neither stand-in shows that a real identity provider accepts the web UI's requests. A person checks the first real sign-in with each identity provider once per variant, and the variant's documents record it (DR-028).

**What the suite knows about a variant.** Besides its two images, only the file `conformance.json` at the root of its repository (DR-027):

| Field | Meaning |
|---|---|
| `variant` | The variant's name (DR-023) |
| `tables` | The table of each insert-only and append-only entity of the Marites database |
| `frontendBuild` | The command that builds the frontend, run in the variant's repository; `{spec}` stands for a folder that holds `contract/` |

**Reference host for performance cases** (TC-PERF-001, TC-PERF-002): one machine with 4 vCPU, 8 GiB of memory and SSD storage, running the whole `core` profile, the backend under test and the traffic generator. A larger host only makes the targets easier.

**Known risks.**

- The Service Bus and Pub/Sub emulators may not behave like the real services, for example in dead-letter handling and counts. TC-CMN-901 runs every provider-integration case once against the emulator and once against the real service and reports each difference; a difference that contradicts `model/providers.yaml` changes it by a decision record (DOC-PROVIDERS §3).

## 3. Harness

| Tool | Does |
|---|---|
| Traffic generator | Publishes a known number of messages with known bodies and properties; runs consumers that acknowledge, refuse without returning, return to the queue, or let messages expire, in known numbers |
| Broker observer | Reads depth, bodies and properties straight from the broker through its own tools, independently of Marites |
| Fault proxy driver | Switches the `faults` profile's behaviours on and off during a case |
| Process control | Starts, stops and kills the backend's processes |
| Clock control | Moves the backend's clock forward for expiry and retention cases, by writing the file named by MARITES_CLOCK_OFFSET_FILE (DOC-ARCH §8; DR-017) |
| Log and response scanner | Collects every response, log line and audit record of a run, and searches them (NFR-SEC-001.AC1) |
| AI stub and MCP client | Record what reached the AI provider; call `/mcp` with a delegated credential |

## 4. Providers

- A `provider-integration` case runs once per provider whose stage the variant has reached (RabbitMQ from S1, Service Bus from S6, Pub/Sub from S7), with that provider's `model/providers.yaml` rows.
- Where the capability row says the feature is not supported, or its condition does not hold, the case expects `ERR-CAP-001` and an unchanged queue instead of the criterion's outcome (FR-CMN-001).
- RabbitMQ cases run on both 3.13.x and 4.x, side by side in the same run, with one result entry per version (§9; DR-034).
- A case creates the broker users and virtual hosts it needs through the broker's management API; the seed holds one user per broker, with every right (DR-034).
- A criterion written with one provider's numbers (for example FR-CAP-003.AC1) is run on the others with the same inputs, and with each count compared under that provider's exactness and accepted error.

## 5. Requirement cases

One case per requirement. **Each case runs every acceptance criterion it covers exactly as written in DOC-REQ**: the criterion's Given is the setup, its When is the action, its Then is the pass condition. Where a criterion names a parameter, the case reads the parameter's value from `listParameters` or DOC-REQ §1. Cases at `provider-integration` level follow §4. *Notes* add only what the criterion leaves to the harness.

Status of every case in this doc: Decided (doc default). A case becomes evidence only through a recorded run (§9).

| Case | Title | Level | Covers | Environment | Notes |
|---|---|---|---|---|---|
| TC-IAM-001 | Sign in with Google or Microsoft Entra ID | backend-http, frontend-e2e | FR-IAM-001: AC1, AC2, AC3 | core |  |
| TC-IAM-002 | Access only through an identity mapping | backend-http, frontend-e2e | FR-IAM-002: AC1, AC2, AC3 | core |  |
| TC-IAM-003 | Enforce the role → capability matrix | backend-http | FR-IAM-003: AC1, AC2, AC3 | core |  |
| TC-IAM-004 | Every request is authenticated | backend-http | FR-IAM-004: AC1, AC2 | core |  |
| TC-IAM-005 | Admin manages identity mappings | backend-http | FR-IAM-005: AC1, AC2, AC3, AC4 | core |  |
| TC-IAM-006 | Break-glass admin | backend-http | FR-IAM-006: AC1, AC2, AC3, AC4 | core | AC1 runs on `backend-no-identity-provider`, AC2 on `backend-no-break-glass`. Audit records are read with `listAuditRecords`. A case that reaches the attempt limit moves the clock past PRM-BREAK-GLASS-ATTEMPT-WINDOW before it ends (DR-029) |
| TC-IAM-007 | Session lifetime and sign-out | backend-http | FR-IAM-007: AC1, AC2 | core | AC2 moves the clock past PRM-SESSION-MAX-AGE, read from DOC-REQ §1 while no milestone has built `listParameters` (DR-029) |
| TC-BRK-001 | Manage broker profiles | backend-http | FR-BRK-001: AC1, AC2, AC3 | core |  |
| TC-BRK-002 | Check a broker before saving its profile | provider-integration | FR-BRK-002: AC1, AC2, AC3 | core |  |
| TC-BRK-003 | Preflight reports missing permissions and disabled features | provider-integration | FR-BRK-003: AC1, AC2, AC3 | core |  |
| TC-BRK-004 | Degraded features | backend-http | FR-BRK-004: AC1, AC2 | core |  |
| TC-BRK-005 | Several brokers at once | backend-http | FR-BRK-005: AC1 | core | The suite stops one RabbitMQ container, then starts it again (DR-037). |
| TC-QUE-001 | Live queue metadata | provider-integration | FR-QUE-001: AC1, AC2 | core |  |
| TC-QUE-002 | Stable queue id | backend-http | FR-QUE-002: AC1, AC2 | core |  |
| TC-QUE-003 | Recognise dead-letter queues | provider-integration | FR-QUE-003: AC1, AC2 | core |  |
| TC-QUE-004 | Admin override of dead-letter classification | backend-http | FR-QUE-004: AC1, AC2 | core |  |
| TC-QUE-005 | No dead-letter routing is not zero | backend-http | FR-QUE-005: AC1 | core |  |
| TC-MSG-001 | Peek | provider-integration | FR-MSG-001: AC1, AC2, AC3, AC4 | core |  |
| TC-MSG-002 | Show the dead-letter reason | provider-integration | FR-MSG-002: AC1 | core |  |
| TC-MSG-003 | Text and binary bodies | backend-http | FR-MSG-003: AC1, AC2 | core |  |
| TC-MSG-004 | Search archived messages | backend-http | FR-MSG-004: AC1, AC2 | core, archive |  |
| TC-MSG-005 | Show an archived message | backend-http | FR-MSG-005: AC1 | core, archive |  |
| TC-OPR-001 | Dry run before every recorded operation | backend-http | FR-OPR-001: AC1, AC2, AC3 | core |  |
| TC-OPR-002 | Typed confirmation | backend-http | FR-OPR-002: AC1, AC2 | core |  |
| TC-OPR-003 | Confirmation tokens | backend-http | FR-OPR-003: AC1, AC2, AC3, AC4, AC5 | core |  |
| TC-OPR-004 | Only a human confirms | backend-http | FR-OPR-004: AC1, AC2 | core |  |
| TC-OPR-005 | Operation record first | backend-http | FR-OPR-005: AC1, AC2 | core |  |
| TC-OPR-006 | Hold before acting, evidence before removing | backend-http | FR-OPR-006: AC1, AC2, AC3 | core |  |
| TC-OPR-007 | Replay | provider-integration | FR-OPR-007: AC1, AC2, AC3, AC4 | core, faults | AC3 uses the faults profile to hold back publisher confirms. |
| TC-OPR-008 | Edit a text body before replay | backend-http | FR-OPR-008: AC1, AC2 | core |  |
| TC-OPR-009 | Discard selected messages | provider-integration | FR-OPR-009: AC1, AC2, AC3 | core |  |
| TC-OPR-010 | Select messages for replay | backend-http | FR-OPR-010: AC1, AC2 | core |  |
| TC-OPR-011 | Queues where returning a message is unsafe | provider-integration | FR-OPR-011: AC1, AC2, AC3 | core | Runs on RabbitMQ 3.13 and 4.x quorum queues. |
| TC-OPR-012 | Purge in purge runs | provider-integration | FR-OPR-012: AC1, AC2, AC3 | core |  |
| TC-OPR-013 | Bodies are never truncated | backend-http | FR-OPR-013: AC1, AC2 | core |  |
| TC-OPR-014 | Idempotent recorded operations | backend-http | FR-OPR-014: AC1, AC2 | core |  |
| TC-OPR-015 | One recorded operation per queue at a time | backend-http | FR-OPR-015: AC1 | core |  |
| TC-OPR-016 | Recovery after interruption | provider-integration | FR-OPR-016: AC1, AC2 | core, faults | Kills the worker process between a send and its recorded outcome. |
| TC-OPR-018 | Mark sent messages | provider-integration | FR-OPR-018: AC1, AC2 | core |  |
| TC-OPR-017 | Publish | provider-integration | FR-OPR-017: AC1, AC2, AC3 | core |  |
| TC-AUD-001 | What is audited | backend-http | FR-AUD-001: AC1, AC2 | core |  |
| TC-AUD-002 | Audit evidence | backend-http | FR-AUD-002: AC1, AC2 | core |  |
| TC-AUD-003 | Audit records are append-only | backend-http | FR-AUD-003: AC1, AC2, AC3 | core |  |
| TC-AUD-004 | Read the audit | backend-http | FR-AUD-004: AC1 | core |  |
| TC-AUD-005 | Read an operation record | backend-http | FR-AUD-005: AC1, AC2, AC3 | core |  |
| TC-CAP-001 | Turn capture on and off | backend-http | FR-CAP-001: AC1, AC2 | core |  |
| TC-CAP-002 | Capture does not disturb the adopter | provider-integration | FR-CAP-002: AC1 | core |  |
| TC-CAP-003 | Counts per queue and period | provider-integration | FR-CAP-003: AC1, AC2 | core |  |
| TC-CAP-004 | Redeliveries are not counted again | provider-integration | FR-CAP-004: AC1 | core |  |
| TC-CAP-005 | Operator-sent and operator-removed are separate | provider-integration | FR-CAP-005: AC1, AC2 | core | Also checks DR-002: a succeeded replay adds one to the dead-letter queue's operator-removed count. |
| TC-CAP-006 | Exact or approximate | provider-integration | FR-CAP-006: AC1, AC2 | core |  |
| TC-CAP-007 | Capture state | provider-integration | FR-CAP-007: AC1 | core |  |
| TC-CAP-008 | Capture starts when it is turned on | provider-integration | FR-CAP-008: AC1 | core |  |
| TC-CAP-009 | Counts survive restarts | provider-integration | FR-CAP-009: AC1 | core, faults | Kills the worker process while capture runs. |
| TC-CAP-010 | Counts do not depend on stored bodies | backend-http | FR-CAP-010: AC1 | core, archive |  |
| TC-STO-001 | The message archive is optional and off by default | backend-http | FR-STO-001: AC1, AC2 | core, archive |  |
| TC-STO-002 | Archive bodies only in the message archive | backend-http | FR-STO-002: AC1, AC2 | core, archive |  |
| TC-STO-003 | Archiving per captured queue | backend-http | FR-STO-003: AC1 | core, archive |  |
| TC-STO-004 | Archive retention and size limit | backend-http | FR-STO-004: AC1, AC2 | core, archive |  |
| TC-RPT-001 | Counts over time | backend-http | FR-RPT-001: AC1 | core |  |
| TC-RPT-002 | Granularities agree | backend-http | FR-RPT-002: AC1 | core |  |
| TC-RPT-003 | Honest gaps | backend-http | FR-RPT-003: AC1, AC2 | core |  |
| TC-AI-001 | AI provider settings | backend-http | FR-AI-001: AC1 | core, ai |  |
| TC-AI-002 | The assistant has exactly the user's permissions | backend-http | FR-AI-002: AC1, AC2, AC3 | core, ai |  |
| TC-AI-003 | The assistant prepares, the human confirms | backend-http, frontend-e2e | FR-AI-003: AC1, AC2 | core, ai |  |
| TC-AI-004 | Audit names the channel and the request | backend-http | FR-AI-004: AC1 | core, ai |  |
| TC-AI-005 | Broker data is untrusted | backend-http | FR-AI-005: AC1 | core, ai |  |
| TC-AI-006 | MCP server | backend-http | FR-AI-006: AC1, AC2 | core, ai |  |
| TC-AI-007 | Bodies reach the AI provider only when allowed | backend-http | FR-AI-007: AC1, AC2 | core, ai |  |
| TC-CMN-001 | Features follow the provider capability matrix | backend-http | FR-CMN-001: AC1 | core |  |
| TC-CMN-002 | Clients can discover what is available | backend-http | FR-CMN-002: AC1, AC2 | core |  |
| TC-CMN-003 | Errors carry a stable code | backend-http | FR-CMN-003: AC1 | core |  |
| TC-SEC-001 | Secrets are encrypted and never disclosed | backend-http | NFR-SEC-001: AC1, AC2 | core | Scans every response body, header, log line, audit record and error produced by the whole suite run, not only this case. |
| TC-SEC-002 | Secrets come only from the API or a secret reference | backend-http | NFR-SEC-002: AC1, AC2 | core |  |
| TC-SEC-003 | Master key rotation | backend-http | NFR-SEC-003: AC1 | core | In a Marites database of its own, the case starts the backend itself with `docker compose run`: K1, create a broker profile; `migrate` with K2 and K1 as previous; serve with K2 and K1, then K2 alone, and the profile works each time. The run's shared backend is not touched (DR-034) |
| TC-SEC-004 | A lost master key is stated, not hidden | backend-http | NFR-SEC-004: AC1 | core | As TC-SEC-003, then serve with a key that decrypts nothing: the profile reports that its credentials must be entered again, and its broker sees no connection from Marites (DR-034) |
| TC-REL-001 | No recorded operation without the Marites database | backend-http | NFR-REL-001: AC1 | core, faults |  |
| TC-PERF-001 | Capture rate | provider-integration | NFR-PERF-001: AC1 | core (performance host) |  |
| TC-PERF-002 | Capture does not slow the adopter's consumers | provider-integration | NFR-PERF-002: AC1 | core (performance host) |  |
| TC-A11Y-001 | WCAG 2.2 AA and keyboard-only use | frontend-e2e | NFR-A11Y-001: AC1, AC2 | core | Visits every page route of DOC-UX §2 as an Admin, a made-up identifier where the route has one, and signed out SCR-SIGN-IN and SCR-ACCESS-REFUSED; a placeholder counts as the screen. On each: the audit reports no level A or AA violation, and every control is reached with Tab, in reading order, with a visible focus indicator. AC2 for each task is shown by the UX-task cases (§7; DR-033) |
| TC-A11Y-002 | Reflow at 320 pixels | frontend-e2e | NFR-A11Y-002: AC1 | core | The pages of TC-A11Y-001 at 320 CSS pixels: no horizontal page scrolling, and the side navigation is collapsed into the menu. Each task at that width is shown by the UX-task cases (§7; DR-033) |
| TC-A11Y-003 | Warn before a confirmation token expires | frontend-e2e | NFR-A11Y-003: AC1, AC2 | core |  |
| TC-OPS-001 | Runs from the reference compose setup | backend-http | NFR-OPS-001: AC1 | core | The run starts from `docker compose up` with nothing else running: that is the clean machine. Through the gateway, sign in as the break-glass admin, create a broker profile for each RabbitMQ of the run and list its queues. **Passes** when each step answers as the contract says and a queue the case declared is listed (DR-034) |
| TC-OPS-002 | Schema changes are a separate step | backend-http | NFR-OPS-002: AC1 | core |  |
| TC-OPS-003 | Backup and restore | backend-http | NFR-OPS-003: AC1 | core (two hosts) |  |

## 6. Security control cases

One case per control in DOC-SECURITY §2. The pass condition is the control's **Check**.

| Case | Control | Level | Covers | Environment |
|---|---|---|---|---|
| TC-SEC-101 | Validate identity-provider tokens | backend-http | SEC-001 (its Check) | core |
| TC-SEC-102 | Identity is the pair (identity provider, subject) | backend-http | SEC-002 (its Check) | core |
| TC-SEC-103 | Sessions | backend-http | SEC-003 (its Check) | core |
| TC-SEC-104 | Cross-site request protection | backend-http | SEC-004 (its Check) | core |
| TC-SEC-105 | Deny by default | backend-http | SEC-005 (its Check) | core |
| TC-SEC-106 | Delegated credentials | backend-http | SEC-006 (its Check) | core |
| TC-SEC-107 | Channel restrictions | backend-http | SEC-007 (its Check) | core |
| TC-SEC-108 | Confirmation tokens are human-only | backend-http | SEC-008 (its Check) | core |
| TC-SEC-109 | Break-glass secret | backend-http | SEC-009 (its Check) | core |
| TC-SEC-110 | Secret encryption | backend-http | SEC-010 (its Check) | core |
| TC-SEC-111 | Where secrets come from | backend-http | SEC-011 (its Check) | core |
| TC-SEC-112 | Rotation and loss | backend-http | SEC-012 (its Check) | core |
| TC-SEC-113 | Secrets never leave | backend-http | SEC-013 (its Check) | core |
| TC-SEC-114 | Three database roles | backend-http | SEC-014 (its Check) | core |
| TC-SEC-115 | Database triggers | backend-http | SEC-015 (its Check) | core |
| TC-SEC-116 | Transport | backend-http | SEC-016 (its Check) | core |
| TC-SEC-117 | Untrusted broker data in the UI | frontend-e2e | SEC-017 (its Check) | core | The body part joins with Peek in M3; the queue name and the policy header are checked from M2 (DR-038). |
| TC-SEC-118 | Untrusted broker data for the assistant | backend-http | SEC-018 (its Check) | core |
| TC-SEC-119 | Idempotency keys belong to one principal | backend-http | SEC-019 (its Check) | core |
| TC-SEC-120 | Least privilege on brokers | backend-http | SEC-020 (its Check) | core |
| TC-SEC-121 | No caching of API responses | backend-http | SEC-021 (its Check) | core |
| TC-SEC-122 | Request rate limits | backend-http | SEC-022 (its Check) | core |

## 7. UX task cases

One `frontend-e2e` case per UX task in DOC-UX §7. Each runs the task twice: with the keyboard alone, and at a width of 320 CSS pixels. Each also runs the automated WCAG 2.2 audit on every screen the task visits (NFR-A11Y-001.AC1). **Passes** when the task is completed both ways with no horizontal page scrolling and the audit reports no level A or AA violation.

| Case | Task | Covers |
|---|---|---|
| TC-A11Y-101 | Sign in with either identity provider | UXT-001; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-102 | Find out why access is refused and what to send an Admin | UXT-002; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-103 | Sign in as the break-glass admin | UXT-003; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-104 | Add a broker profile and read its preflight | UXT-004; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-105 | Fix a degraded feature: see the missing permission, then rerun preflight | UXT-005; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-106 | Find a failing queue | UXT-006; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-107 | Mark or unmark a dead-letter queue | UXT-007; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-108 | Peek and read a message | UXT-008; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-109 | Discard selected messages | UXT-009; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-110 | Replay selected messages, editing one text body | UXT-010; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-111 | Replay the first *n* messages of a dead-letter queue | UXT-011; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-112 | Purge a queue over several purge runs | UXT-012; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-113 | Refresh an expiring confirmation without losing input | UXT-013; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-114 | Read an operation's outcomes and evidence | UXT-014; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-115 | Find who did something in the audit | UXT-015; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-116 | Give a person a role, change it, remove it | UXT-016; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-117 | Change an Admin-settable parameter | UXT-017; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-118 | Turn capture and archiving on for a queue | UXT-018; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-119 | Turn the message archive on | UXT-019; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-120 | Search archived messages and open one | UXT-020; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-121 | Read a queue's counts for the last day | UXT-021; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-122 | Report volume over a range, by granularity, with its data table | UXT-022; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-123 | Publish a message | UXT-023; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-124 | Ask the assistant about a queue, then confirm a replay it prepared | UXT-024; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-125 | Issue and revoke a delegated credential for an MCP client | UXT-025; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-126 | Connect an AI provider and choose body sharing | UXT-026; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-127 | Enter a broker's credentials again after a master-key loss | UXT-027; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |
| TC-A11Y-128 | Revoke another person's delegated credential | UXT-028; NFR-A11Y-001.AC2; NFR-A11Y-002.AC1 |

## 8. Measurement and contract cases

These cases do not check a requirement directly. They produce the evidence that `Decided` rows of `model/providers.yaml` depend on, or they check the contract itself.

| Case | Title | Level | Covers | Environment | Procedure and pass condition |
|---|---|---|---|---|---|
| TC-OPR-901 | Quorum queue read-and-return measurement | provider-integration | `returnSafety.rabbitmq` (DR-004, DR-007) | core | For RabbitMQ 3.13.x and 4.x, and for a dead-letter exchange set by queue argument and by policy, each with the dead-letter queue bound to match: declare a quorum queue with a delivery limit of 3; publish one message; read it without acknowledging and return it, five times. Record after each return: the queue's depth, the dead-letter queue's depth, and the message's dead-letter record. **Passes** when the record is complete for all four combinations. The result decides, by a DR, whether quorum queues stay return-unsafe |
| TC-CAP-901 | Accepted error of approximate counts, RabbitMQ | provider-integration | `counts.rabbitmq` `acceptedError` | core | Run known traffic (in, out, dead-lettered) for PRM-CAPTURE-SOAK-DURATION; compare each approximate count per period with the known number. **Passes** when the per-period differences are recorded. The PO sets `acceptedError` from them |
| TC-CAP-902 | Accepted error of approximate counts, Service Bus | provider-integration | `counts.azure_service_bus` `acceptedError` | core, asb | As TC-CAP-901, against the emulator and once against a real namespace |
| TC-CAP-903 | Accepted error of approximate counts, Pub/Sub | provider-integration | `counts.google_pubsub` `acceptedError` | core, gps | As TC-CAP-901, against the emulator and once against a real project |
| TC-CMN-901 | Emulator fidelity | provider-integration | PCAP-ASB-*, PCAP-GPS-* | asb, gps | Run every provider-integration case once against the emulator and once against the real service. **Passes** when every case has the same result on both, or each difference is listed |
| TC-CMN-902 | Every response matches the contract | backend-http | FR-CMN-003; DOC-API §2, §8 | core | During a full suite run, validate every response against `contract/openapi.yaml` and every error against its `contract/errors.yaml` row. **Passes** with no mismatch |
| TC-CMN-903 | The frontend is built from the contract | frontend-contract | DOC-ARCH §13 | — | Generate the client from `contract/openapi.yaml` and build the frontend; then rename one response field in a copy of the contract and build again. **Passes** when the first build succeeds and the second fails |
| TC-CMN-904 | Generated contract blocks are current | frontend-contract | CONV-004 | — | Run `tools/specgen_enums.py --check`. **Passes** with exit code 0 |
| TC-CMN-905 | Every API operation follows the role matrix | backend-http | SEC-005; `model/roles.yaml` `operations` | core | Call every operation as each role and each channel. **Passes** when each answer is allowed or `ERR-IAM-002` exactly as the matrix and channel restrictions say. Here and in TC-IAM-003, "allowed" is any answer except `ERR-IAM-001` and `ERR-IAM-002` (DR-028) |
| TC-CMN-906 | Trace context is continued | backend-http | DOC-ARCH §9.3 | core | Send a request with a valid `traceparent`, then one without. **Passes** when the first response's `Correlation-Id` equals the trace id sent, and the second is 32 lowercase hexadecimal characters |
| TC-CMN-907 | Read-only broker calls survive a short outage | provider-integration | DOC-ARCH §3 | faults | Drop the broker connection once, then list queues. Then drop it once during a discard. **Passes** when the list answers 200, and the discard's message outcome is `unresolved` with the message still on the queue |

## 9. Recorded runs

A run of the suite against a variant is recorded as one JSON file, committed under `generated/test-runs/<variant>/<spec version>/<run id>.json` (CONV-030):

| Field | Meaning |
|---|---|
| `variant` | The variant's name, which is its repository's name without `marites-` (DR-023) |
| `variantCommit` | The commit of the variant under test |
| `specVersion` | The spec version the variant pins |
| `suiteCommit` | The commit of the conformance suite |
| `startedAt`, `finishedAt` | UTC |
| `environment` | The profiles used and the exact image tags |
| `results` | One entry per case and provider: `case`, `provider` (where §4 applies), `rabbitmqVersion` (RabbitMQ only), `result` (`pass`, `fail` or `not_run`), `evidence` (path of the case's collected output) |

- An item is `Verified` when it names a case whose entry in the **latest** recorded run for the variant passed, for every provider that applies (CONV-013).
- A `fail` or `not_run` is never omitted from the record. A case without code is `not_run`.
- `conformance/run.py` runs the suite and writes the file. It is committed here after the spec version it ran against is released.
- The evidence is not committed, because it can hold logs. The variant's CI keeps it (DR-027).

## 10. Done

**A stage is complete for a variant** (DOC-PRODUCT §3) when one recorded run shows `pass` for:
- every case covering a `MUST` requirement whose stage is that stage or earlier, for every provider the stage has reached;
- every case in §6 for controls the stage uses, and every case in §7 for tasks of that stage or earlier;
- TC-CMN-902, TC-CMN-904 and TC-CMN-905.

A failing case for a `SHOULD` requirement does not block a stage when an OQ or DR records why (CONV-017).

**A backend variant is done** when every stage is complete for it.

**A frontend variant is done** when every `frontend-contract` and `frontend-e2e` case passes with it, paired with a backend variant that is done.

**The first variant** (C# backend with React frontend, DR-016) is done when both halves are done. No second variant starts before then (DOC-PRODUCT §3).

## Open questions

None open.

Decision records approved with this doc: DR-014, DR-015.

## Change log

| Version | Date | Change | Source |
|---|---|---|---|
| 0.1.0 | 2026-11-16 | First version | Approved by the PO, 2026-11-16 |
| 0.1.0 | 2026-12-12 | Clock control writes MARITES_CLOCK_OFFSET_FILE instead of a variant setting (unreleased, no bump) | DR-017 |
| 0.1.0 | 2026-12-12 | Patch: an ID range written out (wording only, found by `tools/specgen.py`) | Patch, no DR needed |
| 0.1.0 | 2026-12-13 | TC-SEC-121, TC-SEC-122, TC-CMN-906 and TC-CMN-907 added (unreleased, no bump) | DR-020 |
| 0.1.0 | 2026-12-13 | §2 *Known risks*; measurement cases no longer cite retired OQ IDs; open-questions section (unreleased, no bump) | DR-022 |
| 0.2.0 | 2026-12-19 | §9 and §10 no longer name `variants/` | DR-025 |
| 0.3.0 | 2026-12-19 | TC-AUD-005 covers FR-AUD-005.AC3 | DR-026 |
| 0.4.0 | 2026-12-19 | §2 and §9: `conformance.json`, the gateway, and how a run is made and kept | DR-027 |
| 0.5.0 | 2026-12-19 | §2: Google sign-in in the frontend cases; TC-CMN-905: the meaning of "allowed" | DR-028 |
| 0.6.0 | 2026-12-19 | §2: two more backends and the shared clock file; notes of TC-IAM-006 and TC-IAM-007 | DR-029 |
| 0.7.0 | 2026-12-19 | §2: the mock OpenID provider | DR-030 |
| 0.8.0 | 2026-12-19 | Cases of the role matrix, identity mappings, delegated credentials and rate limits; the `assistant` channel of TC-CMN-905 waits for the assistant (M7), the only issuer of its credentials (no change in meaning) | DR-031 |
| 0.6.1 | 2026-12-19 | Patch: the spec's CI sets MARITES_CLOCK_DIR; TC-SEC-103 has no placeholder test for the part that needs identity mappings (no change in meaning) | Patch, no DR needed |
| 0.9.0 | 2026-12-20 | §2: the frontend cases play the Microsoft Entra ID authority in the browser; two more backends, one per disabled identity provider; the web UI on every gateway port | DR-032 |
| 0.9.1 | 2026-12-20 | Patch: `conformance/run.py` installs the browser the frontend cases need; the version lines of `model/`, `contract/errors.yaml` and `delivery/milestones.yaml` that 0.9.0 missed | Patch, no DR needed |
| 0.10.0 | 2026-12-20 | §5: the pages TC-A11Y-001 and TC-A11Y-002 visit, and what they check | DR-033 |
| 0.11.0 | 2026-12-20 | §4: both RabbitMQ versions in one run, and cases make their own broker users; §5: the notes of TC-SEC-003, TC-SEC-004 and TC-OPS-001; TC-CMN-907 moves to M3 | DR-034 |
| 0.12.0 | 2026-12-20 | TC-BRK-004 and TC-CMN-001 move to M3 with FR-BRK-004 and FR-CMN-001 (`delivery/milestones.yaml`) | DR-035 |
| 0.13.0 | 2026-12-20 | No change to the cases; the version follows the spec | DR-036 |
| 0.13.1 | 2026-12-20 | The suite: the secret cases TC-SEC-001 to 004 and 110 to 113; a test may check more than one case | Patch |
| 0.13.2 | 2026-12-20 | The suite: the configuration folder of TC-SEC-002 is readable by the backend's container user on Linux | Patch |
| 0.14.0 | 2026-12-20 | TC-BRK-005 runs in `core` | DR-037 |
| 0.14.1 | 2026-12-20 | The suite: the queue cases TC-QUE-001 to 005 and TC-BRK-005 | Patch |
| 0.15.0 | 2026-12-22 | §2: `backend-other-master-key` on gateway port 8085; TC-SEC-117's body part waits for Peek (M3) | DR-038 |
| 0.15.1 | 2026-12-22 | The suite: the broker screen cases TC-A11Y-104, 105 and 127 | Patch |
