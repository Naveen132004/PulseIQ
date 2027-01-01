import assert from "node:assert/strict";
import { test } from "node:test";

import { batches, convert, withOffset, type HealthRecord, type SyncRecord } from "./records.ts";

const INDIA = { totalSeconds: 19_800 };
const metadata = { id: "r1", dataOrigin: "com.example.watch", device: { type: 1 } };
const base = { id: "r1", app: "com.example.watch", hardware: "watch" };
const moment = { metadata, time: "2026-12-31T20:00:00Z", zoneOffset: INDIA };
const span = {
  metadata,
  startTime: "2026-12-31T17:00:00Z",
  endTime: "2027-01-01T01:30:00Z",
  startZoneOffset: INDIA,
  endZoneOffset: INDIA,
};

test("a time keeps the clock of the place it was taken", () => {
  assert.equal(withOffset("2026-12-31T20:00:00Z", INDIA), "2027-01-01T01:30:00.000+05:30");
  assert.equal(withOffset("2026-12-31T20:00:00Z", { totalSeconds: -12_600 }), "2026-12-31T16:30:00.000-03:30");
  assert.equal(Date.parse(withOffset("2026-12-31T20:00:00Z")), Date.parse("2026-12-31T20:00:00Z"));
});

test("single readings", () => {
  const at = "2027-01-01T01:30:00.000+05:30";
  assert.deepEqual(convert("OxygenSaturation", { ...moment, percentage: 97 }), [{ ...base, type: "spo2", at, value: 97 }]);
  assert.deepEqual(convert("RestingHeartRate", { ...moment, beatsPerMinute: 60 }), [
    { ...base, type: "resting_heart_rate", at, value: 60 },
  ]);
  assert.deepEqual(convert("Weight", { ...moment, weight: { inKilograms: 70.5 } }), [
    { ...base, type: "weight", at, value: 70.5 },
  ]);
  assert.deepEqual(convert("Weight", moment), []);
  const pressure = { systolic: { inMillimetersOfMercury: 120 }, diastolic: { inMillimetersOfMercury: 80 } };
  assert.deepEqual(convert("BloodPressure", { ...moment, ...pressure }), [
    { ...base, type: "blood_pressure", at, systolic: 120, diastolic: 80 },
  ]);
});

test("totals and workouts keep their start and end", () => {
  const times = { start: "2026-12-31T22:30:00.000+05:30", end: "2027-01-01T07:00:00.000+05:30" };
  assert.deepEqual(convert("Steps", { ...span, count: 900 }), [{ ...base, type: "steps", ...times, value: 900 }]);
  assert.deepEqual(convert("TotalCaloriesBurned", { ...span, energy: { inKilocalories: 300 } }), [
    { ...base, type: "total_energy", ...times, value: 300 },
  ]);
  assert.deepEqual(convert("ExerciseSession", span), [{ ...base, type: "exercise", ...times }]);
});

test("sleep stages use the names the server knows", () => {
  const stages = [2, 4, 5, 6, 1, 7].map((stage) => ({ startTime: span.startTime, endTime: span.endTime, stage }));
  const [night] = convert("SleepSession", { ...span, stages });
  assert.ok(night?.type === "sleep");
  assert.deepEqual(
    night.stages.map((part) => part.stage),
    ["asleep", "light", "deep", "rem", "awake", "awake"],
  );
});

test("a very long heart-rate record is split and nothing is lost", () => {
  const samples = Array.from({ length: 10_001 }, () => ({ time: span.startTime, beatsPerMinute: 70 }));
  const parts = convert("HeartRate", { ...span, samples });
  assert.deepEqual(
    parts.map((part) => [part.id, part.type === "heart_rate" && part.samples.length]),
    [["r1", 10_000], ["r1:10000", 1]],
  );
  assert.deepEqual(convert("HeartRate", { ...span, samples: [] }), []);
});

test("incomplete records are left out", () => {
  const incomplete: HealthRecord[] = [{ ...moment, metadata: {} }, { metadata }, { ...moment }];
  for (const record of incomplete) assert.deepEqual(convert("OxygenSaturation", record), []);
  assert.deepEqual(convert("Steps", { metadata, count: 4 }), []);
});

test("batches stay small in records and in readings", () => {
  const one = { ...base, type: "exercise", start: "", end: "" } as SyncRecord;
  assert.deepEqual(batches(Array.from({ length: 1_200 }, () => one)).map((b) => b.length), [500, 500, 200]);
  const samples = Array.from({ length: 3_000 }, () => ({ at: "", value: 1 }));
  const long = { ...base, type: "heart_rate", samples } as SyncRecord;
  assert.deepEqual(batches([long, long, one]).map((b) => b.length), [1, 2]);
  assert.deepEqual(batches([]), []);
});
