/** Summarises what Health Connect returned for one data type. Contains no reading values. */

export type Reading = {
  /** ISO time the measurement was taken. */
  measuredAt: string;
  /** Package name of the app that wrote it. */
  source?: string;
  device?: string;
  /** ISO time the record was last written to Health Connect. */
  writtenAt?: string;
};

export type Summary = {
  readings: number;
  days: number;
  latest?: string;
  sources: string[];
  devices: string[];
  /** Median minutes between measuring and arriving in Health Connect. */
  medianDelayMinutes?: number;
};

const unique = (values: (string | undefined)[]) =>
  [...new Set(values.filter((value): value is string => Boolean(value)))].sort();

const localDay = (iso: string) => new Date(iso).toDateString();

export function summarise(readings: Reading[]): Summary {
  const delays = readings
    .flatMap((r) => (r.writtenAt ? [Date.parse(r.writtenAt) - Date.parse(r.measuredAt)] : []))
    .filter((ms) => ms >= 0)
    .sort((a, b) => a - b);
  const middle = delays[Math.floor(delays.length / 2)];
  const latest = readings.reduce<string | undefined>(
    (max, r) => (!max || Date.parse(r.measuredAt) > Date.parse(max) ? r.measuredAt : max),
    undefined,
  );
  return {
    readings: readings.length,
    days: new Set(readings.map((r) => localDay(r.measuredAt))).size,
    latest,
    sources: unique(readings.map((r) => r.source)),
    devices: unique(readings.map((r) => r.device)),
    medianDelayMinutes: middle === undefined ? undefined : Math.round(middle / 60_000),
  };
}
