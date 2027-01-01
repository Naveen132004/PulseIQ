import type { Schemas } from "../../api/client";

export type Metric = Schemas["Metric"];
export type DayPoint = Schemas["DayPoint"];

export const metricLabels: Record<Metric, string> = {
  heart_rate: "Heart rate",
  resting_heart_rate: "Resting heart rate",
  hrv_sdnn: "Heart rate variability",
  respiratory_rate: "Breathing rate",
  spo2: "Blood oxygen",
  steps: "Steps",
  sleep: "Sleep",
};

export const metricUnits: Record<Metric, string> = {
  heart_rate: "bpm",
  resting_heart_rate: "bpm",
  hrv_sdnn: "ms",
  respiratory_rate: "breaths/min",
  spo2: "%",
  steps: "steps",
  sleep: "min",
};

/** How each day's single value was worked out, shown beside the chart. */
export const metricNotes: Record<Metric, string> = {
  heart_rate: "Average of all readings in the day.",
  resting_heart_rate: "Average of the day's resting readings.",
  hrv_sdnn: "Average of the day's readings (SDNN).",
  respiratory_rate: "Average of the readings, taken during sleep.",
  spo2: "Average of the day's readings.",
  steps: "Total for the day, from the device that counted most.",
  sleep: "Time asleep in the night that ended on this day.",
};

const decimals: Partial<Record<Metric, number>> = { respiratory_rate: 1, spo2: 1 };

export function formatValue(metric: Metric, value: number, unit: string): string {
  if (metric === "sleep") {
    const minutes = Math.round(value);
    return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
  }
  const digits = decimals[metric] ?? 0;
  const number = value.toLocaleString("en-IN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
  return unit === "%" ? `${number}%` : `${number} ${unit}`;
}

export function describePosition(point: DayPoint): string {
  return comparison(point) + (point.by_hand ? ", entered by hand" : "");
}

function comparison(point: DayPoint): string {
  if (point.quality === "partial") return "Partial day, not compared";
  if (!point.baseline) return "Not enough earlier days to compare";
  return (
    { below: "Below", within: "Within", above: "Above" }[point.position ?? "within"] +
    " your usual range"
  );
}
