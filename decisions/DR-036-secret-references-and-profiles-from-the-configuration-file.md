---
id: DR-036
title: What a secret reference file holds, and how broker profiles from the configuration file behave
status: Decided
date: 2026-12-20
---

Decided by the PO on 2026-12-20. Applied in 0.13.0.

## Context

M2.2 builds SEC-010 to SEC-013 and NFR-SEC-001 to 004. Three things are not yet decided:

- **The secret reference file.** SEC-011 and DR-010 say a secret reference is `file:<absolute path>` to a mounted secret file. A RabbitMQ secret of kind `basic` has four fields (amqpUsername, amqpPassword, managementUsername, managementPassword). Nothing says how one file holds four fields, when it is read, or what happens when it cannot be read.
- **Profiles from MARITES_CONFIG_FILE after the first start.** DOC-ARCH's open questions ask whether a later change to the file updates the profile, whether an Admin may edit or delete it, and which principal its audit record names. They are marked "to be decided before M2" (DR-024). NFR-SEC-002.AC2, which M2.2 owns, needs a profile from the file to work.
- **The secret kind is not stored.** `BrokerProfile.secretKind` is a required field of the API, but ENT-BrokerProfile has no field for it. M2.3 answers the provider's only kind, which works only while each provider has one.

## Decision

1. **A secret reference file holds a YAML mapping** whose keys are exactly the fields of the secret kind, each value a string. JSON is accepted, since it is YAML.

   ```yaml
   amqpUsername: marites
   amqpPassword: "..."
   managementUsername: marites-monitor
   managementPassword: "..."
   ```

2. **The file is read each time the secret is used**, and its contents are never stored: the Marites database holds only the reference (INV-013). A change to the file takes effect at the next use, without a change in Marites.
3. **A reference that cannot be used is like credentials the broker rejects:**
   - Through the API, a reference whose file cannot be read, or does not hold exactly the kind's fields, is refused with `ERR-BRK-003`. Nothing is stored.
   - Later, the same problem moves the profile to `credentials_required`, and SM-BROKER-READINESS.T04 gains that trigger.
   - SM-BROKER-READINESS.T05 gains a second trigger: an Admin runs a preflight on a profile whose reference can now be used.
   - Messages name the reference and what is wrong with it, never the contents (SEC-013).
4. **`migrate` applies the broker profiles of MARITES_CONFIG_FILE**, and the api and worker processes do not. That way it happens once per deployment, not once per instance. `migrate` does not call the broker, so a new profile starts `unchecked`.
   - A profile is matched by name. A missing one is created. For one that exists, its environment, connection, secret kind and reference are set to the file's values when they differ.
   - A profile removed from the file is not deleted. Deleting is an Admin's act.
   - An Admin may change or delete a profile from the file through the API, as any other. The next `migrate` puts the file's values back, and re-creates the profile if it was deleted. DOC-ARCH §8 says so.
5. **Changes made from the file are audited** as `broker_profile_change`, with:
   - A new principal kind, `system` ("Marites itself, applying its configuration"), with no identity mapping and no role.
   - A new audit-only channel, `config`, which no request ever arrives on and which holds no capability.
6. **ENT-BrokerProfile gains `secretKind`** (required, a secret kind of the provider), for profiles with stored values and with references alike.

## Consequences

- An adopter can rotate a broker password by rewriting the mounted file, with no call to Marites.
- An Admin's change to a profile from the file lasts only until the next deployment. DOC-ARCH §8 states this so it is not a surprise.
- Audit readers see `system` and `config` records. The audit screen and filters show them like any other record.
- DOC-ARCH's open question on configuration-file profiles is closed.
- `migrate` gains a step. It still never calls a broker.

## Alternatives rejected

- **One file per field (a directory reference, as Kubernetes mounts a Secret).** It does not fit Docker secrets, which are single files. A Kubernetes Secret can hold the YAML under one key.
- **Read the file once, at creation, and store it encrypted.** Rotating the broker password would then need a call to Marites, and the database would hold a copy of a secret the adopter keeps elsewhere.
- **Profiles from the file are read-only in the API.** That needs a new error and a flag on the profile, and it blocks an Admin from fixing a broken profile during an incident.
- **The api process applies the file at start.** Several api instances would race. `migrate` already runs once, first.
- **Name the configuration file's changes by no principal.** Every audit record has a principal and a channel. Leaving them empty would make these records the only exception.

## Affects

- `09-architecture.md`:
  - §8: the reference file's form; profiles from the file are applied by `migrate`, with the rules of point 4.
  - The open question is removed.
- `06-security.md` SEC-011: the file's form and that it is read at each use.
- `model/state-machines.yaml`: SM-BROKER-READINESS.T04 and T05 gain the reference triggers.
- `model/data/entities.schema.json`: BrokerProfile gains `secretKind`; Principal kind gains `system`; Channel gains `config`.
- `model/roles.yaml`: the channel `config`, holding nothing.
- `contract/openapi.yaml`: the regenerated Channel; Principal kind gains `system`.
- `04-domain-and-data.md`: ENT-BrokerProfile's field list.

Version bump: minor (0.13.0).

## Supersedes (old set)

Nothing.
