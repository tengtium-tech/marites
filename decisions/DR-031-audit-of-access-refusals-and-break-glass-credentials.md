---
id: DR-031
title: How an access refusal is audited, and the break-glass admin holds no delegated credentials
status: Decided
date: 2026-12-19
---

## Context

Planning the role matrix, identity mappings and delegated credentials (FR-IAM-003, FR-IAM-005, SEC-005, SEC-006, SEC-007) showed two places where the spec is silent:

- FR-AUD-001 audits "a request refused because the role or channel lacks the access capability", and FR-IAM-003.AC2 says the audit record of the refusal is the only change. The AuditAction enum in `model/data/entities.schema.json` has no value for it, so no variant can write that record the same way.
- The break-glass admin holds the Admin row of the matrix (DOC-SECURITY §1), which includes `credentials.manage_own`. A delegated credential is bound to one user (SEC-006), and ENT-DelegatedCredential requires an `identityMappingId`. The break-glass admin has no identity mapping, so nothing says what `issueDelegatedCredential`, `listOwnDelegatedCredentials` or `revokeOwnDelegatedCredential` answer for it.

## Decision

Decided by the PO on 2026-12-19.

1. **A new audit action, `access_refused`**, for a request refused with `ERR-IAM-002` at step 4 of the access decision (DOC-SECURITY §1): the role lacks the operation's capability, or the channel is restricted from it. The record holds the principal and channel of the request, result `refused`, error code `ERR-IAM-002`, and the details `{"operationId": <the operation refused>, "capability": <the capability that was missing>}`. FR-AUD-001 names it.
   - An operation not built yet (DR-028) writes the same record when it refuses.
   - A request refused at step 1 (`ERR-IAM-001`, no valid credential) is not audited by this rule: there is no principal to record. Sign-in refusals keep their own actions (`sign_in_refused`, `break_glass_sign_in`).
2. **The break-glass admin holds the Admin row except `credentials.manage_own`.** It issues, lists and revokes no delegated credentials of its own: those three operations answer `ERR-IAM-002` for it, with an `access_refused` record. It keeps `credentials.manage_all`, so it can still revoke any user's credential in an emergency. `model/roles.yaml` says so under `breakGlass`, as `neverHolds: [credentials.manage_own]`.

## Consequences

- Every variant writes the same record for every refused request, so FR-IAM-003.AC2 and TC-IAM-003 can be checked the same way, and a report can count refusals by operation.
- An Admin who wants a credential for the assistant or an MCP client signs in as themselves, through an identity provider. Break-glass stays a recovery path, as FR-IAM-006 means it.
- The `capabilities` of a break-glass session no longer list `credentials.manage_own`.

## Alternatives rejected

- **Audit a refusal under the action of the operation refused** (for example `identity_mapping_change`, result `refused`). Read operations have no action of their own, so a refused `listAuditRecords` could not be recorded.
- **Bind a break-glass credential to no identity mapping.** SEC-006 evaluates each request with the user's current role and SEC-009 limits break-glass to the `ui` channel; a long-lived bearer credential for the recovery path would step around both.
- **Refuse with `ERR-CMN-001`.** The request is well formed; it is the principal that may not do it, which is what `ERR-IAM-002` means.

## Affects

DOC-REQ FR-AUD-001; DOC-SECURITY §1 (step 4), SEC-006; `model/data/entities.schema.json` (AuditAction gains `access_refused`; regenerated into `contract/openapi.yaml`); `model/roles.yaml` (`breakGlass.neverHolds`). Version bump: minor (0.8.0).

## Supersedes (old set)

none
