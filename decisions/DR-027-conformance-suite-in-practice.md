---
id: DR-027
title: What the conformance suite needs from a variant, and an error code for unexpected failures
status: Decided
date: 2026-12-19
---

## Context

Building the first cases of the conformance suite (milestone M0) showed places where DOC-VERIFY cannot be carried out as written, and one gap in the error catalogue:

- TC-SEC-114 and TC-SEC-115 check the tables of the insert-only and append-only entities. Each variant names its own tables (DOC-ARCH §7.1), and the suite has no way to know the names.
- TC-CMN-903 builds the frontend, and the suite has no way to know how a variant builds it.
- DOC-VERIFY §2 lists every service and seed of the `core` profile at once, but most serve cases of later milestones, and their details are only known when those cases are written. The list also lacks the reverse proxy that DOC-ARCH §9.1 requires.
- TC-CMN-902 and TC-CMN-903 need one working API operation and one response field the frontend reads. Milestone M0 has none.
- DOC-API §8 says every error response carries a code of `contract/errors.yaml`. No code fits a failure inside Marites itself.

## Decision

Decided by the PO on 2026-12-19.

1. A variant's repository has a file `conformance.json` at its root, which is all the suite knows about the variant besides its two images:

   | Field | Meaning |
   |---|---|
   | `variant` | The variant's name (DR-023) |
   | `tables` | The table of each insert-only and append-only entity of the Marites database |
   | `frontendBuild` | The command that builds the frontend, run in the variant's repository; `{spec}` stands for a folder that holds `contract/` |

2. The images meet the compose setup in one way: the backend image takes the entrypoint of DOC-ARCH §2 as its argument, and the frontend image serves on port 8080.
3. A service or a seed joins `conformance/compose.yaml` with the first case that uses it. M0 starts with PostgreSQL, `migrate`, the backend, the frontend, and a gateway: the reverse proxy of DOC-ARCH §9.1 and the only trusted proxy. The brokers join in M2 and the mock OpenID provider in M1.
4. The setup publishes its ports on the local machine only. The backend is also reachable past the gateway, so that a case can be an untrusted client (SEC-016).
5. `conformance/run.py` starts the setup, runs both suites, and writes the recorded run of DOC-VERIFY §9. A case without code is recorded as `not_run`. `conformance/seed/` holds the files the setup is seeded with.
6. The recorded run is committed to this repository after the spec version it ran against is released. Its evidence is not committed, because it can hold logs; the variant's CI keeps it.
7. Milestone M0 includes the operation `listSignInOptions`, and a frontend that reads `identityProviders` from it.
8. `contract/errors.yaml` gains the outcome `internal` and the code `ERR-CMN-010`:

   | Code | Status | Outcome | Retryable | Title | Remedy |
   |---|---|---|---|---|---|
   | ERR-CMN-010 | 500 | internal | false | Marites failed unexpectedly | Read the current state before you try again. Give an Admin the correlation id of this response. |

   `internal` means: Marites itself failed, and the response does not say whether anything changed.

## Consequences

- The suite stays a black box: it reads table names from the variant, never its code.
- A variant that lists a wrong table, or leaves one out, fails its own run.
- An unexpected failure has the same shape as every other error, so a client needs no special case for it.

## Alternatives rejected

- **Fix the table names in the spec.** Every variant would lose a choice DOC-ARCH §7.1 gives it, only to make the tests easier.
- **Find the tables by looking at their columns.** It would guess, and a wrong guess could pass.
- **Start every service of the `core` profile now.** Each run would wait for services that no case uses.
- **Commit the evidence.** The hygiene rules of `DEVELOPER.md` §5 forbid logs in a repository.

## Affects

DOC-VERIFY §2, §3, §9; DOC-CONV §2; DOC-API §8; `contract/errors.yaml`; `contract/openapi.yaml` (generated enums); `delivery/milestones.yaml` M0; `DEVELOPER.md` §4. Version bump: minor.

## Supersedes (old set)

none
