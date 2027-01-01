import type { Schemas } from "../../api/client";

export type Metric = Schemas["Metric"];
export type DayPoint = Schemas["DayPoint"];

export const metricLabels: Record<Metric, string> = {
  heart_rate: "Heart rate",
  resting_heart_rate: "Resting heart rate",
  hrv_sdnn: "Heart rate variability",
  respiratory_rate: "Breathing rate",
  spo2: "Blood oxygen",
  blood_pressure_systolic: "Blood pressure, upper",
  blood_pressure_diastolic: "Blood pressure, lower",
  steps: "Steps",
  active_energy: "Active calories",
  total_energy: "Total calories",
  exercise_minutes: "Exercise",
  sleep: "Sleep",
  weight: "Weight",
};

export const metricUnits: Record<Metric, string> = {
  heart_rate: "bpm",
  resting_heart_rate: "bpm",
  hrv_sdnn: "ms",
  respiratory_rate: "breaths/min",
  spo2: "%",
  blood_pressure_systolic: "mmHg",
  blood_pressure_diastolic: "mmHg",
  steps: "steps",
  active_energy: "kcal",
  total_energy: "kcal",
  exercise_minutes: "min",
  sleep: "min",
  weight: "kg",
};

/** How each day's single value was worked out, shown beside the chart. */
export const metricNotes: Record<Metric, string> = {
  heart_rate: "Average of all readings in the day.",
  resting_heart_rate: "Average of the day's resting readings.",
  hrv_sdnn: "Average of the day's readings (SDNN).",
  respiratory_rate: "Average of the readings, taken during sleep.",
  spo2: "Average of the day's readings.",
  blood_pressure_systolic: "Average of the day's readings (systolic).",
  blood_pressure_diastolic: "Average of the day's readings (diastolic).",
  steps: "Total for the day, from the device that counted most.",
  active_energy: "Burned by moving. An estimate made by the watch or phone.",
  total_energy:
    "Burned in the whole day, at rest included. An estimate made by the watch or phone.",
  exercise_minutes: "Minutes of recorded workouts.",
  sleep: "Time asleep in the night that ended on this day.",
  weight: "Average of the day's readings. It never raises an alert.",
};

const decimals: Partial<Record<Metric, number>> = { respiratory_rate: 1, spo2: 1, weight: 1 };

export const formatHours = (value: number) => {
  const minutes = Math.round(value);
  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
};

export function formatValue(metric: Metric, value: number, unit: string): string {
  if (metric === "sleep") return formatHours(value);
  const digits = decimals[metric] ?? 0;
  // The top of a usual range can be worked out above what is possible.
  const shown = unit === "%" ? Math.min(value, 100) : value;
  const number = shown.toLocaleString("en-IN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
  return unit === "%" ? `${number}%` : `${number} ${unit}`;
}

export function describePosition(point: DayPoint): string {
  return comparison(point) + (point.by_hand ? ", entered by hand" : "");
}

const positions = { below: "Below", within: "Within", above: "Above" };

/** Empty when there is no usual range to compare with. */
export const positionText = (position: Schemas["LiveReading"]["position"]) =>
  position ? `${positions[position]} your usual range` : "";

function comparison(point: DayPoint): string {
  if (point.quality === "partial") return "Partial day, not compared";
  if (!point.baseline) return "Not enough earlier days to compare";
  return positionText(point.position ?? "within");
}
