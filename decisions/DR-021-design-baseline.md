---
id: DR-021
title: Design baseline from the UI prototype
status: Decided
date: 2026-12-13
---

## Context

NG-013 left each frontend variant to choose its own look. That means each variant invents a look, and a React and an Angular frontend drift apart. A UI prototype already exists: 39 screen images and a set of design tokens. The PO wants every variant to start from that design, while each variant may still differ where its framework needs it (PO decision, 2026-12-13).

The images were made before this spec. Some show behaviour this spec forbids, such as the assistant running an operation, and some show screens it does not have. CONV-006 keeps the earlier material out of the spec as a source of behaviour; this DR adopts the images and tokens for their look only.

## Decision

1. Add `design/README.md` (DOC-DESIGN) and `design/screens/` to the layout table of DOC-CONV §2. DOC-DESIGN owns the design tokens, the reference images, what each image shows that a variant ignores, and the screens with no image.
2. Replace NG-013 in DOC-PRODUCT:

| ID | Status | Non-goal |
|---|---|---|
| NG-013 | Decided | One required look for every frontend. Each frontend variant starts from the design baseline (DOC-DESIGN) and lists in its variant doc every place it differs, with the reason (DR-021) |

3. DOC-UX keeps behaviour, content, states, wording and accessibility. Where a reference image and DOC-UX disagree, DOC-UX wins. No conformance case checks the look.
4. Each variant doc that has a frontend gets a section *Differences from the design baseline*.
5. The token colours were checked again for contrast and a `--control-border` token was added, because `--border` is below 3 : 1 and cannot outline a control.

## Consequences

- Every frontend starts from the same look, and every difference is written down with its reason.
- A developer has a picture of each main screen, and a list of what in that picture to ignore.
- The spec repository grows by about 13 MB of images.

## Alternatives rejected

- **Keep NG-013 as it was.** Each variant would design from scratch and the variants would look different.
- **A required look, checked by comparing screenshots.** Brittle and costly, and it stops a variant from using its framework's components.
- **Adopt the images without notes.** A developer would copy behaviour the spec forbids.

## Affects

DOC-CONV §2; DOC-PRODUCT §4 (NG-013); DOC-UX (*Depends on*); DOC-DESIGN (new); `variants/csharp-react.md`; `DEVELOPER.md` §2.

## Supersedes (old set)

DOC-UX-004 (visual design tokens) and DOC-UX-005 (screenshot index) of the old docs, for their look only.
