---
id: DOC-UX
title: Experience
version: 0.15.0
status: Decided
---

# Experience

## Purpose

What each screen of the web UI shows, how it behaves in every state, and how a user moves through the tasks of the product. A frontend variant builds exactly these screens and tasks, in its own visual style (NG-013), from the generated API client.

## Depends on

- DOC-CONV — SCR and UXT IDs (§4; UXT added by DR-011)
- DOC-GLOSSARY — terms; every label in the UI uses the glossary spelling
- DOC-PRODUCT — goals, stages, NG-012, NG-013
- DOC-DESIGN — the look each screen starts from (DR-021). Where its images and this doc disagree, this doc wins
- DOC-REQ — the requirements each screen serves; parameters; NFR-A11Y-*
- DOC-DOMAIN — state machines whose states the UI shows
- DOC-SECURITY — capabilities (`model/roles.yaml`); SEC-004, SEC-017
- DOC-API — the operations each screen calls; `Problem`; the dry-run/run pattern (§7)

## Facts owned here

- The screen inventory: IDs, routes, and the capability that makes each screen visible (§2).
- The navigation (§1).
- Each screen's content, actions, API operations and states (§3).
- The confirmation dialog for recorded operations (§4).
- The display rules for counts, missing values, states and errors (§5).
- How the UI meets the accessibility requirements (§6).
- The UX tasks (`UXT-…`) (§7).

---

## 1. Navigation

- **Calls:** `getSession` on load (no session → SCR-SIGN-IN) and for the navigation, `getCapabilities` for the assistant button only, from the stage that builds the assistant, `signOut` from the header (DR-032).
- A fixed side navigation on wide screens; a menu button that opens it on narrow screens (§6).
- An item appears only when the signed-in user holds the capability of its screen (§2), as `getSession.capabilities` lists it. Hiding is usability only; the server decides (SEC-005).
- A screen that is not built yet still has its item. Its route shows, inside the shell, the screen's name as its heading and the text "This page is not available in this version of Marites yet." It makes no API call of its own. The milestone that builds the screen replaces it (DR-032).
- Order: Queues · Reports · Operations · Audit · Publish · Brokers · Users · Settings (Storage, AI, Parameters) · My credentials.
- The assistant opens as a drawer from a button in the header, on every screen, when the user holds `assistant.use` and the assistant is on (`getCapabilities.assistantOn`).
- The header shows the user's name, role, and a sign-out action. The name is `getSession.displayName`; without one, `getSession.email`; without either, no name, only the role. For the break-glass admin the name is "Break-glass admin", and the header shows a permanent "Break-glass session" banner (DR-032).

## 2. Screen inventory

| Screen | Route | Visible when the user holds | Stage |
|---|---|---|---|
| SCR-SIGN-IN | `/sign-in` | (signed out) | S1 |
| SCR-ACCESS-REFUSED | `/sign-in/refused` | (signed out) | S1 |
| SCR-QUEUES | `/queues` | `queues.read` | S1 |
| SCR-QUEUE | `/queues/:queueId` | `queues.read` | S1 |
| SCR-PEEK | `/queues/:queueId/peek` | `operations.peek` | S1 |
| SCR-ARCHIVE-SEARCH | `/queues/:queueId/archive` | `messages.read` | S2 |
| SCR-MESSAGE | `/messages/:maritesMessageId` | `messages.read` | S2 |
| SCR-CONFIRM | dialog over SCR-PEEK, SCR-QUEUE or SCR-PUBLISH | the capability of the operation | S1 |
| SCR-OPERATIONS | `/operations` | `audit.read` | S1 |
| SCR-OPERATION | `/operations/:operationId` | `audit.read` | S1 |
| SCR-AUDIT | `/audit` | `audit.read` | S1 |
| SCR-REPORTS | `/reports` | `counts.read` | S3 |
| SCR-PUBLISH | `/publish` | `operations.publish` | S4 |
| SCR-BROKERS | `/brokers` | `brokers.read` | S1 |
| SCR-BROKER | `/brokers/:brokerId` | `brokers.read` | S1 |
| SCR-BROKER-EDIT | `/brokers/new`, `/brokers/:brokerId/edit` | `brokers.manage` | S1 |
| SCR-USERS | `/users` | `users.manage` | S1 |
| SCR-CREDENTIALS | `/me/credentials` | `credentials.manage_own` | S5 |
| SCR-SETTINGS-STORAGE | `/settings/storage` | `storage.manage` | S2 |
| SCR-SETTINGS-AI | `/settings/ai` | `ai.manage` | S5 |
| SCR-SETTINGS-PARAMETERS | `/settings/parameters` | `settings.manage` | S1 |
| SCR-ASSISTANT | drawer | `assistant.use` | S5 |

