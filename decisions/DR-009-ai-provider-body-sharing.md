---
id: DR-009
title: Sending bodies to the AI provider is an Admin setting, off by default
status: Decided
date: 2026-11-16
---

## Context

Message bodies can contain personal data and tokens. The assistant sends what it reads to the AI provider, which may be a hosted service outside the adopter's control (OQ-022).

## Decision

1. ENT-AiSettings gains a boolean `shareBodies`, off by default. Changing it is an AI-settings change and is audited (FR-AUD-001).
2. With `shareBodies` off, the assistant receives message metadata, counts, dead-letter reasons and operation records, and no body. With it on, the assistant may also receive bodies the user's role can read.
3. The rule is the same for a hosted and a local AI provider.
4. A new requirement is added to DOC-REQ:

> ### FR-AI-007 — Bodies reach the AI provider only when allowed
> Status: Decided · Priority: MUST · Stage: S5 · Goals: G-2, G-6 · Source: DR-009
> Parameters: none
>
> The system MUST NOT send any message body to the AI provider unless an Admin has turned on body sharing, which is off by default.
>
> - **FR-AI-007.AC1** — Given a fresh installation with the assistant on, When a Support user asks the assistant to explain a dead-lettered message, Then the requests sent to the AI provider contain the message's metadata and dead-letter reason and none of its body.
> - **FR-AI-007.AC2** — Given an Admin has turned body sharing on, When the same question is asked, Then the requests to the AI provider may contain the body, and the setting change has an audit record.

## Consequences

- SEC-018 links to FR-AI-007 instead of OQ-022.
- `model/data/entities.schema.json` `AiSettings` gains `shareBodies`.

## Alternatives rejected

- **Always send bodies for users who may read them.** Moves personal data outside the adopter's control without a deliberate decision.
- **Never send bodies.** Removes the assistant's main value for Support ("why did this fail?").

## Affects

DOC-REQ (new FR-AI-007); ENT-AiSettings; SEC-018; THR-017.

## Supersedes (old set)

none
