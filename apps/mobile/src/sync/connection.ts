/** The link between this phone and one PulseIQ account, and the requests made with it. */

import * as SecureStore from "expo-secure-store";

import { serverAddress } from "./address.ts";

const KEY = "pulseiq.connection";

export type Connection = {
  server: string;
  token: string;
  label: string;
  /** ISO time of the last complete sync. */
  lastSync?: string;
  /** Lets Health Connect say which records were deleted since the last sync. */
  changes?: { token: string; types: string[] };
};

export class Disconnected extends Error {
  constructor() {
    super("This phone was disconnected in PulseIQ. Get a new code to connect it again.");
  }
}

export async function load(): Promise<Connection | undefined> {
  const saved = await SecureStore.getItemAsync(KEY);
  return saved ? (JSON.parse(saved) as Connection) : undefined;
}

export const save = (connection: Connection) => SecureStore.setItemAsync(KEY, JSON.stringify(connection));
export const forget = () => SecureStore.deleteItemAsync(KEY);

async function request(
  server: string,
  method: "GET" | "POST" | "PUT",
  path: string,
  options: { token?: string; body?: unknown } = {},
): Promise<unknown> {
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), 60_000);
  let response: Response;
  try {
    response = await fetch(`${server}/api/v1/device${path}`, {
      method,
      signal: stop.signal,
      headers: {
        "Content-Type": "application/json",
        ...(options.token ? { Authorization: `Bearer ${options.token}` } : {}),
      },
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    throw new Error("PulseIQ can't be reached. Check the address and your internet connection.");
  } finally {
    clearTimeout(timer);
  }
  if (response.status === 401 && options.token) throw new Disconnected();
  const answer = (await response.json().catch(() => undefined)) as
    | { error?: { message?: string } }
    | undefined;
  if (!response.ok) throw new Error(answer?.error?.message ?? "PulseIQ couldn't do this. Try again later.");
  return answer;
}

export async function pair(address: string, code: string): Promise<Connection> {
  const server = serverAddress(address);
  const tidy = code.replace(/[\s-]/g, "").toUpperCase();
  if (!/^[A-Z0-9]{8}$/.test(tidy)) throw new Error("The code has 8 letters and numbers.");
  const answer = (await request(server, "POST", "/pair", { body: { code: tidy } })) as {
    token?: string;
    label?: string;
  };
  if (!answer?.token || !answer.label) throw new Error("This address doesn't answer like PulseIQ.");
  const connection = { server, token: answer.token, label: answer.label };
  await save(connection);
  return connection;
}

/** A request as the connected phone. Forgets the connection if PulseIQ no longer accepts it. */
export async function send(connection: Connection, method: "POST" | "PUT", path: string, body?: unknown) {
  try {
    return await request(connection.server, method, path, { token: connection.token, body });
  } catch (error) {
    if (error instanceof Disconnected) await forget();
    throw error;
  }
}
