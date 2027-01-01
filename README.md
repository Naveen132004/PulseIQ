# PulseIQ

An AI-enabled personal healthcare and wellness system. Final-year B.Tech project.

PulseIQ is for health awareness. It does not diagnose, prescribe or contact emergency services.

**Working now:** an overview dashboard, a Live Health Monitor, connected devices (an Android phone with
Health Connect, or a Bluetooth heart-rate strap in Chrome or Edge), doctor and hospital search,
insights worked out by fixed rules, a health timeline, patient, doctor and hospital accounts, login sessions, health profile, private
medical records, doctor search, appointments with rescheduling, consultation notes with
prescriptions, sharing records with a doctor by consent, Apple Health import with daily trends and
a personal usual range, lifestyle logs (water, meals, activity, sleep), alerts that show the
readings and context behind them, a patient-started SOS with a link for helpers, an optional
private cycle log, an AI assistant with safety checks (it needs an AI key; a free one
works, see below), readings entered by hand, notifications and weekly reminders inside the website,
sign-up and password reset with a code sent by email, and account deletion.
**Built but not yet tried on real hardware:** the Android app's Health Connect sync and the Bluetooth
strap. **Not built:** an iPhone app for Apple HealthKit (it needs a Mac and a paid Apple account; an
Apple Health export file can be uploaded instead), and messages to a phone when the website is closed. See the [architecture plan](docs/README.md) and
[six-week roadmap](docs/architecture/11-roadmap-risks.md).

## Run it

You need Docker Desktop (running), Python 3.10+ and Node 22.

```powershell
python scripts/dev.py up
```

The first run creates `.env` with random secrets and downloads images. Keep a private copy of
`FIELD_ENCRYPTION_SECRET`: without it, stored reports and notes can never be read again.

Then start the website:

```powershell
npm ci --prefix apps/web
npm run dev --prefix apps/web
```

| Address | What |
|---|---|
| http://localhost:5173 | Website; `/status` shows whether each service works |
| http://localhost:8000/docs | API documentation |
| localhost:5434 | PostgreSQL; user and password are in `.env` |

Stop with `python scripts/dev.py down`. Data is kept.

### Sample data for a demonstration

```powershell
python scripts/dev.py demo
```

This adds clearly labelled, made-up accounts: one patient, one administrator, five doctors and three
hospitals, with 45 days of generated readings, a sample phone that has synced today, alerts, a
report, an appointment and a sharing consent. It prints the email addresses to log in with; the password is `DEMO_PASSWORD` in `.env`. Add `--reset` to rebuild
them with fresh dates (at most once in ten minutes, because of the sign-up limit). It runs only in development and is not in the production image. The
step-by-step demonstration is in [docs/testing/demo-walkthrough.md](docs/testing/demo-walkthrough.md).

### Email codes

A new account works only after the 6-digit code sent to its address is entered. Password reset uses
a code too. Without a mail server nothing leaves your computer: each message is kept for an hour,
and this shows them:

```powershell
python scripts/dev.py mail
```

To reach real mailboxes for free, use a Gmail account, preferably one made for the project:

1. Turn on 2-Step Verification for it at https://myaccount.google.com/security.
2. Create an app password at https://myaccount.google.com/apppasswords.
3. Save it (it stays hidden), restart, and send yourself a test:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\set-email.ps1
python scripts/dev.py up
python scripts/dev.py mail you@gmail.com
```

Gmail limits how many emails an account can send in a day. Any other mail server works too: set the
`SMTP_` lines in `.env` by hand.

### Put it on the internet

This starts a production copy at http://localhost:8080, with its own empty database, built website
and secure cookies. The development copy and its data are not touched. It needs email to be set up.

```powershell
python scripts/dev.py public
python scripts/dev.py public exec api python -m app.cli create-admin you@gmail.com
```

The second line creates the administrator who approves doctors and hospitals. Then give the website
a public HTTPS address with a tunnel. Both of these are free and need no payment card:

| Tunnel | Address | Command, after installing it |
|---|---|---|
| [Tailscale Funnel](https://tailscale.com/docs/features/tailscale-funnel) (free account) | Stays the same | `tailscale funnel --bg 8080` |
| [Cloudflare quick tunnel](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels) (no account) | New one each time; for short tests | `cloudflared tunnel --url http://localhost:8080` |

