---
id: DOC-PRODUCT
title: Product
version: 0.15.1
status: Decided
---

# Product

## Purpose

Why Marites exists, who it serves, what v1 delivers in which order, and what it will not do. Every requirement in DOC-REQ serves a goal in this doc and belongs to one of its stages.

## Depends on

- DOC-CONV — IDs for stages and non-goals (§4), status rules (§5)
- DOC-GLOSSARY — every term used here
- DR-001 — goal IDs

## Facts owned here

- The product statement (§1).
- The product goals, one per role (§2).
- The stages of v1 and their order, including the provider order (§3).
- What "v1 is complete" means (§3).
- The non-goals (§4).
- What is planned beyond v1 (§5).
- How the stages are split into milestones: `delivery/milestones.yaml` (DR-019).

---

## 1. Product statement

Marites is self-hosted software that an adopter installs alongside the brokers it already runs. It lets Support find a failing queue, understand why its messages failed, and fix it with replay, discard, purge or publish, with every recorded operation provable afterwards. It also gives Viewer exact message volumes over time, so the adopter can decide whether a broker needs more capacity.

Marites is a client of the adopter's brokers. What that excludes is stated in NG-001 and NG-002.

## 2. Goals

Each goal belongs to one role. A requirement in DOC-REQ serves at least one goal.

| ID | Role | Goal | The question the user arrives with |
|---|---|---|---|
| G-1 | Support | **Detect**: see which queue is failing | "Something is failing. Where?" |
| G-2 | Support | **Understand**: see what failed and why | "What are these messages, and why did they fail?" |
| G-3 | Support | **Act**: replay, discard, purge or publish, safely and in place | "How do I fix it without SSH or the broker console?" |
| G-4 | Support, Admin | **Prove**: show afterwards who did what, when, and to which messages | "What exactly was done to this queue?" |
| G-5 | Viewer | **Plan capacity**: see how many messages come in, go out and are dead-lettered over time | "Is the broker keeping up, and will it next quarter?" |
| G-6 | Admin | **Configure**: connect brokers, decide who has which role, and set storage and the assistant | "How do I set this up safely for my team?" |

G-1, G-2, G-3 and G-4 form one loop: Detect → Understand → Act → Prove. A feature that serves none of the goals is not in v1.

*Goal IDs (`G-<n>`) were added to the ID scheme by DR-001.*

## 3. Stages of v1

v1 is delivered in stages. Each stage builds on the stages before it, and each lists the goals it serves. Which requirements belong to which stage is stated on each requirement in DOC-REQ ("Stage: S<n>").

| Stage | Name | Delivers | Goals | Providers |
|---|---|---|---|---|
| S1 | Live operations and audit | Sign-in with both identity providers, identity mappings and roles, the break-glass admin; broker profiles and preflight; live queue metadata; peek, replay, discard and purge on live queues, with dry runs, typed confirmation, held messages, operation records and audit evidence; the audit itself | G-1, G-2, G-3, G-4, G-6 | RabbitMQ |
| S2 | Capture and counting | Capture of chosen queues; the in, out, dead-lettered, expired-or-dropped, operator-sent, operator-removed, depth-change and unaccounted counts; rollups; the optional message archive with its first archive adapter; the storage settings | G-1, G-2, G-5, G-6 | RabbitMQ |
| S3 | Reporting | The reporting dashboard | G-5 | RabbitMQ |
| S4 | Publish | Publish, as a recorded operation | G-3, G-4 | RabbitMQ |
| S5 | Assistant | The assistant in the web UI, the MCP server, delegated credentials, the AI provider settings | G-1, G-2, G-3 | RabbitMQ |
| S6 | Azure Service Bus | Every feature of S1–S5 for Azure Service Bus, as far as `model/providers.yaml` says the provider supports it | as S1–S5 | Azure Service Bus |
| S7 | Google Pub/Sub | Every feature of S1–S5 for Google Pub/Sub, as far as `model/providers.yaml` says the provider supports it | as S1–S5 | Google Pub/Sub |

