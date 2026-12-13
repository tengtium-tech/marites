---
id: DR-006
title: Marites marks every message it sends with one property
status: Decided
date: 2026-11-16
---

## Context

Capture must count replayed and published messages as operator-sent, not as normal in-count traffic (FR-CAP-005). A captured queue receives these messages through the same routes as any other, so capture cannot tell them apart unless the message carries something that identifies it (OQ-014).

## Decision

1. Every message Marites sends by replay or publish carries exactly one added property, holding the operation id of the recorded operation that sent it. Its name per provider is owned by `model/providers.yaml` (`markerProperty`).
2. Marites changes no other property of a replayed message, and changes its body only when the user edited a text body (FR-OPR-008).
3. Capture counts a message carrying the marker as operator-sent, not in the in count.
4. A new requirement is added to DOC-REQ:

> ### FR-OPR-018 — Mark sent messages
> Status: Decided · Priority: MUST · Stage: S1 · Goals: G-3, G-4 · Source: DR-006
> Parameters: none
>
> The system MUST add the marker property, holding the operation id, to every message it sends by replay or publish, and MUST change no other message property.
>
> - **FR-OPR-018.AC1** — Given a dead-lettered message with known message properties, When Support replays it unedited, Then the delivered message has the same body and the same message properties plus the marker property, whose value is the replay's operation id.
> - **FR-OPR-018.AC2** — Given a captured queue, When a replay delivers 5 messages to it, Then its operator-sent count rises by 5 and its in count does not.

## Consequences

- The adopter's consumers see one extra property on messages that Marites sent. DOC-UX shows this in the confirmation dialog.
- The operator-sent count stays exact.
- A message replayed twice carries the marker of the latest replay only.

## Alternatives rejected

- **Match by body hash and time.** The count would become approximate, and identical bodies would be confused.
- **Count Marites's sends as normal in-count traffic.** It hides Marites's own activity in the adopter's traffic, which the PO ruled out.

## Affects

DOC-REQ (new FR-OPR-018); FR-CAP-005; DOC-DOMAIN §7.1; `model/providers.yaml` (`markerProperty`, `counts.allProviders.operatorSent`); DOC-UX.

## Supersedes (old set)

none
