---
id: DR-011
title: Add UX task IDs to the ID scheme
status: Decided
date: 2026-11-16
---

## Context

NFR-A11Y-001.AC2 and NFR-A11Y-002.AC1 require "every task in DOC-UX" to be completed with the keyboard alone and at 320 CSS pixels. A conformance case can only cover every task if each task has an ID. DOC-CONV §4 has no ID kind for tasks, and DOC-CONV is `Decided` (CONV-028).

## Decision

Add this row to the ID table in DOC-CONV §4:

| Kind | Format | Example | Defined in |
|---|---|---|---|
| UX task | `UXT-<NNN>` | `UXT-012` | DOC-UX |

A UX task is one thing a user does from start to finish in the web UI, such as "replay selected messages". Each task names its screens and the requirements it serves.

specgen gains a check: every UX task names at least one screen and one requirement, and is covered by at least one frontend end-to-end test case in DOC-VERIFY.

## Consequences

- DOC-UX lists the tasks with IDs.
- DOC-VERIFY writes one keyboard-only case and one 320-pixel case per task, or one case that covers both.
- Version: the spec is unreleased (0.1.0), so no bump is made now.

## Alternatives rejected

- **Use screen IDs only.** A screen supports several tasks. A test of "the screen" does not show that each task can be finished.

## Affects

DOC-CONV §4, §10; DOC-UX; NFR-A11Y-001; NFR-A11Y-002; DOC-VERIFY.

## Supersedes (old set)

none
