---
id: DR-034
title: How the suite runs the RabbitMQ and master-key cases, when TC-CMN-907 is built, and what TC-OPS-001 checks
status: Decided
date: 2026-12-20
---

Decided by the PO on 2026-12-20.

## Context

Planning milestone M2 (broker profiles, preflight and live queues) showed four places where the suite's practice is not yet written down:

- DOC-VERIFY §4 says RabbitMQ cases run on both 3.13.x and 4.x, and §2 puts both in the `core` profile, but nothing says whether that is one run or one run per version, nor where the broker users that preflight must find lacking come from.
- TC-SEC-003 (NFR-SEC-003.AC1) and TC-SEC-004 (NFR-SEC-004.AC1) need a backend started with other master keys. The shared backend of the run must keep its key: every other case relies on it.
- TC-CMN-907 is assigned to M2, but half of it is a discard, which M3 builds, and it needs the `faults` profile, which no case has used yet.
- TC-OPS-001 has no notes, and NFR-OPS-001.AC1 speaks of "a clean machine".

## Decision

1. **Both RabbitMQ versions in one run.** The `core` profile runs RabbitMQ 3.13.x and 4.x side by side. Each `provider-integration` case for RabbitMQ runs once against each, in the same run, and writes one result entry per version with its `rabbitmqVersion` (§9). CI still runs the suite once per PostgreSQL version.
2. **A case makes the broker users it needs.** The seed gives each RabbitMQ only one user, with every right. A case that needs a user with given rights, or without some, creates that user and its own virtual host through the RabbitMQ management API, which DOC-VERIFY §1 already allows for setup, and gives Marites that user in a broker profile. No permission set is fixed in the seed.
3. **Master-key cases run their own backend.** TC-SEC-003 and TC-SEC-004 each create their own Marites database, as TC-OPS-002 does, and start the backend image on it themselves with `docker compose run`, a port of their own and the keys the criterion names. For rotation: serve with K1 and create a broker profile; stop; run `migrate` with K2 as the master key and K1 as the previous key; serve with K2 and K1, then with K2 alone, and check the profile works each time. For loss: serve with a key that decrypts nothing, and check that the profile reports its credentials must be entered again and that its broker sees no connection from Marites. The run's shared backend and database are not touched.
4. **TC-CMN-907 moves to M3**, with the discard it needs. The `faults` profile joins `conformance/compose.yaml` with it (DR-027). Until then, the retry of read-only broker calls (DOC-ARCH §3) is built but checked only by the variant's own tests.
5. **TC-OPS-001 is the run itself.** The suite starts from `docker compose up` of the reference compose setup with nothing else running, which is the "clean machine" of the criterion. The case then, through the gateway, signs in as the break-glass admin, creates a broker profile for each RabbitMQ of the run, and lists its queues. **Passes** when each step answers as the contract says and the queue the case declared is listed.

## Consequences

- Every RabbitMQ case shows both versions in one recorded run, and CI does not double.
- The seed stays small; each case states the rights it depends on, so a reader sees why preflight reports what it does.
- The master-key cases are slower than others (several starts of the backend), and need nothing in `compose.yaml` that the other cases do not.
- M2 no longer needs a fault proxy. M3 brings it with the first case that needs it.
- NFR-OPS-001.AC1 is shown on every run, not by a separate install on a fresh machine.

## Alternatives rejected

- **A CI run of the suite per RabbitMQ version.** Four runs of the suite for two PostgreSQL versions, and the recorded run would be split across files.
- **Fixed users in the seed.** Each preflight case would depend on a list kept elsewhere, and a new case would change a file other cases read.
- **Extra backend services with other keys in `compose.yaml`.** They would share the run's database, where a rotation changes the stored secrets of every other case.
- **Build the read part of TC-CMN-907 in M2.** It would bring the fault proxy one milestone early for half a case.

## Affects

DOC-VERIFY §2 (RabbitMQ in `core`), §4 (one run, both versions), §5 (the notes of TC-SEC-003, TC-SEC-004 and TC-OPS-001); `delivery/milestones.yaml` (TC-CMN-907 from M2 to M3). Version bump: minor (0.11.0).

## Supersedes (old set)

none
