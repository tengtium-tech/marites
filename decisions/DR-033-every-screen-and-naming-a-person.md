---
id: DR-033
title: What "every screen" means while screens are placeholders, how a person is named, and when SCR-USERS shows delegated credentials
status: Decided
date: 2026-12-20
---

Decided by the PO on 2026-12-20.

## Context

Planning the Users screen and the accessibility cases of milestone M1 (SCR-USERS, UXT-016, NFR-A11Y-001, NFR-A11Y-002) showed three places where the spec is silent or pulls two ways:

- NFR-A11Y-001.AC1 and NFR-A11Y-002.AC1 speak of "every screen in DOC-UX", and their cases TC-A11Y-001 and TC-A11Y-002 are due in M1. Since DR-032, every route of DOC-UX §2 exists from M1, but most show a placeholder until a later milestone builds the screen. Nothing says which pages these two cases visit, nor what TC-A11Y-001 checks for keyboard use beyond the UX-task cases, which already do every task with the keyboard alone (DOC-VERIFY §7).
- SCR-USERS removes a mapping "with a confirmation that names the person". `displayName` and `email` are both optional in an identity mapping, and the Add form of SCR-USERS asks only for identity provider, subject and role. A mapping made in the web UI then never has a name, for the confirmation or for the header (DR-032 point 3).
- SCR-USERS lists each person's delegated credentials with a Revoke action. Its task, UXT-028, is stage S5. A person can issue a credential in the web UI only on SCR-CREDENTIALS, also S5, so in M1 the list would almost always be empty.

## Decision

1. **"Every screen" is every route of DOC-UX §2, built or not.** TC-A11Y-001 and TC-A11Y-002 visit, as an Admin, every route of DOC-UX §2 whose screen is a page (not a dialog or drawer), with a made-up identifier where the route has one; and, signed out, SCR-SIGN-IN and SCR-ACCESS-REFUSED. A placeholder (DR-032 point 1) counts as the screen. When a milestone builds a screen, the same cases check it without a change.
   - **TC-A11Y-001** passes when, on each of those pages, the automated WCAG 2.2 audit reports no level A or AA violation (AC1), and every control of the page can be reached with the Tab key, in reading order, and shows a visible focus indicator (DOC-UX §6). That every task can be completed with the keyboard alone (AC2) is shown by the UX-task cases (DOC-VERIFY §7).
   - **TC-A11Y-002** passes when, at 320 CSS pixels, each of those pages has no horizontal page scrolling and the side navigation is collapsed into the menu (DOC-UX §6). That every task can be completed at that width is shown by the UX-task cases.
2. **A person is named** by the identity mapping's `displayName`; without one, its `email`; without either, the identity provider and the subject, as "<identity provider> subject <subject>". This applies wherever SCR-USERS names a person, the remove confirmation included. The header keeps DR-032 point 3: no subject there. The Add form of SCR-USERS also offers the optional display name and email.
3. **SCR-USERS shows delegated credentials from stage S5**, with SCR-CREDENTIALS, where people can issue them in the web UI. Until then it shows no credentials section. UXT-028 and TC-A11Y-128 stay S5. The operations `listAllDelegatedCredentials` and `revokeDelegatedCredential` already exist, so an Admin can revoke a credential through the API meanwhile.

## Consequences

- TC-A11Y-001 and TC-A11Y-002 pass in M1 and keep their meaning in every later milestone; a screen built later is held to them on the day it is built.
- Until a screen is built, its accessibility is checked only as a placeholder: little to fail.
- An Admin who adds a person can give a name the header and SCR-USERS then show. A person added without one is still identifiable on SCR-USERS.
- M1's Users screen manages roles only. Revoking another person's credential in the web UI waits for S5; through the API it works from M1.

## Alternatives rejected

- **Leave TC-A11Y-001 and TC-A11Y-002 `not_run` until every screen is built.** Accessibility would be checked as a whole only at the end, when fixing it costs most.
- **List the pages of these cases per milestone.** The cases would change in every milestone, and a screen could be built without being added.
- **Take the name from the ID token at sign-in.** The token's claims differ between identity providers and change without Marites knowing; FR-IAM-002 already makes the mapping, not the token, decide.
- **Build the credentials section in M1 and move UXT-028 to S1.** It would show an empty list until S5, since nobody can issue a credential in the web UI before then.

## Affects

DOC-UX SCR-USERS; DOC-VERIFY §5 (the notes of TC-A11Y-001 and TC-A11Y-002). Version bump: minor (0.10.0).

## Supersedes (old set)

none
