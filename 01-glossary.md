---
id: DOC-GLOSSARY
title: Glossary
version: 0.12.0
status: Decided
---

# Glossary

## Purpose

Defines every domain term once, with the one spelling the spec uses. A reader who meets a term in any doc finds its meaning here and nowhere else (CONV-023).

## Depends on

- DOC-CONV — ID and anchor rules (§4), single-source rules (§3), banned-synonym check (§10 check 5)

## Facts owned here

- The definition and spelling of each domain term.
- The banned synonyms for each term.
- Which terms are **mechanism terms**, allowed only in DOC-PROVIDERS, DOC-ARCH, DOC-VERIFY (DR-014) and decision records.

**What this doc does not own.** A definition says what a thing *is*. It does not state who may use it (`model/roles.yaml`), its allowed values or states (`model/*.yaml`, `contract/openapi.yaml`), its limits or defaults (parameters in DOC-REQ), what it contains (DOC-DOMAIN), or how it is built (DOC-ARCH). Where a term has such facts, the definition names the owner and stops.

**How to read the tables.**
- *Term* is the exact spelling. Its anchor is `term-` plus the term in kebab case.
- Terms are case-insensitive, except role and provider names, which are capitalised as shown.
- *Banned synonyms* come in two kinds:
  - **Plain** entries (no qualifier) are not allowed anywhere in the spec, except in this column. specgen check 5 enforces them.
  - **Qualified** entries, marked *(for this)*, *(alone)*, *(in prose)* or *(as a verb)*, are banned only when used for the concept in that row. The word is still allowed in its ordinary sense elsewhere. A reviewer checks these, not specgen.

---

## 1. People and access

| Term | Definition | Banned synonyms |
|---|---|---|
| **adopter** | The organisation that installs and runs Marites against its own brokers. An adopter is not a user | customer, tenant *(for this)*, client organisation |
| **user** | A person signed in to Marites. Every user has exactly one role | operator, member, account *(for a person)* |
| **role** | The named set of access capabilities a user holds: **Viewer**, **Support** or **Admin**. What each role holds is owned by `model/roles.yaml` | group *(for this)*, permission level |
| **Viewer** | The role for executives who follow message volume over time, to judge whether a broker needs more capacity | executive role, reader *(for this role)*, read-only user |
| **Support** | The role for engineers who find and fix failing queues. The primary role of the product | support engineer *(as a role name)* |
| **Admin** | The role responsible for configuring Marites and for identity mappings | administrator, superuser, owner *(for this)* |
| **access capability** | One named permission in the API. The closed set of values is owned by `model/roles.yaml` | permission *(alone)*, policy *(for this)*, right *(for this)*, scope *(for this)* |
| **identity provider** | An external service that proves who a person is, such as Google or Microsoft Entra ID. The supported ones are owned by DOC-REQ | IdP *(in prose)*, auth provider, login provider |
| **subject** | The stable identifier an identity provider gives a person. Together with the identity provider, it identifies one person | user id *(for this)*, sub *(in prose)*, object id |
| **identity mapping** | A Marites record that links one identity provider and subject to one role | role assignment, user mapping, grant *(as a noun)* |
| **break-glass admin** | A local Admin user, with no identity provider, used to recover access when the identity providers cannot be used | recovery admin, local admin, emergency account |
| **session** | The signed-in state of a user in the web UI, from sign-in until sign-out or expiry | login *(as a noun)*, token *(for this)* |
| **delegated credential** | A credential Marites issues for one user to the assistant or to an MCP client. It carries that user's role and its channel | API key, agent token, service principal |
| **channel** | How a request reached Marites: through the web UI, the assistant or an MCP client. It is taken from the credential, never from the client's own claim. Values are owned by DOC-SECURITY | via *(in prose)*, source *(for this)*, origin *(for this)* |

## 2. Brokers and messages

