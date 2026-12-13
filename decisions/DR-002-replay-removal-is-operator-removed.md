---
id: DR-002
title: A replay's removal from the dead-letter queue counts as operator-removed
status: Decided
date: 2026-11-16
---

## Context

DOC-GLOSSARY defines *operator-removed* as a message that left a queue "through a discard or a purge". A replay also removes each message from its dead-letter queue, after the destination accepts it. That removal is not a consumer acknowledgement (so not the out count), not a discard or a purge (so not operator-removed), and not expiry or dead-lettering. Under the current definitions it would land in the unaccounted count of the dead-letter queue every time, which would make that count meaningless for any queue that is replayed from.

DOC-GLOSSARY is `Decided`, so changing the definition needs a decision record (CONV-028).

## Decision

Change two rows of DOC-GLOSSARY §3 and §6:

| Term | New definition |
|---|---|
| **operator-removed** | Describes a message that left a queue through a discard, a purge, or the removal step of a replay, not by consumer acknowledgement |
| **operator-removed count** | The number of operator-removed messages that left a queue in a period |

DOC-DOMAIN §7.1 counts a succeeded replay once as operator-removed at its dead-letter queue, and once as operator-sent at each captured queue it reached.

## Consequences

- The unaccounted count of a dead-letter queue stays at zero when the only removals are replays.
- FR-CAP-005 is unchanged in wording. Its acceptance criteria already cover discard; a conformance case for replay removal is added in DOC-VERIFY.
- Version: the spec is unreleased (0.1.0), so no bump is made now.

## Alternatives rejected

- **Count a replay's removal in the out count.** Out is defined as consumer acknowledgement by the adopter's consumers. Mixing in Marites's own removals would hide the activity of Marites users in normal traffic, which is the opposite of what the PO decided.
- **A separate "operator-replayed" count.** It adds a ninth count to every rollup for no decision a Viewer needs to make.

## Affects

DOC-GLOSSARY (*operator-removed*, *operator-removed count*); DOC-DOMAIN §7.1; FR-CAP-005; DOC-VERIFY (new case).

## Supersedes (old set)

none