A route the user may not see shows SCR-QUEUES with a notice "You do not have access to that page"; until SCR-QUEUES is built, its placeholder (§1). This holds for the route of a screen that is not built yet too. A route that does not exist shows a "Page not found" message with a link to SCR-QUEUES.

## 3. Screens

Every screen has four states besides its content. Their wording is in §5.

| State | When |
|---|---|
| Loading | The first response has not arrived. A progress indicator with the text "Loading…" |
| Empty | The response has no items. The screen's empty message |
| Error | The request failed. The error panel (§5.5), with a retry action when the code is retryable |
| Partial | Some data is unavailable (an unreachable broker, a degraded feature). The data that exists, with a notice naming what is missing |

### SCR-SIGN-IN
- **Calls:** `listSignInOptions`, `startSignIn`, `signIn`, `signInWithBreakGlass`.
- **Shows:** one button per enabled identity provider, labelled "Sign in with Microsoft" and "Sign in with Google" (FR-IAM-001). When `breakGlass` is true, a "Break-glass sign-in" link that reveals a secret field. The Google button is the one Google Identity Services draws (DOC-API §3).
- **Loads from elsewhere:** only what sign-in needs: the Google Identity Services script, frame and style when Google is enabled, and the Microsoft Entra ID authority (DR-028).
- **After sign-in:** the route the user first asked for, or SCR-QUEUES.
- **Errors:** `ERR-IAM-002` without a mapping → SCR-ACCESS-REFUSED. `ERR-IAM-006` → "Too many attempts. Try again after <time from Retry-After>."

### SCR-ACCESS-REFUSED
- **Shows:** "You signed in, but you do not have access to Marites yet." Then the identity provider and subject from the error, with a copy button, and "Send these to a Marites Admin" (FR-IAM-002.AC1). A "Sign in with another account" action.

### SCR-QUEUES
- **Calls:** `listQueues`, `listBrokerProfiles`, `getBrokerFeatures`.
- **Shows:** a table, one row per queue: name, broker profile and its environment, dead-letter queue marker, depth, consumers, unacknowledged, in and out rate, capture state. Columns follow §5 for missing values.
- **Filters:** broker profile; "dead-letter queues only"; text search. Filters are kept in the route's query, so a link reproduces the view.
- **Sort:** by any column; default depth, highest first, with dead-letter queues before others.
- **Partial:** an unreachable broker's queues are not listed; a notice names the broker and says "cannot be reached" (FR-BRK-005).
- **Empty:** with no broker profile: for users with `brokers.manage`, "No broker is connected yet" and an "Add a broker" action; for others, "No broker is connected yet. Ask an Admin." With brokers but no queues: "This broker reports no queues."

