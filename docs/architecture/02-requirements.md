# 2. Functional and Non-Functional Requirements

Priority: **M** = must (core, fully working and tested), **S** = should (working, lighter polish), **C** = could (stretch; only after M and S are done).

## 2.1 Functional requirements

### Identity and access (all roles)

| ID | Requirement | Pri |
|---|---|---|
| FR-AUTH-1 | Register as patient with email + password; email uniqueness enforced | M |
| FR-AUTH-2 | Register as doctor; account is `unverified` until approved | M |
| FR-AUTH-3 | Hospital admin accounts created by platform admin or by approved hospital registration | M |
| FR-AUTH-4 | Login, logout, token refresh with rotation, logout-all-devices | M |
| FR-AUTH-5 | Password reset by emailed one-time token (console email provider in dev) | S |
| FR-AUTH-6 | List and revoke active sessions | S |
| FR-AUTH-7 | Every endpoint enforces role; patient-data endpoints enforce consent | M |

### Module 1 — Patient

| ID | Requirement | Pri |
|---|---|---|
| FR-PAT-1 | Dashboard overview: latest measurements, trends, steps, sleep, water, exercise, nutrition, alerts, appointments, medication reminders, SOS button | M |
| FR-PAT-2 | Empty states when no data source is connected; never fabricated values | M |
| FR-PAT-3 | Health profile CRUD: demographics, height/weight, blood group, emergency contacts, conditions, surgeries, allergies, medications, history, preferences; age derived from DOB | M |
| FR-PAT-4 | Medical records: upload PDF/JPEG/PNG (size and MIME validated), categorise, describe, date, search, view, download | M |
| FR-PAT-5 | Share selected records and data categories with a chosen doctor, with purpose and expiry; revoke at any time | M |
| FR-PAT-6 | Health timeline merging reports, medications, measurements (daily summaries), symptoms, appointments, alerts, lifestyle changes, user-added events; filter by type and date | M |
| FR-PAT-7 | Symptom logging with severity, onset time and notes | M |
| FR-PAT-8 | Manual measurement entry (BP, weight, glucose, temperature), stored with `source = manual` | M |

### Module 2 — Doctor

| ID | Requirement | Pri |
|---|---|---|
| FR-DOC-1 | Profile: photo, specialisation, qualifications, experience, affiliation, consultation details, contact | M |
| FR-DOC-2 | Verification workflow: submit registration number + council + document; hospital or platform admin approves/rejects; verified badge only after approval | M |
| FR-DOC-3 | Dashboard: consented patients count, upcoming appointments, pending requests, recent patient updates, authorised alerts, follow-ups | M |
| FR-DOC-4 | Patient list and search limited to patients with active consent | M |
| FR-DOC-5 | Patient view: history, allergies, medications, shared reports, trends, symptoms, AI summary — each section shown only if its category is consented | M |
| FR-DOC-6 | Availability: weekly slot templates plus date exceptions | M |
| FR-DOC-7 | Appointment requests: accept, reject, reschedule; history | M |
| FR-DOC-8 | Consultation: notes, observations, recommendations, follow-up creation | M |
| FR-DOC-9 | Prescription record entry — **verified doctors only**, clearly a record, not an e-prescription service | S |
| FR-DOC-10 | Patient insight charts: HR, BP, sleep, activity, weight, nutrition, anomaly events (labelled as supporting context) | M |

### Module 3 — Hospital admin

| ID | Requirement | Pri |
|---|---|---|
| FR-HOS-1 | Hospital profile: name, logo, address, contact, facilities, description | M |
| FR-HOS-2 | Department CRUD and specialisation mapping | M |
| FR-HOS-3 | Doctor management: invite/add, verify, assign to departments, activate/deactivate, view schedule | M |
| FR-HOS-4 | Appointment overview with doctor/department/status/date filters — **patient shown as name + appointment metadata only, no clinical data** | M |
| FR-HOS-5 | Administrative reports: doctor counts, department stats, appointment volumes and completion rates | S |

### Module 4 — Wearable integration

| ID | Requirement | Pri |
|---|---|---|
| FR-WEAR-1 | Android: connect to Health Connect, request per-data-type read permissions | M |
| FR-WEAR-2 | Read supported types (HR, resting HR, steps, sleep sessions + stages, SpO2, BP, calories, exercise sessions, body temperature, respiratory rate, weight) when the source provides them | M |
| FR-WEAR-3 | Incremental sync using change tokens; manual "Sync now"; background periodic sync | M (background: S) |
| FR-WEAR-4 | Connection screen: status, granted permissions, last sync time, per-type availability, disconnect | M |
| FR-WEAR-5 | Server stores source app, device identifier, measured-at and synced-at for every record; duplicates rejected idempotently | M |
| FR-WEAR-6 | iOS HealthKit adapter behind the same interface | C |