**Order.** Stages are delivered in the order of the table. A stage starts only when the stage before it is complete.

**A stage is complete** when the first variant passes every conformance case that covers a `MUST` requirement of that stage. The cases and the definition of passing are owned by DOC-VERIFY. **The conformance suite grows with the stages**: the cases for a stage are written and run in that stage, not afterwards.

**v1 is complete** when S7 is complete.

**The first variant** is the only variant built during v1. Its stack is recorded in its own repository (DR-025) and in a decision record, not here (CONV-022).

## 4. Non-goals

Marites v1 does none of the following. A request to build any of them is a change to this list, made by a decision record (CONV-028), not a feature request.

| ID | Status | Non-goal |
|---|---|---|
| NG-001 | Decided | Provisioning, hosting, upgrading, scaling or repairing a broker |
| NG-002 | Decided | Creating, changing or deleting any broker resource the adopter owns, including its dead-letter configuration. Only resources that Marites creates for its own use are changed by Marites |
| NG-003 | Decided | Supporting any messaging platform other than the three providers, such as Kafka, Amazon SQS or Amazon SNS |
| NG-004 | Decided | Alerting, paging or notification integrations |
| NG-005 | Decided | Running as a hosted service for third parties, or serving more than one organisation from one installation |
| NG-006 | Decided | A graph of message flow between destinations and queues |
| NG-007 | Decided | Reports about data older than its retention |
| NG-008 | Decided | Rewinding a whole Pub/Sub subscription to a point in time |
| NG-009 | Decided | A propose-and-approve workflow, in which one credential drafts a recorded operation for someone else to approve |
| NG-010 | Decided | Any way to use Marites without signing in |
| NG-011 | Decided | Recorded operations that run on a schedule or by automation, without a human's typed confirmation |
| NG-012 | Decided | A separate design for phone-sized screens. Narrow screens are covered only by the accessibility requirements in DOC-REQ |
| NG-013 | Decided | One required look for every frontend. Each frontend variant starts from the design baseline (DOC-DESIGN) and lists in its variant doc every place it differs, with the reason (DR-021) |
| NG-014 | Decided | Recording later what a user found on the broker for a message whose outcome is `unresolved`. An unresolved outcome is final (DR-022) |

## 5. Beyond v1

Planned, and not built in v1. Listed so that v1 is designed not to block them, and so that a developer does not build them early.

| Item | Note |
|---|---|
| More archive adapters | For example SQL Server, MariaDB and Cosmos DB. Each is its own milestone, with its own capability notes and conformance cases |
| More variants | Further backends and frontends that implement the same spec. Each is "done" only when it passes the conformance suite. Which stacks they use is recorded in their own repositories (DR-025), not here |
| Access scoping | Limiting an identity mapping to some broker profiles (DR-008). In v1 a role applies to the whole installation, and teams that need separation run separate installations |
| Secret managers | Secret references to named secrets in external secret managers (DR-010). In v1 a secret reference is a mounted file |

## Open questions

None open.

## Change log

| Version | Date | Change | Source |
|---|---|---|---|
| 0.1.0 | 2026-11-16 | First version | Approved by the PO, 2026-11-16 |
| 0.1.0 | 2026-11-16 | §5 gains access scoping and secret managers (unreleased, no bump) | DR-008, DR-010 |
| 0.1.0 | 2026-12-12 | Patch: goal range written out (wording only, found by `tools/specgen.py`) | Patch, no DR needed |
| 0.1.0 | 2026-12-12 | *Facts owned here* names `delivery/milestones.yaml` (unreleased, no bump) | DR-019 |
| 0.1.0 | 2026-12-13 | NG-013: frontends start from the design baseline (unreleased, no bump) | DR-021 |
| 0.1.0 | 2026-12-13 | NG-014 added; open-questions references removed (unreleased, no bump) | DR-022 |
| 0.2.0 | 2026-12-19 | §3 and §5 point to the variant's repository for its stack | DR-025 |
