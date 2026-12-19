---
id: DR-024
title: The form of the settings and of MARITES_CONFIG_FILE
status: Decided
date: 2026-12-19
---

## Context

DOC-ARCH §8 lists every setting but does not say how some values are written. The first variant had to choose while it built its settings. Every variant is started by the same conformance suite, and one adopter's configuration should work with any variant, so the form has to be the same everywhere and belongs in the spec.

## Decision

DOC-ARCH §8 gains a subsection, *Form of the values*:

1. **An empty variable is unset.** Container tools pass an empty variable for each setting left blank.
2. **Secret files.** When both a secret variable and its `_FILE` form are set, the file is used. Line ends at the end of the file are not part of the secret. An unreadable or empty file stops startup.
3. **Database connections** are URLs: `postgresql://<account>:<password>@<host>:<port>/<database>`, with reserved characters percent-encoded. `postgres://` means the same. Two connections that name the same account stop startup (SEC-014).
4. **Lists**, such as MARITES_TRUSTED_PROXIES, are separated by commas. Spaces around an entry are ignored.
5. **MARITES_CONFIG_FILE** is one YAML mapping:
   - Each key is the name of a non-secret setting, written as in the table. Each value is written as it would be in the environment.
   - One more key, `brokerProfiles`, holds a list. Each entry has the fields of `CreateBrokerProfile` in `contract/openapi.yaml`, and its `secret` has a `reference`, never `values`.
   - A secret setting stops startup, in either of its forms. So does a key that is not listed here, a key given twice, and a broker profile with `values`. The message names the key or the broker profile.

   ```yaml
   MARITES_LOG_LEVEL: info
   MARITES_TRUSTED_PROXIES: 10.0.0.0/8, 192.0.2.7
   brokerProfiles:
     - name: orders
       provider: rabbitmq
       environment: prod
       connection: {amqpUri: "amqps://mq.example:5671", managementUri: "https://mq.example:15671", vhost: "/"}
       secret: {kind: basic, reference: "file:/run/secrets/orders"}
   ```

6. **No value in a message.** A startup message names the setting and what it must be, and never repeats the value, which may be a secret (SEC-013).

One question stays open and is added to *Open questions* in DOC-ARCH (CONV-026). It must be decided before the milestone that builds broker profiles:

> What happens to a broker profile that comes from MARITES_CONFIG_FILE after the first start: whether a later change to the file updates it, whether an Admin may edit or delete it, how the file named by its secret reference holds more than one secret field, and which principal its audit record names.

## Consequences

- The conformance suite can write one configuration and use it with every variant.
- `marites-react-csharp` already follows points 1 to 4, 6 and the settings part of 5. It refuses `brokerProfiles` until the milestone that builds broker profiles.
- The setting names, defaults and meanings do not change.

## Alternatives rejected

- **Nested YAML groups, such as `log: {level: info}`.** They read better, but every setting would have two names, and the spec would need a table to map them.
- **Ignore an unknown key.** A misspelt setting would silently keep its default.
- **Key-value connection strings.** Each database library has its own form; the URL form is understood by the tools of every stack.

## Affects

DOC-ARCH §8 and *Open questions*. Version bump: minor.

## Supersedes (old set)

none