### Module 5 — Context-aware monitoring engine (research core)

| ID | Requirement | Pri |
|---|---|---|
| FR-INT-1 | Reliability assessment on every ingested record (missing, stale, duplicate, unit, range, delay, source) → quality status + score | M |
| FR-INT-2 | Personal baselines per user, measurement type and context bucket; explicit `insufficient_data` state | M |
| FR-INT-3 | Three detectors: rule thresholds, personal robust-z, multivariate Isolation Forest; outputs comparable | M |
| FR-INT-4 | Context collection limited to authorised, relevant data | M |
| FR-INT-5 | Deterministic priority: Information / Attention / High-priority | M |
| FR-INT-6 | Structured explanation for every alert (what changed, measurements used, baseline comparison, contributing context, reason, next step) | M |
| FR-INT-7 | Alert lifecycle: new → viewed → reviewed / dismissed; user feedback "was this useful?" | M |
| FR-INT-8 | Alert rate limiting and de-duplication so the same episode does not notify repeatedly | M |
| FR-INT-9 | Offline evaluation harness comparing the three monitoring strategies | M |

### Module 6 — AI assistant

| ID | Requirement | Pri |
|---|---|---|
| FR-AI-1 | Chat with conversation history | M |
| FR-AI-2 | Router + specialised agents (health info, nutrition, wellness, report explanation, trend explanation, care coordination) | M |
| FR-AI-3 | RAG over a curated, cited knowledge base | M |
| FR-AI-4 | Personal context used only through consent-checked tools; per-category toggle | M |
| FR-AI-5 | Report explanation: text extraction (PDF text layer, OCR fallback), plain-language summary, units and ranges *as printed in the report* | M |
| FR-AI-6 | Guardrails: refuses diagnosis, prescription, dose changes, risk prediction; red-flag symptoms return a fixed, non-LLM safety message pointing to 112 | M |
| FR-AI-7 | Every answer labelled AI-generated, with sources | M |

### Modules 7–8 — Lifestyle

| ID | Requirement | Pri |
|---|---|---|
| FR-NUT-1 | Food diary by meal with item, portion, time | M |
| FR-NUT-2 | Nutrient estimates from a food database with source attribution; "estimated" label | M |
| FR-NUT-3 | Goals and daily dashboard with remaining amounts | M |
| FR-NUT-4 | Suggestions filtered by allergies/restrictions with a deterministic allergen check after generation | S |
| FR-ACT-1 | Steps and activity from wearable; manual workout logging; goals; history | M |
| FR-SLP-1 | Sleep duration, bed/wake time, consistency, stages when available, weekly trend; manual entry | M |
| FR-WAT-1 | Water logging, goal, reminders, daily/weekly progress | M |
| FR-NUT-5 | Barcode, image recognition, voice entry | C |

### Module 9 — Women's health

| ID | Requirement | Pri |
|---|---|---|
| FR-WH-1 | Off by default; enabled only with a separate consent record | S |
| FR-WH-2 | Cycle logging, symptoms, notes, calendar, cycle-length history | S |
| FR-WH-3 | Next-period *estimate* with a range, labelled as an estimate | S |
| FR-WH-4 | Excluded from doctor sharing, AI context, timeline exports and emergency snapshot unless individually opted in | S |
| FR-WH-5 | One-click delete of all module data | S |

### Module 10 — SOS

| ID | Requirement | Pri |
|---|---|---|
| FR-SOS-1 | SOS button → cancellable countdown → event created | M |
| FR-SOS-2 | Snapshot built from pre-authorised emergency fields + location if permitted | M |
| FR-SOS-3 | Notify emergency contacts (SMS/push) and designated doctor; per-recipient delivery and acknowledgement tracking | M |
| FR-SOS-4 | Always-available "Call 112" button that works with no network (native dialer) | M |
| FR-SOS-5 | Duplicate suppression (one active event per user), retries with backoff, offline queue on device | M |
| FR-SOS-6 | Recipient acknowledgement by tokenised link, no account required; link shows snapshot, expires | M |

### Modules 11–13

