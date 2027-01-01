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
| POST | `/me/email/verify` | Any | Confirm the address with the emailed code |
| POST | `/me/email/verification` | Any | Email a new confirmation code |
| POST | `/me/delete` | Any but A | Delete the account after checking the password |
| GET | `/me` | Any | Account and role |
| GET, DELETE | `/me/sessions`, `/me/sessions/{id}` | Any | Sessions |

**Emailed codes** have six digits, last 10 minutes and work once. Only the newest code of each kind
works, and it stops after five wrong tries. Only a keyed hash is stored. At most 3 codes in 15
minutes and 10 a day are sent to an account. Asking for a reset gives the same answer, in the same
time, whether or not the account exists. A reset logs out every session.

**A new account is `signup_pending`** until its code is entered. Until then only `/me`, its sessions,
the two code endpoints and account deletion work; everything else answers 403 `email_not_confirmed`.
Registering an address again replaces a sign-up that was never confirmed, so nobody can block
someone else's address.

**Login** takes an optional `role`. If the password is right but the account is of another kind, the
answer is 409 `other_kind`, naming the right one. It is a help for people, not a security check.

**Gender** (`female`, `male`, `other`, `not_said`) is required when a patient registers. Only the
patient's own profile returns it. The cycle log can be turned on only if it is `female`; a log that
already exists stays reachable (`cycle_available`).

**Deleting an account** removes stored report files first; if storage fails, nothing is changed. A
doctor with appointments or sharing is closed instead: login, profile and hours go, open
appointments are cancelled, and the name stays on notes that belong to patients. An active SOS must
be ended first.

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

### Measurements and lifestyle

Readings come from an uploaded Apple Health export, a connected device (below), or by hand.

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/patient/health/imports` | P | Upload `export.zip` or `export.xml` (up to 300 MB). Read once, not kept. Re-importing adds nothing |
| GET | `/patient/health/imports` | P | What each import added, skipped and refused |
| GET | `/patient/health/overview` | P | Per metric: span, missing days, newest day with its usual range |
| GET | `/patient/health/trends/{metric}?days=` | P | Daily values, each with the range from the 28 days before it |
| POST, GET | `/patient/health/readings` | P | Enter a reading by hand; list the newest 100 |
| DELETE | `/patient/health/readings/{id}` | P | Remove a reading entered by hand |
| DELETE | `/patient/health/data` | P | Delete every reading, imported or by hand, and its summaries |
| GET | `/patient/lifestyle?day=`, `/patient/lifestyle/week` | P | A day's logs and totals; seven days of totals |
| POST | `/patient/lifestyle` | P | Log water, a meal, activity or sleep |
| DELETE | `/patient/lifestyle/{id}` | P | Remove a log |
| GET, PUT | `/patient/wellness` | P | Own daily goals, diet, what a doctor limited, suggestions on or off |
| GET | `/patient/wellness/suggestions` | P | General suggestions from fixed rules, each with its reason, and what was left out |
| GET | `/doctor/patients/{id}/measurements` | D✓ + C | Daily summaries only, with the `measurements` consent |

Metrics: `heart_rate`, `resting_heart_rate`, `hrv_sdnn`, `respiratory_rate`, `spo2`,
`blood_pressure_systolic`, `blood_pressure_diastolic`, `steps`, `active_energy`, `total_energy`,
`exercise_minutes`, `sleep`. Blood pressure, energy and exercise never raise an alert.

**Import checks.** A reading is refused, and counted by reason, if its value is outside what a body
can produce, its unit is unexpected, its dates are unreadable, reversed, in the future or before
2000, it lasts more than a day, or it has more steps than fit in its time. The limits are sanity
checks, not medical thresholds. The XML reader rejects entity declarations, and zip size is capped.

**Readings by hand** use the same limits and are marked `by_hand` in every daily value they reach.
Heart rate variability can't be entered, because devices work it out in ways that can't be compared.
Steps are for a whole day that has ended.

**Daily summaries.** Steps and sleep use the one device that recorded the most that day, so the
phone and watch are not added together. Sleep counts asleep stages only and belongs to the day it
ends. A day is `partial` (shown, never compared, never used in a range) when it has fewer than 24
heart readings, a night under 2 or over 16 hours, or it is the last day in the data.

**Usual range.** Median ± 2 × (1.4826 × median absolute deviation) of the `ok` days in the 28 days
before the day, with at least 7 such days and a minimum width of 3% of the median. The day itself
and later days are never read. It is the person's own range, not a clinical reference range.

### Connected devices and live readings

Built on 1 January 2027. A *phone token* is given once at pairing, stored only as a hash, and works
only for the `/device` endpoints below.

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET, POST | `/patient/devices` | P | List; add a phone (`health_connect`) or strap (`bluetooth`) |
| POST | `/patient/devices/{id}/code` | P | New pairing code for a phone |
| POST | `/patient/devices/{id}/connect`, `/disconnect` | P | Reconnect a strap; stop a device (its token stops at once) |
| DELETE | `/patient/devices/{id}` | P | Remove it with its sync history and every reading it sent |
| GET | `/patient/devices/{id}/syncs` | P | Sync history: time, trigger, added, already known, refused and why |
| POST | `/patient/devices/{id}/samples` | P | Heart rate from a strap connected in this browser |
| POST | `/device/pair` | Code | The phone exchanges the code for its token |
| GET, PUT | `/device/state` | Phone token | Connection; what the owner allowed, and background sync |
| POST | `/device/sync`, `/device/sync/failed`, `/device/disconnect` | Phone token | Send records; report a failure; disconnect |
| GET | `/patient/live` | P | Newest reading of each kind, today's totals, last night |
| GET | `/patient/live/history?metric=&hours=` | P | Readings of the last 1 to 168 hours |
| WebSocket | `/patient/live/socket` | P | First message is the access token. Then `ready`, `changed` and `still_here`, each with a number that rises with every change. Ends after 10 minutes; the page reconnects |
| GET | `/patient/live/events` | P | The same as server-sent events, for networks that block sockets: `ready`, then `changed` when readings arrive. Ends after 10 minutes; the page reconnects |
| GET | `/patient/health/measurements?metric=&before=&count=` | P | Single readings, newest first |
| GET | `/patient/health/sleep?nights=` | P | Nights with their stages |
| GET | `/patient/insights?day=` | P | What changed, compared with what, reliability, context, this week |
| GET | `/patient/intelligence` | P | Usual range and data quality of every reading, the machine learning second opinion, days marked by four methods, past events |
| GET | `/patient/timeline?before=&kind=&count=` | P | Everything dated in the record, newest first |

**Freshness.** Only a strap that is sending right now is `streaming`, which the page calls Live.
Everything else is called synced, with its age. Server-sent events carry no health values, only
"something changed".

**Duplicates.** Each record has the phone's own record id. Sending it again adds nothing, and a
corrected record replaces the old one. Values go through the same checks as an import.

**Insights** use the alert engine's own rules plus medicines, conditions, symptoms, food, water and
activity as background. Background is listed beside a change and never raises or lowers its level.

### Alerts

| Method | Path | Access | Purpose |
|---|---|---|---|
Built (week 4):

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/patient/alerts` | P | Newest 100, each with its evidence |
| POST | `/patient/alerts/{id}/acknowledge` | P | Mark as read; optional `feedback`: `expected` or `unexpected` |

