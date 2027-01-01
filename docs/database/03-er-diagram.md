# 3. Database Design

PostgreSQL with `pgvector`. All primary keys are UUIDs, all timestamps are `timestamptz` in UTC, and mutable tables carry `created_at` / `updated_at` (omitted from the diagrams). Diagrams are split by domain for readability; `USERS` and `PATIENT_PROFILES` are the shared anchors.

## 3.1 Identity, hospitals and governance

```mermaid
erDiagram
  ROLES ||--o{ USERS : "assigned to"
  USERS ||--o{ USER_SESSIONS : has
  USERS ||--o| PATIENT_PROFILES : "is a"
  USERS ||--o| DOCTOR_PROFILES : "is a"
  USERS ||--o{ HOSPITAL_ADMINS : "administers via"
  HOSPITALS ||--o{ HOSPITAL_ADMINS : has
  HOSPITALS ||--o{ DEPARTMENTS : contains
  DEPARTMENTS ||--o{ DOCTOR_DEPARTMENTS : has
  DOCTOR_PROFILES ||--o{ DOCTOR_DEPARTMENTS : "works in"
  SPECIALIZATIONS ||--o{ DOCTOR_PROFILES : classifies
  DOCTOR_PROFILES ||--o{ DOCTOR_VERIFICATIONS : submits
  PATIENT_PROFILES ||--o{ USER_CONSENTS : grants
  DOCTOR_PROFILES ||--o{ USER_CONSENTS : receives
  USER_CONSENTS ||--o{ CONSENT_RECORD_ITEMS : "limits to"
  USERS ||--o{ ACCESS_LOGS : "acts in"
  PATIENT_PROFILES ||--o{ ACCESS_LOGS : "subject of"
  USERS ||--o{ AUDIT_LOGS : performs

  USERS {
    uuid id PK
    uuid role_id FK
    citext email UK
    text password_hash
    text phone_enc
    text status
    bool is_sample
  }
  USER_SESSIONS {
    uuid id PK
    uuid user_id FK
    text refresh_token_hash UK
    uuid token_family
    timestamptz expires_at
    timestamptz revoked_at
  }
  PATIENT_PROFILES {
    uuid id PK
    uuid user_id FK
    text full_name
    date date_of_birth
    numeric height_cm
    text blood_group
    text timezone
  }
  DOCTOR_PROFILES {
    uuid id PK
    uuid user_id FK
    uuid specialization_id FK
    text full_name
    int experience_years
    text verification_status
    bool is_active
  }
  DOCTOR_VERIFICATIONS {
    uuid id PK
    uuid doctor_id FK
    uuid reviewed_by FK
    text registration_no
    text council
    text status
  }
  HOSPITALS {
    uuid id PK
    text name
    text address
    jsonb facilities
    text status
  }
  USER_CONSENTS {
    uuid id PK
    uuid patient_id FK
    uuid grantee_doctor_id FK "null for AI or module consent"
    text consent_type "doctor_share, ai_context, womens_health, emergency"
    text_array scopes
    text purpose
    timestamptz expires_at
    timestamptz revoked_at
  }
  CONSENT_RECORD_ITEMS {
    uuid consent_id FK
    uuid report_id FK
  }
  ACCESS_LOGS {
    bigint id PK
    uuid actor_id FK
    uuid patient_id FK
    uuid consent_id FK
    text data_category
    timestamptz at
  }
```

## 3.2 Medical records and care

