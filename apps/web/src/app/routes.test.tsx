import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, expect, test, vi } from "vitest";

import { routes } from "./routes";

function open(path: string) {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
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
