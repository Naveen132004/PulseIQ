import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, expect, test, vi } from "vitest";

import { setAccessToken } from "../api/session";
import { connectSession } from "../features/auth/session";
import { routes } from "./routes";

function open(path: string, client = new QueryClient()) {
  connectSession(client);
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  setAccessToken(null);
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

test("every page offers the 112 call link", async () => {
  open("/");
  expect(await screen.findByRole("link", { name: "112" })).toHaveAttribute("href", "tel:112");
});

test("unknown addresses show a not-found page", async () => {
  open("/missing");
  expect(await screen.findByRole("heading", { name: "Page not found" })).toBeVisible();
});

test("status names the failing service when the API answers 503", async () => {
  const body = { status: "degraded", checks: { database: true, redis: false } };
  vi.stubGlobal("fetch", () => Promise.resolve(Response.json(body, { status: 503 })));
  open("/status");
  expect((await screen.findByText("Background queue")).parentElement).toHaveTextContent(
    "Unavailable",
  );
  expect(screen.getByText("Database").parentElement).toHaveTextContent("Working");
});

test("status explains what to do when the server is off", async () => {
  vi.stubGlobal("fetch", () => Promise.reject(new TypeError("Failed to fetch")));
  open("/status");
  expect(await screen.findByRole("alert")).toHaveTextContent("can't be reached");
});

const user = {
  id: "1",
  email: "a@example.com",
  role: "patient",
  is_sample: false,
  email_verified: true,
  signup_pending: false,
};

/** A small fake server: "METHOD /path" to a response. */
function serve(handlers: Record<string, () => Response>) {
  const calls: string[] = [];
  vi.stubGlobal("fetch", (request: Request) => {
    const key = `${request.method} ${new URL(request.url).pathname.replace("/api/v1", "")}`;
    calls.push(key);
    return Promise.resolve(handlers[key]?.() ?? Response.json({}, { status: 404 }));
  });
  return calls;
}

const problem = (status: number, message: string, details: object[] = []) =>
  Response.json({ error: { code: "x", message, details } }, { status });

const loggedOut = { "POST /auth/refresh": () => problem(401, "ended") };
const loggedIn = {
  "POST /auth/refresh": () => Response.json({ access_token: "t" }),
  "GET /me": () => Response.json(user),
};

test("private pages send a logged-out visitor to the login page", async () => {
  serve(loggedOut);
  open("/app/records");
  expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
});

test("a failed login shows the server's reason", async () => {
  serve({
    ...loggedOut,
    "POST /auth/login": () => problem(401, "The email or password is incorrect."),
  });
  open("/login");
  await screen.findByLabelText("Email");
  fireEvent.submit(screen.getByRole("button", { name: "Log in" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("email or password is incorrect");
});

test("registration shows a message beside the field that is wrong", async () => {
  serve({
    ...loggedOut,
    "POST /auth/register/patient": () =>
      problem(422, "Some fields are invalid.", [{ field: "body.password", message: "Too short" }]),
  });
  open("/register");
  const password = await screen.findByLabelText("Password");
  fireEvent.submit(password);
  await waitFor(() => expect(password).toHaveAccessibleDescription("Too short"));
  expect(password).toBeInvalid();
});

test("records can be listed, and deleting asks first", async () => {
  let deleted = false;
  const report = {
    id: "r1",
    title: "Blood test",
    category: "lab",
    report_date: "2026-11-02",
    description: null,
    filename: "blood.pdf",
    mime_type: "application/pdf",
    size_bytes: 2048,
    created_at: "2026-11-02T00:00:00Z",
  };
  const calls = serve({
    ...loggedIn,
    "GET /patient/records": () =>
      Response.json({ items: deleted ? [] : [report], next_cursor: null }),
    "DELETE /patient/records/r1": () => {
      deleted = true;
      return new Response(null, { status: 204 });
    },
  });
  open("/app/records");
  fireEvent.click(await screen.findByRole("button", { name: "Delete Blood test" }));
  expect(calls).not.toContain("DELETE /patient/records/r1");
  fireEvent.click(screen.getByRole("button", { name: "Delete" }));
  expect(await screen.findByText(/No reports yet/)).toBeVisible();
});

test("a server failure offers a retry instead of an empty list", async () => {
  serve({
    ...loggedIn,
    "GET /patient/records": () => problem(500, "Something went wrong."),
  });
  open("/app/records", new QueryClient({ defaultOptions: { queries: { retry: false } } }));
  expect(await screen.findByRole("button", { name: "Try again" })).toBeVisible();
  expect(screen.queryByText(/No reports yet/)).toBeNull();
});

test("an expired session in the middle of work returns to the login page", async () => {
  let expired = false;
  serve({
    "POST /auth/refresh": () =>
      expired ? problem(401, "ended") : Response.json({ access_token: "t" }),
    "GET /me": () => Response.json(user),
    "GET /patient/records": () => {
      expired = true;
      return problem(401, "ended");
    },
  });
  open("/app/records");
  expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
});

const doctorUser = { ...user, role: "doctor" };
const doctorProfile = {
  id: "d1",
  full_name: "Dr Sample",
  specialization: "Cardiology",
  registration_no: "TEST/1",
  council: "Sample Council",
  hospital_id: null,
  department_id: null,
  verification_status: "pending",
  is_active: true,
};

test("each kind of account is kept in its own area", async () => {
  serve({
    ...loggedIn,
    "GET /me": () => Response.json(doctorUser),
    "GET /doctor/profile": () => Response.json(doctorProfile),
  });
  open("/app/records");
  expect(await screen.findByText(/waiting for review/)).toBeVisible();
  expect(screen.queryByRole("heading", { name: "Medical records" })).toBeNull();
});

test("a doctor sees only shared sections and can ask for the rest", async () => {
  let asked = false;
  const calls = serve({
    ...loggedIn,
    "GET /me": () => Response.json(doctorUser),
    "GET /doctor/patients/p1": () =>
      Response.json({
        patient_id: "p1",
        full_name: "Test Patient",
        scopes: ["symptoms"],
        expires_at: "2027-01-10T00:00:00Z",
        pending_request: asked,
      }),
    "GET /doctor/patients/p1/symptoms": () =>
      Response.json([
        { id: "s1", name: "Cough", severity: 2, onset_at: "2026-12-01T08:00:00Z", notes: null },
      ]),
    "POST /doctor/patients/p1/consent-requests": () => {
      asked = true;
      return new Response(null, { status: 204 });
    },
  });
  open("/doctor/patients/p1");
  expect(await screen.findByText("Cough")).toBeVisible();
  expect(screen.getAllByText("Not shared.")).toHaveLength(5);
  expect(calls).not.toContain("GET /doctor/patients/p1/history");
  fireEvent.click(screen.getByRole("button", { name: /Ask the patient/ }));
  expect(await screen.findByRole("status")).toHaveTextContent("has not answered yet");
});

test("sharing needs a booked doctor and at least one choice", async () => {
  const sent: unknown[] = [];
  vi.stubGlobal("fetch", async (request: Request) => {
    const path = new URL(request.url).pathname.replace("/api/v1", "");
    const json = (body: unknown) => Response.json(body);
    if (path === "/auth/refresh") return json({ access_token: "t" });
    if (path === "/me") return json(user);
    if (path === "/patient/appointments") {
      return json([
        {
          id: "a1",
          starts_at: "2027-01-05T04:00:00Z",
          status: "accepted",
          reason: null,
          has_consultation: false,
          doctor_id: "d1",
          doctor_name: "Dr Sample",
          specialization: "Cardiology",
          hospital_name: null,
        },
      ]);
    }
    if (path === "/patient/consents" && request.method === "POST") {
      sent.push(await request.json());
      return new Response(null, { status: 204 });
    }
    if (path === "/patient/records") return json({ items: [], next_cursor: null });
    return json([]);
  });
  open("/app/sharing");
  const share = await screen.findByRole("button", { name: "Share" });
  expect(share).toBeDisabled();
  fireEvent.click(screen.getByLabelText("Symptoms"));
  fireEvent.click(share);
  await waitFor(() => expect(sent).toHaveLength(1));
  expect(sent[0]).toMatchObject({
    doctor_id: "d1",
    scopes: ["symptoms"],
    report_ids: [],
    days: 30,
  });
});

test("the doctor sign-up form lists specializations for a logged-out visitor", async () => {
  serve({ ...loggedOut, "GET /directory/specializations": () => Response.json(["Cardiology"]) });
  open("/register/doctor");
  expect(await screen.findByRole("option", { name: "Cardiology" })).toBeInTheDocument();
});

const point = (day: string, value: number, position: string | null) => ({
  day,
  value,
  low: value,
  high: value,
  samples: 1,
  quality: "ok",
  by_hand: false,
  baseline: position ? { median: 60, low: 56, high: 64, days_used: 10 } : null,
  position,
});

test("health data shows each day beside the usual range, with a table", async () => {
  const latest = point("2026-11-12", 90, "above");
  serve({
    ...loggedIn,
    "GET /patient/health/overview": () =>
      Response.json([
        {
          metric: "resting_heart_rate",
          unit: "bpm",
          first_day: "2026-11-01",
          last_day: "2026-11-12",
          days: 11,
          missing_days: 1,
          latest,
        },
      ]),
    "GET /patient/health/trends/resting_heart_rate": () =>
      Response.json({
        metric: "resting_heart_rate",
        unit: "bpm",
        points: [point("2026-11-01", 60, null), point("2026-11-11", 61, "within"), latest],
      }),
    "GET /patient/health/imports": () =>
      Response.json([
        {
          id: "i1",
          created_at: "2026-12-20T10:00:00Z",
          source: "apple_health",
          records_seen: 5,
          added: 5,
          duplicates: 0,
          unsupported: 0,
          rejected: {},
          first_at: "2026-11-05T06:30:00Z",
          last_at: "2026-11-12T06:30:00Z",
        },
      ]),
  });
  open("/app/health");
  expect(await screen.findByText(/covers 5 Nov 2026 to 12 Nov 2026/)).toBeVisible();
  const readout = await screen.findByTestId("readout");
  expect(readout).toHaveTextContent("12 Nov 2026: 90 bpm");
  expect(readout).toHaveTextContent("Above your usual range (56 bpm to 64 bpm)");
  expect(screen.getByText(/1 days between/)).toBeVisible();
  expect(screen.getByText(/not a medical normal range/)).toBeVisible();
  expect(screen.getAllByRole("row")).toHaveLength(4);
  expect(screen.getByText("Not enough earlier days to compare")).toBeInTheDocument();
});

test("a patient with no readings is pointed to the import", async () => {
  serve({
    ...loggedIn,
    "GET /patient/health/overview": () => Response.json([]),
    "GET /patient/health/imports": () => Response.json([]),
  });
  open("/app/health");
  expect(await screen.findByText(/No readings yet/)).toBeVisible();
  expect(screen.getByLabelText("Apple Health export")).toBeRequired();
  expect(screen.getByText(/not a live connection/)).toBeVisible();
});

test("water can be logged in one tap and counts towards the day", async () => {
  let water = 250;
  const calls = serve({
    ...loggedIn,
    "GET /patient/lifestyle": () =>
      Response.json({
        totals: {
          day: "2026-12-20",
          water_ml: water,
          calories: 0,
          meals: 0,
          activity_minutes: 0,
          sleep_minutes: 0,
        },
        water_goal_ml: 2000,
        entries: [],
      }),
    "GET /patient/lifestyle/week": () => Response.json([]),
    "POST /patient/lifestyle": () => {
      water += 500;
      return Response.json({}, { status: 201 });
    },
  });
  open("/app/lifestyle");
  expect(await screen.findByText("250 ml")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Add 500 ml" }));
  expect(await screen.findByText("750 ml")).toBeVisible();
  expect(calls).toContain("POST /patient/lifestyle");
  expect(screen.getByText(/not medical advice/)).toBeVisible();
});

const alert = {
  id: "a1",
  day: "2026-12-18",
  level: "attention",
  title: "Resting heart rate above your usual range",
  message: "Your resting heart rate was 80 bpm. This is not a diagnosis.",
  evidence: {
    signals: [
      {
        metric: "resting_heart_rate",
        value: 80,
        median: 60,
        low: 56,
        high: 64,
        days_in_a_row: 2,
        baseline_days: 20,
      },
    ],
    context: ["logged_symptoms"],
    steps: ["1 signal, lasting: attention"],
  },
  engine_version: "context-1",
  acknowledged_at: null as string | null,
  feedback: null as string | null,
};

test("an alert shows the readings behind it and can be marked as read", async () => {
  const shown = { ...alert };
  const calls = serve({
    ...loggedIn,
    "GET /patient/alerts": () => Response.json([shown]),
    "POST /patient/alerts/a1/acknowledge": () => {
      shown.acknowledged_at = "2026-12-20T10:00:00Z";
      shown.feedback = "expected";
      return Response.json(shown);
    },
  });
  open("/app/alerts");
  expect(await screen.findByRole("heading", { name: alert.title })).toBeVisible();
  const why = screen.getByText("Why am I seeing this?").parentElement;
  expect(why).toHaveTextContent("Your usual range was 56 bpm to 64 bpm");
  expect(why).toHaveTextContent("the 20 usable days before it");
  expect(why).toHaveTextContent("2 days in a row");
  expect(why).toHaveTextContent("You logged symptoms around this day.");
  expect(why).toHaveTextContent("no AI model was involved");
  fireEvent.click(screen.getByRole("button", { name: "I know why" }));
  expect(await screen.findByText(/You said this was expected/)).toBeVisible();
  expect(calls).toContain("POST /patient/alerts/a1/acknowledge");
});

/** Lets the five-second SOS countdown run out, one second at a time so the page redraws. */
async function countDown() {
  for (let second = 0; second < 6; second += 1) {
    await act(() => vi.advanceTimersByTimeAsync(1000));
  }
  vi.useRealTimers();
}

const sos = {
  id: "s1",
  status: "active",
  started_at: "2026-12-20T10:00:00Z",
  ended_at: null,
  has_location: false,
  token: "tok",
  acknowledged_by: [{ name: "Sample Friend", at: "2026-12-20T10:01:00Z" }],
};

test("SOS starts only after a countdown that can be cancelled", async () => {
  vi.stubGlobal("navigator", { ...navigator, geolocation: undefined });
  let started = false;
  const calls = serve({
    ...loggedIn,
    "GET /patient/sos": () => Response.json(started ? [sos] : []),
    "GET /patient/emergency-contacts": () => Response.json([]),
    "POST /patient/sos": () => {
      started = true;
      return Response.json(sos, { status: 201 });
    },
  });
  open("/app/sos");
  fireEvent.click(await screen.findByRole("button", { name: "Start SOS" }));
  expect(await screen.findByText(/Starting SOS in 5/)).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(await screen.findByRole("button", { name: "Start SOS" })).toBeVisible();
  expect(calls).not.toContain("POST /patient/sos");

  vi.useFakeTimers({ shouldAdvanceTime: true });
  fireEvent.click(screen.getByRole("button", { name: "Start SOS" }));
  await countDown();
  expect(await screen.findByRole("heading", { name: "SOS is active" })).toBeVisible();
  expect(screen.getByText(/has not called or messaged anyone/)).toBeVisible();
  expect(screen.getByRole("link", { name: "Call 112" })).toHaveAttribute("href", "tel:112");
  expect(screen.getByText(/\/sos\/tok$/)).toBeVisible();
  expect(screen.getByText("Sample Friend")).toBeVisible();
  expect(calls.filter((call) => call === "POST /patient/sos")).toHaveLength(1);
});

test("a failed SOS start says so and still offers 112", async () => {
  vi.stubGlobal("navigator", { ...navigator, geolocation: undefined });
  serve({
    ...loggedIn,
    "GET /patient/sos": () => Response.json([]),
    "POST /patient/sos": () => problem(503, "The service is busy. Try again."),
  });
  open("/app/sos");
  vi.useFakeTimers({ shouldAdvanceTime: true });
  fireEvent.click(await screen.findByRole("button", { name: "Start SOS" }));
  await countDown();
  expect(await screen.findByRole("alert")).toHaveTextContent("Try again");
  expect(screen.getByRole("button", { name: "Try again" })).toBeVisible();
  expect(screen.getByRole("link", { name: "call 112" })).toHaveAttribute("href", "tel:112");
});

test("a helper opens an SOS link without an account and can answer", async () => {
  const view = {
    patient_name: "Sample Patient",
    status: "active",
    started_at: "2026-12-20T10:00:00Z",
    ended_at: null,
    latitude: 13.08,
    longitude: 80.27,
    acknowledged_by: [] as { name: string; at: string }[],
  };
  const calls = serve({
    ...loggedOut,
    "GET /public/sos/tok": () => Response.json(view),
    "POST /public/sos/tok/acknowledge": () => {
      view.acknowledged_by = [{ name: "Sample Friend", at: "2026-12-20T10:01:00Z" }];
      return Response.json(view);
    },
  });
  open("/sos/tok");
  expect(await screen.findByRole("heading", { name: "Sample Patient needs help" })).toBeVisible();
  expect(screen.getByRole("link", { name: /Google Maps/ })).toHaveAttribute(
    "href",
    "https://www.google.com/maps?q=13.08,80.27",
  );
  fireEvent.change(screen.getByLabelText("Your name"), { target: { value: "Sample Friend" } });
  fireEvent.click(screen.getByRole("button", { name: "I've seen this" }));
  expect(await screen.findByText("Sample Friend")).toBeVisible();
  expect(calls).not.toContain("POST /auth/refresh");
});

test("an SOS link that is wrong or expired says so", async () => {
  serve({
    ...loggedOut,
    "GET /public/sos/bad": () => problem(404, "This link is not valid or has expired."),
  });
  open("/sos/bad");
  expect(await screen.findByRole("alert")).toHaveTextContent("not valid or has expired");
});

test("the assistant asks for agreement first and labels who wrote each reply", async () => {
  const state = {
    configured: true,
    provider: "google",
    consent: null as { use_health_data: boolean; accepted_at: string } | null,
    messages: [] as object[],
  };
  const reply = (
    id: string,
    role: string,
    kind: string,
    content: string,
    tools: string[] = [],
  ) => ({
    id,
    role,
    kind,
    content,
    tools_used: tools,
    created_at: "2026-12-20T10:00:00Z",
  });
  const calls = serve({
    ...loggedIn,
    "GET /patient/assistant": () => Response.json(state),
    "PUT /patient/assistant/consent": () => {
      state.consent = { use_health_data: true, accepted_at: "2026-12-20T10:00:00Z" };
      return Response.json(state);
    },
    "POST /patient/assistant/messages": () => {
      state.messages = [
        reply("1", "user", "question", "How is my heart rate?"),
        reply("2", "assistant", "answer", "It was 80 bpm on 19 December.", ["get_alerts"]),
        reply("3", "user", "question", "I have chest pain"),
        reply("4", "assistant", "urgent", "This may be an emergency. Call 112 now."),
      ];
      return Response.json([], { status: 201 });
    },
  });
  open("/app/assistant");
  expect(await screen.findByText(/outside PulseIQ \(Google's Gemini\)/)).toBeVisible();
  expect(screen.getByText(/Enter made-up information only/)).toBeVisible();
  expect(screen.queryByLabelText("Your question")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "I agree, turn the assistant on" }));

  fireEvent.change(await screen.findByLabelText("Your question"), {
    target: { value: "How is my heart rate?" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(await screen.findByText("It was 80 bpm on 19 December.")).toBeVisible();
  expect(screen.getByText(/Written by AI. It can be wrong.*It read: your alerts\./)).toBeVisible();
  expect(screen.getByText("Fixed safety message. Not written by AI.")).toBeVisible();
  expect(screen.getByRole("link", { name: "Call 112" })).toHaveAttribute("href", "tel:112");
  expect(screen.getByRole("link", { name: "Go to SOS" })).toHaveAttribute("href", "/app/sos");
  expect(calls).toContain("PUT /patient/assistant/consent");
});

test("the assistant says so when the server has no AI key", async () => {
  serve({
    ...loggedIn,
    "GET /patient/assistant": () =>
      Response.json({
        configured: false,
        provider: null,
        consent: { use_health_data: false, accepted_at: "2026-12-20T10:00:00Z" },
        messages: [],
      }),
  });
  open("/app/assistant");
  expect(await screen.findByText(/not set up on this server yet/)).toBeVisible();
});

test("on small screens the menu folds away and SOS stays in view", async () => {
  serve(loggedIn);
  open("/app/sos");
  const menu = await screen.findByRole("button", { name: "Menu" });
  expect(menu).toHaveAttribute("aria-expanded", "false");
  expect(screen.getByRole("link", { name: "Go to SOS" })).toHaveAttribute("href", "/app/sos");
  fireEvent.click(menu);
  expect(menu).toHaveAttribute("aria-expanded", "true");
  fireEvent.click(screen.getByRole("link", { name: "Settings" }));
  expect(menu).toHaveAttribute("aria-expanded", "false");
});

test("the cycle log is off until turned on and explains who can see it", async () => {
  const state = {
    enabled: false,
    enabled_at: null as string | null,
    logs: [] as object[],
    summary: null as object | null,
  };
  const calls = serve({
    ...loggedIn,
    "GET /patient/cycle": () => Response.json(state),
    "PUT /patient/cycle": () => {
      Object.assign(state, {
        enabled: true,
        enabled_at: "2026-12-20T10:00:00Z",
        logs: [{ day: "2026-12-18", flow: "medium", symptoms: ["cramps"], notes: null }],
        summary: {
          last_period_start: "2026-12-18",
          cycles_counted: 1,
          average_cycle_days: null,
          shortest_cycle_days: null,
          longest_cycle_days: null,
        },
      });
      return Response.json(state);
    },
  });
  open("/app/cycle");
  expect(await screen.findByText(/Doctors can't, even ones you share/)).toBeVisible();
  expect(screen.queryByText("Log a day")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Turn the cycle log on" }));
  expect(await screen.findByText("Log a day")).toBeVisible();
  expect(screen.getByText("Needs two full cycles")).toBeVisible();
  expect(screen.getByText(/does not predict periods or fertile days/)).toBeVisible();
  expect(screen.getByText(/Medium/, { selector: "div" })).toHaveTextContent("Cramps");
  expect(calls).toContain("PUT /patient/cycle");
});

const done = () => new Response(null, { status: 204 });

test("deleting an account needs the password and ends on a goodbye page", async () => {
  let tries = 0;
  const calls = serve({
    ...loggedIn,
    "GET /me/sessions": () => Response.json([]),
    "POST /me/delete": () => (tries++ ? done() : problem(403, "The password is incorrect.")),
  });
  open("/app/settings");
  fireEvent.click(await screen.findByRole("button", { name: "Delete my account" }));
  expect(calls).not.toContain("POST /me/delete");
  const password = screen.getByLabelText("Your password, to confirm");
  fireEvent.submit(password);
  expect(await screen.findByRole("alert")).toHaveTextContent("password is incorrect");
  fireEvent.submit(password);
  expect(await screen.findByRole("heading", { name: "Your account was deleted" })).toBeVisible();
});

test("a forgotten password is changed with the emailed code", async () => {
  const sent: unknown[] = [];
  vi.stubGlobal("fetch", async (request: Request) => {
    if (request.url.includes("/auth/refresh")) return problem(401, "ended");
    sent.push(await request.json());
    return done();
  });
  open("/login");
  fireEvent.click(await screen.findByRole("link", { name: "Forgot your password?" }));
  const email = await screen.findByLabelText("Email");
  fireEvent.change(email, { target: { value: "a@example.com" } });
  fireEvent.submit(email);
  // The same words whether or not the address has an account.
  expect(await screen.findByRole("status")).toHaveTextContent("If a@example.com has a PulseIQ");
  fireEvent.change(screen.getByLabelText("6-digit code"), { target: { value: "012 345" } });
  fireEvent.change(screen.getByLabelText("New password"), {
    target: { value: "four random words here" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save the new password" }));
  expect(await screen.findByText(/password was changed/)).toBeVisible();
  expect(sent).toEqual([
    { email: "a@example.com" },
    { email: "a@example.com", code: "012345", password: "four random words here" },
  ]);
});

test("a new account sees only the code page until its email is confirmed", async () => {
  let pending = true;
  const calls = serve({
    ...loggedIn,
    "GET /me": () => Response.json({ ...user, signup_pending: pending, email_verified: !pending }),
    "POST /me/email/verify": () => {
      pending = false;
      return done();
    },
  });
  open("/app/sos");
  expect(await screen.findByRole("heading", { name: "Check your email" })).toBeVisible();
  expect(screen.queryByRole("link", { name: "Records" })).toBeNull();
  expect(screen.getByRole("button", { name: /Send a new code in/ })).toBeDisabled();
  expect(calls).not.toContain("GET /patient/sos");
  // The sixth digit sends it, without pressing the button.
  fireEvent.change(screen.getByLabelText("6-digit code"), { target: { value: "123456" } });
  expect(await screen.findByRole("heading", { name: "SOS" })).toBeVisible();
});

test("the chosen kind of account and gender are sent", async () => {
  const sent: Record<string, unknown>[] = [];
  vi.stubGlobal("fetch", async (request: Request) => {
    if (request.url.includes("/auth/refresh")) return problem(401, "ended");
    sent.push((await request.json()) as Record<string, unknown>);
    return problem(409, "This is a doctor account. Choose Doctor above.");
  });
  open("/login");
  fireEvent.click(await screen.findByRole("radio", { name: "Hospital" }));
  fireEvent.submit(screen.getByLabelText("Email"));
  expect(await screen.findByRole("alert")).toHaveTextContent("Choose Doctor above");
  fireEvent.click(screen.getByRole("link", { name: "Create an account" }));
  fireEvent.click(await screen.findByRole("radio", { name: "Female" }));
  fireEvent.submit(screen.getByLabelText("Email"));
  await waitFor(() => expect(sent).toHaveLength(2));
  expect(sent[0]).toMatchObject({ role: "hospital_admin" });
  expect(sent[1]).toMatchObject({ gender: "female" });
  // The other kinds are one tap away, and don't ask for a gender.
  fireEvent.click(screen.getByRole("link", { name: "Hospital" }));
  expect(await screen.findByRole("heading", { name: "Register a hospital" })).toBeVisible();
  expect(screen.queryByRole("radio")).toBeNull();
});

test.each([true, false])("the cycle log is in the menu only when offered: %s", async (offered) => {
  serve({
    ...loggedIn,
    "GET /patient/profile": () => Response.json({ full_name: "A", cycle_available: offered }),
    "GET /patient/cycle": () => Response.json({ enabled: false, logs: [], summary: null }),
  });
  open("/app/cycle");
  if (offered) {
    expect(await screen.findByRole("link", { name: "Cycle log" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Turn the cycle log on" })).toBeVisible();
  } else {
    expect(await screen.findByText(/offered when your gender is Female/)).toBeVisible();
    expect(screen.queryByRole("link", { name: "Cycle log" })).toBeNull();
  }
});

test("logging out returns to the login page", async () => {
  serve({
    ...loggedIn,
    "GET /me/sessions": () => Response.json([]),
    "POST /auth/logout": done,
    "POST /auth/logout-all": done,
  });
  open("/app/settings");
  fireEvent.click(await screen.findByRole("button", { name: "Log out everywhere" }));
  expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
});

test("unread messages are counted in the menu and can be marked as read", async () => {
  let read = false;
  const message = {
    id: "n1",
    kind: "alert",
    text: "Something unusual",
    created_at: "2026-12-31T10:00:00Z",
  };
  serve({
    ...loggedIn,
    "GET /me/notifications": () =>
      Response.json({
        unread: read ? 0 : 1,
        items: [{ ...message, read_at: read ? "2026-12-31T11:00:00Z" : null }],
      }),
    "GET /patient/reminders": () => Response.json([]),
    "POST /me/notifications/n1/read": () => {
      read = true;
      return done();
    },
  });
  open("/app/notifications");
  expect(await screen.findByText("Something unusual")).toBeVisible();
  expect(screen.getByRole("link", { name: "Notifications 1 unread" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Open alerts" })).toHaveAttribute("href", "/app/alerts");
  fireEvent.click(screen.getByRole("button", { name: "Mark as read" }));
  expect(await screen.findByRole("link", { name: "Notifications" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Mark all as read" })).toBeNull();
});

/** Like serve, but also keeps what was sent. */
function record(handlers: Record<string, () => Response>) {
  const sent: unknown[] = [];
  const all = { ...loggedIn, ...handlers };
  vi.stubGlobal("fetch", async (request: Request) => {
    const key = `${request.method} ${new URL(request.url).pathname.replace("/api/v1", "")}`;
    if (request.method === "POST" && !key.includes("refresh")) sent.push(await request.json());
    return (all as typeof handlers)[key]?.() ?? Response.json({}, { status: 404 });
  });
  return sent;
}

test("a reminder is saved with its time and chosen days", async () => {
  const sent = record({
    "GET /me/notifications": () => Response.json({ unread: 0, items: [] }),
    "GET /patient/reminders": () => Response.json([]),
    "POST /patient/reminders": () => Response.json({}, { status: 201 }),
  });
  open("/app/notifications");
  fireEvent.click(await screen.findByRole("button", { name: "Add reminder" }));
  fireEvent.change(screen.getByLabelText("Remind me to"), { target: { value: "Walk" } });
  fireEvent.click(screen.getByLabelText("Sat"));
  fireEvent.click(screen.getByLabelText("Sun"));
  fireEvent.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() =>
    expect(sent).toEqual([{ label: "Walk", at_time: "09:00", days: [0, 1, 2, 3, 4] }]),
  );
  expect(await screen.findByRole("button", { name: "Add reminder" })).toBeVisible();
});

test("sleep typed in hours and minutes is sent as minutes", async () => {
  const sent = record({
    "GET /patient/health/overview": () => Response.json([]),
    "GET /patient/health/imports": () => Response.json([]),
    "GET /patient/health/readings": () => Response.json([]),
    "POST /patient/health/readings": () => Response.json({}, { status: 201 }),
  });
  open("/app/health");
  fireEvent.change(await screen.findByLabelText("What you measured"), {
    target: { value: "sleep" },
  });
  fireEvent.change(screen.getByLabelText("Hours asleep"), { target: { value: "7" } });
  fireEvent.change(screen.getByLabelText("Minutes"), { target: { value: "30" } });
  fireEvent.change(screen.getByLabelText("Day you woke up"), { target: { value: "2026-12-01" } });
  fireEvent.click(screen.getByRole("button", { name: "Save reading" }));
  expect(await screen.findByText("Reading saved.")).toBeVisible();
  expect(sent).toEqual([{ metric: "sleep", value: 450, day: "2026-12-01" }]);
});
