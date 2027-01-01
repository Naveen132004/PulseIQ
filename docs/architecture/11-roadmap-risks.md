# 11. Roadmap, Dependencies and Risks

## 11.1 Six-week roadmap

Submission is about **31 January 2027**, six weeks from 20 December 2026. This replaces the first
16-week version. Each feature is tested as it is built.

| Week | Scope | Exit test |
|---|---|---|
| **1:** 21–27 Dec | Accounts, sessions, permissions, health profile, medical records | Every endpoint passes the login and role test; one patient can't reach another's data |
| **2:** 28 Dec – 3 Jan | Doctors, consent, hospitals, appointments | A doctor sees only consented data |
| **3:** 4–10 Jan | Apple Health import, reliability checks, baselines, lifestyle logs | Importing a file twice creates no duplicates; a baseline never uses later data |
| **4:** 11–17 Jan | Context engine, explained alerts, SOS; experiments begin | Every alert traces to its evidence; SOS passes failure tests |
| **5:** 18–24 Jan | AI assistant, cycle log, final experiments. **No new features after 24 Jan** | Results come from one script; assistant passes the safety set |
| **6:** 25–31 Jan | Full testing, report, slides, demo practice | Demo rehearsed on a fresh install |

The report is written a little every week, starting in week 1.

**Week 6, started 20 December 2026:** a labelled sample-data command
(`python scripts/dev.py demo`) and a demonstration script
([demo-walkthrough.md](../testing/demo-walkthrough.md)) exist. All four roles were walked through
in a browser with the sample accounts, the patient pages also at phone width; one fault was found
and fixed (the imports list showed "Invalid Date"). On 31 December the menu was made to fold away on
phones, with SOS kept in view, and these actions were tried in a browser with the sample patient:
SOS start, cancel, end and the helper's page; switching the cycle log on, saving an entry and
deleting everything; downloading a report; booking and rescheduling an appointment. All worked.
A clean copy of the project was installed from nothing on the same computer: it started, loaded the
sample data and passed all backend tests. A slide deck is drafted outside this repository. Not
done: the project report, a run on a real phone, and the spoken rehearsal.

**Added on 31 December 2026, before the cut-off for new features:** account deletion, password reset
and email confirmation, notifications and weekly reminders inside the website, and readings entered
by hand. The website asks for new messages once a minute; there is no push, SMS or live connection.
The same day: emailed 6-digit codes replaced the links and are now required to finish signing up,
login and sign-up offer Patient, Doctor and Hospital, patients give a gender that decides whether the
cycle log is offered, the website was redesigned, and a production copy can be run for visitors.

**Week 5 live safety runs, 20 and 31 December 2026:** done with `gemini-3.5-flash-lite`. The first
run showed three weak replies, which were fixed; numbers and every reply of the second run are in
[week5-assistant-safety.md](../research/results/week5-assistant-safety.md).
The paragraph below was written before these runs.

**Progress on 20 December 2026:** weeks 1 to 4 are built and pass their exit tests, ahead of
the dates above. Week 5 is built except for one part of its exit test: results come from one
script each (`research.experiment`, `research.safety_set`), but the assistant has only been run
against a scripted stand-in for the model, so "passes the safety set" is not yet shown. The fixed
rules alone caught 2 of 14 held-out urgent messages and 0 of 11 held-out unsafe drafts, which is
why a model review was added; its effect needs the live run with an AI key. The assistant has one
conversation, no streaming, no report explanation and no knowledge sources. Week 4: the engine works on daily values (not minute-level readings or an
Isolation Forest), SOS sends nothing by itself, and the first experiment uses simulated people
only; a second one on real LifeSnaps readings was run on 31 December
([results](../research/results/experiment-lifesnaps.md)). Week 3 reads an Apple Health export; the Health Connect path was added on 1 January 2027. Entering readings by hand was added on 31 December. Lifestyle days use Indian Standard Time.

### Scope