```mermaid
erDiagram
  PATIENT_PROFILES ||--o{ MEDICAL_CONDITIONS : has
  PATIENT_PROFILES ||--o{ MEDICAL_HISTORIES : has
  PATIENT_PROFILES ||--o{ ALLERGIES : has
  PATIENT_PROFILES ||--o{ MEDICATIONS : takes
  MEDICATIONS ||--o{ MEDICATION_SCHEDULES : "reminded by"
  PATIENT_PROFILES ||--o{ SYMPTOMS : reports
  PATIENT_PROFILES ||--o{ MEDICAL_REPORTS : uploads
  MEDICAL_REPORTS ||--o| REPORT_EXTRACTIONS : "text from"
  PATIENT_PROFILES ||--o{ HEALTH_EVENTS : records
  DOCTOR_PROFILES ||--o{ AVAILABILITY_RULES : sets
  DOCTOR_PROFILES ||--o{ AVAILABILITY_EXCEPTIONS : sets
  PATIENT_PROFILES ||--o{ APPOINTMENTS : books
  DOCTOR_PROFILES ||--o{ APPOINTMENTS : attends
  DEPARTMENTS ||--o{ APPOINTMENTS : "under"
  APPOINTMENTS ||--o{ APPOINTMENT_EVENTS : "history of"
  APPOINTMENTS ||--o| CONSULTATIONS : "results in"
  CONSULTATIONS ||--o{ PRESCRIPTIONS : includes
  CONSULTATIONS ||--o{ FOLLOW_UPS : schedules

  MEDICAL_REPORTS {
    uuid id PK
    uuid patient_id FK
    text category
    text title
    date report_date
    text storage_key UK
    text mime_type
    text sha256
  }
  MEDICATIONS {
    uuid id PK
    uuid patient_id FK
    text name
    text dosage_text
    text_array effect_tags "e.g. may_affect_heart_rate"
    date start_date
    date end_date
  }
  SYMPTOMS {
    uuid id PK
    uuid patient_id FK
    text name
    int severity
    timestamptz onset_at
  }
  APPOINTMENTS {
    uuid id PK
    uuid patient_id FK
    uuid doctor_id FK
    uuid department_id FK
    tstzrange slot
    text status
    text reason
  }
  CONSULTATIONS {
    uuid id PK
    uuid appointment_id FK
    text notes_enc
    text observations_enc
    text recommendations
  }
```

## 3.3 Health data and intelligence