### SCR-QUEUE
- **Calls:** `getQueue`, `getBrokerFeatures`, `getQueueCounts` (S2), `setDeadLetterOverride`, `setCapture`.
- **Shows:** name, broker profile, environment, provider; live metadata with the time it was read; dead-letter status and override; capture state and archiving state (S2); counts for the last day by hour (S2; DR-013); the latest operations on this queue (link to SCR-OPERATIONS filtered).
- **Actions**, each shown only when the user holds its capability and the feature is available for this queue (FR-CMN-002): Peek (→ SCR-PEEK), Replay first *n* (dead-letter queues only), Purge, Search archive (S2), Mark/unmark as dead-letter queue, Capture on/off and Archiving on/off (S2). An action whose operation is not built yet is not shown, and the notice below does not list it (DR-038).
- **Unavailable actions:** not shown. Instead, one notice lists what is unavailable and why, in the user's words: "Replay is not available: the broker user lacks write permission on the destination (PERM-RMQ-003)" for a degraded feature; "Peek, discard, replay and purge are not available on quorum queues yet" for a return-unsafe queue (FR-OPR-011). Users with `brokers.manage` get a link to SCR-BROKER.
- **No dead-letter routing:** "Dead-letter monitoring unavailable: this queue has no dead-letter routing" in place of every dead-lettered figure (FR-QUE-005).

### SCR-PEEK
- **Calls:** `peekMessages`; opens SCR-CONFIRM for discard and replay.
- **Before peeking:** a limit field (default and maximum from PRM-PEEK-MAX-MESSAGES) and a "Peek" action. A notice: "Peeking reads the messages and puts them back. They are briefly unavailable to consumers."
- **Shows:** one row per message: position, body preview (first line of a text body; size and hash otherwise), content type, dead-letter reason, provider message identifier. A row expands to the full body viewer (§5.4) and the message properties.
- **Selection:** a checkbox per row and "Select all". With messages selected: "Discard selected" and, on a dead-letter queue, "Replay selected" — each opens SCR-CONFIRM.
- **Expiry:** "Selection valid until <time>" from `selectionExpiresAt`. After it, the selection actions are replaced by "Peek again" (FR-OPR-009.AC3).

### SCR-ARCHIVE-SEARCH (S2)
- **Calls:** `searchArchivedMessages`.
- **Filters:** time range, dead-letter reason, message property (name and value). Newest first, paged.
- **Empty:** for a queue whose archiving is off: "Archiving is off for this queue, so no bodies are kept." (FR-MSG-004.AC2).

### SCR-MESSAGE (S2)
- **Calls:** `getArchivedMessage`.
- **Shows:** the body viewer (§5.4), message properties, dead-letter reason with the provider's text, captured time, queue.

### SCR-CONFIRM
Specified in §4.

### SCR-OPERATIONS
- **Calls:** `listOperations`.
- **Shows:** one row per operation record: kind, queue, who and through which channel, state, counts, start time. Filters: queue, state, time range.

### SCR-OPERATION
- **Calls:** `getOperation`, `listMessageOutcomes`, `getEvidence`.
- **Shows:** kind, queue, broker profile, who started it, channel, the assistant request if any, state, counts (total, succeeded, failed, skipped, unresolved, remaining), start and finish times, and the correlation id, which can be copied.
- **Progress:** while the state is not final, the screen reads `getOperation` at most once a second and announces state changes politely (§6).
- **Outcomes:** a paged table of per-message outcomes with the error code and reason. A row opens the evidence: body before and, for an edited replay, body after, with a text difference (FR-AUD-002.AC1).
- **Unresolved:** when any outcome is `unresolved`, a prominent notice: "Marites cannot tell whether these messages were affected. Check the broker before acting on them again." Never a retry action.
- **Purge with remaining messages:** "This purge run removed <n>. <m> remain." and a "Run another purge run" action that opens SCR-CONFIRM.

### SCR-AUDIT
- **Calls:** `listAuditRecords`.
- **Shows:** one row per audit record: time, user, role at the time, channel, action, target, result, error code. Filters: time range, user, channel, broker profile, queue, action (FR-AUD-004). A row with an operation links to SCR-OPERATION.

### SCR-REPORTS (S3)
- **Calls:** `getReportAvailability`, `getCountsReport`, `listBrokerProfiles`, `listQueues`.
- **Controls:** broker profiles and queues to include; time range; granularity, offering only those `getReportAvailability` returns.
- **Shows:** for the totals and for each queue, a chart of in, out and dead-lettered counts per period, and **a data table with every count** of FR-CAP-003 per period, including operator-sent, operator-removed, depth change and unaccounted. The table is always available, not only the chart (§6).
- **Display:** §5.1 and §5.2 for approximate, unavailable and incomplete values.

