import createClient from "openapi-fetch";

import type { paths } from "./schema";

/** Typed from the backend's OpenAPI document. Refresh with `npm run api:types`. */
export const api = createClient<paths>({
  baseUrl: import.meta.env.VITE_API_URL ?? "http://localhost:8000",
  // Resolved per call so tests can replace it.
  fetch: (request) => globalThis.fetch(request),
});
