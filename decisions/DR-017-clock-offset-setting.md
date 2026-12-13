---
id: DR-017
title: The test clock is a stack-neutral setting, MARITES_CLOCK_OFFSET_FILE
status: Decided
date: 2026-12-12
---

## Context

DOC-VERIFY §3 *Clock control* moved the backend's clock "through the `Clock` port's test setting (variant doc)". The conformance suite is language-neutral, so every variant has to offer the same control, and DOC-ARCH §8 owns every setting. DR-015 also requires the tested build to be the shipped build, so the control has to be configuration, not a build flag (OQ-025).

## Decision

1. DOC-ARCH §8 gains one setting:

| Setting | Meaning | Default | Secret |
|---|---|---|---|
| MARITES_CLOCK_OFFSET_FILE | Path of a file holding a whole, non-negative number of seconds that the `Clock` port adds to real time. The file is read again on every `Clock` read. For the conformance suite only; leave unset in production. When set, every process logs a warning at start naming the setting and the current offset. If a later read finds the file missing or invalid, the last valid offset is kept and an error is logged | none | no |

2. DOC-VERIFY §3 *Clock control* moves the clock by writing that file, and no longer points at the variant doc.

## Consequences

- Every variant implements the same control, so the suite drives each one the same way.
- The offset only moves time forward, which is all the expiry and retention cases need.
- A production install that sets it by mistake is visible at every start in the logs.

## Alternatives rejected

- **A setting in each variant doc.** The suite would need per-variant code, and DOC-ARCH §8 would no longer list every setting.
- **A test-only build or endpoint.** The tested build would differ from the shipped one (DR-015), and an endpoint that moves time is an attack surface.

## Affects

DOC-ARCH §8; DOC-VERIFY §3; `variants/react-csharp.md` §5.3; OQ-025.

## Supersedes (old set)

none
