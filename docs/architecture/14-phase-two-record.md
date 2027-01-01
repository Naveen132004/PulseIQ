# 14. Phase 2: Audit, What Was Built, Speed and Security

Built and tested on 1 January 2027, on top of [13-upgrade-record.md](13-upgrade-record.md). Nothing was
rebuilt from scratch: accounts, records and endpoints stayed, apart from one endpoint that was renamed
before it was ever released (`/directory/hospitals/outside` is now `/directory/outside`).

## 14.1 Audit

State before Phase 2, and now. No mock API, hard-coded health reading or placeholder page was found.

| Feature | Before | Now |
|---|---|---|
| Accounts, roles, records, private reports, sharing, SOS, reminders, cycle log, assistant | Built and tested | Unchanged |
| Metric cards without a device | Large empty notice | Eight cards always shown, empty ones say so |
| Live updates | Server-sent events only | WebSocket, with server-sent events as the fallback |
| Weight | Missing | Built: by hand, Apple Health export, phone app |
| Page for each reading | One page for all | One page each, day to year |
| Machine learning | Missing | Built, as a second opinion |
| Macronutrients, goals, suggestions | Missing | Built |
| Outside search | Hospitals, near me only | Also clinics and doctors, and by town |
| Claiming a listing | Missing | Built, with review |
| Android app with Health Connect | Built, **never run on a phone** | The same, plus weight |
| Bluetooth heart-rate strap | Built, **never tried with a real strap** | The same |
| Apple HealthKit | **Not built** | **Not built.** It needs a Mac and a paid Apple developer account, so it could be neither built nor tested here. The Apple Health export is the route for an iPhone |
| Direct booking at outside hospitals | **Not possible** | Needs an agreement with each hospital. Their own booking page is linked when the map has one |

## 14.2 What was built

- **Overview:** one-line connection banner, metric cards, one chart with day, week and month, PulseIQ
  Intelligence, the day's visit, medicines, water, food and activity, and doctor or hospital search while typing.
- **How a reading arrived** is always shown: Live, Synced, Uploaded or By hand. Only a strap that is
  sending at that moment is called Live.
- **PulseIQ Intelligence:** latest day, usual ranges with data quality, past unusual days, and how it
  decides. An isolation forest, trained on the person's own earlier days, gives a second opinion. It can't
  raise an alert, and neither it nor the assistant can start an SOS.
- **Places outside PulseIQ** come from OpenStreetMap, in a separate list marked "Not on PulseIQ". No
  account is ever made from the map. A registered account can claim its entry; an administrator decides.
- **Goals and suggestions:** the person sets the goals. Suggestions follow fixed rules, respect
  allergies, diet and a doctor's limits, give their reason, and can be turned off.
- **Design:** Manrope, navy and dark teal on a soft neutral background, loading shapes, tooltips.
- **Migration** `0015`. **Settings:** `PLACES_URL` and `GEOCODE_URL`, both optional.

## 14.3 Does machine learning help?

Forty simulated people ([full results](../research/results/experiment-synthetic.md)). Simulated data
can't show how well this works on real people.

| Method | Precision | Recall | F1 | False alerts per person per week |
|---|---|---|---|---|
| Fixed limits | 0.745 | 0.204 | 0.320 | 0.029 |
| Usual range alone | 0.448 | 0.949 | 0.609 | 0.488 |
| PulseIQ's rules | 0.882 | 0.760 | 0.816 | 0.041 |
| Isolation forest alone | 0.932 | 0.204 | 0.335 | 0.006 |

The forest is rarely wrong but misses most events, and adding it to the rules found nothing more. So the
rules decide.

## 14.4 Speed, before and after

Measured with `python -m research.speed` on the same computer: one synthetic person with a year of
readings, 400 doctors, 15 requests each. Each figure is one run, so differences of a few milliseconds
mean nothing.

| Request | Median before | After | SQL before | After |
|---|---|---|---|---|
| Live readings | 42 ms | 16 ms | 24 | 8 |
| Overview of all readings | 34 ms | 13 ms | 14 | 3 |
| Insights | 54 ms | 24 ms | 10 | 10 |
| Trend, 90 days | 12 ms | 14 ms | 4 | 4 |
| Live history | 11 ms | 10 ms | 3 | 3 |
| Alerts | 9 ms | 12 ms | 3 | 3 |
| Week of logs | 8 ms | 11 ms | 3 | 3 |
| Doctor search | 48 ms | 47 ms | 4 | 4 |
| Hospital search | 10 ms | 10 ms | 4 | 4 |
| PulseIQ Intelligence | new | 155 ms | new | 8 |
| Rebuild after an import | 0.25 s | 0.12 s | | |

| Website | Before | After |
|---|---|---|
| First JavaScript file | 569 kB (172 kB compressed) | 411 kB (131 kB compressed); other pages load when opened |
| CSS | 34 kB (7.8 kB compressed) | 41 kB (10.8 kB compressed) |
| Fonts | 246 kB in 4 files | 74 kB in 6 files; a browser loads only the alphabets it needs |

Searches wait for a pause in typing. The database connection pool is set to 10, up to 30. Map answers are
kept in Redis for a day. Registered doctors are **not** cached, because a stale free time could be booked.

## 14.5 Security and privacy check

| Point | Finding |
|---|---|
| Login | 157 of 171 routes check a login in the route itself. The other 14 are sign-up, login, password reset, health checks, the list of specializations, the SOS link, phone pairing by code, and the live socket, which checks the token in its first message |
| Live socket | The token is a message, never part of the address. Pages of other websites are refused. It carries no health value, only that something changed |
| Roles | Doctors, hospitals and administrators can't read goals, diet or the cycle log. A hospital sees no patient names |
| Deleting an account | Goals and claims go with it |
| Map lookups | The position is rounded to about 1 km and sent by the server, without name or account. Limited to 20 in 10 minutes. Only `http` and `https` links are accepted from the map |
| Secrets | `.env` is not in the repository; no key or address was found in the changed files |
| Packages | Website: no known vulnerability. Phone app: three moderate ones in Expo's build tools, without a safe automatic fix |
| Encryption at rest | Reports, notes, messages and emergency numbers are encrypted before storage. **Readings, logs and goals are not encrypted one by one**; they rely on the server's disk encryption |
| Websites on old browsers | Some old Safari versions may block the socket under the security header. The page then uses server-sent events |

This was a check by the builder, not an independent security test.

## 14.6 Tests

| Check | Result |
|---|---|
| Backend integration and unit tests | 409 and 173 passed |
| Backend style, types, architecture rules, `alembic check` | clean |
| Website tests, types, style, production build | 61 passed; clean |
| Phone app tests and types | 12 passed; clean |

In a browser, with sample accounts: every patient page at computer and phone width, six main pages at
tablet width, and every doctor page opened without an error or sideways scrolling. Goals were saved and a
value out of range was refused. One real town lookup and hospital search was answered by the public
servers. A hospital's claim reached the administrator and was withdrawn.

**Not tested:** a real phone, watch or strap; "Near me" with a real browser location; the new version on
the public copy; many users at once.
