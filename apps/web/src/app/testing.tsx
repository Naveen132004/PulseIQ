import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { vi } from "vitest";

import { setAccessToken } from "../api/session";
import { connectSession } from "../features/auth/session";
import { routes } from "./routes";

export function open(path: string, client = new QueryClient()) {
  vi.stubGlobal("WebSocket", FakeSocket);
  connectSession(client);
  return render(
    <QueryClientProvider client={client}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />
    </QueryClientProvider>,
  );
}

/** After each test. */
export function tidy() {
  cleanup();
  setAccessToken(null);
  vi.unstubAllGlobals();
  vi.useRealTimers();
  FakeSocket.opens = false;
  FakeSocket.last = undefined;
}

/** Stands in for the browser's socket. It closes at once unless a test holds it open. */
export class FakeSocket {
  static last: FakeSocket | undefined;
  static opens = false;
  readonly url: string;
  readonly sent: string[] = [];
  onopen?: () => void;
  onmessage?: (event: { data: string }) => void;
  onclose?: (event: { code: number }) => void;
  constructor(url: string) {
    this.url = url;
    FakeSocket.last = this;
    queueMicrotask(() => (FakeSocket.opens ? this.onopen?.() : this.onclose?.({ code: 1006 })));
  }
  send(text: string) {
    this.sent.push(text);
  }
  close(code = 1005) {
    this.onclose?.({ code });
  }
  tell(type: string, number: number) {
    this.onmessage?.({ data: JSON.stringify({ type, number }) });
  }
}

export const user = {
  id: "1",
  email: "a@example.com",
  role: "patient",
  is_sample: false,
  email_verified: true,
  signup_pending: false,
};

/** A small fake server: "METHOD /path" to a response. */
export function serve(handlers: Record<string, () => Response>) {
  const calls: string[] = [];
  vi.stubGlobal("fetch", (request: Request) => {
    const key = `${request.method} ${new URL(request.url).pathname.replace("/api/v1", "")}`;
    calls.push(key);
    return Promise.resolve(handlers[key]?.() ?? Response.json({}, { status: 404 }));
  });
  return calls;
}

export const problem = (status: number, message: string, details: object[] = []) =>
  Response.json({ error: { code: "x", message, details } }, { status });

export const loggedOut = { "POST /auth/refresh": () => problem(401, "ended") };
export const loggedIn = {
  "POST /auth/refresh": () => Response.json({ access_token: "t" }),
  "GET /me": () => Response.json(user),
};
