# 1. System Architecture

Status: **approved 20 December 2026**. Implemented so far: the Phase 0 skeleton only.

## 1.1 Architectural style

PulseIQ is a **modular monolith**: one codebase run as three processes.

| Process | What it runs | Why separate |
|---|---|---|
| `api` | FastAPI app: auth, all REST endpoints, server-sent events that tell the live page when readings arrive | Single deployable unit keeps a student team productive; modules are isolated by package boundaries, not network boundaries |
| `worker` | Celery workers: measurement ingestion pipeline, baseline recomputation, anomaly detection, notifications, report generation, SOS delivery retries | Intelligence work is CPU-bound and must never block API requests |
| `beat` | Celery beat scheduler: reminders, nightly baselines, stale-sync checks | Time-driven jobs |

**Decision: modular monolith, not microservices.** The spec asks for the intelligence engine to be "a separate backend intelligence service". We satisfy this with a hard package boundary (`app/intelligence/`) that the API never imports directly — the API only enqueues jobs and reads results from the database. That gives the same separation that matters for the research claim (the engine is independently testable and runnable offline against datasets in `notebooks/`) without the operational cost of a second service. It can be split into its own container later without code changes because its only interfaces are the queue and the database.

## 1.2 Layered view

```mermaid
flowchart TB
  subgraph P["Presentation"]
    WEB["React web app<br/>(patient / doctor / hospital / platform admin)"]
    MOB["React Native mobile app<br/>(patient-first: sync, dashboard, SOS, reminders)"]
  end

  subgraph A["API layer — FastAPI"]
    AUTH["Auth + sessions"]
    POL["Policy engine<br/>RBAC + consent checks"]
    VAL["Pydantic validation<br/>rate limiting"]
    REST["REST routers /api/v1"]
    WS["Server-sent events: new readings arrived"]
  end

  subgraph S["Application services"]
    PAT["Patients & profiles"]
    REC["Medical records"]
    DOC["Doctors"]
    HOS["Hospitals & departments"]
    APT["Appointments & consultations"]
    ING["Measurement ingestion"]
    LIFE["Lifestyle: food, water, exercise, sleep"]
    WH["Women's health"]
    SOS["Emergency SOS<br/>(deterministic state machine)"]
    NOTI["Notifications"]
    REP["Analytics & reports"]
  end

  subgraph I["Intelligence layer (worker only)"]
    DQ["Data reliability assessor"]
    BL["Personal baseline service"]
    CTX["Context collector"]
    AD["Anomaly detectors"]
    PRI["Deterministic prioritiser"]
    EXP["Explanation builder"]
    AG["LangGraph assistant + RAG"]
  end

  subgraph D["Data layer"]
    PG[("PostgreSQL + pgvector")]
    FS[("Private object storage<br/>SeaweedFS or any S3-compatible")]
    RD[("Redis: queue, cache, rate limits")]
  end

  subgraph X["Integration layer"]
    HC["Health Connect (on device)"]
    HK["Apple HealthKit (on device)"]
    FCM["Firebase Cloud Messaging"]
    SMS["SMS gateway adapter"]
    LLM["Gemini API"]
  end

  WEB --> REST
  MOB --> REST
  WEB --> WS
  HC --> MOB
  HK --> MOB
  REST --> AUTH --> POL --> S
  S --> PG
  REC --> FS
  ING -->|enqueue| RD
  RD --> I
  I --> PG
  NOTI --> FCM
  NOTI --> SMS
  AG --> LLM
  SOS --> NOTI
  SOS -.->|never| AG
```

## 1.3 The three critical flows

### A. Wearable measurement → explainable alert

```mermaid
sequenceDiagram
  participant W as Wearable + companion app
  participant HC as Health Connect / HealthKit
  participant M as PulseIQ mobile app
  participant API as FastAPI
  participant Q as Redis queue
  participant E as Intelligence worker
  participant DB as PostgreSQL
  participant N as Notification service

  W->>HC: writes readings (vendor-controlled)
  M->>HC: read changes since last sync token
  M->>API: POST /measurements/batch (idempotent)
  API->>DB: upsert raw rows, write sync_log
  API->>Q: enqueue analyse(user, types, window)
  API-->>M: accepted + per-record status
  E->>DB: load new rows
  E->>E: 1 reliability assessment
  E->>DB: store quality status + data_quality_events
  E->>E: 2 baseline lookup / update
  E->>E: 3 detectors (rule, robust-z, Isolation Forest)
  E->>DB: 4 collect context (activity, sleep, meds, symptoms)
  E->>E: 5 context adjustment + deterministic priority
  E->>E: 6 build structured explanation
  E->>DB: anomaly_event + health_alert + alert_explanation
  E->>N: notify (respecting preferences)
  N-->>M: push / in-app
```

