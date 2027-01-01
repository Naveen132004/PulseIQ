# 13. Dashboard and Functional Upgrade: What Was Built and Tested

Built and tested on 1 January 2027. Phase 2, later the same day, changed parts of this:
see [14-phase-two-record.md](14-phase-two-record.md). The starting point is in [12-gap-analysis.md](12-gap-analysis.md).
Every endpoint is described in [07-api-design.md](../api/07-api-design.md).

## 13.1 What is not proven

| Integration | State |
|---|---|
| Android app and Health Connect | Built. The records it makes are accepted by the server, and pairing, syncing and refusals are tested against the real API. **The app has not been run on a phone or emulator, and no watch has been tried through it** |
| Bluetooth heart-rate strap | Built on the standard service. The message format and sending are tested with a stand-in. **No real strap has been tried** |
| Apple HealthKit | **Not built.** It needs an iPhone app, a Mac and a paid Apple account. The Apple Health export upload remains the route for an iPhone or Apple Watch |
| OpenStreetMap hospitals | Built, off by default. One real query for a city centre was answered. Listings are volunteers' data and can be wrong |
| Samsung, boAt, Noise, realme and other brands | No maker's own kit is used and no brand is claimed as supported. Section 12.3 says what their makers state |

## 13.2 Features

Paths are short: `web` is `apps/web/src/features`, `api` is `backend/app`.

### Connected devices and sync

- **Files:** `api/{models,schemas,services}/devices.py`, `api/api/v1/devices.py`, `api/services/reading_rules.py`,
  `web/devices/`, `apps/mobile/App.tsx`, `apps/mobile/src/{ConnectScreen.tsx,sync/}`
- **Migration:** `0013`: tables `device_connections`, `sync_runs`; four columns on `measurements`
- **Endpoints:** `/patient/devices…`, `/device/pair`, `/device/state`, `/device/sync…`, `/device/disconnect`
- **Settings:** none on the server. The phone must be able to reach the server's address
- **Tests:** `backend/tests/integration/test_devices.py`, `web/devices/bluetooth.test.ts`,
  `apps/web/src/app/monitoring.test.tsx`, `apps/mobile` tests

### Live Health Monitor

- **Files:** `api/services/live.py`, `api/schemas/live.py`, `web/live/`, `web/health/{metrics.ts,ManualReadings.tsx}`
- **Migration:** none beyond `0013`
- **Endpoints:** `/patient/live`, `/patient/live/history`, `/patient/live/events`,
  `/patient/health/measurements`, `/patient/health/sleep`
- **Settings:** none. Updates use server-sent events, because the page only needs to be told that
  something changed; they pass through ordinary HTTPS and the existing login check
- **Tests:** `test_devices.py`, `monitoring.test.tsx` (a synced reading is never called live; a live one stops
  being called live by itself)

### Insights and timeline

- **Files:** `api/services/{insights,timeline}.py`, `api/schemas/insights.py`, `api/api/v1/insights.py`, `web/insights/`
- **Migration:** none
- **Endpoints:** `/patient/insights`, `/patient/timeline`
- **How it decides:** the alert engine's fixed rules, no AI model. Medicines, conditions, symptoms,
  food, water and activity are listed beside a change and never raise or lower its level
- **Tests:** `backend/tests/integration/test_insights.py`, `monitoring.test.tsx`

### Doctor search, hospitals and booking

- **Files:** `api/services/{directory,outside,appointments}.py`, `api/integrations/places.py`, `web/care/`,
  `web/hospital/HospitalPage.tsx`, `web/doctor/DoctorProfilePage.tsx`, `backend/demo/seed.py`
- **Migration:** `0014`: fee and city for doctors; website and position for hospitals; one open visit at a
  time per patient. It stops with an error if a patient already holds two visits at one time
- **Endpoints:** `/directory/summary`, `/directory/doctors`, `/directory/hospitals…`, `/patient/appointments…`
- **Settings:** `PLACES_URL` (optional) turns on the separate list from OpenStreetMap
- **Why search was empty:** hardly any doctor was registered, and the search ignored specialization. Both
  the search and the message on the empty page are fixed. The public copy still has no doctors: real
  ones must register and be approved. Sample doctors load only in development and are labelled
- **Tests:** `backend/tests/integration/{test_directory,test_care}.py`, `apps/web/src/app/care.test.tsx`

### Overview, menu and separate pages

- **Files:** `web/patient/{OverviewPage,Board,ListPages,ProfilePage}.tsx`, `web/health/{LogPages,WeekBars,HealthPage}.tsx`,
  `apps/web/src/app/{routes,Layouts}.tsx`, `apps/web/src/styles/index.css`
- **Migration and settings:** none
- **Tests:** `apps/web/src/app/{routes,monitoring}.test.tsx` (menu order; an overview without a device shows no numbers; the board names what is missing)

## 13.3 Test results

Final run on 1 January 2027, after the last code change:

| Check | Result |
|---|---|
| Backend integration tests | 374 passed |
| Backend unit tests | 170 passed |
| Backend style, types, architecture rules, `alembic check` | clean |
| Website tests, types, style, production build | 53 passed; clean |
| Phone app tests, types, Android bundle | 12 passed; clean |
| Migrations `0013` and `0014` up, down and up again on an empty database | passed |
| New-reading events through the public copy's web server settings | arrived in under 0.1 s |

Seen in a browser with the sample accounts: every patient page opens without an error, also at phone
width with no sideways scrolling. Doctor search by word, specialization and city works. A second
visit at the same time was refused; another time was requested, accepted by the doctor, and shown to
the hospital without the patient's name.

The event check found one fault, now fixed: the public copy's web server compressed the event stream, which
can hold events back.

**Not tested:** everything in 13.1 marked so; "Near me" with a real browser location (tested with a
stand-in). The phone app's packages still have three moderate warnings in Expo's build tools, which
have no safe automatic fix.