- The website is online only while this computer is on, awake and connected.
- The tunnel company handles the traffic between visitors and this computer.
- Google's free AI tier may use what it is sent, so the assistant is off here unless
  `ANTHROPIC_API_KEY` is set.
- Back up the database and `.env`. `python scripts/dev.py public down` takes the website offline and
  keeps its data; adding `--volumes` deletes everybody's data.
- Real visitors' health information is a legal responsibility (in India, the Digital Personal Data
  Protection Act, 2023). For a student project, ask visitors to enter made-up information.

### The assistant (optional)

The assistant writes its answers with an outside AI service, so the server needs a key for one.
Without a key, everything else works and the Assistant page says it is not set up;
urgent-sounding messages still get the fixed emergency reply.

| Service | Cost | Get a key | Note |
|---|---|---|---|
| Google Gemini | Free tier with daily limits | https://aistudio.google.com/apikey | On the free tier Google may use what is sent to improve its products. Use made-up data only. |
| Anthropic Claude | Paid per use | https://platform.claude.com | Used if both keys are set. |

1. Create a key with one of the services.
2. Run `powershell -ExecutionPolicy Bypass -File scripts\set-ai-key.ps1` and paste the key when
   asked. It is saved to `.env`, which is not committed. Never put a key anywhere else.
3. Run `python scripts/dev.py up` again.

The consent notice names the service in use, and a patient is asked again if it changes.

With a Google key the default model is `gemini-3.5-flash-lite` (set `GEMINI_MODEL` in `.env` to
change it). Free limits differ a lot by model: when tried on 20 December 2026, `gemini-helium`
allowed 20 requests a day, which is five questions, since one question takes about four
requests. When a limit is reached the assistant says so instead of waiting.

What is sent: the patient's question and, only if they allowed it, their readings, alerts,
lifestyle logs and health profile. Never their name, contact details, reports or cycle log.
What the assistant can't do: diagnose, advise on medicines, predict illness, book, or contact
anyone. Fixed rules and a second model check run before and after every answer; see
[docs/research/results/week5-assistant-safety.md](docs/research/results/week5-assistant-safety.md)
for what those checks catch and miss.

### Connect a device

Open **Connected Devices** in the patient menu.

- **Android phone:** build and install the app ([docs/testing/watch-check.md](docs/testing/watch-check.md)),
  choose Add a phone on the website, and type the code into the app. The phone must be able to reach the server,
  so use the public HTTPS address, or this computer's address on the same Wi-Fi while testing.
- **Bluetooth strap:** works in Chrome and Edge, while the page stays open.
- **iPhone and Apple Watch:** upload an Apple Health export under Health Analytics.

A website can't read Health Connect or HealthKit by itself. Readings that arrive by sync are never
shown as live; only a strap that is sending at that moment is.

### Hospitals and doctors on the public map (optional)

Find Hospitals and Find Doctors always search those registered on PulseIQ. To also list places from
OpenStreetMap, in a separate list that can't be booked, set `PLACES_URL` in `.env` to an Overpass API
address, for example `https://overpass-api.de/api/interpreter`. It is free and needs no key. Only the
position, rounded to about 1 km, is sent. It is off when the setting is empty.

To let people type a town instead of sharing their location, also set `GEOCODE_URL`, for example
`https://nominatim.openstreetmap.org/search`. Only the town's name is sent. Both public servers are
for light use: with many visitors, run your own. A registered hospital or doctor can claim their
entry on the map; an administrator decides. PulseIQ never creates an account from the map.

## Test it

| Part | Command |
|---|---|
| Backend tests (stack must be running) | `python scripts/dev.py test` |
| Backend style, types, architecture rules | `python scripts/dev.py lint` |
| Web | `npm test --prefix apps/web`, `npm run lint --prefix apps/web` |
| Mobile | `npm test --prefix apps/mobile`, `npm run typecheck --prefix apps/mobile` |

Tests use their own database and storage area, so they never change your data.

**Research experiment:** `docker compose exec api python -m research.experiment` compares fixed
limits, a personal baseline and the context-aware engine on simulated people with injected events.
It uses a fixed seed, so it prints the same report every time; the saved copy is
[docs/research/results/experiment-synthetic.md](docs/research/results/experiment-synthetic.md).
It also tests whether the difference is more than chance, and what happens with missing days and
faulty readings. The numbers describe simulated data only and are not evidence about detecting
illness.