Key property: **the web app never reads a phone's health store.** The one exception to "no wearable" is a standard Bluetooth heart-rate strap, which Chrome and Edge can read while the page is open. Health Connect and HealthKit are on-device APIs, so the mobile app is the only ingestion path for wearable data. The web app additionally supports manual entry (clearly marked `source = manual`).

### B. Doctor reads a patient record

1. Doctor requests `GET /doctor/patients/{id}/measurements`.
2. Auth middleware verifies the access token and role.
3. Policy engine loads active `user_consents` for (patient, doctor) and checks the requested data category is in scope, not expired, not revoked.
4. On allow: the read happens and an `access_logs` row is written (who, what category, purpose, when). On deny: 403 and an audit entry.
5. Women's-health categories are never satisfied by a general consent — they need their own explicit scope.

### C. SOS

A deterministic state machine, isolated in `app/services/sos/`, with **no import path to the LLM or anomaly code**:

`countdown (on the phone, cancellable, 10 s) → dispatching (event created on server) → delivered | partially_delivered | failed → acknowledged → resolved`

The full state diagram is in [08-user-workflows.md](08-user-workflows.md).

Triggers are: explicit user action only (v1). Anomaly alerts may *suggest* opening the SOS screen; they can never create an SOS event.

## 1.4 Major architectural decisions

| # | Decision | Rationale | Alternative rejected |
|---|---|---|---|
| D1 | Modular monolith + Celery workers | Team size and timeline; clear module seams | Microservices: ops overhead with no benefit at this scale |
| D2 | Mobile app is the only wearable ingestion path | Health Connect/HealthKit are on-device only | Direct vendor cloud APIs (Fitbit, Samsung): each needs partner approval |
| D3 | React Native via **Expo with a custom dev client** | Fast iteration; Health Connect needs native modules so Expo Go is not enough, dev client is | Bare RN: more native setup for little gain |
| D4 | Android first, iOS designed-for but optional | HealthKit needs a Mac, a paid Apple Developer account and a physical iPhone | Parallel iOS: blocks on hardware/accounts |
| D5 | Detection is deterministic + classical ML; LLM only *rephrases* | Reproducible, evaluable, safe; explanations stay faithful to computed facts | LLM-generated alerts: unverifiable, cannot be evaluated honestly |
| D6 | Consent enforced in one policy module called by every patient-data endpoint | Single place to test and audit | Per-endpoint ad hoc checks: guaranteed gaps |
| D7 | Access JWT (15 min) + rotating opaque refresh token stored hashed in `user_sessions` | Revocable sessions, reuse detection | Long-lived JWTs: cannot be revoked |
| D8 | Files in private object storage; downloads streamed through an authorised API endpoint or 60-second pre-signed URLs | No public URLs for medical documents | Static file serving |
| D9 | Field-level encryption (AES-GCM, key from env/KMS) for the most sensitive columns, plus volume encryption | "At rest" requirement with defence in depth | Disk encryption only |
| D10 | `health_measurements` range-partitioned by month, with a daily aggregate table | Heart-rate samples grow fast; dashboards read aggregates | One unpartitioned table |
| D11 | Notification and SMS providers behind adapter interfaces with a `console` dev provider | Project runs end-to-end with zero paid accounts | Hard dependency on Twilio/MSG91 |
| D12 | LLM behind a provider interface (Gemini default) | Spec allows "another configured LLM"; Gemini's terms restrict medical use and personal data (risk R1 in [11-roadmap-risks.md](11-roadmap-risks.md)) | Direct SDK calls scattered in code |

## 1.5 Deployment view

Development (docker-compose): `postgres` (pgvector image), `redis`, `storage`, `api`, `worker`, `beat`. Web runs with Vite on the host; mobile via Expo dev client on a physical Android phone.

Demonstration/production: same containers on one cloud VM (or Render/Railway/Fly), managed Postgres optional, TLS terminated by Caddy or the platform. Structured JSON logs, request IDs, `/health` and `/ready` endpoints, Sentry (optional, free tier).

## 1.6 Cross-cutting concerns

- **Configuration**: `pydantic-settings`, everything from environment; `.env.example` committed, `.env` git-ignored. No secrets in code.
- **Errors**: one error envelope `{ "error": { "code", "message", "details", "request_id" } }`.
- **Idempotency**: `Idempotency-Key` header on SOS creation and measurement batches.
- **Time**: all timestamps stored UTC (`timestamptz`); user timezone stored on profile (default Asia/Kolkata); day-bucketed analytics use the user's timezone.
- **Provenance**: every displayed number carries one of `measured | manual | estimated | ai_generated | sample` so the UI can label it.
- **Sample data**: a seed script creates demo accounts whose rows are flagged `is_sample = true`; the UI shows a persistent "Sample data" badge for them.