**As built for devices** (migrations `0013` and `0014`): `device_connections` (kind, label, status,
hashed pairing code and token, permissions, last sync and error), `sync_runs` (one row per sync:
counts, refusals by reason, apps), and on `measurements` the columns `connection_id`, `origin` (the
app that recorded it), `external_id` (the phone's record id, for duplicates) and `received_at`.
Deleting a connection deletes its runs and readings. `hospitals` gained `website`, `latitude` and
`longitude`; `doctor_profiles` gained `consultation_fee` and `city`; a unique index stops one patient
holding two open visits at one time. Migration `0015` adds `wellness_settings` (goals, diet, limits from a
doctor), `listing_claims` (an account's claim on a map entry) and protein, carbohydrate and fat on
`lifestyle_logs`. The diagram below is the first plan.

```mermaid
erDiagram
  PATIENT_PROFILES ||--o{ WEARABLE_CONNECTIONS : connects
  WEARABLE_CONNECTIONS ||--o{ SYNC_LOGS : produces
  PATIENT_PROFILES ||--o{ HEALTH_MEASUREMENTS : has
  SYNC_LOGS ||--o{ HEALTH_MEASUREMENTS : delivers
  MEASUREMENT_TYPES ||--o{ HEALTH_MEASUREMENTS : defines
  HEALTH_MEASUREMENTS ||--o{ DATA_QUALITY_EVENTS : flagged
  PATIENT_PROFILES ||--o{ DAILY_AGGREGATES : summarised
  PATIENT_PROFILES ||--o{ PERSONAL_HEALTH_BASELINES : has
  PATIENT_PROFILES ||--o{ ANOMALY_EVENTS : has
  PERSONAL_HEALTH_BASELINES ||--o{ ANOMALY_EVENTS : "compared with"
  ANOMALY_EVENTS ||--o{ ANOMALY_EVIDENCE : "supported by"
  ANOMALY_EVENTS ||--o| HEALTH_ALERTS : raises
  HEALTH_ALERTS ||--|| ALERT_EXPLANATIONS : explained
  HEALTH_ALERTS ||--o{ ALERT_FEEDBACK : receives

  MEASUREMENT_TYPES {
    text code PK
    text canonical_unit
    numeric plausible_min
    numeric plausible_max
    interval stale_after
  }
  HEALTH_MEASUREMENTS {
    uuid id PK
    timestamptz measured_at PK "partition key"
    uuid patient_id FK
    text type_code FK
    numeric value
    text unit
    text original_unit
    text source "health_connect, healthkit, manual, sample"
    text source_app
    text device_id
    timestamptz synced_at
    text quality_status
    numeric quality_score
    text dedupe_hash
  }
  DATA_QUALITY_EVENTS {
    uuid id PK
    uuid patient_id FK
    uuid measurement_id "with measured_at"
    text issue_type
    text detail
  }
  PERSONAL_HEALTH_BASELINES {
    uuid id PK
    uuid patient_id FK
    text type_code FK
    text context_bucket "resting, active, asleep, daily"
    numeric median
    numeric mad
    int sample_days
    text status "insufficient_data, provisional, established"
    timestamptz computed_at
    text algo_version
  }
  ANOMALY_EVENTS {
    uuid id PK
    uuid patient_id FK
    uuid baseline_id FK
    text type_code FK
    text detector
    numeric deviation
    timestamptz started_at
    timestamptz ended_at
    text context_verdict
  }
  ANOMALY_EVIDENCE {
    uuid id PK
    uuid anomaly_id FK
    uuid measurement_id
    timestamptz measured_at
  }
  HEALTH_ALERTS {
    uuid id PK
    uuid anomaly_id FK
    uuid patient_id FK
    text priority
    text title
    text status
    text episode_key
  }
  ALERT_EXPLANATIONS {
    uuid alert_id PK
    jsonb facts
    jsonb context_factors
    text reason
    text next_step
  }
```

## 3.4 Lifestyle, women's health

```mermaid
erDiagram
  PATIENT_PROFILES ||--o{ FOOD_ENTRIES : logs
  FOOD_ITEMS ||--o{ FOOD_ENTRIES : "referenced by"
  PATIENT_PROFILES ||--o{ NUTRITION_GOALS : sets
  PATIENT_PROFILES ||--o{ WATER_LOGS : logs
  PATIENT_PROFILES ||--o{ EXERCISE_LOGS : logs
  PATIENT_PROFILES ||--o{ ACTIVITY_LOGS : has
  PATIENT_PROFILES ||--o{ ACTIVITY_GOALS : sets
  PATIENT_PROFILES ||--o{ SLEEP_LOGS : has
  SLEEP_LOGS ||--o{ SLEEP_STAGES : contains
  PATIENT_PROFILES ||--o| CYCLE_PREFERENCES : "opts in"
  PATIENT_PROFILES ||--o{ MENSTRUAL_CYCLES : logs
  MENSTRUAL_CYCLES ||--o{ CYCLE_SYMPTOMS : has

  FOOD_ITEMS {
    uuid id PK
    text name
    text source "IFCT, USDA, user"
    numeric kcal_100g
    numeric protein_g
    numeric carbs_g
    numeric fat_g
    numeric fiber_g
    text_array allergen_tags
  }
  FOOD_ENTRIES {
    uuid id PK
    uuid patient_id FK
    uuid food_item_id FK
    text meal
    numeric grams
    jsonb nutrient_snapshot
    timestamptz eaten_at
  }
  SLEEP_LOGS {
    uuid id PK
    uuid patient_id FK
    timestamptz bed_at
    timestamptz wake_at
    int asleep_minutes
    text source
  }
  MENSTRUAL_CYCLES {
    uuid id PK
    uuid patient_id FK
    text start_date_enc
    text end_date_enc
    text notes_enc
  }
```

## 3.5 Emergency, notifications and AI

```mermaid
erDiagram
  PATIENT_PROFILES ||--o{ EMERGENCY_CONTACTS : registers
  PATIENT_PROFILES ||--o{ SOS_EVENTS : triggers
  SOS_EVENTS ||--|| EMERGENCY_HEALTH_SNAPSHOTS : captures
  SOS_EVENTS ||--o{ SOS_NOTIFICATIONS : sends
  EMERGENCY_CONTACTS ||--o{ SOS_NOTIFICATIONS : receives
  USERS ||--o{ DEVICE_TOKENS : registers
  USERS ||--o{ NOTIFICATIONS : receives
  NOTIFICATIONS ||--o{ NOTIFICATION_DELIVERIES : "sent through"
  USERS ||--o{ NOTIFICATION_PREFERENCES : sets
  PATIENT_PROFILES ||--o{ REMINDERS : schedules
  PATIENT_PROFILES ||--o{ HEALTH_SUMMARIES : generates
  PATIENT_PROFILES ||--o{ AI_CONVERSATIONS : has
  AI_CONVERSATIONS ||--o{ AI_MESSAGES : contains
  AI_MESSAGES ||--o{ AGENT_EXECUTIONS : "produced by"
  AI_MESSAGES ||--o{ MESSAGE_CITATIONS : cites
  KNOWLEDGE_SOURCES ||--o{ KNOWLEDGE_CHUNKS : "split into"
  KNOWLEDGE_CHUNKS ||--o{ MESSAGE_CITATIONS : "cited in"

  SOS_EVENTS {
    uuid id PK
    uuid patient_id FK
    text client_event_id UK
    text status
    text location_enc
    timestamptz triggered_at
    timestamptz cancelled_at
  }
  SOS_NOTIFICATIONS {
    uuid id PK
    uuid sos_event_id FK
    uuid contact_id FK "or doctor"
    text channel
    text delivery_status
    int attempts
    text ack_token_hash
    timestamptz acknowledged_at
  }
  KNOWLEDGE_CHUNKS {
    uuid id PK
    uuid source_id FK
    text content
    vector embedding
  }
  AGENT_EXECUTIONS {
    uuid id PK
    uuid message_id FK
    text agent
    text_array data_categories_used
    int latency_ms
    text guardrail_result
  }
```

## 3.6 Integrity rules enforced in the database

| Rule | Mechanism |
|---|---|
| No duplicate measurements | `UNIQUE (patient_id, type_code, measured_at, dedupe_hash)`. The hash covers source app, device, canonical value and end time. The key includes `measured_at` because PostgreSQL requires the partition key in unique constraints |
| No double booking | `EXCLUDE USING gist (doctor_id WITH =, slot WITH &&) WHERE status IN ('requested','confirmed')` (needs `btree_gist`) |
| One active SOS per user | Partial unique index on `sos_events(patient_id)` for non-terminal statuses |
| One active alert per episode | Partial unique index on `health_alerts(episode_key)` for open alerts |
| One current baseline per type and context | Unique `(patient_id, type_code, context_bucket, algo_version, computed_at)`; latest selected by index |
| Audit and access logs are append-only | The application database role has no `UPDATE`/`DELETE` grant on them |

Key indexes: `health_measurements (patient_id, type_code, measured_at DESC)`; `user_consents (patient_id, grantee_doctor_id)` where not revoked; `appointments (doctor_id, lower(slot))`; trigram index on report titles and descriptions; HNSW index on `knowledge_chunks.embedding`.

## 3.7 Deliberate changes from the entity list in the specification

- **Added**: `consent_record_items`, `doctor_verifications`, `hospital_admins`, `daily_aggregates`, `measurement_types`, `anomaly_evidence`, `alert_feedback`, `availability_rules`, `appointment_events`, `reminders`, `device_tokens`, `notifications`, `food_items`, `report_extractions`. Each supports a stated requirement that had no table.
- **`hospital_profiles` merged into `hospitals`**: they would be one-to-one with no separate lifecycle.
- **Personal reports are never embedded into the shared knowledge index**. Report text is stored encrypted per patient and passed to the model only for that patient's question.

## 3.8 Retention (proposed defaults)

| Data | Retention |
|---|---|
| Raw high-frequency samples | 13 months, then daily aggregates only |
| Records, consultations, profile | Until the user deletes the account |
| SOS location | 30 days, then erased from the event |
| Access and audit logs | At least 1 year (confirm against the DPDP Rules) |
| Deleted accounts | 30-day grace period, then hard delete including stored files |

**To confirm:** commentary on the DPDP Rules 2025 describes a minimum one-year retention of personal data and processing logs. If that applies to PulseIQ, the SOS-location and deleted-account periods above must change. Check the gazette text with your guide.
