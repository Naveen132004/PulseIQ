import { useEffect, useState } from "react";

import type { Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { useListening } from "./updates";

export type Live = Schemas["LiveOut"];
export type Reading = Schemas["LiveReading"];
export type Freshness = Reading["freshness"];

const PATH = "/patient/live";
/** Without the connection the page still asks this often. */
const ASK_AGAIN_MS = 60_000;
const STREAMING_FOR_MS = 45_000;

/** The newest readings. They are asked for again when the server says that something arrived. */
export function useLive() {
  return { query: useGet<Live>(PATH, true, ASK_AGAIN_MS), listening: useListening() };
}

/** The time, kept current so that ages and labels on the page don't go stale. */
export function useNow(everyMs: number) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), everyMs);
    return () => clearInterval(timer);
  }, [everyMs]);
  return now;
}

/**
 * How old a reading is, by the server's clock plus the time since its answer. A wrong clock on
 * this computer therefore can't make an old reading look new.
 */
export function ageOf(measuredAt: string, live: Live, answeredAt: number, now: number) {
  return Math.max(Date.parse(live.now) - Date.parse(measuredAt) + Math.max(now - answeredAt, 0), 0);
}

/** "streaming" ends by itself when readings stop, even if the server can't be reached. */
export function freshnessNow(reading: Reading, ageMs: number): Freshness {
  return reading.freshness === "streaming" && ageMs > STREAMING_FOR_MS
    ? "recent"
    : reading.freshness;
}

export function formatAge(ms: number): string {
  const minutes = Math.floor(ms / 60_000);
  const some = (n: number, unit: string) => `${n} ${unit}${n === 1 ? "" : "s"} ago`;
  if (minutes < 1) return "less than a minute ago";
  if (minutes < 60) return some(minutes, "minute");
  if (minutes < 48 * 60) return some(Math.floor(minutes / 60), "hour");
  return some(Math.floor(minutes / 1440), "day");
}
