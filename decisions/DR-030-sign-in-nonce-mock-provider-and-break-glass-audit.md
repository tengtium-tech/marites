---
id: DR-030
title: Where a sign-in nonce is kept, the mock OpenID provider, and how a failed break-glass sign-in is audited
status: Decided
date: 2026-12-19
---

## Context

Planning the cases of Google and Microsoft Entra ID sign-in (FR-IAM-001, FR-IAM-002, SEC-001, SEC-002) showed three places where the spec is silent:

- `startSignIn` returns a nonce and its `expiresAt`, and DOC-API §3 says a nonce is used once. No entity keeps the nonce, no parameter says how long it lives, and nothing says that a nonce issued by one `api` process must be accepted by another.
- DOC-VERIFY §2 names "a mock OpenID provider" and nothing more. TC-SEC-101 needs ID tokens with a bad signature, a wrong issuer, a wrong audience, a past expiry and a wrong nonce; TC-SEC-102 and FR-IAM-002.AC2 need tokens with chosen claims. A mock that only issues well-formed tokens for fixed users cannot give them.
- FR-AUD-001 lists "sign-in (successful or refused)" and "break-glass sign-in" as actions, and the action list has both `sign_in_refused` and `break_glass_sign_in`. Nothing says which one a refused break-glass sign-in uses. The first variant chose `break_glass_sign_in` with result `refused` (its decision 006).

## Decision

Decided by the PO on 2026-12-19.

1. **A sign-in nonce is an entity, ENT-SignInNonce**, kept in the Marites database, written `mutable`:

   | Field | Meaning |
   |---|---|
   | `id` | UUID |
   | `nonceHash` | SHA-256 of the nonce; the nonce itself is not stored |
   | `createdAt` | When `startSignIn` issued it |
   | `expiresAt` | `createdAt` + PRM-SIGN-IN-NONCE-MAX-AGE |
   | `usedAt` | When a `signIn` presented it; unset until then |

   The nonce is at least 128 random bits. The first `signIn` whose ID token carries it uses it up, whatever the outcome, and sets `usedAt`. A token whose nonce is unknown, expired or already used is refused with `ERR-IAM-001` (SEC-001). Retention deletes a nonce once it is used or expired and older than PRM-SIGN-IN-NONCE-MAX-AGE (DOC-DOMAIN §9).

2. **A new parameter in DOC-REQ §1:**

   | ID | Meaning | Default | Range | Unit | Admin-settable | Status | Source |
   |---|---|---|---|---|---|---|---|
   | PRM-SIGN-IN-NONCE-MAX-AGE | How long a sign-in nonce can be used | 10 | fixed | minutes | no | Decided | DR-030 |

3. **The mock OpenID provider is part of the suite**, in `conformance/`, and joins the `core` profile with these cases (DR-027):
   - It serves, for Google, an issuer with its OpenID configuration and keys, and, for Microsoft Entra ID, `<authority>/<tenant>/v2.0` with its OpenID configuration and keys. The backends point MARITES_GOOGLE_ISSUER, MARITES_GOOGLE_JWKS_URL and MARITES_ENTRA_AUTHORITY_URL at it (DR-015).
   - Its signing key is a public test key in `conformance/seed/`. The suite signs the ID tokens a case needs with that key, and signs a "bad signature" token with another key.
   - It holds one identity per role (DOC-VERIFY §2): a subject and an email for each of Viewer, Support and Admin, the same for both identity providers.
   - The authorization endpoints the frontend cases need are added with those cases (milestone M1, web UI).

4. **A refused break-glass sign-in is audited as `break_glass_sign_in` with result `refused`** and the error code of the refusal. `sign_in_refused` is only for a Google or Microsoft Entra ID sign-in. FR-AUD-001 and SEC-009 say so.

## Consequences

- Nonces work across any number of `api` processes, and a replayed ID token is refused even within its own lifetime.
- The database gains one table. A variant adds it with a new migration.
- The suite can build every token SEC-001's Check names without depending on a third-party mock's behaviour. The mock stays small: discovery documents and keys, until the frontend cases need more.
- The audit record of a refused break-glass attempt is the same in every variant, so a case or a report can count them the same way.

## Alternatives rejected

- **A signed nonce that needs no storage.** It cannot be used only once without remembering which ones were used, which is storage again.
- **Keep nonces in each process's memory.** A nonce issued by one process would be refused by another behind the same gateway.
- **An existing mock OpenID server image.** It issues tokens it considers valid; tokens with a wrong issuer, audience or expiry would still have to be signed by the suite, so the suite would need its key either way.
- **Audit a refused break-glass attempt as `sign_in_refused`.** Counting failed break-glass attempts (SEC-009, DR-029) would then need the details of each record to tell them apart from identity-provider refusals.

## Affects

DOC-REQ §1 (new parameter), FR-AUD-001; DOC-SECURITY SEC-001, SEC-009; DOC-DOMAIN §1, §9; `model/data/entities.schema.json` (ENT-SignInNonce); DOC-API §3; DOC-VERIFY §2; `conformance/compose.yaml`, `conformance/seed/`. Version bump: minor (0.7.0).

## Supersedes (old set)

none
