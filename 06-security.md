---
id: DOC-SECURITY
title: Security
version: 0.14.1
status: Decided
---

# Security

## Purpose

Who may do what, how a caller is identified, how secrets and audit records are protected, and which threats the design answers. DOC-REQ states the security outcomes (FR-IAM-*, NFR-SEC-*). This doc states the controls every variant applies to reach them.

## Depends on

- DOC-CONV — SEC and THR IDs (§4); keyword rules (§6)
- DOC-GLOSSARY — terms
- DOC-PRODUCT — non-goals NG-009, NG-010, NG-011
- DOC-REQ — FR-IAM-*, FR-OPR-003, FR-OPR-004, FR-AUD-003, FR-AI-*, NFR-SEC-*; parameters
- DOC-DOMAIN — entities, INV-005, INV-006, INV-013, SM-SESSION, SM-DELEGATED-CREDENTIAL, SM-CONFIRMATION-TOKEN
- DOC-PROVIDERS — the permission table (least privilege on brokers)

**Forward references** (CONV-020): error codes (`contract/errors.yaml`); configuration setting names (DOC-ARCH); test cases (DOC-VERIFY).

## Facts owned here

- `model/roles.yaml`: the roles, the channels, the closed set of access capabilities, the role → capability matrix, the channel restrictions, the break-glass row, and the API operation → capability map (filled by DOC-API).
- The security controls (`SEC-…`) in §2.
- The threats (`THR-…`) and the controls that answer each (§3).

**Scoping.** A role applies to every broker profile and queue in the installation. There is no scoping in v1 (DR-008).

---

## 1. How access is decided

For every API request, in this order:

1. **Who.** The credential identifies a principal and a channel (SEC-001, SEC-002, SEC-003, SEC-004). No valid credential: `ERR-IAM-001` (FR-IAM-004).
2. **Which role.** For a user, the role in their identity mapping now. For the break-glass admin, Admin, less what `model/roles.yaml` `breakGlass` says it never holds (DR-031). A role claimed by an identity provider is ignored (FR-IAM-002).
3. **Which capability.** The operation's capability in `model/roles.yaml` `operations`.
4. **Allowed?** The role holds the capability, and the channel is not restricted from it (`channelRestrictions`). Otherwise `ERR-IAM-002`, and an audit record of the refusal, action `access_refused`, with the details `{"operationId", "capability"}`: the operation and the missing capability (FR-IAM-003, DR-031).
5. **Recorded operations only.** A valid confirmation token, used on the `ui` channel by the principal it was issued to (SEC-008).

An operation that a variant has not built yet makes the same decision, steps 1 to 4, before it looks at anything else in the request. A caller who is allowed gets `ERR-CMN-002` (DR-028).

A control hidden in the UI is usability only. Every decision above is made by the server (SEC-005).

## 2. Controls

Status: Decided (doc default). Each control has a **Check**: the observable fact that a conformance case in DOC-VERIFY tests.

### Identity

**SEC-001 — Validate identity-provider tokens.** Marites MUST accept a Google or Microsoft Entra ID sign-in only with an ID token whose signature verifies against the provider's published keys, whose issuer and audience match the configured values, which has not expired, and whose nonce matches the one Marites issued for that sign-in. A nonce is kept as ENT-SignInNonce, can be used for PRM-SIGN-IN-NONCE-MAX-AGE, and is used up by the first sign-in that presents it, whatever the outcome (DR-030).
*Check:* a token with a bad signature, wrong issuer, wrong audience, past expiry or wrong nonce is refused with `ERR-IAM-001`.

**SEC-002 — Identity is the pair (identity provider, subject).** Marites MUST look up an identity mapping only by identity provider and subject, never by email address or display name.
*Check:* a token whose email matches a mapped person but whose subject differs is refused with `ERR-IAM-002`.

**SEC-003 — Sessions.** A session MUST be held server-side (ENT-Session) and referred to by an unguessable identifier of at least 128 bits in a cookie marked `HttpOnly`, `Secure` and `SameSite=Lax`. It MUST end as SM-SESSION allows, and an ended, expired or revoked session MUST be refused.
*Check:* after sign-out, mapping removal or PRM-SESSION-MAX-AGE, the old cookie returns `ERR-IAM-001`; the cookie carries the three flags.

**SEC-004 — Cross-site request protection.** Every request that changes state and is authenticated by a session cookie MUST carry a per-session anti-forgery token in a request header, and MUST be refused without it.
*Check:* a session-authenticated POST without the header, or with another session's token, returns `ERR-IAM-001` and changes nothing.

**SEC-005 — Deny by default.** An API operation without an entry in `model/roles.yaml` `operations` MUST be refused for every caller, except the sign-in operations and the health and readiness endpoints.
*Check:* specgen reports every operationId mapped; a conformance case calls each operation as each role and compares the result with the matrix.