### SCR-PUBLISH (S4)
- **Calls:** `listBrokerProfiles`, `dryRunPublish`; opens SCR-CONFIRM.
- **Shows:** broker profile, destination (fields per provider), content type, body editor, message properties editor. If the content type is JSON, the body is checked as JSON before the dry run (FR-OPR-017.AC3).

### SCR-BROKERS
- **Calls:** `listBrokerProfiles`.
- **Shows:** name, provider, environment, readiness, last preflight. "Add a broker" for `brokers.manage`.

### SCR-BROKER
- **Calls:** `getBrokerProfile`, `getBrokerFeatures`, `runPreflight`, `setBrokerSecret`, `deleteBrokerProfile`.
- **Shows:** the profile without its secret; readiness; each preflight check with its result, the missing permission and the features it disables; each feature's state.
- **Actions** (`brokers.manage`): Run preflight, Edit, Enter credentials again (prominent when readiness is `credentials_required`), Delete (with a typed name confirmation).

### SCR-BROKER-EDIT
- **Calls:** `createBrokerProfile`, `updateBrokerProfile`.
- **Form:** name, provider, environment, connection fields for the provider, secret kind and its fields, or a secret reference. The field names come from the contract's generated enums (DR-039).
- **On save:** `ERR-BRK-002` or `ERR-BRK-004` keep the form filled, show the error panel, and move focus to it (FR-BRK-002). A `201` shows the preflight result before leaving the screen.

### SCR-USERS
- **Calls:** `listIdentityMappings`, `createIdentityMapping`, `updateIdentityMapping`, `deleteIdentityMapping`; from S5, with `credentials.manage_all`, `listAllDelegatedCredentials` and `revokeDelegatedCredential`.
- **Shows:** identity provider, subject, name, email, role. Add (identity provider, subject, role, and optionally display name and email), change role, remove — remove with a confirmation that names the person. `ERR-IAM-005` explains that another Admin must exist first.
- **Naming a person:** the display name; without one, the email; without either, "<identity provider> subject <subject>" (DR-033).
- **Delegated credentials** (`credentials.manage_all`, from S5 with SCR-CREDENTIALS; DR-033): per person, their active delegated credentials, with label, channel and expiry, and a Revoke action.

### SCR-CREDENTIALS (S5)
- **Calls:** `listOwnDelegatedCredentials`, `issueDelegatedCredential`, `revokeOwnDelegatedCredential`.
- **Issue:** label and lifetime. The credential is shown once, with a copy button and "This is shown only once."

### SCR-SETTINGS-STORAGE (S2)
- **Calls:** `getArchiveSettings`, `setArchiveSettings`.
- **Shows:** archive on/off, adapter, connection, secret or secret reference, current size against PRM-ARCHIVE-MAX-BYTES, retention.

### SCR-SETTINGS-AI (S5)
- **Calls:** `getAiSettings`, `setAiSettings`.
- **Shows:** assistant on/off, AI provider endpoint and model, secret, and "Allow message bodies to be sent to the AI provider" (off by default) with the explanation that bodies may contain personal data (FR-AI-007).

### SCR-SETTINGS-PARAMETERS
- **Calls:** `listParameters`, `setParameter`.
- **Shows:** each Admin-settable parameter with its value, default, range and unit. A value outside the range is refused before sending and, if sent, by the server.

### SCR-ASSISTANT (S5)
- **Calls:** `sendAssistantMessage`.
- **Shows:** the conversation; streamed text as it arrives; each API call the assistant made, as "Looked at <summary>"; a `proposal` as a card with "Review and confirm", which runs the dry run itself and opens SCR-CONFIRM (FR-AI-003).
- **Notice when body sharing is off:** "The assistant cannot see message bodies."
- **Off:** the drawer button is not shown.

## 4. The confirmation dialog (SCR-CONFIRM)

