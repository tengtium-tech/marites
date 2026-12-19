---
id: DR-025
title: A variant's documents live in the variant's repository
status: Decided
date: 2026-12-19
---

## Context

This repository is shared by every variant (DR-023), yet it holds `variants/react-csharp.md`: one variant's versions, layout and commands. A new library version there needs a new spec version, and every other variant sees a change that does not concern it. The PO wants this repository to hold only what all variants share, and each variant to keep its own documents (PO decision, 2026-12-19).

`DEVELOPER.md` also contradicts itself. Rule 2 forbids editing the spec from a variant repository, while step 3 of the workflow tells the developer to write conformance cases in `spec/conformance/`.

## Decision

1. **What goes where:**

   | Kind of document | Repository |
   |---|---|
   | What Marites does, its API, data, security, settings, design baseline and conformance suite | the spec repository |
   | A variant's stack, versions, folder layout, commands, and how it meets a choice the spec leaves open | the variant's repository |

2. `variants/react-csharp.md` moves to `marites-react-csharp` as `docs/variant.md`. The `variants/` folder and its row in DOC-CONV §2 are removed.
3. A variant records its own decisions in `docs/decisions/` in its repository. Such a decision changes nothing the spec states. If it would, it is an open question for the spec (CONV-026).
4. Every variant has a `docs/variant.md` that names the spec version it pins.
5. `DEVELOPER.md` step 3 says: conformance cases are written in the spec repository and released in a new spec version; the variant then moves its pin to that version. Rule 2 stays as it is.
6. Other references to `variants/` point to `docs/variant.md` in the variant's repository. Decision records that name the old path keep it, as history.

Recorded runs stay in the spec repository (DOC-VERIFY §9), because an item's `Verified` status depends on them.

## Consequences

- A variant updates a library or its layout without a new spec version.
- The spec repository no longer says which versions a variant uses. A reader opens the variant's repository for that.
- A milestone that adds cases needs a spec release before the variant can pass it.

## Alternatives rejected

- **Keep one file per variant here.** With the nine planned variants, most changes in the shared repository would concern only one of them.
- **Let a variant commit cases through its submodule.** The cases would first exist on an untagged commit, so the variant would not pin a released version.

## Affects

DOC-CONV §2; DOC-PRODUCT §3, §5; DOC-VERIFY §9, §10; `DEVELOPER.md`; `variants/react-csharp.md`; `tools/specgen.py` (README links). Version bump: minor.

## Supersedes (old set)

none
