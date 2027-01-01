/**
 * The access token lives only in memory, so it is never left behind in browser storage. The
 * refresh token is an httpOnly cookie that JavaScript can't read.
 */
export const API_URL: string = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

let accessToken: string | null = null;
let refreshing: Promise<boolean> | null = null;
let onEnded: () => void = () => undefined;

export function setAccessToken(token: string | null) {
  accessToken = token;
}

/** Called when the server says the session is over, for example after logging out elsewhere. */
export function onSessionEnded(listener: () => void) {
  onEnded = listener;
}

async function requestNewToken(): Promise<boolean> {
  const response = await globalThis.fetch(
    new Request(`${API_URL}/api/v1/auth/refresh`, { method: "POST", credentials: "include" }),
  );
  if (response.status === 401) return false;
  if (!response.ok) throw new Error(`Session refresh failed: ${response.status}`);
  accessToken = ((await response.json()) as { access_token: string }).access_token;
  return true;
}

/** Parallel requests share one refresh. */
function refresh(): Promise<boolean> {
  refreshing ??= requestNewToken().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

/** The token for something that isn't a request, such as a socket. Null when logged out. */
export async function tokenForSocket(renew: boolean): Promise<string | null> {
  if ((renew || !accessToken) && !(await refresh())) return null;
  return accessToken;
}

function sendWithToken(request: Request): Promise<Response> {
  if (accessToken) request.headers.set("Authorization", `Bearer ${accessToken}`);
  return globalThis.fetch(request);
}

/** Endpoints that need no login, so no session is looked up for them. */
const opensSession =
  /\/api\/v1\/(auth\/(login|register|password|email)|directory\/specializations|public\/)/;

/** fetch, plus the access token and one retry after renewing it. */
export async function sessionFetch(request: Request): Promise<Response> {
  if (!request.url.includes("/api/v1/") || opensSession.test(request.url)) {
    return globalThis.fetch(request);
  }
  const retry = request.clone();
  if (accessToken || (await refresh())) {
    const response = await sendWithToken(request);
    if (response.status !== 401) return response;
    if (await refresh()) return sendWithToken(retry);
  }
  accessToken = null;
  onEnded();
  return Response.json(
    { error: { code: "unauthenticated", message: "Your session has ended. Log in again." } },
    { status: 401 },
  );
}
