# 5. Frontend Pages and Dashboards

## 5.1 Web application (React, TypeScript, Vite, Tailwind)

State and data: TanStack Query for server state, native HTML forms with the server as the single source of validation messages, React Router for role-guarded routes, Recharts for charts. API types are generated from the backend's OpenAPI file.

### Public

| Route | Page |
|---|---|
| `/` | Product introduction |
| `/login`, `/register`, `/register/doctor`, `/register/hospital` | Authentication |
| `/forgot-password` | Recovery with an emailed code |
| `/sos/view/:token` | Emergency recipient view: snapshot, location, "I'm responding" |

### Patient: `/app`

| Route | Page | Modules |
|---|---|---|
| `/app` | Dashboard overview | 1 |
| `/app/profile` | Health profile: demographics, conditions, surgeries, allergies, medications, contacts | 1 |
| `/app/records`, `/app/records/:id` | Medical records: upload, search, viewer, share, ask the assistant | 1, 6 |
| `/app/timeline` | Personal health timeline | 1 |
| `/app/vitals`, `/app/vitals/:type` | Measurements, trend against personal baseline, quality flags, manual entry | 4, 5 |
| `/app/alerts`, `/app/alerts/:id` | Alert list and full explanation | 5 |
| `/app/symptoms` | Symptom log | 1, 5 |
| `/app/assistant` | AI assistant with context toggles and citations | 6 |
| `/app/nutrition` | Food diary, goals, suggestions | 7 |
| `/app/activity`, `/app/sleep`, `/app/water` | Lifestyle tracking | 8 |
| `/app/cycle` | Women's health; absent from navigation until opted in | 9 |
| `/app/emergency` | Contacts, snapshot contents, SOS history; web shows "Call 112" and SOS without background location | 10 |
| `/app/doctors`, `/app/doctors/:id` | Search, profile, booking | 11 |
| `/app/appointments`, `/app/appointments/:id` | Appointments, consultation notes, follow-ups | 11 |
| `/app/notifications` | Notification centre and reminders | 12 |
| `/app/reports` | Analytics and downloadable summaries | 13 |
| `/app/devices` | Connection status, last sync; setup directs to the mobile app | 4 |
| `/app/privacy` | Consents, access history, export, deletion | Governance |
| `/app/settings` | Account, sessions, notification preferences | 12 |

### Doctor: `/doctor`

| Route | Page |
|---|---|
| `/doctor` | Overview: today's schedule, requests, recent patient updates, authorised alerts, follow-ups |
| `/doctor/verification` | Submit registration details and see status |
| `/doctor/patients` | Consented patients, search |
| `/doctor/patients/:id` | Tabs: Summary, History, Medications and allergies, Reports, Trends, Symptoms, Alerts. Tabs without consent show "Not shared" and a request button |
| `/doctor/appointments`, `/doctor/availability` | Requests, calendar, slots |
| `/doctor/consultations/:appointmentId` | Patient record beside notes, recommendations, follow-up, prescription record |
| `/doctor/profile` | Professional profile |

### Hospital: `/hospital`

| Route | Page |
|---|---|
| `/hospital` | Administrative overview |
| `/hospital/profile`, `/hospital/departments` | Profile, departments, specialisations |
| `/hospital/doctors`, `/hospital/doctors/:id` | Add, verify, assign, schedule, activate or deactivate |
| `/hospital/appointments` | Filterable table |
| `/hospital/reports` | Statistics |

### Platform admin: `/admin`

`/admin/hospitals` (approval), `/admin/verifications`, `/admin/knowledge`, `/admin/audit`.

## 5.2 Mobile application (React Native, Expo dev client)

Patient-only in version 1. Doctors and hospitals use the responsive website.

| Tab or stack | Screens |
|---|---|
| **Home** | Summary, latest alerts, next appointment, medications due, persistent SOS button |
| **Health** | Vitals, trends, sleep, activity, alerts and explanations |
| **Log** | Food, water, workout, symptom, measurement |
| **Assistant** | Chat |
| **More** | Records (camera upload), appointments, timeline, cycle, devices and sync, emergency setup, privacy, settings |
| **SOS (full-screen)** | 10-second cancellable countdown, live delivery status, Call 112 |

Native concerns: tokens in the device keystore through `expo-secure-store`; optional biometric lock; offline queue for logs and SOS; permission screens that explain each request first.

## 5.3 Dashboard layout

Patient overview, top to bottom:

1. Greeting, data freshness ("Last synced 14 min ago"), SOS.
2. **What needs attention**: open alerts, or a plain statement that there are none.
3. Latest vitals against the personal baseline range.
4. Today: steps, sleep, water, nutrition progress.
5. Upcoming: appointments and medication.

Doctor and hospital views are denser and table-led.

## 5.4 Design system

| Token | Value | Use |
|---|---|---|
| Theatre | `#0C3A38` | Menu, account pages and "your usual" panels, after operating-theatre green |
| Leaf | `#0B6E63` | Primary actions, links (AA on white) |
| Mint | `#DCEFE9` | Selected states, the usual-range band |
| Canvas / Line | `#EDF4F2` / `#D3E0DC` | Background, borders |
| Marigold | `#F2A93B` | "Outside your usual range" and what needs reading; never text on white |
| Red | `#B3192A` | High-priority alerts and SOS only |

One typeface, Anek Latin (SIL Open Font License, served from our own site), wider for headings. The
repeated idea is the usual-range band: the same drawing on the home page, overview, reading tiles,
alerts and trend chart. The menu is a grouped column on computers and folds away on phones, where SOS
stays in view.

Rules: status is never shown by colour alone; every chart shows its unit, source and gaps (missing data is not interpolated); every value has a provenance label; every view has loading, empty, error and no-permission states; sample data carries a persistent badge.