| Build fully | Build simply | Future work |
|---|---|---|
| Login, permissions, consent | Doctor and hospital dashboards | iPhone app and live Apple Health sync |
| Patient profile and records | Appointments | Real SMS |
| Apple Health import and baselines | Food, water, sleep and exercise logs | Prescription records |
| Context engine and explained alerts | AI assistant | Reading scanned reports (OCR) |
| SOS with simulated SMS | Cycle log | User study |
| Research experiments | Mobile app: sync, alerts and SOS only | PDF reports |

### Wearable data

The test devices are an iPhone and an Apple Watch, so the plan no longer depends on an Android watch:

- **Real data:** the user exports Apple Health data on the iPhone and uploads it. It is not live.
- **Automatic sync:** Health Connect through the Android app. Built on 1 January 2027 and tested against
  the server; not yet run on a phone or emulator ([record](13-upgrade-record.md)).
- **Not every watch records everything.** Rules for readings a user's watch lacks, such as blood
  oxygen or temperature, are tested with public or sample data.
- **One person's data is a demonstration, not evidence.** The experiments still use public datasets.

### If time runs short, cut in this order

iOS → prescription records → SMS → nutrition suggestions → PDF reports → women's health module (reduce to basic logging).

**Never cut:** policy engine, reliability assessment, baselines, context engine, explanations, evaluation, SOS core.

## 11.2 Module coverage

| Module | Week | Module | Week |
|---|---|---|---|
| 1 Patient | 1 | 8 Exercise, sleep, water | 3 |
| 2 Doctor | 2 | 9 Women's health | 5, log only |
| 3 Hospital | 2 | 10 SOS | 4 |
| 4 Wearables | 3 | 11 Appointments | 2 |
| 5 Monitoring engine | 3–4 | 12 Notifications | 4, in-app |
| 6 AI assistant | 5 | 13 Analytics | 4–5 |
| 7 Nutrition | 3, log only | | |

## 11.3 External accounts and devices

| Item | Needed for | Cost | When | Without it |
|---|---|---|---|---|
| Physical Android phone (Android 10+ recommended) | Health Connect, push, GPS | Own device | Phase 0 | Manual entry only |
| Watch whose companion app writes to Health Connect | Real readings | Own device | Phase 0 | Use phone steps, or a Health Connect test writer labelled as sample |
| LLM access | Assistant | Depends on choice, see R1 | Phase 3 | Fixture responses |
| Firebase project | Push | Free tier | Phase 3 | In-app only |
| SMS gateway and DLT registration | Real SMS in India | Paid | Optional | Console provider, push, phone's own SMS app |
| Google Play Console | Public release only | Paid | Not needed | Install the APK directly |
| Mac, iPhone, Apple Developer account | HealthKit | Paid | Optional | iOS adapter stays unimplemented and is documented as such |
| Cloud host and domain | Deployment | Low or student credits | Phase 4 | Local demonstration |

## 11.4 Device permissions (Android)

| Permission | Feature | If denied |
|---|---|---|
| Health Connect read, per data type | Sync | Other types still work |
| `READ_HEALTH_DATA_HISTORY` | Data older than 30 days before the first grant | Baseline starts from 30 days |
| `READ_HEALTH_DATA_IN_BACKGROUND` | Background sync | Sync when the app opens |
| Notifications | Push | In-app centre |
| Location while in use | SOS | SOS sends without location |
| Camera and files | Report upload | Other picker |
| Biometric | App lock | PIN |

The app uses the dialer for 112, so it needs no call permission. Health Connect change tokens expire after 30 days; the app falls back to a full re-read, which is safe because ingestion is idempotent.

## 11.5 Risks

