---
id: DR-016
title: The first variant is a C# backend with a React frontend
status: Decided
date: 2026-12-12
---

## Context

DOC-PRODUCT §3 says the first variant's stack is recorded in `variants/` and in a decision record, and CONV-022 keeps implementation choices out of the other docs. The PO chose the stack in the Phase 2 interview (Q-08, 2026-11-16), but no decision record held it.

## Decision

1. The first variant is a .NET 10 (C#) backend paired with a React 19 frontend in TypeScript with strict checking.
2. The frontend calls the API only through a client generated from `contract/openapi.yaml` (DOC-ARCH §13, choice A8).
3. Exact versions, layout and commands are in `variants/react-csharp.md`, which pins spec version 0.1.0.

## Consequences

- `variants/react-csharp.md` exists and is the only place the stack's versions are stated.
- The conformance suite's own languages (DR-014) stay independent of this choice.

## Alternatives rejected

- **Recording the stack in DOC-ARCH.** It would make the stack-neutral architecture name one stack.

## Affects

DOC-PRODUCT §3; `variants/react-csharp.md`.

## Supersedes (old set)

none
