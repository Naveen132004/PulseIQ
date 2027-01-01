import { useQueryClient, type QueryClient } from "@tanstack/react-query";
import { useEffect, useSyncExternalStore } from "react";

import { API_URL, sessionFetch, tokenForSocket } from "../../api/session";

const PATH = "/api/v1/patient/live";
const FIRST_WAIT_MS = 2_000;
const LONGEST_WAIT_MS = 60_000;
/** The server says "still here" more often than this, so silence means a dead connection. */
const SILENCE_MS = 45_000;
const LOGIN_ENDED = 4401;
const TRY_LATER = 4429;
/** What can change when readings arrive. */
const affected = ["live", "health", "insights", "intelligence", "devices", "alerts"].map(
  (path) => `/patient/${path}`,
);

let listening = false;
const watchers = new Set<() => void>();
function setListening(now: boolean) {
  if (listening === now) return;
  listening = now;
  watchers.forEach((tell) => tell());
}

/** Whether the page is being told about new readings as they arrive. */
export const useListening = () =>
  useSyncExternalStore(
    (tell) => {
      watchers.add(tell);
      return () => watchers.delete(tell);
    },
    () => listening,
  );

interface Message {
  type: string;
  /** Rises with every change, so a page knows whether it missed one while disconnected. */
  number?: number;
}
type Hear = (message: Message) => void;

/** One socket until it closes. Returns the code it closed with. */
async function overSocket(signal: AbortSignal, renew: boolean, hear: Hear): Promise<number> {
  const token = await tokenForSocket(renew);
  if (!token || signal.aborted) return LOGIN_ENDED;
  const base = API_URL || window.location.origin;
  const socket = new WebSocket(`${base.replace(/^http/, "ws")}${PATH}/socket`);
  return new Promise((resolve) => {
    let timer = setTimeout(() => socket.close(), SILENCE_MS);
    const close = () => socket.close();
    signal.addEventListener("abort", close);
    // The first message, not the address, carries the token: servers log addresses.
    socket.onopen = () => socket.send(token);
    socket.onmessage = (event: MessageEvent<string>) => {
      clearTimeout(timer);
      timer = setTimeout(close, SILENCE_MS);
      hear(JSON.parse(event.data) as Message);
    };
    socket.onclose = ({ code }) => {
      clearTimeout(timer);
      signal.removeEventListener("abort", close);
      resolve(code);
    };
  });
}

/** The same as server-sent events, for networks that block sockets. */
async function overStream(signal: AbortSignal, hear: Hear) {
  // EventSource can't send the login, so the stream is read with fetch.
  const response = await sessionFetch(
    new Request(`${API_URL}${PATH}/events`, { credentials: "include", signal }),
  );
  if (!response.ok || !response.body) return;
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let text = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    text += value;
    const messages = text.split("\n\n");
    text = messages.pop() ?? "";
    for (const message of messages) {
      const type = /^event: (\w+)/m.exec(message)?.[1];
      const number = /^id: (\d+)/m.exec(message)?.[1];
      if (type) hear({ type, number: number === undefined ? undefined : Number(number) });
    }
  }
}

async function keepListening(client: QueryClient, signal: AbortSignal) {
  const wait = (ms: number) =>
    new Promise<void>((resolve) => {
      const timer = setTimeout(resolve, ms);
      signal.addEventListener("abort", () => {
        clearTimeout(timer);
        resolve();
      });
    });
  let pause = FIRST_WAIT_MS;
  let renew = false;
  let known: number | undefined;
  while (!signal.aborted) {
    let heard = false;
    const hear: Hear = ({ type, number }) => {
      if (signal.aborted) return;
      heard = true;
      pause = FIRST_WAIT_MS;
      setListening(true);
      const isNews = number === undefined ? type === "changed" : number !== known;
      const isFirst = known === undefined && type !== "changed";
      if (number !== undefined) known = number;
      if (!isNews || isFirst) return;
      void client.invalidateQueries({
        predicate: ({ queryKey: [key] }) =>
          typeof key === "string" && affected.some((path) => key.startsWith(path)),
      });
    };
    let code = 0;
    try {
      code = await overSocket(signal, renew, hear);
      if (!heard && code !== LOGIN_ENDED && code !== TRY_LATER) await overStream(signal, hear);
    } catch {
      // Waits longer below, and the pages go on asking every minute.
    }
    if (signal.aborted) return;
    setListening(false);
    // An access token lasts minutes, so a refused one is normal. It is renewed once, at once.
    if (code === LOGIN_ENDED && !renew) {
      renew = true;
      continue;
    }
    renew = false;
    if (!heard) pause = Math.min(pause * 2, LONGEST_WAIT_MS);
    await wait(pause * (0.75 + Math.random() / 2)); // not every page at the same moment
  }
}

/** One connection for the whole signed-in area, so moving between pages doesn't drop it. */
export function useLiveUpdates(on: boolean) {
  const client = useQueryClient();
  useEffect(() => {
    if (!on) return;
    const stop = new AbortController();
    void keepListening(client, stop.signal);
    return () => {
      stop.abort();
      setListening(false);
    };
  }, [client, on]);
}
