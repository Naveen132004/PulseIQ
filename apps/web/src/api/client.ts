import createClient from "openapi-fetch";

import type { components, paths } from "./schema";
import { API_URL, sessionFetch } from "./session";

export type Schemas = components["schemas"];

/** Typed from the backend's OpenAPI document. Refresh with `npm run api:types`. */
export const api = createClient<paths>({
  baseUrl: API_URL,
  credentials: "include",
  fetch: sessionFetch,
});

interface ErrorBody {
  error?: {
    message?: string;
    details?: { field: string; message: string }[] | null;
  };
}

export class ApiError extends Error {
  readonly status: number;
  /** Messages by form field name. */
  readonly fields: Record<string, string>;

  constructor(status: number, body: unknown) {
    const error = (body as ErrorBody | undefined)?.error;
    const details = error?.details ?? [];
    // "body" alone means a rule about the whole form, such as dates in the wrong order.
    const general = details.find((d) => d.field === "body");
    super(general?.message ?? error?.message ?? "Something went wrong. Try again.");
    this.status = status;
    this.fields = Object.fromEntries(
      details.map((d) => [d.field.replace(/^body\./, ""), d.message]),
    );
  }
}

/** Returns the data or throws an ApiError. */
export async function unwrap<T>(
  call: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await call;
  if (!response.ok) throw new ApiError(response.status, error);
  return data as T;
}

/** For uploads, downloads and the configurable lists, where the path isn't a fixed string. */
export async function send(method: string, path: string, body?: object): Promise<Response> {
  const isForm = body instanceof FormData;
  const response = await sessionFetch(
    new Request(`${API_URL}/api/v1${path}`, {
      method,
      credentials: "include",
      headers: body && !isForm ? { "Content-Type": "application/json" } : {},
      body: isForm ? body : body && JSON.stringify(body),
    }),
  );
  if (!response.ok) {
    throw new ApiError(response.status, await response.json().catch(() => undefined));
  }
  return response;
}

export async function download(path: string, filename: string) {
  const response = await send("GET", path);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

export function messageFor(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "The PulseIQ server can't be reached. Check your connection and try again.";
}
