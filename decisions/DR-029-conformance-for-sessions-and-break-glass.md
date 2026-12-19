---
id: DR-029
title: What the conformance suite needs to test sessions and the break-glass admin
status: Decided
date: 2026-12-19
---

## Context

Writing the cases of milestone M1.2 (TC-IAM-004, TC-IAM-006, TC-IAM-007, TC-SEC-103, TC-SEC-104, TC-SEC-109, TC-SEC-121) showed three places where DOC-VERIFY cannot be carried out as written:

- FR-IAM-006.AC3 and SEC-009 need the suite to see that an audit record of each break-glass attempt exists. The only way a black-box case may read audit records is `listAuditRecords` (DOC-VERIFY §1), and no milestone before M3 builds it.
- FR-IAM-006.AC1 needs a backend with both identity providers disabled, and FR-IAM-006.AC2 a backend with no break-glass secret. The reference setup has one backend, with both identity providers enabled and a secret configured.
- FR-IAM-006.AC4 and FR-IAM-007.AC2 need time to pass: PRM-BREAK-GLASS-ATTEMPT-WINDOW (15 minutes) and PRM-SESSION-MAX-AGE (8 hours). Clock control exists (MARITES_CLOCK_OFFSET_FILE, DR-017), but the reference setup does not yet set it, and the suite has no way to write the file.

## Decision

Decided by the PO on 2026-12-19.

1. **`listAuditRecords` is built in milestone M1**, with the sessions and the break-glass admin, exactly as `contract/openapi.yaml` describes it, with all its filters. Until later milestones record more actions, it returns the sign-in actions only. M3 builds nothing new on it.
2. **Two more backends join the reference setup**, both run with the entrypoint `api`, on the same Marites database, after `migrate`, and both behind the gateway, so that plain HTTP from them is trusted as for the main backend (SEC-016):

   | Service | Differs from `backend` | Gateway port | Serves |
   |---|---|---|---|
   | `backend-no-identity-provider` | MARITES_GOOGLE_ENABLED and MARITES_ENTRA_ENABLED are `false` | 8081 | FR-IAM-006.AC1 |
   | `backend-no-break-glass` | MARITES_BREAK_GLASS_SECRET is not set | 8082 | FR-IAM-006.AC2 |

3. **Every backend of the reference setup sets MARITES_CLOCK_OFFSET_FILE** to one shared file. `conformance/run.py` creates it with `0` before the setup starts. The suite only ever raises the offset, and a case that moves time reads the current offset and adds to it, so cases do not depend on their order.
4. **A case that uses up the break-glass attempts moves time past PRM-BREAK-GLASS-ATTEMPT-WINDOW before it ends**, so that later cases can still sign in as the break-glass admin.
5. **Failed break-glass attempts are counted in the Marites database** (SEC-009), so every process of one installation shares one count, however many `api` processes run.

## Consequences

- Every M1.2 criterion runs exactly as written, and the suite stays a black box.
- M1 grows by one operation. It is a read with no side effects, behind the capability `audit.read`, which Support and Admin hold.
- A run starts three backends instead of one. Only one runs the worker; they share the database, so the run takes a little longer but needs no more seeding.
- An installation with several `api` processes still allows PRM-BREAK-GLASS-MAX-ATTEMPTS failed attempts per window in all, not per process.
- Because time only moves forward, a case cannot rely on a session made by an earlier case still being valid.

## Alternatives rejected

- **Read the audit table in the Marites database.** DOC-VERIFY §1 allows it only where a criterion says so, and these do not. It would also check how a variant stores records, not what it serves.
- **Record the audit part as `not_run` until M3.** M1's recorded run could not show TC-IAM-006 and TC-SEC-109 passing, so M1 could not be closed.
- **Restart the one backend with other settings in the middle of the run.** Cases would depend on their order, and a failed restart would fail every later case.
- **Count failed attempts in each process.** Every extra process would give an attacker PRM-BREAK-GLASS-MAX-ATTEMPTS more guesses per window.
- **Run the extra backends with `all`.** Three workers would share one database for no case's benefit.
- **Move the clock back after a case.** DR-017 allows only a non-negative offset, and moving back would bring expired sessions back to life.

## Affects

DOC-SECURITY SEC-009; DOC-VERIFY §2, §5 (notes of TC-IAM-006 and TC-IAM-007); `conformance/compose.yaml`; `conformance/seed/gateway.conf`; `conformance/run.py`; `delivery/milestones.yaml` M1. Version bump: minor (0.6.0).

## Supersedes (old set)

none
