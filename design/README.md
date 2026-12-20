---
id: DOC-DESIGN
title: Design baseline
version: 0.14.1
status: Decided
---

# Design baseline

## Purpose

The look every frontend variant starts from: design tokens and reference screens taken from the UI prototype (DR-021). A variant may differ from this baseline and lists each difference in its variant doc. Behaviour and content are DOC-UX's, never this doc's.

## Depends on

- DOC-UX — screens, content, states, wording, accessibility. Where a screen image and DOC-UX disagree, DOC-UX wins.
- NFR-A11Y-001, NFR-A11Y-002 — every token pairing used for text meets their contrast rules.

## Facts owned here

- The design tokens: colour (light and dark), type, spacing, radius, elevation (§2).
- The reference screen images in `design/screens/` and which screen each one illustrates (§3).
- What each image shows that a variant ignores (§3).
- The screens that have no reference image (§4).

---

## 1. How to use this baseline

| Layer | Owner | A variant may differ? |
|---|---|---|
| Behaviour, content, states, wording, navigation order | DOC-UX | No. The conformance suite checks it. |
| Accessibility | NFR-A11Y-001, NFR-A11Y-002, DOC-UX §6 | No. |
| Look and layout: tokens, shell, tables, cards, badges, dialogs | this doc | Yes. Each difference and its reason go in the variant doc's *Differences from the design baseline*. |

- The images are a **prototype**. They show the look; their data, columns, actions and wording are examples. Build the content of each screen from DOC-UX §3, in the look of the images.
- A screen with no image (§4) is designed in the same look: the same shell, tokens and components as the screens that have one.
- No conformance case checks the look.

## 2. Design tokens

Colours are HSL triplets. Contrast is computed against the lower of `--background` and `--card` (DR-021, 2026-12-13).

### 2.1 Colour — light

| Token | Value | Use | Contrast |
|---|---|---|---|
| `--background` | `220 20% 97%` | Application canvas | — |
| `--card` | `0 0% 100%` | Surfaces above the canvas | — |
| `--foreground` | `222 24% 8%` | Primary text | 17.4 : 1 |
| `--muted-foreground` | `220 9% 42%` | Secondary text, labels, captions | 5.2 : 1 |
| `--border` | `220 14% 91%` | Decorative hairlines and table rules only | 1.2 : 1 |
| `--control-border` | `220 9% 38%` | Outlines of inputs, checkboxes and other controls | 6.1 : 1 |
| `--primary` | `232 78% 53%` | The one accent: primary buttons, focus ring, links | 6.5 : 1 |
| `--success` | `160 76% 26%` | `live`, configured, succeeded | 5.3 : 1 |
| `--warning` | `32 100% 29%` | `stale`, `paused_full`, `paused_unreachable`, caution notices | 5.8 : 1 |
| `--destructive` | `4 72% 39%` | Production broker, purge, invalid input | 6.5 : 1 |
| `--idle` | `220 9% 38%` | `off`, `unavailable`, neutral chips | 6.1 : 1 |

### 2.2 Colour — dark

| Token | Value | Contrast |
|---|---|---|
| `--background` | `220 22% 5%` | — |
| `--card` | `220 20% 8%` | — |
| `--foreground` | `220 20% 96%` | 16.9 : 1 |
| `--muted-foreground` | `220 10% 66%` | 7.6 : 1 |
| `--border` | `220 16% 17%` | 1.3 : 1 |
| `--control-border` | `220 10% 64%` | 7.1 : 1 |
| `--primary` | `230 100% 77%` | 7.4 : 1 |
| `--success` | `160 62% 56%` | 10.0 : 1 |
| `--warning` | `38 85% 64%` | 10.4 : 1 |
| `--destructive` | `5 100% 72%` | 7.4 : 1 |
| `--idle` | `220 10% 64%` | 7.1 : 1 |

`--border` is below the 3 : 1 that control outlines need, so it is used only where nothing depends on seeing it. Controls use `--control-border`.

### 2.3 Status is never colour alone

Every state chip pairs its colour with the state's word from DOC-GLOSSARY and a dot: filled for an active state (`starting`, `live`, `stale`, `on`, `paused_full`, `paused_unreachable`), hollow for an inactive one (`off`, `unavailable`). DOC-UX §5 decides which states exist and their words.

### 2.4 Type

One sans-serif family and one monospace family. Every figure uses tabular numerals so columns line up.

| Role | Size / line height (px) | Weight | Letter spacing |
|---|---|---|---|
| Page title | 22 / 1.2 | 600 | −0.025em |
| Section title | 12, upper case | 600 | +0.08em |
| Metric | 24 / 1.1 | 600 | −0.03em |
| Body and table cell | 14 / 1.45 | 400 | 0 |
| Label and caption | 12 / 1.4 | 500 for labels, 400 for captions | 0 |
| Monospace (identifiers, bodies) | 12.5 / 1.5 | 400 | 0 |

