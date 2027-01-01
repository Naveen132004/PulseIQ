/** Turns Health Connect records into what PulseIQ's server accepts. Pure, so it can be tested. */

import type { DataType } from "../health/healthConnect.ts";

export type Hardware = "watch" | "phone" | "other";
export type Stage = "awake" | "light" | "deep" | "rem" | "asleep" | "in_bed";
type Base = { id: string; app: string; hardware: Hardware };
export type SyncRecord = Base &
  (
    | { type: "heart_rate"; samples: { at: string; value: number }[] }
    | { type: "resting_heart_rate" | "respiratory_rate" | "spo2" | "weight"; at: string; value: number }
    | { type: "blood_pressure"; at: string; systolic: number; diastolic: number }
    | { type: "steps" | "active_energy" | "total_energy"; start: string; end: string; value: number }
    | { type: "exercise"; start: string; end: string }
    | { type: "sleep"; start: string; end: string; stages: { start: string; end: string; stage: Stage }[] }
  );

/** Names used by the server for what the owner allows. */
export const SERVER_TYPES: Record<DataType, string> = {
  HeartRate: "heart_rate",
  RestingHeartRate: "resting_heart_rate",
  Steps: "steps",
  SleepSession: "sleep",
  OxygenSaturation: "spo2",
  BloodPressure: "blood_pressure",
  ActiveCaloriesBurned: "active_energy",
  TotalCaloriesBurned: "total_energy",
  ExerciseSession: "exercise",
  RespiratoryRate: "respiratory_rate",
  Weight: "weight",
};

type Zone = { totalSeconds: number } | null;
type Energy = { inKilocalories: number };
type Pressure = { inMillimetersOfMercury: number };

/** The parts of any Health Connect record that are used here. */
export type HealthRecord = {
  metadata?: { id?: string; dataOrigin?: string; device?: { type?: number } | null };
  time?: string;
  zoneOffset?: Zone;
  startTime?: string;
  endTime?: string;
  startZoneOffset?: Zone;
  endZoneOffset?: Zone;
  samples?: { time: string; beatsPerMinute: number }[];
  beatsPerMinute?: number;
  rate?: number;
  percentage?: number;
  weight?: { inKilograms: number };
  count?: number;
  energy?: Energy;
  systolic?: Pressure;
  diastolic?: Pressure;
  stages?: { startTime: string; endTime: string; stage: number }[];
};

const MAX_SAMPLES = 10_000;
/** Health Connect's own numbers for sleep stages. 7 is awake in bed, 0 is unknown. */
const STAGES: Record<number, Stage> = {
  0: "asleep",
  1: "awake",
  2: "asleep",
  3: "awake",
  4: "light",
  5: "deep",
  6: "rem",
  7: "awake",
};
/** Device types: 1 is a watch, 6 a fitness band, 2 a phone. */
const HARDWARE: Record<number, Hardware> = { 1: "watch", 2: "phone", 6: "watch" };

/** The same moment, written with the clock of the place where the reading was taken. */
export function withOffset(iso: string, zone?: Zone): string {
  const at = new Date(iso);
  const seconds = zone ? zone.totalSeconds : -at.getTimezoneOffset() * 60;
  const local = new Date(at.getTime() + seconds * 1000).toISOString().slice(0, -1);
  const minutes = Math.abs(Math.trunc(seconds / 60));
  const two = (value: number) => String(value).padStart(2, "0");
  return `${local}${seconds < 0 ? "-" : "+"}${two(Math.trunc(minutes / 60))}:${two(minutes % 60)}`;
}

/** A record that lacks what it should have is left out. */
export function convert(type: DataType, record: HealthRecord): SyncRecord[] {
  const { id, dataOrigin, device } = record.metadata ?? {};
  if (!id || !dataOrigin) return [];
  const base: Base = { id, app: dataOrigin, hardware: HARDWARE[device?.type ?? 0] ?? "other" };

  const moment = (value?: number) =>
    record.time && value !== undefined ? { at: withOffset(record.time, record.zoneOffset), value } : undefined;
  const span =
    record.startTime && record.endTime
      ? {
          start: withOffset(record.startTime, record.startZoneOffset),
          end: withOffset(record.endTime, record.endZoneOffset),
        }
      : undefined;

  switch (type) {
    case "HeartRate": {
      const samples = (record.samples ?? []).map((sample) => ({
        at: withOffset(sample.time, record.startZoneOffset),
        value: sample.beatsPerMinute,
      }));
      const parts: SyncRecord[] = [];
      for (let from = 0; from < samples.length; from += MAX_SAMPLES) {
        const part = from === 0 ? id : `${id}:${from}`;
        parts.push({ ...base, id: part, type: "heart_rate", samples: samples.slice(from, from + MAX_SAMPLES) });
      }
      return parts;
    }
    case "RestingHeartRate": {
      const found = moment(record.beatsPerMinute);
      return found ? [{ ...base, type: "resting_heart_rate", ...found }] : [];
    }
    case "RespiratoryRate": {
      const found = moment(record.rate);
      return found ? [{ ...base, type: "respiratory_rate", ...found }] : [];
    }
    case "OxygenSaturation": {
      const found = moment(record.percentage);
      return found ? [{ ...base, type: "spo2", ...found }] : [];
    }
    case "Weight": {
      const found = moment(record.weight?.inKilograms);
      return found ? [{ ...base, type: "weight", ...found }] : [];
    }
    case "BloodPressure": {
      if (!record.time || !record.systolic || !record.diastolic) return [];
      return [
        {
          ...base,
          type: "blood_pressure",
          at: withOffset(record.time, record.zoneOffset),
          systolic: record.systolic.inMillimetersOfMercury,
          diastolic: record.diastolic.inMillimetersOfMercury,
        },
      ];
    }
    case "Steps":
      return span && record.count !== undefined ? [{ ...base, type: "steps", ...span, value: record.count }] : [];
    case "ActiveCaloriesBurned":
    case "TotalCaloriesBurned": {
      if (!span || !record.energy) return [];
      const name = type === "ActiveCaloriesBurned" ? "active_energy" : "total_energy";
      return [{ ...base, type: name, ...span, value: record.energy.inKilocalories }];
    }
    case "ExerciseSession":
      return span ? [{ ...base, type: "exercise", ...span }] : [];
    case "SleepSession": {
      if (!span) return [];
      const stages = (record.stages ?? []).map((part) => ({
        start: withOffset(part.startTime, record.startZoneOffset),
        end: withOffset(part.endTime, record.startZoneOffset),
        stage: STAGES[part.stage] ?? "asleep",
      }));
      return [{ ...base, type: "sleep", ...span, stages }];
    }
  }
}

/** Small enough for one request each, whether that is many records or a few long ones. */
export function batches(records: SyncRecord[], maxRecords = 500, maxReadings = 5_000): SyncRecord[][] {
  const groups: SyncRecord[][] = [];
  let group: SyncRecord[] = [];
  let readings = 0;
  for (const record of records) {
    const size = record.type === "heart_rate" ? record.samples.length : 1;
    if (group.length > 0 && (group.length >= maxRecords || readings + size > maxReadings)) {
      groups.push(group);
      group = [];
      readings = 0;
    }
    group.push(record);
    readings += size;
  }
  if (group.length > 0) groups.push(group);
  return groups;
}
