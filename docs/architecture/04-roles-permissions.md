# 4. User Roles and Permission Matrix

## 4.1 Roles

| Role | Description |
|---|---|
| **Patient** | Owns their health data and controls all sharing |
| **Doctor (unverified)** | Can complete a profile and submit verification only |
| **Doctor (verified)** | Listed in search; can accept appointments and read consented data |
| **Hospital admin** | Manages one hospital's departments, doctors and schedules |
| **Platform admin** | Approves hospitals, manages knowledge sources, reads system audit logs |
| **Emergency recipient** | Not an account: holds an expiring link to one SOS event |

The specification names three dashboards. **Platform admin is an addition**: somebody must approve the first hospital and verify doctors with no hospital. It gets a minimal screen, not a full dashboard.

## 4.2 Permission matrix

Legend: ✅ allowed · 🟡 own or assigned scope only · 🔐 requires active patient consent for that category · ❌ denied

| Resource / action | Patient | Doctor (unverified) | Doctor (verified) | Hospital admin | Platform admin |
|---|---|---|---|---|---|
| Own account and sessions | ✅ | ✅ | ✅ | ✅ | ✅ |
| Patient profile, conditions, allergies, medications: read | 🟡 | ❌ | 🔐 | ❌ | ❌ |
| Patient profile and history: write | 🟡 | ❌ | ❌ | ❌ | ❌ |
| Medical reports: upload, delete | 🟡 | ❌ | ❌ | ❌ | ❌ |
| Medical reports: view, download | 🟡 | ❌ | 🔐 selected reports | ❌ | ❌ |
| Measurements, trends, baselines: read | 🟡 | ❌ | 🔐 | ❌ | ❌ |
| Measurements: write or sync | 🟡 | ❌ | ❌ | ❌ | ❌ |
| Symptoms, lifestyle, sleep, nutrition: read | 🟡 | ❌ | 🔐 | ❌ | ❌ |
| Health alerts: read | 🟡 | ❌ | 🔐 | ❌ | ❌ |
| Health alerts: mark reviewed | 🟡 | ❌ | ❌ | ❌ | ❌ |
| Women's health data | 🟡 after opt-in | ❌ | 🔐 separate explicit scope | ❌ | ❌ |
| Consents: grant, revoke | 🟡 | ❌ | ❌ | ❌ | ❌ |
| Consent: request access | ❌ | ❌ | ✅ | ❌ | ❌ |
| Own access history ("who viewed my data") | 🟡 | ❌ | ❌ | ❌ | ❌ |
| Doctor search | ✅ | ✅ | ✅ | ✅ | ✅ |
| Doctor profile: edit | ❌ | 🟡 | 🟡 | 🟡 own hospital | ❌ |
| Doctor verification: submit | ❌ | 🟡 | 🟡 | ❌ | ❌ |
| Doctor verification: approve | ❌ | ❌ | ❌ | 🟡 own hospital | ✅ |
| Doctor availability: manage | ❌ | ❌ | 🟡 | 🟡 own hospital | ❌ |
| Appointments: request, cancel own | 🟡 | ❌ | ❌ | ❌ | ❌ |
| Appointments: accept, reject, reschedule | 🟡 reschedule | ❌ | 🟡 | 🟡 reschedule, cancel | ❌ |
| Appointment list with metadata | 🟡 | ❌ | 🟡 | 🟡 no clinical data or reason | ❌ |
| Consultation notes: write | ❌ | ❌ | 🟡 own appointments | ❌ | ❌ |
| Consultation notes: read | 🟡 | ❌ | 🟡 author, others 🔐 | ❌ | ❌ |
| Prescription record: write | ❌ | ❌ | 🟡 | ❌ | ❌ |
| Hospital profile, departments | ❌ | ❌ | ❌ | 🟡 | ✅ approve |
| Hospital statistics | ❌ | ❌ | ❌ | 🟡 aggregates | ✅ aggregates |
| AI assistant | 🟡 | ❌ | ❌ | ❌ | ❌ |
| Trigger SOS | 🟡 | ❌ | ❌ | ❌ | ❌ |
| SOS event: view | 🟡 | ❌ | 🟡 if designated | ❌ | ❌ |
| Knowledge sources: manage | ❌ | ❌ | ❌ | ❌ | ✅ |
| Audit logs | ❌ | ❌ | ❌ | ❌ | ✅ no health values |

## 4.3 Consent scopes

Granted individually, each with a purpose and an expiry (default 30 days):

`profile_basic` · `conditions_history` · `allergies_medications` · `reports_selected` · `vitals` · `activity_sleep` · `nutrition` · `symptoms` · `alerts` · `ai_summary` · `cycle_data` (never preselected, never bundled)

Separate consent types cover non-doctor uses: `ai_context` (per category), `womens_health` module activation, `emergency` snapshot contents.

## 4.4 Policy evaluation order

1. Is the session valid and the account active?
2. Does the role permit the action at all?
3. Is the resource owned by the caller, or in their hospital?
4. If it is another person's health data, does an active consent cover this exact category?
5. If cycle data, does the dedicated `cycle_data` scope exist?
6. Write `access_logs`, then return the data.

Any failure returns `403`, or `404` where revealing that the resource exists would itself leak information. **Booking an appointment does not grant access**: the booking screen offers a consent form that the patient may decline.
