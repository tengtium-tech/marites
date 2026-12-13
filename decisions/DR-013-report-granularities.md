---
id: DR-013
title: Report granularities and rollup tiers
status: Decided
date: 2026-11-16
---

## Context

OQ-009 asked which granularities the reporting dashboard offers and over what horizon. DOC-ARCH §6 proposed stored tiers, and the PO approved that proposal with DOC-ARCH on 2026-11-16. DOC-GLOSSARY says granularity values are owned by DOC-REQ, but a value list belongs in a machine-readable file (CONV-003), and DOC-ARCH's tier retention values are retention, which DOC-GLOSSARY says DOC-REQ owns.

## Decision

1. **Granularities offered** by every counts and report operation: `hour`, `day`, `week`, `month`, `quarter`, `year`. Weeks start on Monday; all periods are in UTC.
2. The values are the `Granularity` enum in `model/data/entities.schema.json`, generated into `contract/openapi.yaml`. DOC-GLOSSARY's *granularity* row points there.
3. The one-minute smallest stored granularity of DOC-ARCH §6 is internal. It is not offered by the API.
4. Two parameters are added to DOC-REQ §1; DOC-ARCH §6 cites them instead of numbers:

| ID | Meaning | Default | Range or hard maximum | Unit | Admin-settable | Status | Source |
|---|---|---|---|---|---|---|---|
| PRM-MINUTE-ROLLUP-RETENTION | Retention of one-minute rollups | 48 | 24–168 | hours | no | Decided | DR-013 |
| PRM-HOUR-ROLLUP-RETENTION | Retention of hour rollups | 90 | 7–400 | days | yes | Decided | DR-013 |

   PRM-ROLLUP-RETENTION is the retention of day rollups. Week, month, quarter and year are computed from day rollups, so they reach back as far as day rollups do.
5. `getReportAvailability` reports `hour` only for ranges within PRM-HOUR-ROLLUP-RETENTION, and the others for ranges within PRM-ROLLUP-RETENTION (FR-RPT-003.AC2).

## Consequences

- OQ-009 is answered.
- `Granularity` is no longer an open string in the contract.

## Alternatives rejected

- **Offer minutes.** The minute tier is kept for 48 hours only; offering it would make most report ranges refuse it.

## Affects

DOC-GLOSSARY (*granularity*); DOC-REQ §1, §10; `model/data/entities.schema.json` (`Granularity`); `contract/openapi.yaml`; DOC-ARCH §6; DOC-DOMAIN §9.

## Supersedes (old set)

none