Used for discard, replay, purge and publish. It is a modal dialog.

**Calls:** `dryRunDiscard`, `dryRunReplay`, `dryRunPurge` or `dryRunPublish` when it opens and on Refresh; `runDiscard`, `runReplay`, `runPurge` or `runPublish` on confirm, with a new idempotency key per confirm and the same key on an automatic retry after a network error (DOC-API §4).

**Content, in order:**
1. **What:** "<Operation> on <queue> in <broker profile>", with the environment. A production broker gets a distinct banner: "Production broker".
2. **Dry run:** from `DryRunResult`:
   - Replay, discard: the messages that will be affected (paged, never truncated without saying so), and for replay each destination. For Pub/Sub, "Also delivered to: <receivers>" (FR-OPR-001.AC3).
   - Purge: "Queue depth: <depth>. This run removes at most <maxMessages> messages or <maxBytes>. About <estimatedRuns> runs are needed." (FR-OPR-001.AC2).
   - Replay and publish: "Each sent message carries one added property naming this operation." (FR-OPR-018).
   - Warnings, each on its own line.
3. **Typed confirmation:** "Type <typedConfirmationTarget> to confirm". For a production broker, a second field: "Type the environment (<environment>)".
4. **Time left:** visible text "This confirmation is valid until <time>." At PRM-CONFIRM-WARNING-LEAD before expiry: the warning in §6 and a **Refresh** action. Refresh runs the dry run again, shows what changed ("2 messages are no longer in the queue"), keeps every typed input, and replaces the token (NFR-A11Y-003).
5. **Actions:** "Cancel" and "<Operation>". The operation button stays disabled until the typed text matches. The server checks again (FR-OPR-002).

**Behaviour:**
- Escape and Cancel close the dialog and change nothing. Neither ever confirms.
- A refusal (§5.5) keeps the dialog open with every input. `ERR-OPR-005` and `ERR-OPR-006` offer Refresh.
- On `202`, the dialog closes and SCR-OPERATION opens for the new operation.

## 5. Display rules

### 5.1 Counts and metadata

| Value | Shown as |
|---|---|
| Exact count | The number, grouped by thousands in the user's locale |
| Approximate count | "≈" before the number; its error range in text next to it or in an accessible description, never only on hover |
| Unaccounted count marked "includes expired-or-dropped" | The number with the note "includes expired or dropped messages" |
| Unavailable count | "—" with the accessible text "not reported by this provider" |
| A metadata value the provider does not report | "—" with the accessible text "not reported by this provider" (FR-QUE-001.AC2) |
| Depth change, unaccounted | Signed: "+12", "−3" |

A value is never shown as `0` unless the API returned `0`.

### 5.2 Periods

| Period | Shown as |
|---|---|
| Fully captured | The counts |
| Partly captured (`capturedSeconds` less than its length) | The counts with the label "incomplete" |
| Not captured, or older than retention | "No data", not zero; in charts a gap, not a line at zero |

### 5.3 States

Capture state, archiving state, broker readiness, operation state and per-message outcome are shown with a text label, never colour alone. Labels:

| Value | Label |
|---|---|
| `live` | Capturing |
| `starting` | Starting |
| `stale` | Stale — capture has stopped advancing |
| `unavailable` | Unavailable |
| `off` | Off |
| `paused_full` | Archiving paused — archive full |
| `paused_unreachable` | Archiving paused — archive unreachable |
| `unchecked` | Not checked yet |
| `ready` | Ready |
| `degraded` | Some features unavailable |
| `credentials_required` | Credentials must be entered again |
| `partially_completed` | Partly completed |
| `not_attempted` | Not attempted |

Any other state value is shown as its glossary term with the first letter in upper case.

### 5.4 Bodies

- A text body that parses as JSON: formatted JSON with a toggle to the raw text (FR-MSG-003.AC1).
- Any other text body: the text, in a monospaced block.
- Any other body: "Binary body, <size>, SHA-256 <hash>" and a "Download" action (FR-MSG-003.AC2).
- Every body and every value from a broker is shown as text, never as HTML (SEC-017).
- A large body is shown in a scrolling block; it is never cut without "Showing the first <n> of <m> bytes" and a way to see the rest.

