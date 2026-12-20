# 7. API Design

Base path `/api/v1`, JSON, bearer access token. FastAPI will generate the authoritative OpenAPI document; this is the agreed contract to build from.

## 7.1 Conventions

- **Pagination**: cursor-based, `?cursor=&limit=` → `{ "items": [], "next_cursor": null }`.
- **Errors**: `{ "error": { "code", "message", "details", "request_id" } }`. `401` unauthenticated, `403` no permission or consent, `404` not found or not visible, `409` conflict, `422` validation, `429` rate limited.
- **Refresh token**: httpOnly, Secure, SameSite cookie on web; secure device storage on mobile.
- **Access column**: P patient, D verified doctor, D* any doctor, H hospital admin, A platform admin, C consent required.

## 7.2 Endpoints

### Authentication

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/auth/register/{patient\|doctor\|hospital}` | Public | Register |
| POST | `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/logout-all` | Public / any | Session lifecycle |
| POST | `/auth/password/forgot`, `/auth/password/reset` | Public | Recovery |
| GET | `/me` | Any | Account and role |
| GET, DELETE | `/me/sessions`, `/me/sessions/{id}` | Any | Sessions |

### Patient profile and records

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/patient/dashboard` | P | Aggregated overview |
| GET, PATCH | `/patient/profile` | P | Profile |
| CRUD | `/patient/{conditions\|surgeries\|allergies\|medications\|symptoms}` | P | Health background |
| CRUD | `/patient/medications/{id}/schedules` | P | Reminder times |
| GET, POST | `/patient/records` | P | Search, multipart upload |
| GET, PATCH, DELETE | `/patient/records/{id}` | P | Manage record |
| GET | `/patient/records/{id}/content` | P | Authorised stream |
| GET, POST | `/patient/timeline`, `/patient/timeline/events` | P | Timeline, custom events |

### Measurements and wearables

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET, POST | `/wearables/connections` | P | List, register source |
| PATCH, DELETE | `/wearables/connections/{id}` | P | Permissions, disconnect |
| GET | `/wearables/connections/{id}/sync-logs` | P | History |
| POST | `/measurements/batch` | P | Idempotent sync, maximum 5,000 |
| POST | `/measurements` | P | Manual entry |
| GET | `/measurements`, `/measurements/latest`, `/measurements/aggregates` | P | Query |
| GET | `/baselines` | P | Baselines, including `insufficient_data` |
| GET | `/data-quality` | P | Issues by source |

### Alerts

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/alerts`, `/alerts/{id}` | P | List, full explanation |
| PATCH | `/alerts/{id}` | P | Viewed, reviewed, dismissed |
| POST | `/alerts/{id}/feedback` | P | Usefulness rating |

### Lifestyle and women's health

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/foods` | P | Search food database |
| CRUD | `/food-entries` | P | Diary |
| GET, PUT | `/nutrition/goals`; GET `/nutrition/summary`, `/nutrition/suggestions` | P | Nutrition |
| CRUD | `/water-logs`, `/exercise-logs`, `/sleep-logs` | P | Tracking |
| GET, PUT | `/activity/goals`; GET `/activity/summary`, `/sleep/summary` | P | Goals, summaries |
| POST, DELETE | `/cycle/activation` | P | Opt in; opt out and erase |
| CRUD | `/cycle/cycles`, `/cycle/symptoms`; GET `/cycle/estimate` | P (opted in) | Cycle tracking |

### AI assistant

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET, POST | `/ai/conversations` | P | List, create |
| GET, DELETE | `/ai/conversations/{id}` | P | Read, delete |
| POST | `/ai/conversations/{id}/messages` | P | Send; streamed through server-sent events |
| GET, PUT | `/ai/context-preferences` | P | Which data it may use |
| POST | `/ai/reports/{record_id}/explain` | P | Explain a report |

### Emergency

| Method | Path | Access | Purpose |
|---|---|---|---|
| CRUD | `/emergency/contacts` | P | Contacts |
| GET, PUT | `/emergency/settings` | P | Snapshot fields, designated doctor |
| POST | `/emergency/sos` | P | Create event with client event ID |
| POST | `/emergency/sos/{id}/cancel`, `/emergency/sos/{id}/resolve` | P | End event |
| GET | `/emergency/sos`, `/emergency/sos/{id}` | P | History, live status |
| GET, POST | `/public/sos/{token}`, `/public/sos/{token}/acknowledge` | Token | Recipient view |