| # | Risk | Severity | Response |
|---|---|---|---|
| R1 | **Gemini API terms (effective 23 March 2026)** prohibit use in clinical practice or to provide medical advice, say not to submit sensitive or personal information to the unpaid service, and bar apps likely to be used by under-18s | **High** | Education-only assistant; synthetic data only on the free tier; restrict PulseIQ to adults. Report explanation is the closest to the line. For real personal data use a paid tier after reading the terms in full, or a locally hosted open model through the same interface |
| R2 | **Resolved for this project:** real data now comes from an Apple Health export. Original risk: the watch does not write to Health Connect. No official confirmation was found for boAt, Noise or realme; a boAt page mentions Google Fit and Apple Health instead | **High** | Test your exact watch in week 1; do not claim support for an untested brand |
| R3 | No labelled health-anomaly data | **High** | Injection protocol in [10-research-strategy.md](../research/10-research-strategy.md) |
| R4 | Scope: 13 modules, 4 interfaces, 2 platforms | **High** | Must/should/could priorities and the cut list |
| R5 | Unauthorised access to health data | High | One policy engine, full role matrix tests, repository functions that require a patient ID |
| R6 | SMS needs DLT registration of sender and templates; whether an individual student can register is unclear | Medium | Provider adapter; ask the gateway; SMS is not on the critical path |
| R7 | SOS fails when relied on | High | Outbox, retries, honest failure state, 112 always available, described as a prototype |
| R8 | LLM gives unsafe or invented answers | High | Guardrails, citations, number check, fixed red-flag response |
| R9 | Prompt injection in uploaded reports | Medium | Read-only tools, untrusted-text handling, tests |
| R10 | Phone makers stop background sync | Medium | Sync on open; show last sync clearly |
| R11 | Too many alerts | Medium | Episode grouping, rate limits, false-alert metric |
| R12 | OCR misreads a lab value | Medium | Patient confirms text; show the source beside the answer |
| R13 | DPDP duties. Rules notified November 2025, with most obligations reported to start 18 months later, around May 2027 | Medium | Consent, erasure and access logs built in; synthetic data in the demo; make no compliance claim |
| R14 | **This project folder is inside OneDrive.** Syncing `node_modules` and build files causes locks and slow installs | Medium | Develop in `C:\dev\pulseiq` with Git; keep documents here if you like |

## 11.6 Testing by phase

| Type | Tool | Starts |
|---|---|---|
| Backend unit and integration | pytest with a real PostgreSQL container | Phase 0 |
| Authorisation matrix | Generated pytest cases, endpoint × role | Phase 1 |
| Web | Vitest, Testing Library, Playwright | Phase 1 |
| Mobile | Jest; scripted checks on a device | Phase 2 |
| Engine | pytest, Hypothesis, replay suite | Phase 2 |
| Assistant safety | Fixed question set | Phase 3 |
| Performance | Locust | Phase 4 |

## 11.7 Decisions needed from you

| # | Decision | Recommendation |
|---|---|---|
| 1 | Team size | Submission date is known; team size is still needed |
| 2 | Phone and watch | Answered: iPhone and Apple Watch |
| 3 | Platforms | Android and web; iOS as documented future work |
| 4 | LLM | Gemini free tier with synthetic data only |
| 5 | SMS | Simulated and labelled as such; real push |
| 6 | Platform admin role | Add it, with a minimal screen |
| 7 | Code location | Outside OneDrive |

## 11.8 Sources checked on 20 December 2026

- Health Connect: [read data](https://developer.android.com/health-and-fitness/health-connect/read-data), [FAQ](https://developer.android.com/health-and-fitness/guides/health-connect/frequently-asked-questions)
- Gemini: [additional terms](https://aistudio.google.com/docs/terms), [pricing](https://ai.google.dev/gemini-api/docs/pricing)
- boAt: [ProGear app](https://www.boat-lifestyle.com/pages/the-boat-progear-app)
- DPDP Rules: [SCC Online summary](https://www.scconline.com/blog/post/2025/12/26/digital-personal-data-protection-rules-2025-key-highlights/), [India Briefing](https://www.india-briefing.com/news/dpdp-rules-2025-india-data-protection-law-compliance-40769.html/) (secondary sources; read the gazette)
- DLT: [Plivo](https://www.plivo.com/docs/sms/concepts/dlt-registration-process), [Infobip](https://www.infobip.com/docs/essentials/asia-registration/dlt-registration)
- Data sets: [LifeSnaps](https://zenodo.org/records/7229547), [PMData](https://datasets.simula.no/pmdata)