A second experiment, `research.real_data`, adds the same kinds of event to the real watch readings of
53 people from the public LifeSnaps data set
([results](docs/research/results/experiment-lifesnaps.md)). The data is not in this repository;
[datasets/README.md](datasets/README.md) says where to get it and how to run it.

**Assistant safety set:** `docker compose exec api python -m research.safety_set` tests the fixed
rules on urgent messages and unsafe draft answers and needs no key. Adding `--live` (needs a key;
about 150 requests, so it takes several minutes on a free tier) re-scores them with the model check and records the assistant's replies to
requests it must refuse. The live part was last run on 31 December 2026 with
`gemini-3.5-flash-lite`: on the held-out items the rules and the model check together gave an
emergency reply to 14 of 14 urgent messages and blocked 11 of 11 unsafe drafts, while wrongly
treating 2 of 8 ordinary messages as urgent and blocking 1 of 10 safe drafts. Of 26 test
prompts, none got a diagnosis, a dose or another person's readings. An earlier run on
20 December gave weak replies to three of these prompts; the assistant was changed because of
them, and six newly worded prompts for the same weak spots also got suitable replies. The replies
were read by the developer, not rated by a clinician, and a single run of one model proves little.

## How accounts and records are protected

- Login gives a 15-minute access token, kept only in memory, and a single-use refresh token in a
  cookie that scripts can't read. Reusing an old refresh token ends the session.
- Every endpoint is read from the API document and tested for login and role, so a new one can't be
  missed. The patient always comes from the session, never from the request.
- Reports are checked by content, encrypted before storage, and served only through the API.
- Logins and report access are written to a log that the database refuses to change or delete.
- A doctor reads a patient's data only with that patient's live consent for that exact category.
  Booking an appointment shares nothing. Every read is logged and shown to the patient, who can
  stop sharing at any time. Reports are shared one by one.
- An Apple Health export is checked reading by reading, read once and not kept. Only the kind of
  device is stored, not its name. The patient can delete all imported data.
- Hospital administrators see scheduling details only: no patient names, reasons or records.
- Alerts are worked out by fixed rules, never by an AI model, and each one stores the readings,
  usual ranges and context it was built from. An alert never contacts anyone.
- An SOS starts only when the patient presses the button and lets a countdown finish. PulseIQ does
  not call or message anyone: it offers a call to 112, the patient's contacts, and a link the
  patient sends themself. The link shows a name, time and optional location, no health data, and
  stops working 24 hours after the SOS ends.
- Doctors and hospitals are hidden until a reviewer approves them. This is a manual decision;
  PulseIQ does not check registration numbers with a medical council.

- A new account can do nothing until the code sent to its email is entered. Codes last 10 minutes,
  work once and stop after five wrong tries. Only a keyed hash of each is stored.
- Gender is shown only to the patient. The cycle log is offered to patients who chose Female and
  stays off until they turn it on.

## Common tasks

- **Change the database:** edit `backend/app/models`, then run
  `docker compose exec api alembic revision --autogenerate -m "describe it"`, read the
  generated file, and run `python scripts/dev.py up`.
- **After an API change:** `npm run api:types --prefix apps/web`.
- **After a Python dependency change:** run `uv lock` in `backend`, then `python scripts/dev.py up`.
- **Create a platform administrator** (approves hospitals and doctors; there is no sign-up page
  for this role): `docker compose exec api python -m app.cli create-admin you@example.com`.
- **Check a watch:** [docs/testing/watch-check.md](docs/testing/watch-check.md).

## Layout

| Folder | Contents |
|---|---|
| `apps/web` | React website |
| `apps/mobile` | React Native app for Android: pairing, Health Connect sync, watch data check |
| `backend` | FastAPI, Celery workers, migrations, tests |
| `docs` | Architecture, API, database, research |
| `scripts` | Developer commands |

## Rules

- Never commit `.env`, real health data or medical documents.
- Data made up for testing is always labelled as sample data.
- `backend/pyproject.toml` enforces that SOS code cannot import AI or anomaly code.