Sizes are in CSS pixels at 100% zoom and scale with the user's zoom (DOC-UX §6).

### 2.5 Spacing, radius, elevation

| Token | Value | Use |
|---|---|---|
| Base unit | 4 px | Every gap is a multiple |
| Control height | 32 / 36 / 40 px | small, default, large |
| Radius | 10 px cards, 7 px controls, 16 px dialogs | — |
| Shadow, card | `0 1px 2px` and `0 10px 30px -18px` | A hairline and a soft ambient layer |
| Shadow, dialog | `0 2px 6px` and `0 40px 90px -40px` | Deeper, above a scrim |

Borders separate; shadows only suggest depth.

### 2.6 Shell

- A left sidebar with the product name and the navigation of DOC-UX §1, grouped under small upper-case section titles; the current page is highlighted with a `--primary` tint.
- A top bar with the assistant button (S5), the light/dark switch, and the signed-in person with their role and a sign-out action.
- The page: a breadcrumb on detail screens, the page title, one line of context in `--muted-foreground`, then notices, then content cards.
- Notices are full-width bands with an icon and a link to the affected items, in `--warning` or `--destructive` tints.
- A production broker is marked with a `--destructive` chip wherever its environment is shown.

What every image shows in its shell that a variant ignores:

- The sidebar entries and their order. They follow DOC-UX §1.
- The broker switcher in the top bar. The broker profile is a filter and a column on the screens that show it (DOC-UX §3).
- The role names "EXECUTIVE", "SUPPORT" and "ADMIN" under the person. The roles are Viewer, Support and Admin (DOC-GLOSSARY).
- The "Prototype · not authoritative" note in the sidebar, the throughput and poll-interval footer, and all sample data.
- The words "capped", "capture stopped" and "live-only", and any word DOC-GLOSSARY lists as a synonym to avoid. State chips use the states of §2.3.
- The assistant shown under a product name or as running an operation. The assistant only reads and proposes; a person confirms (FR-OPR-004).

## 3. Reference screens

Images are in `design/screens/`. Their file names come from the prototype and do not always match what they show: `04-setup-profile.png` shows the archive form and `04a-setup-storage.png` shows the broker form. **Ignore** lists what the image shows that DOC-UX does not have, or has differently, on top of the shell items of §2.6.

