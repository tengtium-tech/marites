---
id: DR-038
title: Queue actions before their operations are built, a backend with another master key, and the body part of TC-SEC-117
status: Decided
date: 2026-12-22
---

## Context

Planning the broker and queue screens (M2.6, M2.7) and the recorded run of M2 (M2.8) showed three places where the spec cannot be carried out as written:

- SCR-QUEUE offers Peek, Replay first *n* and Purge, and lists the latest operations on the queue. Their operations (`peekMessages`, the dry runs and runs of replay and purge, and `listOperations`) are built in M3, in the same stage. `getBrokerFeatures` reports those features `available` on a ready broker, so SCR-QUEUE would offer actions that answer `ERR-CMN-002`. DR-032 gives a screen that is not built yet a placeholder, but says nothing about an action on a screen that is built.
- TC-A11Y-127 (UXT-027) needs SCR-BROKER for a profile whose stored secret the master key cannot decrypt. The master-key cases of DR-034 start their own backend on their own database, with no web UI in front of it. The gateway serves the web UI only in front of the backends of the reference setup, which all share one master key.
- SEC-017's Check renders a body and a queue name containing `<script>`. Bodies are read by Peek, in M3. In M2, only the queue name can be checked.

## Decision

Decided by the PO on 2026-12-22.

1. **An action whose operation is not built yet is left out.** SCR-QUEUE shows Peek, Replay first *n*, Purge and the latest operations from the milestone that builds their operations. Until then they are not shown, and the notice of unavailable actions does not list them, because they are not unavailable on this queue: they are not in this version yet. An action of a later stage, marked (S2) to (S7) in DOC-UX §3, is left out the same way until its stage.
2. **One more backend joins the reference setup**, as DR-029 point 2 describes, with the web UI in front of it as DR-032 point 5 describes:

   | Service | Differs from `backend` | Gateway port | Serves |
   |---|---|---|---|
   | `backend-other-master-key` | MARITES_MASTER_KEY is another public test key; there is no previous key | 8085 | NFR-SEC-004 in the web UI: TC-A11Y-127 |

   A case uses it only for broker profiles it created itself, and deletes them before it ends. It never lists queues through it, because that would read every profile of the run. A session made on another backend is not valid on this one, since sessions are bound to the master key: the case signs in on 8085.
3. **TC-SEC-117 checks the queue name in M2** and gains its body part in M3, with Peek. The content security policy part is checked in M2.

## Consequences

- SCR-QUEUE offers only what works, in every milestone. The milestone that builds an operation adds its action and its case.
- A run starts six backends instead of five; the new one serves one case.
- TC-A11Y-127 runs the task exactly as an Admin would after a lost key. The backend-only cases of DR-034 stay as they are.
- M2's recorded run shows TC-SEC-117 passing on the part M2 can check, as TC-SEC-103 did in M1.2.

## Alternatives rejected

- **Show the actions and let them fail.** A person would press Replay and read "not built", and the accessibility cases would visit controls that do nothing.
- **Show the actions as unavailable in the notice.** The notice names a missing permission or an unsafe queue type (FR-CMN-002); a missing build is neither, and the wording would be untrue.
- **Make the profile need its credentials by breaking a secret reference.** DR-036 gives a reference that cannot be used the same readiness, but UXT-027 is about a lost master key, and the case would test another way into that state.
- **Start a backend and a gateway of the case's own.** It would copy the gateway's setup into a case, and the web UI would need a second origin registered nowhere.
- **Leave the whole of TC-SEC-117 to M3.** The queue name and the policy header can be checked now, and SCR-QUEUES is the first screen that shows broker data.

## Affects

DOC-UX SCR-QUEUE; DOC-VERIFY §2, §5 (note of TC-SEC-117); `conformance/compose.yaml`, `conformance/seed/gateway.conf`, `conformance/run.py`. Version bump: minor (0.15.0).

## Supersedes (old set)

none