| Term | Definition | Banned synonyms |
|---|---|---|
| **provider** | A messaging platform Marites supports: **RabbitMQ**, **Azure Service Bus** or **Google Pub/Sub**. What each one supports is owned by `model/providers.yaml` | platform *(for this)*, vendor, broker type |
| **broker** | A running messaging system the adopter owns: a RabbitMQ cluster, a Service Bus namespace or a Pub/Sub project | cluster *(alone)*, server *(for this)*, instance *(for this)*, namespace *(alone)* |
| **broker profile** | The Marites record that describes how to reach one broker. Its fields are owned by DOC-DOMAIN | connection *(for this)*, broker config, broker connection profile |
| **environment** | A label on a broker profile, such as `prod` or `dev` | tier *(for this)*, stage *(for this)* |
| **production broker** | A broker whose broker profile has the environment `prod` | live broker, prod cluster |
| **queue** | A provider entity that holds messages until a consumer takes them: a RabbitMQ queue, a Service Bus queue or topic subscription, or a Pub/Sub subscription | source *(for this)*, entity *(for this)*, mailbox |
| **queue id** | Marites's stable identifier for a queue. How it is derived is owned by DOC-DOMAIN | queue key, queue ref |
| **destination** | A provider entity a message is sent to: a RabbitMQ exchange, a Service Bus queue or topic, or a Pub/Sub topic | target *(alone)*, sink |
| **dead-letter queue** | A queue that receives the messages a broker refused, expired or could not deliver from another queue. How Marites recognises one is owned by `model/providers.yaml`. Abbreviation: **DLQ** | DLX queue, error queue, poison queue, failed queue |
| **dead-letter reason** | Why a broker dead-lettered a message, as Marites normalises it, with the provider's own text kept beside it. Values are owned by `model/providers.yaml` | death reason, failure reason |
| **message** | One unit of data on a broker: a body plus message properties | event *(for this)*, record *(for this)*, item *(for this)* |
| **body** | The bytes of a message, without its message properties | payload, content *(for this)*, data *(for this)* |
| **text body** | A body that is valid text in the encoding its message properties declare. Which encodings count is owned by DOC-REQ | string body, readable body |
| **message properties** | Everything about a message other than its body, such as headers, content type and provider metadata | headers *(for the whole set)*, metadata *(alone)*, attributes *(for the whole set)* |
| **body hash** | The SHA-256 of a body's exact bytes | checksum, fingerprint, digest *(alone)* |
| **provider message identifier** | The identifier the provider gives a message, where it has one: a message id, sequence number, ack id or delivery tag | broker id, native id |
| **Marites message id** | The unique identifier Marites gives a message when it holds or captures it. Two messages with identical bodies have different Marites message ids | message id *(alone)*, internal id |
| **depth** | The number of messages a queue holds at one moment, as the broker reports it | size *(for this)*, backlog, queue length |
| **acknowledge** | Tell the broker a message is handled, so it may remove the message from the queue | ack *(in prose)*, settle, commit *(for this)*, complete *(for this)* |

## 3. Acting on messages

| Term | Definition | Banned synonyms |
|---|---|---|
| **operation** | One of the actions Marites performs on a broker at a user's request: **peek**, **replay**, **discard**, **purge** or **publish** | action *(for these)*, command *(for these)*, job |
| **recorded operation** | An operation that creates an operation record and stores audit evidence: replay, discard, purge or publish | destructive operation, mutating operation |
| **peek** | Show messages that are in a queue, without removing them | browse, inspect *(for this)*, get *(for this)*, sample *(for this)* |
| **replay** | Send held messages from a dead-letter queue to a destination, then remove them from the dead-letter queue | retry *(for this)*, redrive, resend, requeue *(for this)*, republish *(for the operation)* |
| **discard** | Remove chosen held messages from a queue without sending them anywhere | delete *(for the operation)*, drop *(for the operation)*, remove *(for the operation name)*, dismiss |
| **purge** | Remove messages from a queue in bulk, one purge run at a time | clear *(for this)*, empty *(as a verb for this)*, flush, truncate *(for this)* |
| **purge run** | One execution of a purge, bounded by the purge parameters in DOC-REQ. A large queue may need several | batch *(for this)*, pass *(for this)*, chunk |
| **publish** | Send a new message, written by a user, to a destination | send *(for the operation name)*, inject, produce *(for this)*, post *(for this)* |
| **dry run** | Work out what an operation would do, without changing anything on the broker, and issue a confirmation token for it | preview *(as the term)*, simulation, what-if |
| **typed confirmation** | The queue name (for a publish, the destination name), typed by a human in the UI, that a recorded operation requires before it runs | confirmation text, confirm phrase |
| **confirmation token** | A single-use, short-lived token that a dry run issues and the matching recorded operation consumes. Its binding rules are owned by DOC-SECURITY; its states by `model/state-machines.yaml` | confirm token, nonce *(for this)*, approval *(for this)* |
| **hold** *(verb)* | Read a message from a queue and store it durably in the Marites database before acting on it. What is stored is owned by DOC-DOMAIN | stage *(as a verb)*, buffer *(as a verb)*, cache *(as a verb)*, park |
| **held message** | A message Marites has held | staged message, intent, buffered message |
| **operation record** | The durable record of one recorded operation, created before any message is touched. Its contents are owned by DOC-DOMAIN | job record, run record, operation log |
| **per-message outcome** | The result of a recorded operation for one message. Values are owned by `model/state-machines.yaml` | message result, item status |
| **unresolved** | The outcome where Marites cannot tell whether an effect on the broker happened | unknown *(for this)*, indeterminate, partial *(for this)* |
| **operator-sent** | Describes a message that reached a destination through a replay or a publish, not from the adopter's own producers | manual message, injected message |
| **operator-removed** | Describes a message that left a queue through a discard, a purge, or the removal step of a replay, not by consumer acknowledgement | manually deleted, purged message *(as a class)* |
| **idempotency key** | A key a client puts on a request so that repeating the request returns the first result instead of acting twice. The rules are owned by DOC-API | request id, dedupe key |