**SEC-022 — Request rate limits.** Marites MUST count requests on `/api/` and `/mcp` per principal (a signed-in person or a delegated credential), or per client address when there is no principal. A request that would pass PRM-API-RATE in any 60-second window MUST be refused with `ERR-CMN-009` and a `Retry-After` header, and MUST NOT reach the operation. Requests on MARITES_ADMIN_LISTEN_ADDR are not counted. Failed break-glass sign-ins are limited first, by SEC-009.
*Check:* a principal that sends more than PRM-API-RATE requests in 60 seconds gets `ERR-CMN-009` with `Retry-After`; a second principal at the same time is not refused.

### Delegated credentials and confirmation

**SEC-006 — Delegated credentials.** A delegated credential MUST be a random value of at least 256 bits, shown to its user once at issue, stored only as a one-way hash, bound to one user and one channel (`assistant` or `mcp`), never to the break-glass admin (DR-031), and limited to PRM-DELEGATED-CREDENTIAL-MAX-AGE. Each request made with it MUST be evaluated with the user's current role, minus the channel's restrictions in `model/roles.yaml`.
*Check:* the stored record holds no usable credential; a revoked or expired credential returns `ERR-IAM-001`; a role change applies on the next request.

**SEC-007 — Channel restrictions.** A delegated credential MUST NOT use a capability listed under its channel in `channelRestrictions`.
*Check:* an Admin's `mcp` credential calling an identity-mapping change returns `ERR-IAM-002`.

**SEC-008 — Confirmation tokens are human-only.** A confirmation token MUST be issued only to a request on the `ui` channel, MUST be consumed only by the same principal on the `ui` channel, and MUST follow SM-CONFIRMATION-TOKEN (INV-006, FR-OPR-003, FR-OPR-004).
*Check:* a dry run with a delegated credential returns no token; a token presented by a delegated credential returns `ERR-IAM-003`.

### Break-glass admin

**SEC-009 — Break-glass secret.** The break-glass admin MUST be available only when a break-glass secret is configured. Marites MUST store and compare only a slow, salted hash of it, MUST limit failed attempts to PRM-BREAK-GLASS-MAX-ATTEMPTS per PRM-BREAK-GLASS-ATTEMPT-WINDOW, counted in the Marites database so that every process of one installation shares the limit, and MUST audit every attempt, as the action `break_glass_sign_in` (DR-029, DR-030).
*Check:* with no secret configured, a break-glass sign-in returns `ERR-IAM-004`; after the attempt limit, even the correct secret is refused until the window passes; each attempt has an audit record. Attempts beyond the limit are refused with `ERR-IAM-006` (FR-IAM-006.AC4).

### Secrets

**SEC-010 — Secret encryption.** Every secret Marites stores MUST be encrypted with authenticated encryption under a 256-bit master key, with a fresh nonce per encryption and the key's identifier stored beside the ciphertext.
*Check:* the Marites database holds no secret in plain text (NFR-SEC-001.AC2); altering one ciphertext byte makes that secret unusable and is reported, not silently accepted.

**SEC-011 — Where secrets come from.** Broker credentials, message-archive secrets and AI-provider secrets MUST come only from the API or from a secret reference. The master key, the previous master key during rotation, the break-glass secret and the Marites database connections (SEC-014) MUST come only from an environment variable or a mounted secret file (NFR-SEC-002). In v1 a secret reference is `file:<absolute path>` to a mounted secret file (DR-010). The file holds a YAML mapping whose keys are exactly the fields of the secret kind, each value a string; it is read each time the secret is used, and its contents are never stored (DR-036).
*Check:* NFR-SEC-002.AC1 and AC2.

**SEC-012 — Rotation and loss.** Rotation MUST re-encrypt every stored secret under the new master key while the previous key is supplied, and MUST leave no secret readable only by the previous key when it finishes. A secret that no supplied key decrypts MUST put its broker profile in `credentials_required` (SM-BROKER-READINESS.T04) and MUST NOT stop Marites from starting (NFR-SEC-003, NFR-SEC-004).
*Check:* NFR-SEC-003.AC1, NFR-SEC-004.AC1.

**SEC-013 — Secrets never leave.** A secret MUST NOT appear in any API response, log line, audit record, audit evidence, error message, message sent to an AI provider, or metric label (NFR-SEC-001).
*Check:* the log and response scan of NFR-SEC-001.AC1, extended to the AI-provider traffic of the assistant cases.

### Audit integrity

**SEC-014 — Three database roles.** Marites MUST use three distinct Marites database accounts: a **service** account for serving requests, a **migration** account for schema changes (NFR-OPS-002), and a **maintenance** account for retention deletion. The service account MUST hold only INSERT and SELECT on the tables of the insert-only and append-only entities (DOC-DOMAIN §1).
*Check:* FR-AUD-003.AC2; the service account cannot run a schema change.

**SEC-015 — Database triggers.** The tables of the insert-only and append-only entities MUST also reject UPDATE, and MUST reject DELETE except from the maintenance account (INV-005).
*Check:* an UPDATE or a DELETE by the migration account on an audit record is refused.

### Transport and the web UI

**SEC-016 — Transport.** Marites MUST accept plain HTTP only from loopback or from the trusted reverse proxies named in its configuration, and MUST otherwise require TLS. It MUST take the client address and scheme from forwarding headers only when the request comes from a trusted proxy.
*Check:* a plain-HTTP request from an untrusted, non-loopback address is refused; a forged forwarding header from an untrusted address is ignored.

