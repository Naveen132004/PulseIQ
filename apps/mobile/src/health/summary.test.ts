import assert from "node:assert/strict";
import { test } from "node:test";

import { summarise } from "./summary.ts";

test("no readings gives an empty summary, not invented values", () => {
  assert.deepEqual(summarise([]), {
    readings: 0,
    days: 0,
    latest: undefined,
    sources: [],
    devices: [],
    medianDelayMinutes: undefined,
  });
});

test("counts days and sources, finds the latest reading and the median delay", () => {
  const at = (day: number, minute: number) => new Date(2026, 11, day, 12, minute).toISOString();
  const result = summarise([
    { measuredAt: at(2, 0), writtenAt: at(2, 10), source: "watch.app", device: "Watch" },
    { measuredAt: at(1, 0), writtenAt: at(1, 5), source: "watch.app" },
    { measuredAt: at(1, 30), writtenAt: at(1, 59), source: "phone.app" },
  ]);
  assert.equal(result.readings, 3);
  assert.equal(result.days, 2);
  assert.equal(result.latest, at(2, 0));
  assert.deepEqual(result.sources, ["phone.app", "watch.app"]);
  assert.deepEqual(result.devices, ["Watch"]);
  assert.equal(result.medianDelayMinutes, 10);
});