## 4. Audit

| Term | Definition | Banned synonyms |
|---|---|---|
| **audit record** | An append-only entry that records one audited action: who, through which channel, what, when, and with what result. What is audited is owned by DOC-REQ | audit row *(in prose)*, log entry, audit event, history *(for this)* |
| **audit evidence** | The bodies stored with the audit record of a recorded operation. Which bodies, for which operation, is owned by DOC-REQ | evidence row, payload evidence, snapshot *(for this)* |

## 5. Readiness and capability

| Term | Definition | Banned synonyms |
|---|---|---|
| **feature** | A named function of Marites that can be on or off for one broker profile, such as capture or replay. The list is owned by `model/providers.yaml` | capability *(for this)*, module |
| **preflight** | A check of one broker profile that reports, item by item, whether Marites has what it needs on that broker | health check, readiness check, connection test, validation *(for this)* |
| **preflight check** | One item of a preflight, with its result and, on failure, what is missing and which feature it disables | test *(for this)*, probe |
| **provider capability** | Something a provider can do through Marites. The matrix is owned by `model/providers.yaml` | feature *(for this)*, support level |
| **permission table** | The list, per provider and per feature, of the broker permissions Marites needs. Owned by `model/providers.yaml` | grant list, required rights |
| **degraded feature** | A feature that is off for one broker profile because a preflight check failed, while other features keep working | partial mode, limited mode |

## 6. Capture and counting

| Term | Definition | Banned synonyms |
|---|---|---|
| **capture** | Continuously observe the messages entering a queue, to count them and, when the message archive is in use, to archive them. Capture never removes a message from the adopter's queue | tap, sniff, mirror *(as a verb)*, monitor *(as a verb for this)* |
| **captured queue** | A queue for which capture is on | watched queue, monitored queue, tracked queue |
| **capture state** | Whether capture of one queue is working, as reported to users. Values are owned by `model/state-machines.yaml` | capture status, health *(for this)* |
| **period** | A time interval, with a start and an end, for which counts are reported | window *(for this)*, bucket, range *(for this)* |
| **granularity** | The length of the periods in a report. Values are the `Granularity` enum in `model/data/entities.schema.json` (DR-013) | resolution *(for this)*, interval *(for this)*, tier *(for this)* |
| **in count** | The number of messages newly enqueued to a queue in a period. A redelivery is not counted again | published count, incoming |
| **out count** | The number of messages removed from a queue by consumer acknowledgement in a period | delivered count, consumed count, outgoing |
| **dead-lettered count** | The number of messages moved from a queue to a dead-letter queue in a period | DLQ count, failed count, error count |
| **expired-or-dropped count** | The number of messages that left a queue in a period because the broker expired or dropped them without dead-lettering them | lost count |
| **operator-sent count** | The number of operator-sent messages that reached a queue in a period | manual count |
| **operator-removed count** | The number of operator-removed messages that left a queue in a period | discarded count, purged count |
| **depth change** | Depth at the end of a period minus depth at its start | delta, net change |
| **unaccounted count** | The part of the in count that the other counts do not explain, for one queue and period. The formula is owned by DOC-DOMAIN. It is always reported, never hidden | gap *(for this)*, discrepancy, difference *(for this)*, error *(for this)* |
| **exact count** | A count that equals the true number of messages | precise count, accurate count |
| **approximate count** | A count that may differ from the true number within a stated error range. Which counts are approximate is owned by `model/providers.yaml` | estimate, rough count |
| **rollup** | A stored total of counts for one queue, one period and one granularity | aggregate *(for this)*, summary row |
| **reporting dashboard** | The screens that show counts over time | analytics *(for this)*, BI, metrics page |

