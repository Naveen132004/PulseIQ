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

As built, in menu order.

| Route | Page |
|---|---|
| `/app` | Overview |
| `/app/live`, `/app/devices` | Live Health Monitor; Connected Devices |
| `/app/health`, `/app/insights`, `/app/alerts` | Health Analytics (trends, import, by hand); AI Health Insights; Health Alerts |
| `/app/profile`, `/app/records`, `/app/medications`, `/app/timeline` | Health Profile; Medical Records; Medications; Health Timeline |
| `/app/food`, `/app/exercise`, `/app/sleep`, `/app/water`, `/app/cycle` | Food and Nutrition; Exercise and Activity; Sleep Tracker; Water Intake; Women's Health (only if the profile allows it) |
| `/app/doctors`, `/app/doctors/:id` | Find Doctors; profile and booking |
| `/app/hospitals`, `/app/hospitals/:id` | Find Hospitals; details, departments, doctors |
| `/app/appointments` | Appointments |
| `/app/assistant`, `/app/sos`, `/app/contacts` | AI Health Assistant; Emergency SOS; Emergency Contacts |
| `/app/notifications`, `/app/sharing`, `/app/settings` | Notifications; Privacy and Sharing; Settings |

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

1. Greeting, one sentence from the insights, and one line on the connected device.
2. **The board.** Heart rate with its last 24 hours, then one row per reading. A single pale column is
   the person's own usual range for every row, so a dot outside it stands out. Opening a row shows its
   last 30 days, and the stages for sleep. Readings never received are named in one line. With none at
   all, the board holds only the three ways to add one.
3. **Your day:** alerts, next visit, medicines, water, food, activity, one line each.
4. **Find care:** one search for doctors or hospitals, and the two soonest free times.

The menu shows Overview and six groups. Only the group of the current page is open. Emergency SOS stays
at the foot of the menu, and in the top bar on phones.

Doctor and hospital views are denser and table-led.

## 5.4 Design system

| Token | Value | Use |
|---|---|---|
| Theatre | `#0B3A40` | Menu, account pages and "your usual" panels, after operating-theatre green |
| Ink | `#12263A` | Navy: text and chosen filters |
| Leaf | `#0A6C6A` | Primary actions, links (AA on white) |
| Mint | `#DFF0EF` | Selected states, the usual-range band |
| Canvas / Line | `#F4F7F8` / `#D9E3E8` | The page behind white cards, borders |
| Marigold | `#F2A93B` | "Outside your usual range" and what needs reading; never text on white |
| Red | `#B3192A` | High-priority alerts and SOS only |

One typeface, Manrope (SIL Open Font License, served from our own site). The
repeated idea is the usual-range band: the same drawing on the home page, overview, reading tiles,
alerts and trend chart. The menu is a grouped column on computers and folds away on phones, where SOS
stays in view.

Rules: status is never shown by colour alone; every chart shows its unit, source and gaps (missing data is not interpolated); every value has a provenance label; every view has loading, empty, error and no-permission states; sample data carries a persistent badge.
