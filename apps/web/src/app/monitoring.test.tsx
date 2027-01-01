import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { FakeSocket, loggedIn, open, serve, tidy } from "./testing";

afterEach(tidy);

const NOW = "2027-01-01T10:00:00Z";
const where = { source: "watch", origin: "com.sec.android.app.shealth", device: "My phone" };
const reading = (freshness: string, measuredAt: string, value = 72) => ({
  metric: "heart_rate",
  unit: "bpm",
  value,
  measured_at: measuredAt,
  received_at: measuredAt,
  freshness,
  where,
  baseline: null,
  position: null,
});
const live = (readings: object[]) => ({ now: NOW, readings, totals: [], night: null });
const emptyHistory = {
  metric: "heart_rate",
  unit: "bpm",
  since: "2027-01-01T04:00:00Z",
  until: NOW,
  points: [],
};
const livePage = (readings: () => object[]) => ({
  ...loggedIn,
  "GET /patient/live": () => Response.json(live(readings())),
  "GET /patient/live/history": () => Response.json(emptyHistory),
  "GET /patient/health/measurements": () => Response.json([]),
});

test("a synced reading is never called live, and says where it came from", async () => {
  serve(livePage(() => [reading("recent", "2027-01-01T09:30:00Z")]));
  open("/app/live");
  expect(await screen.findByText("Synced, not live")).toBeVisible();
  expect(
    screen.getByText(/Measured 30 minutes ago. Watch from Samsung Health through My phone/),
  ).toBeVisible();
  expect(screen.queryByText("Live")).toBeNull();
  // Kinds that nothing has sent are empty, not zero.
  expect(screen.getAllByText("No reading yet")).toHaveLength(4);
  expect(screen.getAllByText("No data yet")).toHaveLength(3);
});

test("a live reading stops being called live when the sensor goes quiet", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  serve(livePage(() => [reading("streaming", "2027-01-01T09:59:58Z")]));
  open("/app/live");
  expect(await screen.findByText("Live")).toBeVisible();
  // The server can't be asked any more, so the page has to notice by itself.
  vi.stubGlobal("fetch", () => Promise.reject(new TypeError("Failed to fetch")));
  await act(() => vi.advanceTimersByTimeAsync(50_000));
  expect(screen.queryByText("Live")).toBeNull();
  expect(screen.getByText("Synced, not live")).toBeVisible();
});

test("a socket tells the page about a new reading, once, and asks for nothing it knows", async () => {
  FakeSocket.opens = true;
  let value = 72;
  const calls = serve(livePage(() => [reading("recent", "2027-01-01T09:59:00Z", value)]));
  open("/app/live");
  expect(await screen.findByText("72")).toBeVisible();
  // The token is a message. In the address it could end up in a log.
  await waitFor(() => expect(FakeSocket.last?.sent).toEqual(["t"]));
  expect(FakeSocket.last?.url).not.toContain("t=");
  act(() => FakeSocket.last?.tell("ready", 4));
  expect(await screen.findByText("New readings appear here by themselves.")).toBeVisible();
  const asked = () => calls.filter((call) => call === "GET /patient/live").length;
  const before = asked();
  act(() => FakeSocket.last?.tell("still_here", 4));
  act(() => FakeSocket.last?.tell("changed", 4));
  expect(asked()).toBe(before);
  value = 91;
  act(() => FakeSocket.last?.tell("changed", 5));
  expect(await screen.findByText("91")).toBeVisible();
  expect(asked()).toBe(before + 1);
});

test("a refused login is renewed and the socket opened again at once", async () => {
  FakeSocket.opens = true;
  const calls = serve(livePage(() => []));
  open("/app/live");
  await waitFor(() => expect(FakeSocket.last?.sent).toEqual(["t"]));
  const first = FakeSocket.last;
  const renewals = calls.filter((call) => call === "POST /auth/refresh").length;
  act(() => first?.close(4401));
  await waitFor(() => expect(FakeSocket.last).not.toBe(first));
  expect(calls.filter((call) => call === "POST /auth/refresh")).toHaveLength(renewals + 1);
});

test("without a socket the page listens to the event stream instead", async () => {
  let value = 72;
  let tell: (text: string) => void = () => undefined;
  const events = new ReadableStream<Uint8Array>({
    start(controller) {
      tell = (text) => controller.enqueue(new TextEncoder().encode(text));
    },
  });
  serve({
    ...livePage(() => [reading("recent", "2027-01-01T09:59:00Z", value)]),
    "GET /patient/live/events": () => new Response(events),
  });
  open("/app/live");
  expect(await screen.findByText("72")).toBeVisible();
  act(() => tell("event: ready\ndata: {}\n\n"));
  expect(await screen.findByText("New readings appear here by themselves.")).toBeVisible();
  value = 91;
  // A message can arrive in pieces.
  act(() => tell("event: chan"));
  act(() => tell("ged\ndata: {}\n\n"));
  expect(await screen.findByText("91")).toBeVisible();
});

