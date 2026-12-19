---
id: DR-032
title: The navigation before every screen is built, the name in the header, and how the frontend cases sign in
status: Decided
date: 2026-12-20
---

Decided by the PO on 2026-12-20.

## Context

Planning the web UI shell and the sign-in screens (UXT-001, UXT-002, UXT-003, FR-IAM-001, FR-IAM-002) showed five places where the spec is silent or cannot be carried out as written:

- DOC-UX §1 shows a navigation item for every screen the user's capabilities allow, and sign-in ends on SCR-QUEUES. Milestone M1 builds the shell, but SCR-QUEUES comes in M2 and other screens as late as M7. Nothing says what a route shows until its screen is built.
- DOC-UX §1 takes the navigation from `getCapabilities`. Its requirement, FR-CMN-002, is built in M2 with the broker profiles it describes. `getSession`, which the shell calls anyway, already returns the same capabilities for the `ui` channel.
- The header shows the user's name. `displayName` and `email` are both optional in an identity mapping, and the break-glass admin has neither.
- DR-030 point 3 adds authorization endpoints to the mock OpenID provider for the frontend cases. The mock serves static files, at an address that exists only inside the reference setup: the backend reaches `http://mock-openid:8080`, a browser on the host does not. Both must use the same address, because `listSignInOptions` gives the browser the backend's `authorityUrl`.
- FR-IAM-001.AC2 and AC3 need a sign-in page with exactly one identity provider disabled. The reference setup has backends with both enabled and with both disabled. The gateway serves the web UI in front of the main backend only.

## Decision

1. **A screen that is not built yet has a placeholder.** The navigation shows every item the user's capabilities allow, from the first milestone with a shell. The route of a screen that is not built yet shows the screen's name as its heading and the text "This page is not available in this version of Marites yet.", inside the shell. It makes no API call of its own. The milestone that builds the screen replaces it. A route the user may not see, and a route that does not exist, behave as DOC-UX §2 says from the start.
2. **The navigation follows `getSession.capabilities`.** The shell calls `getCapabilities` only for `assistantOn`, from the milestone that builds the assistant (M7). `getCapabilities` stays in M2 with FR-CMN-002.
3. **The name in the header** is the identity mapping's `displayName`; without one, its `email`; without either, no name, only the role. For the break-glass admin it is "Break-glass admin". `getSession` returns `displayName` and `email` whenever the identity mapping has them, as they are now, not as they were at sign-in.
4. **The frontend cases play the identity provider in the browser.** The suite intercepts the browser's requests to the mock's Microsoft Entra ID authority and answers them itself: the OpenID configuration, the authorization endpoint and the token endpoint. It signs the ID token with the mock's key, so the backend verifies it against the mock's published keys as before. The suite refuses the sign-in when the request is not the one DR-028 describes: response type `code`, the answer in the fragment, the registered redirect URI `<MARITES_PUBLIC_URL>/sign-in`, a `state`, a nonce, and an S256 code challenge that the code verifier matches. The mock stays a set of static files; this replaces the last part of DR-030 point 3.
5. **Two more backends join the reference setup**, both as DR-029 point 2 describes, and the gateway serves the web UI on the port of every backend:

   | Service | Differs from `backend` | Gateway port | Serves |
   |---|---|---|---|
   | `backend-no-google` | MARITES_GOOGLE_ENABLED is `false` | 8083 | FR-IAM-001.AC2 |
   | `backend-no-entra` | MARITES_ENTRA_ENABLED is `false` | 8084 | FR-IAM-001.AC3 |

## Consequences

- The cases of the role rules of the navigation are written once, in M1, and do not change with each milestone.
- Until its last screen is built, a variant shows menu items that lead to a placeholder. Nobody mistakes one for an error, but an early version looks unfinished.
- The shell loads with one request less, and no operation is built ahead of its requirement.
- The frontend cases check that the web UI runs the code flow correctly. They do not show that a real identity provider accepts it: the check by a person of DR-028 point 5 does.
- A run starts five backends instead of three. The new ones serve only the two criteria, with the entrypoint `api`.

## Alternatives rejected

- **Hide an item until its screen is built.** The navigation's content, and the cases that check it, would change in every milestone, and after sign-in in M1 there would be no page to land on.
- **Build `getCapabilities` in M1.** Nothing in M1 needs what it adds to the session: providers, the archive and the assistant do not exist yet.
- **Show the subject when there is no name.** It is an opaque identifier that tells the person nothing.
- **Give the mock real authorization endpoints.** It would become a program to write and keep, and the host would need a name entry or a changed browser to reach it.
- **Change the answer of `listSignInOptions` in the browser to hide one provider.** The case would test the suite's own answer, not a Marites installation with that provider disabled.

## Affects

DOC-UX §1, §2, SCR-SIGN-IN; DOC-API §3 (the name in `getSession`); DOC-VERIFY §2; `conformance/compose.yaml`, `conformance/seed/gateway.conf`, `conformance/run.py`, `conformance/frontend/`. Changes DR-030 point 3 in part. Version bump: minor (0.9.0).

## Supersedes (old set)

none