### 5.5 Errors

An error panel shows the code's title, the remedy, and the code itself in small type ("Code: ERR-OPR-001"). It never shows `detail` as the only explanation. For `ERR-CMN-001` it also marks the field named in `field`. For a retryable code it offers "Try again".

## 6. Accessibility

NFR-A11Y-001, NFR-A11Y-002 and NFR-A11Y-003 are met as follows.

| Topic | Rule |
|---|---|
| Keyboard | Every action is reachable and usable with the keyboard, in reading order. A visible focus indicator on every focusable element. A "Skip to content" link first on every page |
| Dialogs | SCR-CONFIRM and every other dialog trap focus while open, put focus on the first field when opened, and return focus to the control that opened them when closed |
| Live regions | Operation progress (SCR-OPERATION) is announced politely, at most once every few seconds. The confirmation expiry warning is announced assertively. Errors after a submit move focus to the error panel |
| Tables | Every data table has header cells and a caption. Sorting is announced |
| Charts | Every chart has the data table of the same values next to it (SCR-REPORTS) |
| Colour | No information is given by colour alone (§5.3); text and non-text contrast meet WCAG 2.2 AA |
| Reflow | At 320 CSS pixels: one column; the side navigation collapses into a menu; each table row becomes a stacked card with its header labels; the confirmation dialog becomes a full-screen sheet. No horizontal page scrolling. A body viewer may scroll horizontally inside itself |
| Time limits | The only time limit is the confirmation token. Its warning and Refresh meet WCAG 2.2.1 by the "extend" option (NFR-A11Y-003). The session limit (PRM-SESSION-MAX-AGE) is announced with a sign-in-again prompt that keeps the current route |
| Labels | Every input has a visible label. Placeholders are not labels |

## 7. UX tasks

*IDs added by DR-011.*

