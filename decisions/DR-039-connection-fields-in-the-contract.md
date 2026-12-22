---
id: DR-039
title: The connection and secret fields of a provider in the contract
status: Decided
date: 2026-12-22
---

## Context

SCR-BROKER-EDIT asks for "connection fields for the provider, secret kind and its fields". Those fields are listed only in `model/providers.yaml` (`connection.<provider>.fields` and `secretKinds`). `contract/openapi.yaml` describes `connection` as a free object and `SecretInput.values` as a map of strings.

A frontend is built from the contract alone: DOC-ARCH §13 says it calls the API only through the generated client, and TC-CMN-903 builds it from a folder that holds `contract/` and nothing else. So a frontend cannot learn a provider's fields without retyping them, which DEVELOPER.md rule 5 forbids, and renaming a field in the model would not break its build.

## Decision

Decided by the PO on 2026-12-22.

1. **The contract lists each provider's field names as generated enums**, written by `tools/specgen_enums.py` from `model/providers.yaml`, like the other generated blocks (CONV-004). For RabbitMQ:

   | Schema | Generated from |
   |---|---|
   | `RabbitmqConnectionField` | `connection.rabbitmq.fields` |
   | `RabbitmqSecretKind` | `connection.rabbitmq.secretKinds` |
   | `RabbitmqBasicSecretField` | `connection.rabbitmq.secretKinds.basic.fields` |

2. **A provider's blocks join the contract with its stage**: Azure Service Bus in S6, Google Pub/Sub in S7. A secret kind with no fields, such as `managed_identity`, has no block, because an enum cannot be empty.
3. **The contract's shapes do not change.** `connection` stays an object and `SecretInput.values` a map. Which fields are required, and what each one means, stay in `model/providers.yaml`. The backend still validates them and answers `ERR-CMN-001` naming the field.

## Consequences

- A frontend shows a form for each provider from the generated names, with its own labels, and a renamed field breaks its build.
- No tool changes: `specgen_enums.py` already reads the keys of a mapping and the items of a list.
- A form cannot mark a field as required from the contract alone. The backend's answer marks it after a submit (DOC-UX §5.5).

## Alternatives rejected

- **Let the frontend read `model/providers.yaml`.** TC-CMN-903 builds the frontend from `contract/` alone, and a second source of the API's shapes is what DOC-ARCH §13 rules out.
- **A full schema per provider, with required fields and descriptions.** `specgen_enums.py` writes enums only; a generator of whole schemas is a new tool, for a form that the backend checks anyway.
- **An API operation that returns the fields.** A new operation for data that is fixed at build time.

## Affects

`contract/openapi.yaml` (generated enums); DOC-API §1; DOC-UX SCR-BROKER-EDIT. Version bump: minor (0.15.0, with DR-038).

## Supersedes (old set)

none