Alerts are recalculated for the newest 30 days of data after each import. One alert per day at
most. Recalculating changes nothing if the data is the same, and never changes an alert the
patient has acknowledged.

**How a level is decided** (engine `context-1`, fixed rules, no model):

1. A *signal* is a day's value at least 2 spreads beyond the personal usual range in the direction
   that matters: resting heart rate or breathing rate high; heart rate variability, blood oxygen
   or sleep low. Partial days and days without a 7-day baseline give no signal.
2. One signal on one day is `notice`. Two signals, or one lasting two or more days, is
   `attention`. Three signals, or two with one lasting, is `important`.
3. If the patient walked far more than usual, or logged at least 20 minutes of vigorous activity,
   on that day or the day before, and every signal is one that exercise commonly moves (not blood
   oxygen or sleep), the level drops by one. A `notice` then becomes no alert.
4. A symptom logged with severity 3 or more on that day or the day before raises the level by one.
5. `important` needs every baseline to have at least 14 days; otherwise it is `attention`.

`evidence` holds, for every signal, the value, the median and range it was compared against, the
number of baseline days and days in a row; the context codes; and the steps above as they were
applied. The message is built from fixed templates and always says it is not a diagnosis.

Planned originally and not built: a separate usefulness rating and dismiss state.

### Lifestyle and women's health

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/foods` | P | Search food database |
| CRUD | `/food-entries` | P | Diary |
| GET, PUT | `/nutrition/goals`; GET `/nutrition/summary`, `/nutrition/suggestions` | P | Nutrition |
| CRUD | `/water-logs`, `/exercise-logs`, `/sleep-logs` | P | Tracking |
| GET, PUT | `/activity/goals`; GET `/activity/summary`, `/sleep/summary` | P | Goals, summaries |

**Cycle log, as built.** Optional and off by default. Only the patient can read it: it is in no
sharing scope, no assistant tool and no SOS view. Entries are encrypted.

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/patient/cycle` | P | Whether it is on, entries, and a summary counted from them |
| PUT | `/patient/cycle` | P | Turn on; body `{"accept": true}` is the separate consent |
| DELETE | `/patient/cycle` | P | Turn off and delete every entry |
| PUT | `/patient/cycle/logs/{day}` | P (turned on) | Save a day: `flow`, `symptoms`, `notes` |
| DELETE | `/patient/cycle/logs/{day}` | P (turned on) | Delete a day |

