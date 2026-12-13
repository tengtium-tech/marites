---
id: DR-014
title: The conformance suite lives in conformance/, in two languages
status: Decided
date: 2026-11-16
---

## Context

DOC-VERIFY needs a place for the reference compose setup and for the suite's code, which the first milestone builds (Phase 3 choice C6). DOC-CONV §2 fixes the layout and CONV-001 forbids adding to it without a DR. The suite must be language-neutral towards variants: it judges any backend and any frontend from outside.

## Decision

1. Add to the layout table of DOC-CONV §2:

| Path | Contents | Owner doc |
|---|---|---|
| `conformance/compose.yaml` | The reference compose setup and its profiles | DOC-VERIFY |
| `conformance/backend/` | The `backend-http` and `provider-integration` cases and the harness | DOC-VERIFY |
| `conformance/frontend/` | The `frontend-contract` and `frontend-e2e` cases | DOC-VERIFY |

2. The backend suite is written in **Python**, with pytest, an HTTP client and a JSON Schema validator; it talks to the backend only over HTTP and to the brokers and databases through their own client tools.
3. The frontend suite is written in **TypeScript** with Playwright and an automated WCAG checker.
4. Each case's code names its `TC-` ID, so a recorded run (DOC-VERIFY §9) maps results to cases.
5. DOC-GLOSSARY §10 is widened: mechanism terms are also allowed in DOC-VERIFY, because measurement and fault cases must name the broker behaviour they set up or provoke.

## Consequences

- The suite is versioned with the spec. A variant runs the suite of the spec version it pins.
- Neither language is a requirement on variants.

## Alternatives rejected

- **Write the suite in the first variant's language (C#).** It would invite testing through the variant's internals, and a Go or Rust variant would need a C# toolchain to prove itself.
- **One language for both suites.** Browser end-to-end tooling is strongest in TypeScript; broker and database client tooling is broadest in Python.

## Affects

DOC-CONV §2; DOC-GLOSSARY §10; DOC-VERIFY §1, §2, §8, §9.

## Supersedes (old set)

none
