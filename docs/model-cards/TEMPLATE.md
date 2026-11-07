# Model card: {{MODEL_NAME}} {{VERSION}}

> Copy this template per promoted weight. Fill every `【FILL】`. Keep the card
> next to the registry entry (sha256 + storage_uri).

## Identity

| Field | Value |
|---|---|
| Name | 【FILL】 |
| Version label | 【FILL】 |
| SHA-256 | 【FILL】 |
| Storage URI | `file://…` or `s3://…` 【FILL】 |
| Dataset version id | 【FILL】 / n/a |
| Registered by | 【FILL】 |
| Registered at | 【FILL】 ISO-8601 |

## Intended use

- **Primary task:** 【FILL — e.g. PPE detection (helmet, vest)】
- **Camera / site context:** 【FILL】
- **Out of scope:** 【FILL — e.g. not for medical diagnosis】

## Classes

| Index | Label | Notes |
|---|---|---|
| 0 | 【FILL】 | |
| 1 | 【FILL】 | |

## Metrics

| Metric | Value | Split / notes |
|---|---|---|
| mAP@50 | 【FILL】 | |
| mAP@50-95 | 【FILL】 | |
| Precision / Recall | 【FILL】 | |

Paste full JSON into ``ai_model_versions.metrics`` when registering.

## Training data

- Dataset name / version: 【FILL】
- Collection window / sites: 【FILL】
- Known bias / gaps: 【FILL】

## Ethical / PDPA notes

- Personal data in training frames? 【FILL】
- Retention of event snapshots for this model: 【FILL】

## Changelog

| Date | Change | Author |
|---|---|---|
| 【FILL】 | Initial registration | 【FILL】 |
