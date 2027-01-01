# 12. Dashboard and Functional Upgrade: Gap Analysis

Written on 1 January 2027, before any code for the upgrade was changed. It compares what the project
did on that day (commit `a187730`) with what the upgrade asks for. What was built, and how it was
tested, is in [13-upgrade-record.md](13-upgrade-record.md).

## 12.1 Two findings that shaped the work

**Why doctor search returned nothing.** The search code works. There was almost nothing to find:

| Cause | Development copy | Public copy |
|---|---|---|
| Doctors in the database | 1, labelled as sample | 0 |
| Hospitals in the database | 1, labelled as sample | 0 |
| Administrator who can approve doctors | yes | none created yet |
| Text search | looked at the doctor's name, hospital name and hospital city, **not** at the specialization | same |
| Empty page | said "no doctors match" without saying that none are registered | same |

A doctor is listed only after an administrator approves them, and only then. That rule stays.

**What a website can't do.** A browser can't read Google Health Connect or Apple HealthKit. Both are
stores on the phone, opened only by an app installed there with the owner's permission. So Health
Connect needs the Android app in `apps/mobile`, and HealthKit needs an iPhone app. Building one needs
a Mac and a paid Apple developer account, which this project doesn't have. A browser **can** read a
standard Bluetooth heart-rate strap (Chrome and Edge, through Web Bluetooth).

## 12.2 Comparison

| # | Asked for | On 1 January 2027 | Gap |
|---|---|---|---|
| 1 | Overview with latest readings, trends, usual range, alerts, quick search and booking, SOS, daily totals, reminders | Resting heart rate, sleep and steps; next appointment; summaries of lists | Connection status, latest heart rate, SpO2, blood pressure, calories, sleep stages, insights, quick search, SOS, water, food, medicines |
| 2 | Connected Devices | None. An Apple Health export can be uploaded; the Android app only reads Health Connect on the phone and sends nothing | Everything: pairing, tokens, permissions, sync, history, errors, disconnecting |
| 3 | Live Health Monitor | None. Daily trends only | Ingestion API, latest readings, updates while the page is open, live and synced told apart, blood pressure, calories, exercise, sleep stages |
| 4 | Context from medical history, medicines, sleep, activity, food, symptoms and usual range; reliability; explained alerts | Usual range, steps, logged activity and symptoms; alerts list their evidence; days marked complete or partial | Medicines, conditions, short sleep, food and water as context; reliability shown to the patient; a page for insights |
| 5 | Doctor directory | Name, specialization, qualifications, experience, hospital, booking | Fee, city, next free time, search by specialization and city, sample label, several labelled sample doctors |
| 6 | Find Hospitals | A list used only as a filter | The whole page: search, near me, departments, doctors, contact, directions, outside listings |
| 7 | Quick booking | Free times, booking, confirming, rescheduling, cancelling, history. Two patients can't take one slot | One patient could hold two visits at the same time with different doctors; no booking from the overview |
| 8 | Sidebar of 24 pages | 12 pages plus notifications and settings | Separate pages for analytics, insights, timeline, medicines, food, exercise, sleep, water and emergency contacts |
| 9 | Real APIs, loading, empty and error states, tests | In place for what exists | The same for everything new |

## 12.3 What watches can be supported

"Listed" means the maker or Google says so. It doesn't mean PulseIQ has been tested with it.

| Watch | Route into PulseIQ | Basis |
|---|---|---|
| Samsung, Fitbit and Pixel, Garmin, Amazfit (Zepp), Xiaomi (Mi Fitness) | Watch's own app, then Health Connect, then the PulseIQ Android app | Listed by the makers or Google. Each shares only some readings |
| realme | None on Android | An integration vendor reports that realme Link doesn't write to Health Connect |
| Noise, boAt | Not confirmed | Sources disagree, and no statement from either maker was found |
| Apple Watch | Apple Health export file, uploaded on the website | Tested in this project with a real export |
| Bluetooth chest straps and watches that broadcast heart rate | Directly in Chrome or Edge | Bluetooth's standard heart-rate service |

Sources read on 1 January 2027:
[Google Health help](https://support.google.com/googlehealth/answer/14236613),
[BIOXS compatibility list](https://bioxs.app/compatibility),
[Metrik watch guide](https://metrik.fit/help/body-progress/connect-your-watch),
[Sahha on realme Link](https://sahha.ai/integrations/realme).

## 12.4 Order of work

1. Connected devices and sync
2. Live Health Monitor
3. Doctor search
4. Find Hospitals
5. Quick booking
6. Insights, overview, sidebar and the separate pages
7. Full test run