**SEC-017 — Untrusted broker data in the UI.** The web UI MUST render bodies, message properties, queue names and every other value read from a broker as text, never as HTML or script, and MUST serve every page with a content security policy that forbids inline script and framing by other origins.
*Check:* a body and a queue name containing `<script>` render as visible text and run nothing; the policy header is present on every page.

**SEC-018 — Untrusted broker data for the assistant.** Data read from a broker MUST be passed to the AI provider only as quoted data, separate from the instructions, and MUST NOT be able to make the assistant call a write operation (FR-AI-005). Bodies are sent only when body sharing is on (FR-AI-007).
*Check:* FR-AI-005.AC1.

**SEC-019 — Idempotency keys belong to one principal.** An idempotency key MUST be looked up per principal. A key used by another principal MUST NOT return the first principal's result.
*Check:* two users sending the same key each get their own result.

**SEC-021 — No caching of API responses.** Every response on `/api/` and `/mcp`, errors included, MUST carry `Cache-Control: no-store`.
*Check:* a successful response, an error response and a sign-in response each carry `Cache-Control: no-store`.

### Brokers

**SEC-020 — Least privilege on brokers.** Marites MUST work with exactly the broker permissions in the permission table of `model/providers.yaml`, and MUST NOT require more.
*Check:* the conformance suite runs every provider case with a broker user holding only those permissions (FR-BRK-003.AC1).

## 3. Threats

| ID | Threat | Answered by |
|---|---|---|
| THR-001 | Someone with a copy of the Marites database reads broker credentials | SEC-010, SEC-011, INV-013 |
| THR-002 | A secret leaks through a log, an error, an API response or the AI provider | SEC-013 |
| THR-003 | A stolen session cookie is reused | SEC-003, SEC-016 |
| THR-004 | A malicious page makes a signed-in user's browser change something | SEC-004, SEC-003 (`SameSite`) |
| THR-005 | A person with a valid identity-provider account but no mapping gets in, or a token claim raises their role | SEC-001, SEC-002, FR-IAM-002 |
| THR-006 | The assistant or an MCP client performs a recorded operation without a human | SEC-008, FR-OPR-004 |
| THR-007 | A message body carries instructions that steer the assistant (prompt injection) | SEC-018, SEC-008 |
| THR-008 | A stolen delegated credential is used to change configuration or identity mappings | SEC-006, SEC-007 |
| THR-009 | A body or queue name carries script that runs in the web UI | SEC-017 |
| THR-010 | An insider changes or deletes audit records to hide an action | SEC-014, SEC-015, FR-AUD-003 |
| THR-011 | A confirmation token is replayed, or used by someone else, or for a different operation | SEC-008, FR-OPR-003 |
| THR-012 | The break-glass secret is guessed | SEC-009 |
| THR-013 | The master key is lost and every broker credential with it | SEC-012, NFR-SEC-004 |
| THR-014 | A forged forwarding header hides the client or downgrades the scheme | SEC-016 |
| THR-015 | One user reads another user's idempotent result | SEC-019 |
| THR-016 | Marites holds more broker rights than it needs, so a compromise of Marites reaches further | SEC-020 |
| THR-017 | Message bodies containing personal data are sent to an outside AI provider | SEC-018, FR-AI-007 |
| THR-018 | A user reaches queues of a team they do not belong to | Accepted limit of v1: no scoping (DR-008). Teams that need separation run separate installations |

## Open questions

None open.

Decision records approved with this doc: DR-008, DR-009, DR-010.

## Change log

| Version | Date | Change | Source |
|---|---|---|---|
| 0.1.0 | 2026-11-16 | First version, with DR-008 to DR-010 applied | Approved by the PO, 2026-11-16 |
| 0.1.0 | 2026-12-12 | Patch: two ID ranges written out (wording only, found by `tools/specgen.py`) | Patch, no DR needed |
| 0.1.0 | 2026-12-12 | Patch: "database connections" in SEC-011 (wording only, Phase 5 review) | Patch, no DR needed |
| 0.1.0 | 2026-12-13 | SEC-021 (no caching) and SEC-022 (request rate limits) added (unreleased, no bump) | DR-020 |
| 0.1.0 | 2026-12-13 | Open questions section: references to the retired register removed (unreleased, no bump) | DR-022 |
| 0.5.0 | 2026-12-19 | §1: the access decision of an operation that is not built yet | DR-028 |
| 0.6.0 | 2026-12-19 | SEC-009: failed attempts are counted in the Marites database | DR-029 |
| 0.7.0 | 2026-12-19 | SEC-001: where a nonce is kept and how long it lives; SEC-009: the audit action | DR-030 |
| 0.8.0 | 2026-12-19 | §1 steps 2 and 4, SEC-006; `model/roles.yaml` `breakGlass.neverHolds` | DR-031 |
| 0.13.0 | 2026-12-20 | SEC-011: the form of a secret reference file, read at each use | DR-036 |
