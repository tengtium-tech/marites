---
id: DR-023
title: One repository per variant, named after its frontend and backend
status: Decided
date: 2026-12-13
---

## Context

`variants/csharp-react.md` puts the first variant in two repositories, `marites-csharp` for the backend and `marites-react` for the frontend, and DOC-CONV §1 lets a variant be one backend, one frontend, or a pairing. The PO plans every pairing of three frontends (React, Angular, Vue) with three backends (C#, Go, Rust), and wants each pairing in one repository that can be cloned, built and run on its own (PO decision, 2026-12-13).

## Decision

1. A variant is one frontend paired with one backend, in one repository named `marites-<frontend>-<backend>`. The planned names are:

   | Frontend | C# | Go | Rust |
   |---|---|---|---|
   | React | `marites-react-csharp` | `marites-react-go` | `marites-react-rust` |
   | Angular | `marites-angular-csharp` | `marites-angular-go` | `marites-angular-rust` |
   | Vue | `marites-vue-csharp` | `marites-vue-go` | `marites-vue-rust` |

   Only `marites-react-csharp` is built in v1 (DOC-PRODUCT §3). Each further pairing is a new variant doc and a new repository.
2. Each variant repository holds the spec as one git submodule at `spec/`, the backend in `backend/` and the frontend in `frontend/`. It still builds two images, `marites-backend` and `marites-web`, so the deployment of DOC-ARCH §1 does not change.
3. The variant doc is named after its repository: `variants/csharp-react.md` becomes `variants/react-csharp.md` (DOC-VARIANT-REACT-CSHARP), and its §2 and §4 describe the one repository.
4. DOC-CONV §1 *variant* becomes: "One implementation of the spec: one frontend paired with one backend, in one repository (DR-023). A variant pins one spec version and owns only its own variant doc."
5. The M0 goal in `delivery/milestones.yaml` says "The variant repository exists" instead of "Both repositories exist". `DEVELOPER.md` §1 and §4 refer to the variant repository.

## Consequences

- Each repository is self-contained: one clone, one CI, one conformance run for the pair.
- A frontend or backend is repeated across the pairings that use it; React, for example, appears in three repositories. A new pairing may start from a copy of an existing pairing's half, after which each repository changes on its own. Both halves still meet only at `contract/openapi.yaml`, so a copied half needs no change to work with its new partner.
- A fix to one frontend or backend has to be made in every repository that holds it.

## Alternatives rejected

- **Keep one repository per backend and one per frontend.** Fewer repositories and no repeated code, but a pairing exists only on paper and cannot be cloned and run as one project.
- **One repository for all variants.** Every stack's tooling in one place, and every CI run builds what a change does not touch.

## Affects

DOC-CONV §1 (*variant*); `variants/csharp-react.md` (renamed `variants/react-csharp.md`; §2, §4, §5); `DEVELOPER.md` §1, §4; `delivery/milestones.yaml` (M0 goal); every reference to `variants/csharp-react.md`.

## Supersedes (old set)

None.