### Doctors, appointments, consultations

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/specializations`, `/hospitals`, `/doctors`, `/doctors/{id}`, `/doctors/{id}/slots` | Any | Directory |
| GET, PATCH | `/doctor/profile` | D* | Profile |
| GET, POST | `/doctor/verification` | D* | Verification |
| GET | `/doctor/dashboard` | D | Overview |
| CRUD | `/doctor/availability` | D | Slots and exceptions |
| GET | `/doctor/patients` | D + C | Consented patients |
| GET | `/doctor/patients/{id}/{summary\|history\|medications\|records\|measurements\|lifestyle\|symptoms\|alerts}` | D + C | Each checks its own scope |
| POST | `/doctor/consent-requests` | D | Ask for access |
| GET, POST | `/appointments` | P, D | List; patient requests |
| GET | `/appointments/{id}` | P, D, H | Detail, shaped by role |
| POST | `/appointments/{id}/{accept\|reject\|reschedule\|cancel\|complete}` | By role | Transitions |
| GET, PUT | `/appointments/{id}/consultation` | D author, P read | Notes |
| POST | `/consultations/{id}/prescriptions`, `/consultations/{id}/follow-ups` | D | Records |

### Hospital and platform administration

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET, PATCH | `/hospital/profile` | H | Profile |
| CRUD | `/hospital/departments` | H | Departments |
| GET, POST, PATCH | `/hospital/doctors` | H | Add, assign, activate |
| POST | `/hospital/doctors/{id}/verification-decision` | H | Verify |
| GET | `/hospital/appointments`, `/hospital/reports/summary` | H | Metadata, statistics |
| GET, POST | `/admin/hospitals`, `/admin/verifications` | A | Approvals |
| CRUD | `/admin/knowledge-sources` | A | RAG content |
| GET | `/admin/audit-logs` | A | Security audit |

### Notifications, reports, governance

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET, PATCH | `/notifications` | Any | List, mark read |
| GET, PUT | `/notifications/preferences` | Any | Types, channels, quiet hours |
| POST, DELETE | `/devices/push-token` | Any | Register device |
| CRUD | `/reminders` | P | Reminders |
| WS | `/ws/notifications` | Any | Live updates; one-time ticket authentication |
| GET | `/analytics/{daily\|weekly\|monthly}` | P | Summaries |
| POST, GET | `/reports`, `/reports/{id}/download` | P | PDF summaries |
| GET, POST, DELETE | `/consents` | P | Grant, list, revoke |
| GET | `/privacy/access-history` | P | Who viewed data |
| POST | `/privacy/export`, `/privacy/deletion` | P | Data rights |

## 7.3 Key payloads

**Measurement batch**

```json
{
  "connection_id": "uuid",
  "records": [{
    "client_record_id": "hc-123",
    "type": "heart_rate",
    "value": 72,
    "unit": "bpm",
    "measured_at": "2027-01-10T06:30:00Z",
    "source_app": "com.example.companion",
    "device_id": "watch-1"
  }]
}
```

Response: `{ "accepted": 1, "duplicates": 0, "flagged": 0, "rejected": [], "sync_log_id": "uuid" }`

**Alert detail** (illustrative values, not results)

```json
{
  "title": "Resting heart rate above your usual range",
  "priority": "attention",
  "reading": { "value": 84, "unit": "bpm", "measured_at": "...", "source": "health_connect" },
  "baseline": { "median": 66, "usual_range": [61, 71], "days_used": 28, "status": "established" },
  "context_factors": [
    { "factor": "recent_exercise", "present": false, "effect": "does_not_explain" },
    { "factor": "short_sleep", "present": true, "effect": "may_contribute", "detail": "4 h 50 min last night" }
  ],
  "data_quality": { "status": "good", "readings_used": 14 },
  "reason": "Your resting heart rate stayed above your usual range for 3 hours.",
  "next_step": "Rest and check again later. If you feel unwell, contact a healthcare professional.",
  "status": "new"
}
```
