import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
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

const user = { id: "1", email: "a@example.com", role: "patient", is_sample: false };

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
  serve({ ...loggedIn, "GET /patient/records": () => problem(500, "Something went wrong.") });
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