| ID | Requirement | Pri |
|---|---|---|
| FR-APT-1 | Doctor search with specialisation and hospital filters; only verified, active doctors listed | M |
| FR-APT-2 | Slot availability, request, confirm, reschedule, cancel; double-booking prevented at the database level | M |
| FR-APT-3 | History, consultation notes visible to the patient, follow-up reminders | M |
| FR-NOT-1 | In-app notification centre with read state; WebSocket live updates | M |
| FR-NOT-2 | Push via FCM; SMS via adapter where configured | M (SMS: S) |
| FR-NOT-3 | Per-type, per-channel preferences and quiet hours (SOS exempt) | M |
| FR-NOT-4 | Delivery status stored per notification | M |
| FR-REP-1 | Daily/weekly/monthly summaries and trend charts | M |
| FR-REP-2 | Date-range health summary as downloadable PDF, with provenance labels | S |
| FR-REP-3 | Share a generated report with a consented doctor | S |

### Governance

| ID | Requirement | Pri |
|---|---|---|
| FR-GOV-1 | Consent centre: list, grant, revoke, see history | M |
| FR-GOV-2 | "Who accessed my data" view from `access_logs` | M |
| FR-GOV-3 | Export my data (JSON + files as ZIP) | S |
| FR-GOV-4 | Delete my account: soft delete, grace period, then hard delete job | S |
| FR-GOV-5 | Audit log of security-relevant actions | M |

## 2.2 Non-functional requirements

| ID | Category | Requirement | How verified |
|---|---|---|---|
| NFR-SEC-1 | Security | Argon2id password hashing; no plaintext or reversible storage | Unit test + code review |
| NFR-SEC-2 | Security | TLS for all traffic in deployment; HSTS | Deployment check |
| NFR-SEC-3 | Security | Sensitive columns encrypted at application level; storage volume encrypted | Test reading raw DB rows |
| NFR-SEC-4 | Security | Rate limits: login 5/min/IP+account, AI chat 20/min/user, uploads 10/min/user | Automated test |
| NFR-SEC-5 | Security | No IDOR: every object access checks ownership or consent | Authorisation test matrix (every endpoint × every role) |
| NFR-SEC-6 | Security | Uploads: MIME sniffing, size cap 15 MB, randomised storage keys, no execution | Tests with malicious files |
| NFR-PRIV-1 | Privacy | Data minimisation in LLM prompts: only fields required by the active agent; no name, phone, email, address | Prompt-builder unit tests |
| NFR-PRIV-2 | Privacy | Consent is specific, purpose-bound, time-limited, revocable (DPDP-aligned) | Consent tests |
| NFR-PRIV-3 | Privacy | Logs never contain health values, tokens or document contents | Log scrubbing test |
| NFR-PERF-1 | Performance | p95 < 300 ms for dashboard read endpoints on a 90-day data set (single user, dev hardware) | Locust/k6 run, reported honestly |
| NFR-PERF-2 | Performance | Batch ingestion of 5,000 records < 5 s server time | Benchmark test |
| NFR-PERF-3 | Performance | Alert generated within 60 s of ingestion under normal load | Pipeline timing test |
| NFR-REL-1 | Reliability | Ingestion idempotent: replaying a batch creates zero duplicates | Property test |
| NFR-REL-2 | Reliability | SOS delivery retried up to N times; final status always recorded | Fault-injection test |
| NFR-REL-3 | Reliability | Worker failure does not lose jobs (acks-late, retry) | Kill-worker test |
| NFR-USE-1 | Usability | Responsive from 360 px to desktop; WCAG AA contrast; keyboard navigable | Manual audit + axe |
| NFR-USE-2 | Usability | Loading, empty and error states on every data view | UI review checklist |
| NFR-MNT-1 | Maintainability | Typed Python (mypy-clean core), ruff; TypeScript strict; ESLint | CI |
| NFR-MNT-2 | Maintainability | OpenAPI generated from code; frontend API types generated from OpenAPI | CI check |
| NFR-TST-1 | Testability | ≥ 80 % line coverage on `core/`, `policy/`, `intelligence/`, `services/sos/` | Coverage report |
| NFR-SAFE-1 | Safety | No code path from LLM output or anomaly score to SOS dispatch | Import-graph test + review |
| NFR-SAFE-2 | Safety | Alert wording reviewed against a banned-phrase list (no "heart attack", "you have…", etc.) | Template tests |
| NFR-PORT-1 | Portability | Whole stack starts with `docker compose up` and one seed command | Fresh-clone test |

## 2.3 Explicit non-goals

- No custom hardware and no direct Bluetooth pairing with wearables.
- No diagnosis, risk scores presented as clinical probabilities, or treatment recommendations.
- No automated contact with emergency services; 112 is always a user-initiated phone call.
- No payment processing, video consultation or pharmacy ordering.
- No claim of regulatory compliance or clinical validation; the documentation will say "designed with reference to DPDP Act 2023 principles".
