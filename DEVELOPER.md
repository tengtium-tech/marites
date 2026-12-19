# Developer guide

## Purpose

How to build a Marites variant from this spec. Read this file first, then the milestone you are working on in `generated/milestones/`.

## Depends on

- DOC-CONV — how the spec is written, how IDs and statuses work, and how it changes
- Every numbered doc, `model/`, `contract/` and `decisions/` — the spec itself
- The variant doc, `docs/variant.md` in the variant's repository — its stack, versions, layout and commands (DR-025)
- `generated/milestones/` — what to build, in order (DR-019)

## Facts owned here

- The reading order for a developer.
- The rules a developer follows while building.
- The workflow for one milestone.
- The repository hygiene rules (decided by the PO, 2026-11-16).

---

## 1. What you are building

Marites is self-hosted software that finds failing queues on RabbitMQ, Azure Service Bus and Google Pub/Sub, explains why messages failed, fixes them safely (replay, discard, purge, publish), proves afterwards who did what, and reports message volume over time. DOC-PRODUCT says why; DOC-REQ says what.

The spec is **stack-neutral**. The first variant is a React frontend with a C# backend (DR-016), in one repository, `marites-react-csharp` (DR-023). Its stack, versions, layout and commands are in `docs/variant.md` in that repository, and its own decisions in `docs/decisions/` (DR-025). The repository holds this spec as a git submodule at `spec/`, pinned to one spec version, the backend in `backend/` and the frontend in `frontend/`.

## 2. Read in this order

1. This file.
2. The variant doc, `docs/variant.md` in the variant's repository — your stack and commands.
3. DOC-CONV (`00-conventions.md`) — IDs, statuses, the meaning of `MUST`, how to cite.
4. DOC-GLOSSARY (`01-glossary.md`) — use these words in code, UI text and logs. Never a banned synonym.
5. DOC-PRODUCT (`02-product.md`) — goals, stages and the **non-goals**. Build nothing on the non-goal list.
6. DOC-ARCH (`09-architecture.md`) — components, ports and adapters, how operations and capture are built, every setting.
7. DOC-DESIGN (`design/README.md`) — frontend work only: the tokens and reference screens to start from, and what in each image to ignore.
8. The milestone file you are working on (`generated/milestones/M<n>-….md`).
9. For each ID in that milestone, its owner doc: requirements in DOC-REQ, entities and state machines in DOC-DOMAIN and `model/`, provider behaviour in `model/providers.yaml`, access in `model/roles.yaml`, operations and errors in `contract/`, screens in DOC-UX, cases in DOC-VERIFY.

`README.md` lists every doc and the facts each one owns. `generated/traceability.md` shows, for each requirement, where it is designed and which cases test it.

## 3. Rules

1. **The spec is the only source of truth.** Build exactly what it says. When code, a library default, an example or your own judgement disagrees with the spec, the spec wins.
2. **Never edit the spec from a variant repository.** If the spec is wrong, unclear or silent, stop that piece of work and raise an open question in the spec (CONV-026), with the IDs it touches and a proposed answer. Do not guess, and do not fill a gap with "what seems reasonable".
3. **Do not use the earlier implementation.** The earlier implementation and the earlier docs are not sources (CONV-006). Do not copy code, names, migrations or tests from them.
4. **The contract is fixed.** Serve `contract/openapi.yaml` exactly: paths, shapes, status codes, error codes from `contract/errors.yaml`. The frontend calls the API only through a client generated from that file (DOC-ARCH §13). Never hand-write an API call or a DTO that the generator can produce.
5. **Machine-readable files are read, not copied.** States, transitions, roles, capabilities, provider rows and error codes come from `model/` and `contract/`. Generate code from them or load them at build time. Do not retype their values.
6. **Parameters by ID.** Every limit, cap, timeout and retention is a `PRM-` parameter in DOC-REQ §1. Use its default and range from there. Admin-settable ones are stored and changed through the API.
7. **Ports and adapters.** Domain and application code depends only on the ports of DOC-ARCH §3. Broker client types never leave their adapter. What an adapter does on a broker is exactly the `mechanism` of its row in `model/providers.yaml`.
8. **Safety rules are not optional.** Hold before acting, evidence before removing, operation record first, one operation per queue, confirmation only by a human on the `ui` channel, and unresolved outcomes are never retried automatically (DOC-DOMAIN §4 and the invariants of §8, SEC-008).
9. **Security controls are part of done.** Every `SEC-` control in your milestone has a Check, and a case tests it. Never log or return a secret, a body or an ID token (SEC-013).
10. **Accessibility is part of done.** Every screen meets NFR-A11Y-001, NFR-A11Y-002 and DOC-UX §6. A task that cannot be done with the keyboard alone, or at 320 CSS pixels, is not done.
11. **No extra features.** Nothing beyond the milestone's IDs: no extra endpoints, settings, screens, options or "for later" code. Things planned beyond v1 are listed in DOC-PRODUCT §5 so that you do not build them early.
12. **Cite IDs.** Name the requirement, control or case ID in the test that checks it, and in a short comment where code exists only because of a rule (for example `// INV-002`). Each conformance case's code names its `TC-` ID (DR-014).
13. **Words from the glossary.** UI labels, error text, log fields and identifiers use DOC-GLOSSARY's spelling.

## 4. Workflow for one milestone

1. **Start.** Check out the variant repository with the spec submodule at the pinned tag. Re-check the versions in `docs/variant.md` that this milestone first uses, and record any change in that doc's change log.
2. **Read.** Read the milestone file and the owner doc of every ID in it. List anything the owner docs name under *Open questions*, and do not build what it blocks.
3. **Write the cases first.** In the spec repository, not through the submodule, write or extend the conformance cases of the milestone in `conformance/` (DR-014). They are released in a new spec version, and the variant moves its pin to it (DR-025). The languages are fixed: the backend suite in Python with pytest, the frontend suite in TypeScript with Playwright. A case runs each acceptance criterion exactly as written (DOC-VERIFY §5).
4. **Build** the backend, then the frontend, until the milestone's cases pass against the reference compose setup (`conformance/compose.yaml`).
5. **Keep earlier milestones green.** Run the whole suite, not only the new cases.
6. **Record the run.** Run `conformance/run.py` and commit the recorded run file to the spec repository (DOC-VERIFY §9).
7. **Finish.** Tick the milestone's checklist. The milestone is done when its *Done when* list holds.

Work one milestone at a time, in order. M0 comes first; nothing else starts until its CI runs the suite.

## 5. Repository hygiene

Never commit:
- runtime data (databases, broker data, logs, recorded traffic other than the recorded run files of DOC-VERIFY §9);
- secrets of any kind, including test secrets outside the seeded reference setup;
- local environment files (`.env`, IDE settings, user-specific config);
- build output and dependencies (`bin/`, `obj/`, `node_modules/`, `dist/`, generated API clients).

Each repository has a `.gitignore` for these, and a CI check that fails the build when a commit adds any of them.

## 6. When you are stuck

- **The spec seems wrong, or two parts disagree:** raise an open question with both IDs. Do not choose one silently.
- **A case cannot be written without reading the backend's internals:** the criterion is wrong. Raise an open question (DOC-VERIFY §1).
- **A provider behaves differently from `model/providers.yaml`:** record what you saw in a measurement case. The row changes only by a decision record.
- **A library cannot do what a `mechanism` requires:** raise an open question. Do not change the broker-side behaviour.
