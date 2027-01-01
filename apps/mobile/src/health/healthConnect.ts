import {
  FeatureStatus,
  getFeatureStatus,
  getGrantedPermissions,
  getSdkStatus,
  HealthConnectFeature,
  initialize,
  readRecords,
  requestPermission,
  SdkAvailabilityStatus,
  type RecordType,
} from "react-native-health-connect";

import { summarise, type Reading, type Summary } from "./summary.ts";

/** Data types PulseIQ needs. Each one also needs its permission in app.json. */
export const DATA_TYPES = {
  HeartRate: "Heart rate",
  RestingHeartRate: "Resting heart rate",
  Steps: "Steps",
  SleepSession: "Sleep",
  OxygenSaturation: "Blood oxygen (SpO2)",
  BloodPressure: "Blood pressure",
  ActiveCaloriesBurned: "Calories burned by activity",
  TotalCaloriesBurned: "All calories burned",
  ExerciseSession: "Workouts",
  RespiratoryRate: "Respiratory rate",
  Weight: "Weight",
} as const satisfies Partial<Record<RecordType, string>>;

export type DataType = keyof typeof DATA_TYPES;
export const dataTypes = Object.keys(DATA_TYPES) as DataType[];

export type Result =
  | { state: "not_allowed" }
  | { state: "failed"; message: string }
  | { state: "read"; summary: Summary; truncated: boolean };

export type Availability = "ready" | "needs_update" | "unavailable";

/** Every record type has exactly one of these ways to say when it happened. */
type Timed = { samples?: { time: string }[]; endTime?: string; time?: string };

/** Health Connect shares at most 30 days from before access was first granted. */
export const WINDOW_DAYS = 30;
const MAX_PAGES = 20;

export async function connect(): Promise<Availability> {
  const status = await getSdkStatus();
  if (status === SdkAvailabilityStatus.SDK_UNAVAILABLE_PROVIDER_UPDATE_REQUIRED) {
    return "needs_update";
  }
  if (status !== SdkAvailabilityStatus.SDK_AVAILABLE) return "unavailable";
  return (await initialize()) ? "ready" : "unavailable";
}

export async function canReadInBackground(): Promise<boolean> {
  const status = await getFeatureStatus(HealthConnectFeature.READ_HEALTH_DATA_IN_BACKGROUND);
  return status === FeatureStatus.AVAILABLE;
}

export async function askForAccess(): Promise<void> {
  const background = (await canReadInBackground())
    ? [{ accessType: "read" as const, recordType: "BackgroundAccessPermission" as const }]
    : [];
  await requestPermission([
    ...dataTypes.map((recordType) => ({ accessType: "read" as const, recordType })),
    ...background,
  ]);
}

/** What the owner allows right now. They can change it in Health Connect at any time. */
export async function allowed(): Promise<{ types: DataType[]; background: boolean }> {
  const granted = new Set(
    (await getGrantedPermissions())
      .filter((permission) => permission.accessType === "read")
      .map((permission) => permission.recordType as string),
  );
  return {
    types: dataTypes.filter((type) => granted.has(type)),
    background: granted.has("BackgroundAccessPermission"),
  };
}

async function readType(type: DataType): Promise<Result> {
  const timeRangeFilter = {
    operator: "after" as const,
    startTime: new Date(Date.now() - WINDOW_DAYS * 86_400_000).toISOString(),
  };
  const readings: Reading[] = [];
  let pageToken: string | undefined;
  let page = 0;
  do {
    const result = await readRecords(type, {
      timeRangeFilter,
      ascendingOrder: false,
      pageSize: 1000,
      pageToken,
    });
    for (const record of result.records) {
      const { dataOrigin: source, device, lastModifiedTime: writtenAt } = record.metadata ?? {};
      const shared = {
        source,
        device: [device?.manufacturer, device?.model].filter(Boolean).join(" ") || undefined,
        writtenAt,
      };
      // One heart-rate record holds many samples; intervals count from when they end.
      const { samples, endTime, time } = record as Timed;
      const times = samples?.map((sample) => sample.time) ?? [endTime ?? time];
      for (const measuredAt of times) if (measuredAt) readings.push({ measuredAt, ...shared });
    }
    pageToken = result.pageToken || undefined;
    page += 1;
  } while (pageToken && page < MAX_PAGES);
  return { state: "read", summary: summarise(readings), truncated: Boolean(pageToken) };
}

export async function readEverything(): Promise<Record<DataType, Result>> {
  const granted = new Set((await allowed()).types);
  const results = {} as Record<DataType, Result>;
  for (const type of dataTypes) {
    if (!granted.has(type)) {
      results[type] = { state: "not_allowed" };
      continue;
    }
    try {
      results[type] = await readType(type);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unknown error";
      results[type] = { state: "failed", message };
    }
  }
  return results;
}