const device = {
  id: "d1",
  kind: "health_connect",
  label: "My phone",
  status: "waiting",
  permissions: [] as string[],
  background: false,
  created_at: NOW,
  connected_at: null as string | null,
  disconnected_at: null,
  last_sync_at: null as string | null,
  last_error: null as string | null,
  code_expires_at: "2027-01-01T10:15:00Z",
};

test("a phone gets a code to type in, and disconnecting asks first", async () => {
  const devices: (typeof device)[] = [];
  const calls = serve({
    ...loggedIn,
    "GET /patient/devices": () => Response.json(devices),
    "POST /patient/devices": () => {
      devices.push({ ...device });
      return Response.json({ device, code: "ABCD2345" }, { status: 201 });
    },
    "POST /patient/devices/d1/disconnect": () => {
      Object.assign(devices[0] ?? {}, { status: "disconnected" });
      return Response.json(devices[0]);
    },
  });
  open("/app/devices");
  expect(await screen.findByText(/No device is connected/)).toBeVisible();
  // What a website can't do is said, not hidden.
  expect(screen.getByText(/Only an iPhone app can read Apple Health/)).toBeVisible();
  expect(screen.getByText(/This browser can't use Bluetooth/)).toBeVisible();
  const name = screen.getByLabelText("Name for this phone");
  fireEvent.change(name, { target: { value: "My phone" } });
  fireEvent.submit(name);
  expect(await screen.findByText("ABCD2345")).toBeVisible();
  expect(screen.getByText("Waiting for its code")).toBeVisible();

  Object.assign(devices[0] ?? {}, {
    status: "connected",
    permissions: ["heart_rate", "sleep"],
    last_sync_at: NOW,
    last_error: "permission_missing",
  });
  fireEvent.submit(name); // any change loads the list again
  expect(await screen.findByText("heart rate, sleep")).toBeVisible();
  expect(screen.queryByText("ABCD2345")).toBeNull();
  expect(screen.getByRole("alert")).toHaveTextContent("isn't allowed to read anything");
  const mine = screen.getAllByRole("button", { name: "Disconnect My phone" })[0] as HTMLElement;
  fireEvent.click(mine);
  expect(calls).not.toContain("POST /patient/devices/d1/disconnect");
  fireEvent.click(screen.getByRole("button", { name: "Disconnect" }));
  await waitFor(() => expect(calls).toContain("POST /patient/devices/d1/disconnect"));
});

const overview = (readings: () => object[]) => ({
  ...livePage(readings),
  "GET /patient/devices": () => Response.json([]),
  "GET /patient/health/overview": () => Response.json([]),
  "GET /patient/alerts": () => Response.json([]),
  "GET /patient/appointments": () => Response.json([]),
  "GET /patient/reminders": () => Response.json([]),
  "GET /patient/medications": () => Response.json([]),
  "GET /directory/doctors": () => Response.json([]),
});

test("an overview without a device keeps every card, empty, and shows no made-up numbers", async () => {
  serve(overview(() => []));
  open("/app");
  expect(await screen.findByText("No device connected.")).toBeVisible();
  expect(screen.getByRole("link", { name: "Connect a device" })).toHaveAttribute(
    "href",
    "/app/devices",
  );
  for (const name of [
    "Heart rate",
    "Blood oxygen",
    "Blood pressure",
    "Sleep",
    "Steps",
    "Physical activity",
    "Calories burned",
    "Weight",
  ]) {
    const card = await screen.findByRole("button", {
      name: new RegExp(`^${name} ?No reading yet`),
    });
    expect(card).not.toHaveTextContent(/\d/);
  }
  expect(
    await screen.findByText(/No registered doctor has a free time at the moment./),
  ).toBeVisible();
});

test("a card shows how a reading arrived and compares it, and opens its chart", async () => {
  const points = [
    { day: "2026-12-31", value: 96, low: 95, high: 97, samples: 4, quality: "ok", by_hand: false },
    { day: "2027-01-01", value: 91, low: 90, high: 93, samples: 4, quality: "ok", by_hand: false },
  ].map((point) => ({ ...point, baseline: null, position: null }));
  const calls = serve({
    ...overview(() => [
      reading("recent", "2027-01-01T09:30:00Z"),
      {
        ...reading("recent", "2027-01-01T08:00:00Z", 91),
        metric: "spo2",
        unit: "%",
        where: { source: "watch", origin: null, device: null },
        baseline: { median: 97, low: 95, high: 99, days: 20 },
        position: "below",
      },
    ]),
    "GET /patient/health/trends/spo2": () => Response.json({ metric: "spo2", unit: "%", points }),
  });
  open("/app");
  expect(await screen.findByRole("button", { name: /^Heart rate.*bpm/ })).toHaveTextContent(
    "Synced, 30 minutes ago",
  );
  const card = screen.getByRole("button", { name: /^Blood oxygen.*%/ });
  expect(card).toHaveTextContent("Uploaded, 2 hours ago");
  expect(card).toHaveTextContent("Below your usual range");
  expect(screen.queryByText("Live")).toBeNull();
  fireEvent.click(card);
  expect(card).toHaveAttribute("aria-pressed", "true");
  expect(await screen.findByTestId("readout")).toHaveTextContent("91.0%");
  expect(calls).toContain("GET /patient/health/trends/spo2");
  fireEvent.click(screen.getByRole("button", { name: "Day" }));
  expect(await screen.findByText(/Nothing was measured in the last 24 hours/)).toBeVisible();
});

test("a reading's own page shows its source, its period and how far to trust it", async () => {
  const weight = { ...reading("recent", "2027-01-01T09:30:00Z", 70), metric: "weight", unit: "kg" };
  const day = {
    day: "2027-01-01",
    value: 70,
    low: 70,
    high: 70,
    samples: 1,
    quality: "ok",
    by_hand: true,
    baseline: null,
    position: null,
  };
  serve({
    ...livePage(() => [{ ...weight, where: { source: "manual", origin: null, device: null } }]),
    "GET /patient/health/overview": () =>
      Response.json([
        {
          metric: "weight",
          unit: "kg",
          first_day: day.day,
          last_day: day.day,
          days: 1,
          missing_days: 0,
          latest: day,
        },
      ]),
    "GET /patient/health/trends/weight": () =>
      Response.json({ metric: "weight", unit: "kg", points: [day] }),
  });
  open("/app/health/weight");
  expect(await screen.findByText("Entered by hand")).toBeVisible();
  expect((await screen.findByText("Average day")).parentElement).toHaveTextContent("70.0 kg");
  // One value a day has no shape within a day.
  expect(screen.queryByRole("button", { name: "Day" })).toBeNull();
  expect(screen.getByText("PulseIQ never raises an alert about weight.")).toBeVisible();
});

test("the method view gives counts as counts and calls the model a second opinion", async () => {
  serve({
    ...loggedIn,
    "GET /patient/intelligence": () =>
      Response.json({
        newest_day: "2026-12-31",
        standings: [],
        model: {
          status: "ready",
          day: "2026-12-31",
          days_learned: 40,
          days_needed: 21,
          score: 0.71,
          needed: 0.62,
          unusual: true,
          parts: [{ metric: "sleep", distance: 3, share: 0.6 }],
        },
        methods: [{ method: "context_aware", days_judged: 30, days_flagged: 2 }],
        events: [],
        engine_version: "rules-1",
        model_version: "forest-1",
      }),
  });
  open("/app/insights?view=method");
  expect(await screen.findByText("It finds this day unusual for you.")).toBeVisible();
  expect(screen.getByText(/This model never raises an alert/)).toBeVisible();
  expect(screen.getByText(/These are counts, not accuracy/)).toBeVisible();
  expect(screen.getByText("PulseIQ's rules").closest("tr")).toHaveTextContent("302");
});

const nothingEaten = {
  totals: {
    day: "2027-01-01",
    water_ml: 0,
    calories: 300,
    meals: 1,
    protein_g: 12,
    carbs_g: 0,
    fat_g: 0,
    activity_minutes: 0,
    sleep_minutes: 0,
  },
  water_goal_ml: null,
  goals: { protein_g: 60, limited_by_doctor: ["fluids"], suggestions: true },
  allergy_notes: ["“Peanut chikki” may contain peanut, which is on your allergy list."],
  entries: [],
};

test("food is shown beside the person's own goals, with their allergies", async () => {
  serve({
    ...loggedIn,
    "GET /patient/lifestyle": () => Response.json(nothingEaten),
    "GET /patient/wellness": () => Response.json(nothingEaten.goals),
    "GET /patient/wellness/suggestions": () =>
      Response.json({
        on: true,
        items: [{ kind: "food", title: "More protein", text: "Try dal.", because: "12 of 60 g" }],
        left_out: ["Water: you said your doctor gave you a limit. Follow that."],
      }),
  });
  open("/app/food");
  expect(await screen.findByText("of 60 g")).toBeVisible();
  expect(await screen.findByText(/may contain peanut/)).toBeVisible();
  expect(await screen.findByText("Why: 12 of 60 g")).toBeVisible();
  expect(screen.queryByText(/^Water: you said/)).toBeNull();
  expect(screen.getByLabelText("How much I drink")).toBeChecked();
});

test("no amount of water is suggested when a doctor limited it", async () => {
  serve({
    ...loggedIn,
    "GET /patient/lifestyle": () => Response.json(nothingEaten),
  });
  open("/app/water");
  expect(await screen.findByText(/No amount is shown, because/)).toBeVisible();
  expect(screen.queryByRole("progressbar")).toBeNull();
});

test("the menu has every page, in the agreed order", async () => {
  serve({
    ...loggedIn,
    "GET /patient/profile": () => Response.json({ full_name: "A", cycle_available: true }),
  });
  open("/app/food");
  await screen.findByRole("link", { name: "Women's Health" });
  const menu = screen.getByRole("navigation", { name: "Main" });
  expect(
    within(menu)
      .getAllByRole("link", { hidden: true })
      .map((link) => link.textContent),
  ).toEqual([
    "Overview",
    "Live Health Monitor",
    "Connected Devices",
    "Health Analytics",
    "PulseIQ Intelligence",
    "Health Alerts",
    "Health Profile",
    "Medical Records",
    "Medications",
    "Health Timeline",
    "Food and Nutrition",
    "Exercise and Activity",
    "Sleep Tracker",
    "Water Intake",
    "Women's Health",
    "Find Doctors",
    "Find Hospitals",
    "Appointments",
    "AI Health Assistant",
    "Emergency SOS",
    "Emergency Contacts",
    "Notifications",
    "Privacy and Sharing",
    "Settings",
  ]);
});

test("an insight shows the change, what it was compared with and how far to trust it", async () => {
  serve({
    ...loggedIn,
    "GET /patient/insights": () =>
      Response.json({
        day: "2026-12-31",
        level: "attention",
        summary: "One reading was outside your usual range.",
        changes: [
          {
            metric: "resting_heart_rate",
            unit: "bpm",
            value: 80,
            median: 60,
            low: 56,
            high: 64,
            direction: "above",
            days_in_a_row: 2,
            raises_alerts: true,
            reliability: { level: "limited", reasons: ["Only 8 earlier days to compare with"] },
          },
        ],
        steady: ["sleep"],
        learning: ["spo2"],
        context: [],
        background: [{ kind: "medication", text: "You take Sample tablet." }],
        steps: ["1 signal, lasting: attention"],
        week: [
          { metric: "steps", unit: "steps", this_week: 6000, earlier: 8000, percent: -25, days: 6 },
        ],
      }),
  });
  open("/app/insights");
  const change = (await screen.findByText("Resting heart rate above your usual range")).closest(
    "li",
  );
  expect(change).toHaveTextContent("56 bpm to 64 bpm, with 60 bpm in the middle");
  expect(change).toHaveTextContent("2 days in a row");
  expect(change).toHaveTextContent("Limited data. Only 8 earlier days to compare with");
  expect(screen.getByText("25% lower")).toBeVisible();
  expect(screen.getByText(/can't tell whether any of this is connected/)).toBeVisible();
  expect(screen.getByText(/not written by an AI model, and it is not a diagnosis/)).toBeVisible();
});

test("the timeline can be narrowed and continued", async () => {
  const asked: string[] = [];
  vi.stubGlobal("fetch", (request: Request) => {
    const url = new URL(request.url);
    const path = url.pathname.replace("/api/v1", "");
    if (path === "/auth/refresh") return Promise.resolve(Response.json({ access_token: "t" }));
    if (path === "/me") return Promise.resolve(loggedIn["GET /me"]());
    if (path !== "/patient/timeline") return Promise.resolve(Response.json({}, { status: 404 }));
    asked.push(url.search);
    const earlier = url.searchParams.has("before");
    const event = {
      kind: "report",
      day: earlier ? "2026-11-02" : "2026-12-20",
      at: null,
      title: earlier ? "Older report" : "Newer report",
      detail: null,
    };
    return Promise.resolve(
      Response.json({ events: [event], earlier: earlier ? null : "2026-12-20" }),
    );
  });
  open("/app/timeline");
  expect(await screen.findByText("Newer report")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Show earlier" }));
  expect(await screen.findByText("Older report")).toBeVisible();
  expect(screen.getByText("Newer report")).toBeVisible();
  expect(screen.getByText("That is everything.")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Reports" }));
  await waitFor(() => expect(asked).toContain("?count=40&kind=report"));
});
