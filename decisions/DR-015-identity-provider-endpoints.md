---
id: DR-015
title: Identity-provider endpoints are settings with real defaults
status: Decided
date: 2026-11-16
---

## Context

The conformance suite signs in through a mock OpenID provider (DOC-VERIFY §2), so the backend must accept that provider's issuer and keys. DOC-ARCH §8 had no setting for them (OQ-023). Microsoft Entra ID national clouds use a different authority as well.

## Decision

Add to DOC-ARCH §8:

| Setting | Meaning | Default | Secret |
|---|---|---|---|
| MARITES_GOOGLE_ISSUER | The issuer Google ID tokens must carry (SEC-001) | `https://accounts.google.com` | no |
| MARITES_GOOGLE_JWKS_URL | Where Google's signing keys are read | `https://www.googleapis.com/oauth2/v3/certs` | no |
| MARITES_ENTRA_AUTHORITY_URL | The Microsoft Entra ID authority; the issuer and signing keys are read from its OpenID configuration for the configured tenant | `https://login.microsoftonline.com` | no |

A production installation keeps the defaults, except for an Entra national cloud.

## Consequences

- The tested build is the shipped build; only configuration differs.
- A wrong value makes every sign-in with that provider fail closed (SEC-001); it cannot let anyone in.

## Alternatives rejected

- **A test-only build flag.** The tested build would differ from the shipped one.

## Affects

DOC-ARCH §8; SEC-001; DOC-VERIFY §2.

## Supersedes (old set)

none