The summary gives the last period start and, from two full cycles, the average, shortest and
longest length. It does not predict periods or fertile days. Errors: 403 `not_enabled`, 422
`bad_day` (future, or older than two years).

### AI assistant

As built. One conversation per patient; no streaming, report explanation or knowledge sources.

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/patient/assistant` | P | `configured` (server has a key), `provider` (`anthropic` or `google`), consent, messages |
| PUT | `/patient/assistant/consent` | P | Agree; `use_health_data` chooses whether it may read the patient's data |
| DELETE | `/patient/assistant/consent` | P | Turn off and delete the conversation |
| POST | `/patient/assistant/messages` | P (agreed) | Ask; returns the question and reply. 20 per 10 minutes |
| DELETE | `/patient/assistant/messages` | P | Delete the conversation |

Consent is recorded for the provider named in the notice. If the server later uses the other
provider, `consent` comes back as `null` and asking returns 403 `consent_needed` until the
patient agrees again.

Every reply has a `kind`: `answer` (written by the model), `urgent` (fixed emergency text; the
model's answer is never shown) or `refused` (fixed text, because a draft failed the output check
twice), and `tools_used`, the data it read. Order of work for one question:

1. Urgent check on the message: keyword rules, then a one-word model review. Either gives the
   fixed reply. The rules work without a key.
2. The model answers, with five read-only tools bound to the logged-in patient. There is no tool
   that writes, books, messages or starts an SOS, and none that takes a patient ID.
3. Output check on the draft: rules for diagnosis, doses, medicine changes, predictions, claimed
   actions and numbers not found in the tool results; then a one-word model review. A failed draft
   is rewritten once, then replaced by the fixed refusal.

Errors: 403 `consent_needed`, 503 `assistant_not_configured`, 503 `assistant_unavailable`,
503 `assistant_busy` (the provider's per-minute limit), 503 `assistant_limit_reached` (its
daily limit). Neither is retried by the server.

### Emergency

| Method | Path | Access | Purpose |
|---|---|---|---|
Built (week 4):

| Method | Path | Access | Purpose |
|---|---|---|---|
| CRUD | `/patient/emergency-contacts` | P | Contacts |
| POST | `/patient/sos` | P | Start, with `client_event_id` and optional `latitude`, `longitude` |
| POST | `/patient/sos/{id}/cancel`, `/patient/sos/{id}/resolve` | P | End it |
| GET | `/patient/sos` | P | Newest 20, with who has answered |
| GET | `/public/sos/{token}` | Token | Helper view: name, times, status, location |
| POST | `/public/sos/{token}/acknowledge` | Token | Helper says they have seen it |

- Only the patient's own request starts an SOS. The SOS code cannot import the monitoring engine
  or the assistant (checked by `python scripts/dev.py lint`).
- **Nothing is sent automatically.** There is no SMS or call provider. The page gives a `tel:112`
  link, call and text links for the patient's contacts, and a message to share.
- A repeated request with the same `client_event_id` returns the first event; a request while one
  is active returns the active one. The database allows one active SOS per patient.
- SOS works with no location, no contacts and no health data.
- The token is random (256 bits), stored as a hash for lookup and encrypted for showing again.
  It stops working 24 hours after the SOS ends. A wrong or expired token gives 404.
- Limits: 10 starts an hour per patient; 60 views and 10 answers a minute per link; 20 helpers.

Planned originally and not built: emergency settings, a health snapshot for helpers, a designated
doctor, automatic notifications.

### Doctors, appointments, consultations

Built in week 2. P = patient, D = doctor, D✓ = verified and active doctor, C = the patient's live
consent for that category.

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/auth/register/doctor`, `/auth/register/hospital` | Public | New accounts start as pending |
| GET | `/directory/specializations` | Public | List for forms |
| GET | `/directory/summary` | Any | How many doctors and hospitals are registered, cities, whether outside search is on |
| GET | `/directory/hospitals?q=&city=`, `/directory/hospitals/{id}` | Any | Approved hospitals, with departments and doctors |
| POST | `/directory/hospitals/nearby` | Any | Registered hospitals by distance. The position is in the body, not the address, and isn't stored |
| POST | `/directory/outside` | Any | Hospitals, or clinics and doctors, from OpenStreetMap, if `PLACES_URL` is set. They can't be booked unless claimed |
| POST | `/directory/towns` | Any | Up to five places in India with a name, if `GEOCODE_URL` is set |
| GET | `/directory/doctors?q=&specialization=&hospital_id=&city=&max_fee=&within_days=&sort=` | Any | Verified, active doctors. `q` looks at name, specialization, hospital and city |
| GET | `/directory/doctors/{id}` | Any | Profile, fee, next free time |
| GET | `/directory/doctors/{id}/slots?day=` | Any | Free 30-minute times (IST), up to 60 days ahead |
| GET, PUT | `/doctor/profile` | D | Changing name, registration or hospital returns it to review |
| GET, PUT | `/doctor/availability` | D✓ | Weekly consulting hours |
| GET | `/doctor/appointments` | D✓ | With patient name and reason |
| POST | `/doctor/appointments/{id}/{accept\|reject\|cancel\|complete}` | D✓ | Steps; 409 if not allowed now |
| GET, PUT | `/doctor/appointments/{id}/consultation` | D✓ author | Notes, recommendations, prescription text, follow-up date |
| GET | `/doctor/patients` | D✓ | Patients sharing now |
| GET | `/doctor/patients/{id}` | D✓ | Name and shared categories; needs an appointment or consent |
| POST | `/doctor/patients/{id}/consent-requests` | D✓ | Ask for access; needs an appointment |
| GET | `/doctor/patients/{id}/{summary\|history\|medications\|symptoms\|records}` | D✓ + C | Each checks its own category and is logged |
| GET | `/doctor/patients/{id}/records/{report_id}/content` | D✓ + C | Only reports the patient chose |
| GET, POST | `/patient/appointments` | P | List; book a free slot |
| POST | `/patient/appointments/{id}/cancel` | P | Frees the slot |
| POST | `/patient/appointments/{id}/reschedule` | P | Move to a free time; the doctor accepts again |
| GET | `/patient/appointments/{id}/consultation` | P | Read the doctor's notes |
| GET, POST | `/patient/consents` | P | A new consent replaces the old one for that doctor |
| DELETE | `/patient/consents/{id}` | P | Stop sharing at once |
| GET | `/patient/consent-requests` | P | Requests from doctors |
| POST | `/patient/consent-requests/{id}/decline` | P | Decline |
| GET | `/patient/access-history` | P | Who opened what, and when |