| Image | Screen | Use it for | Ignore |
|---|---|---|---|
| `00-login.png`, `00-login-dark.png` | SCR-SIGN-IN | Split layout: a dark product panel on the left, the sign-in form on the right; light and dark | The demo accounts, the email and password form and the identity-provider caveat. SCR-SIGN-IN shows one button per identity provider and the break-glass link |
| `01-queues.png` | SCR-QUEUES | Table, state chips, notice bands, refresh | Columns, notices and their wording, which follow DOC-UX §3 |
| `01b-queues-filter-dlq.png`, `01c-queues-filter-capture.png` | SCR-QUEUES | Filtered table, filter chips | Filters other than those of DOC-UX §3 |
| `14c-live-only-queues.png` | SCR-QUEUES | Table with a notice band | The "no counts until a database is connected" notice. Counts work without the message archive |
| `02-queue-detail.png`, `06-dark.png` | SCR-QUEUE | Metric strip, cards, chips, action buttons, light and dark | The band saying the assistant replayed messages; the inline dead-letter table with Replay and Discard (those start from SCR-PEEK); the capture-policy card (capture mode, sampled body, row retention, storage); the failure-reasons card, the dead-letter rate and "same hash" groups. SCR-QUEUE shows what DOC-UX §3 lists |
| `14b-live-only.png` | SCR-QUEUE | Metric strip with empty values | The "no counts until a database is connected" wording. Counts work without the message archive |
| `07-peek.png` | SCR-PEEK | Message rows, monospace bodies, the peek notice | The dialog form: SCR-PEEK is a page with a checkbox per message and Replay selected and Discard selected actions. The "destructive" and "use the dead-letter list" text. Wording follows DOC-UX §3 |
| `03-replay-dialog.png`, `08-discard.png`, `15-purge.png` | SCR-CONFIRM | Dialog layout, summary rows, typed-confirmation field, disabled button until typed | The content: SCR-CONFIRM shows the dry-run result, its "valid until" time with Refresh, the marker-property note, the typed target and, for a production broker, the typed environment, and for a purge its caps and estimated runs (DOC-UX §4). The "Time" field, and labels that use a word DOC-GLOSSARY lists as a synonym to avoid |
| `08b-discard-body.png` | SCR-CONFIRM | Preview of an affected message's body inside the dialog | As above |
| `09-publish.png` | SCR-PUBLISH | Destination fields (exchange and routing key for RabbitMQ), body editor, headers | The typed environment and Publish button on the page (publish runs a dry run, then SCR-CONFIRM); the idempotency-key panel; "body hash" and "the audit never holds the body" (evidence holds the body, FR-AUD-002) |
| `11-audit.png`, `11c-audit-bulk.png` | SCR-AUDIT | Audit table, result chips, the banner that an MCP client acts as the person whose credential it holds | Rows applied through the assistant and the "proposal dismissed" row; result words, which follow DOC-UX §3; bodies inside the table (evidence opens from SCR-OPERATION) |
| `11b-audit-body.png`, `11h-audit-expired.png` | SCR-AUDIT | Expanded row with the operation's facts | The bodies and the "no longer retained" evidence inside the row. Evidence, and evidence past its retention, are shown on SCR-OPERATION |
| `11d-body-diff.png`, `11g-body-dark.png`, `11e-body-discard.png`, `11f-body-purge.png`, `15c-body-publish.png` | SCR-OPERATION | Evidence viewer: before and after bodies side by side with line numbers and the changed line marked; a single body for discard, purge and publish; size, retention, sha256 and Copy body; light and dark | Opening it from the audit table (it opens from the outcomes on SCR-OPERATION); the edited-body chip's wording, which follows DOC-UX |
| `04a-setup-storage.png` | SCR-BROKER-EDIT | Broker form: provider switch, name, endpoint, management API, credential kind, write-only credential note, Run preflight | The wizard steps. The "what this will create" panel unless its words match capture as DOC-ARCH §5 describes it |
| `04b-setup-preflight.png` | SCR-BROKER | Preflight rows: check, result, error code, remedy panel with a command | The wizard steps |
| `04-setup-profile.png` | SCR-SETTINGS-STORAGE | Archive connection form | The wizard steps; SQL Server and the "your DBA creates it" choice unless the archive adapters of DOC-ARCH list them |
| `14-storage.png` | SCR-SETTINGS-STORAGE | Connected state: engine, status chip, facts list, Test connection | "Counts kept here" and "traffic only" text. Counts do not live in the message archive; the archiving state of §2.3 is shown |
| `15b-storage-add.png` | SCR-SETTINGS-STORAGE | Add state: form beside a "what changes" card and a caution notice | The "counts turn on" rows and "counts begin now" notice. Only message search and archived bodies depend on the archive |
| `04c-setup-queues.png`, `04d-setup-capture.png` | none | — | Not v1 screens. Capture is turned on per queue on SCR-QUEUE; there is no storage ceiling or backfill offer |
| `05-reporting.png` | SCR-REPORTS | Period selector, metric tiles with comparison, chart, per-queue table | Tiles that are not counts of FR-CAP-003. The data table with every count is required (DOC-UX §3) |
| `14d-live-only-report.png` | SCR-REPORTS | Empty tiles with a dash and a reason, empty chart card | The "live only" notice and its text about connecting a store. Counts work without the archive; the empty state wording follows DOC-UX §3 |
| `12-ai-settings.png` | SCR-SETTINGS-AI | Provider cards, model fields, the body-sharing switch with its explanation, Test connection, "what leaves" card | The tool list, which follows the MCP tools of DOC-API |
| `13-chat-drawer.png` | SCR-ASSISTANT | Drawer over a dimmed page, suggested questions, the note on what is sent to the provider | — |
| `13b-chat-answer.png` | SCR-ASSISTANT | Answer with a facts table | The completed "Replayed 3 messages" card. A proposal shows "Review and confirm" and opens SCR-CONFIRM |
| `13c-chat-not-configured.png`, `13d-chat-not-configured-admin.png` | none | — | When the assistant is off, the drawer button is not shown |

## 4. Screens with no reference image

SCR-ACCESS-REFUSED, SCR-ARCHIVE-SEARCH, SCR-MESSAGE, SCR-OPERATIONS, SCR-BROKERS, SCR-USERS, SCR-CREDENTIALS, SCR-SETTINGS-PARAMETERS. SCR-OPERATION has images of its evidence viewer only.

Design these from the shell (§2.6) and the components the other screens use: list screens like `01-queues.png`, detail screens like `02-queue-detail.png`, forms like `04a-setup-storage.png`.

## Open questions

None open.

## Change log

| Version | Date | Change | Decision |
|---|---|---|---|
| 0.1.0 | 2026-12-13 | Created from the UI prototype (unreleased, no bump) | DR-021 |
| 0.1.0 | 2026-12-13 | §2.6 shell items to ignore; §3 rechecked against all 39 images, `04` and `04a` remapped (unreleased, no bump) | DR-021 |