## 7. Storage

| Term | Definition | Banned synonyms |
|---|---|---|
| **Marites database** | The PostgreSQL database that every installation of Marites needs. What it holds, and what it never holds, is owned by DOC-DOMAIN | bookkeeping store, main store, message store, primary DB |
| **message archive** | An optional database, supplied by the adopter, that holds the bodies of captured messages | message store, capture store, body store, archive DB |
| **archive adapter** | The part of Marites that writes to and reads from one kind of message-archive database | storage driver, connector *(for this)* |
| **archived message** | A captured message whose body is in the message archive | stored message, captured row |
| **retention** | How long a kind of stored data is kept before Marites deletes it. Values are owned by DOC-REQ | TTL *(in prose)*, lifetime *(for this)*, expiry *(for this)* |

## 8. Assistant

| Term | Definition | Banned synonyms |
|---|---|---|
| **assistant** | The AI helper in the Marites web UI. It acts only through a delegated credential | agent, bot, copilot, chatbot |
| **MCP client** | A program outside Marites that uses the Marites MCP server with a delegated credential | agent, integration *(for this)*, tool client |
| **AI provider** | The language-model service, hosted or local, that the assistant uses | LLM backend, model server |

## 9. Security

| Term | Definition | Banned synonyms |
|---|---|---|
| **secret** | A value that grants access, such as broker credentials, a message-archive connection secret or the master key | credential *(for all of these)*, password *(for all of these)* |
| **master key** | The key that encrypts every secret Marites stores. Supplied by the adopter. If it is lost, the stored secrets cannot be recovered | KEK *(in prose)*, root key, encryption key *(alone)* |
| **secret reference** | The name of a secret held in an external secret manager or a mounted secret file, used in configuration in place of the value | secret pointer, secret id |

## 10. Mechanism terms

These name *how* something is built. **They are allowed only in DOC-PROVIDERS, DOC-ARCH, DOC-VERIFY (DR-014) and decision records**, never in requirements, product or experience text.

| Term | Definition | Banned synonyms |
|---|---|---|
| **shadow queue** | A queue Marites declares on a broker, under a Marites name prefix, to receive a copy of messages for capture | tap queue, mirror queue, spy queue |
| **requeue** | Return a message to its queue without acknowledging it, so the broker may deliver it again | nack *(in prose)*, put back |
| **publisher confirm** | A broker's acknowledgement to a sender that it has taken responsibility for a sent message | receipt |
| **delivery limit** | A broker setting that dead-letters or drops a message once it has been delivered a set number of times | redelivery cap |

## Open questions

None open.

## Change log

| Version | Date | Change | Source |
|---|---|---|---|
| 0.1.0 | 2026-11-16 | First version | Approved by the PO, 2026-11-16 |
| 0.1.0 | 2026-11-16 | Mechanism terms also allowed in DOC-VERIFY (unreleased, no bump) | DR-014 |
| 0.1.0 | 2026-11-16 | *granularity* now points at the `Granularity` enum (unreleased, no bump) | DR-013 |
| 0.1.0 | 2026-11-16 | *operator-removed* and *operator-removed count* now include a replay's removal (unreleased, no bump) | DR-002 |
| 0.1.0 | 2026-11-16 | Patch: "tenant" made a qualified ban, so the Microsoft Entra ID tenant stays nameable. Wording only | Patch, no DR needed |
| 0.1.0 | 2026-11-16 | Patch: "nonce" and "attributes" made qualified bans, so the protocol terms (OpenID nonce, encryption nonce, Pub/Sub attributes) stay usable. Wording only | Patch, no DR needed |
| 0.1.0 | 2026-11-16 | Patch: "reader" made a qualified ban, so the ordinary word stays usable. Wording only (CONV-028, patch) | Patch, no DR needed |
| 0.1.0 | 2026-12-12 | Patch: DOC-VERIFY added to the mechanism-term owners in *Facts owned here* (DR-014); change-log versions corrected; open-questions section brought up to date (wording only, Phase 5 review) | Patch, no DR needed |
| 0.1.0 | 2026-12-12 | *typed confirmation* covers publish (unreleased, no bump) | DR-018 |
| 0.1.0 | 2026-12-13 | Open questions section: references to the retired register removed (unreleased, no bump) | DR-022 |