Without consent, and for an unknown patient, the answer is the same `403 not_shared`. Sharing
measurements with a doctor is not built.

### Hospital and platform administration

H = hospital administrator, H✓ = approved hospital, A = platform administrator (created with
`python -m app.cli create-admin`).

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET, PUT | `/hospital/profile` | H | Profile |
| GET, POST, DELETE | `/hospital/departments`, `/hospital/departments/{id}` | H | Departments |
| GET | `/hospital/doctors` | H✓ | Doctors who chose this hospital |
| PUT | `/hospital/doctors/{id}` | H✓ | Department, activate or deactivate |
| POST | `/hospital/doctors/{id}/decision` | H✓ | Verify or reject |
| GET | `/hospital/appointments`, `/hospital/summary` | H✓ | Time, doctor and status only; counts |
| GET, POST, DELETE | `/hospital/claim`, `/doctor/claim` | H✓, D✓ | Say that a place on the public map is theirs; withdraw |
| GET | `/admin/claims` | A | Claims waiting for review |
| POST | `/admin/claims/{id}/decision` | A | Approve or reject a claim |
| GET | `/admin/hospitals`, `/admin/doctors` | A | Waiting for review |
| POST | `/admin/hospitals/{id}/decision`, `/admin/doctors/{id}/decision` | A | Approve or reject |

Not built: knowledge sources, audit-log viewer.

### Notifications, reports, governance

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/me/notifications` | Any | Newest 50 and the unread count. Kept for 90 days |
| POST | `/me/notifications/read`, `/me/notifications/{id}/read` | Any | Mark all, or one, as read |
| CRUD | `/patient/reminders` | P | Weekly reminders: text, time (IST), days, on or off |
| GET | `/analytics/{daily\|weekly\|monthly}` | P | Summaries |
| POST, GET | `/reports`, `/reports/{id}/download` | P | PDF summaries |
| GET, POST, DELETE | `/consents` | P | Grant, list, revoke |
| GET | `/privacy/access-history` | P | Who viewed data |
| POST | `/privacy/export` | P | Data rights |

## 7.3 Key payloads

These are the first plan, kept for reference. `/docs` on a running server shows the real ones.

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