| ID | Task | Screens | Requirements | Stage |
|---|---|---|---|---|
| UXT-001 | Sign in with either identity provider | SCR-SIGN-IN | FR-IAM-001 | S1 |
| UXT-002 | Find out why access is refused and what to send an Admin | SCR-SIGN-IN, SCR-ACCESS-REFUSED | FR-IAM-002 | S1 |
| UXT-003 | Sign in as the break-glass admin | SCR-SIGN-IN | FR-IAM-006 | S1 |
| UXT-004 | Add a broker profile and read its preflight | SCR-BROKERS, SCR-BROKER-EDIT, SCR-BROKER | FR-BRK-001, FR-BRK-002, FR-BRK-003 | S1 |
| UXT-005 | Fix a degraded feature: see the missing permission, then rerun preflight | SCR-BROKER | FR-BRK-003, FR-BRK-004 | S1 |
| UXT-006 | Find a failing queue | SCR-QUEUES, SCR-QUEUE | FR-QUE-001, FR-QUE-003, FR-QUE-005 | S1 |
| UXT-007 | Mark or unmark a dead-letter queue | SCR-QUEUE | FR-QUE-004 | S1 |
| UXT-008 | Peek and read a message | SCR-PEEK | FR-MSG-001, FR-MSG-002, FR-MSG-003 | S1 |
| UXT-009 | Discard selected messages | SCR-PEEK, SCR-CONFIRM, SCR-OPERATION | FR-OPR-001, FR-OPR-002, FR-OPR-003, FR-OPR-009 | S1 |
| UXT-010 | Replay selected messages, editing one text body | SCR-PEEK, SCR-CONFIRM, SCR-OPERATION | FR-OPR-007, FR-OPR-008, FR-OPR-010 | S1 |
| UXT-011 | Replay the first *n* messages of a dead-letter queue | SCR-QUEUE, SCR-CONFIRM, SCR-OPERATION | FR-OPR-007, FR-OPR-010 | S1 |
| UXT-012 | Purge a queue over several purge runs | SCR-QUEUE, SCR-CONFIRM, SCR-OPERATION | FR-OPR-012 | S1 |
| UXT-013 | Refresh an expiring confirmation without losing input | SCR-CONFIRM | FR-OPR-003, NFR-A11Y-003 | S1 |
| UXT-014 | Read an operation's outcomes and evidence | SCR-OPERATIONS, SCR-OPERATION | FR-AUD-002, FR-AUD-005 | S1 |
| UXT-015 | Find who did something in the audit | SCR-AUDIT | FR-AUD-004 | S1 |
| UXT-016 | Give a person a role, change it, remove it | SCR-USERS | FR-IAM-005 | S1 |
| UXT-017 | Change an Admin-settable parameter | SCR-SETTINGS-PARAMETERS | FR-OPR-012.AC3 | S1 |
| UXT-018 | Turn capture and archiving on for a queue | SCR-QUEUE | FR-CAP-001, FR-STO-003 | S2 |
| UXT-019 | Turn the message archive on | SCR-SETTINGS-STORAGE | FR-STO-001 | S2 |
| UXT-020 | Search archived messages and open one | SCR-ARCHIVE-SEARCH, SCR-MESSAGE | FR-MSG-004, FR-MSG-005 | S2 |
| UXT-021 | Read a queue's counts for the last day | SCR-QUEUE | FR-CAP-003, FR-CAP-006, FR-CAP-007 | S2 |
| UXT-022 | Report volume over a range, by granularity, with its data table | SCR-REPORTS | FR-RPT-001, FR-RPT-002, FR-RPT-003 | S3 |
| UXT-023 | Publish a message | SCR-PUBLISH, SCR-CONFIRM, SCR-OPERATION | FR-OPR-017, FR-OPR-018 | S4 |
| UXT-024 | Ask the assistant about a queue, then confirm a replay it prepared | SCR-ASSISTANT, SCR-CONFIRM | FR-AI-002, FR-AI-003, FR-AI-004 | S5 |
| UXT-025 | Issue and revoke a delegated credential for an MCP client | SCR-CREDENTIALS | FR-AI-006 | S5 |
| UXT-026 | Connect an AI provider and choose body sharing | SCR-SETTINGS-AI | FR-AI-001, FR-AI-007 | S5 |
| UXT-027 | Enter a broker's credentials again after a master-key loss | SCR-BROKER | NFR-SEC-004 | S1 |
| UXT-028 | Revoke another person's delegated credential | SCR-USERS | FR-AI-002 | S5 |

## Open questions

None open.

Decision records approved with this doc: DR-011 (UX task IDs).

## Change log

| Version | Date | Change | Source |
|---|---|---|---|
| 0.1.0 | 2026-11-16 | First version | Approved by the PO, 2026-11-16 |
| 0.1.0 | 2026-12-12 | Patch: SCR-QUEUE counts are by hour; open-questions section brought up to date (wording only, Phase 5 review) | Patch, no DR needed |
| 0.1.0 | 2026-12-13 | *Depends on* names DOC-DESIGN (unreleased, no bump) | DR-021 |
| 0.1.0 | 2026-12-13 | Open questions section: references to the retired register removed (unreleased, no bump) | DR-022 |
| 0.3.0 | 2026-12-19 | SCR-OPERATION shows the correlation id | DR-026 |
| 0.5.0 | 2026-12-19 | SCR-SIGN-IN: what the page may load from an identity provider | DR-028 |
| 0.9.0 | 2026-12-20 | §1: the navigation follows `getSession`; a placeholder for a screen not built yet; the name in the header. §2: the refused route before SCR-QUEUES is built | DR-032 |
| 0.15.0 | 2026-12-22 | SCR-QUEUE: an action whose operation is not built yet is left out (DR-038). SCR-BROKER-EDIT: the field names come from the contract (DR-039) | DR-038, DR-039 |
| 0.10.0 | 2026-12-20 | SCR-USERS: the Add form's optional name and email, how a person is named, delegated credentials from S5 | DR-033 |
