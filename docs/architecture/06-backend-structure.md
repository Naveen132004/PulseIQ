# 6. Backend Module Structure

## 6.1 Repository

```text
pulseiq/
├── apps/
│   ├── web/src/{app,features,components,lib,api}
│   └── mobile/src/{navigation,features,components,health,lib}
│       └── health/            # HealthSource interface + Health Connect / HealthKit adapters
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/v1/            # routers only: parse, authorise, call service, return
│   │   ├── core/              # config, security, database, errors, logging, encryption, rate limits
│   │   ├── policy/            # RBAC table, consent evaluation, access logging
│   │   ├── models/            # SQLAlchemy, one file per domain
│   │   ├── schemas/           # Pydantic request and response models
│   │   ├── repositories/      # queries; every patient query requires patient_id
│   │   ├── services/
│   │   │   ├── accounts/ patients/ records/ timeline/
│   │   │   ├── doctors/ hospitals/ appointments/ consultations/
│   │   │   ├── measurements/ lifestyle/ cycle/
│   │   │   ├── sos/           # state machine, snapshot, dispatch
│   │   │   ├── notifications/ reports/ governance/
│   │   ├── intelligence/      # research core; pure functions over dataframes
│   │   │   ├── reliability/ baselines/ detectors/
│   │   │   ├── context/ prioritisation/ explanations/
│   │   │   └── pipeline.py    # engine version is stamped on every output
│   │   ├── agents/            # LangGraph graph, nodes, tools, guardrails, RAG
│   │   ├── integrations/      # llm, sms, push, email, storage adapters
│   │   └── workers/           # Celery app, task modules, schedule
│   ├── alembic/
│   └── tests/{unit,integration,security,evaluation}
├── datasets/                  # download scripts and licences; raw data git-ignored
├── notebooks/
├── infrastructure/{docker,deployment}
├── docs/
└── docker-compose.yml
```

Changes from the suggested structure: `ml/` becomes `intelligence/` because most of it is not machine learning, and `policy/` is its own package.

## 6.2 Dependency rules (checked in CI with import-linter)

1. `api → services → repositories → models`. Never upwards.
2. `api` must not import `intelligence`; it enqueues jobs.
3. `services/sos` must not import `agents` or `intelligence`.
4. `agents` reads patient data only through `policy`-checked tools, never through repositories.
5. `intelligence` does no I/O except in `pipeline.py`, so the same code runs in evaluation notebooks and production.

## 6.3 Background work

| Queue | Jobs |
|---|---|
| `critical` | SOS dispatch and retries. Dedicated worker so nothing can delay it |
| `analysis` | Reliability, detection, alerts, baseline recompute |
| `notifications` | Push, SMS, email, reminders |
| `documents` | Text extraction, OCR, PDF reports, export |

Scheduled: baselines nightly; reminders every minute; stale-source check hourly; retention clean-up nightly.

**SOS does not rely on Redis.** The event and its recipients are committed to PostgreSQL first (outbox pattern). A sweep every 15 seconds dispatches anything the queue missed.

## 6.4 External adapters

| Interface | Development default | Real provider |
|---|---|---|
| `LLMProvider` | Recorded fixture responses in tests | Gemini |
| `PushProvider` | Console | Firebase Cloud Messaging |
| `SmsProvider` | Console | Configurable gateway |
| `EmailProvider` | Console or Mailpit | SMTP |
| `StorageProvider` | SeaweedFS | Any S3-compatible store |

A provider that is not configured reports `not_configured`; the system never records a message as delivered when nothing was sent.
