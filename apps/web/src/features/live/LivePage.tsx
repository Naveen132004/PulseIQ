import { useState } from "react";
import { Link } from "react-router";

import type { Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { buttonClass, linkClass } from "../../components/styles";
import { Button, Loaded, Section } from "../../components/ui";
import { useSensor } from "../devices/bluetooth";
import { metricLabels, type Metric } from "../health/metrics";
import { MomentChart } from "./MomentChart";
import { describeWhere } from "./origins";
import { SingleReadings } from "./SingleReadings";
import { FreshnessBadge, ReadingTile, TotalTile, type Shown } from "./readings";
import { SleepNight } from "./SleepNight";
import { ageOf, formatAge, freshnessNow, useLive, useNow } from "./useLive";

/** The newest heart rate, large, with its own recent trace. For a dark panel. */
export function HeartNow({ shown, hours }: { shown: Shown; hours: number }) {
  const sensor = useSensor();
  const history = useGet<Schemas["History"]>(
    `/patient/live/history?metric=heart_rate&hours=${hours}`,
    true,
    60_000,
  );
  const reading = shown.live.readings.find(({ metric }) => metric === "heart_rate");
  if (!reading) {
    return (
      <>
        <h2 className="text-xl font-bold">Heart rate</h2>
        <p className="mt-2 max-w-xl text-white/85">
          No heart rate has been received. Connect a phone or a Bluetooth sensor, or upload an Apple
          Health export.
        </p>
        <Link to="/app/devices" className={`mt-4 ${buttonClass("bright")}`}>
          Connect a device
        </Link>
      </>
    );
  }
  const age = ageOf(reading.measured_at, shown.live, shown.answeredAt, shown.now);
  const isLive = freshnessNow(reading, age) === "streaming";
  // The sensor in this browser is a few seconds ahead of what has been stored.
  const value = isLive && sensor.status === "streaming" && sensor.bpm ? sensor.bpm : reading.value;
  return (
    <div className="grid items-end gap-x-10 gap-y-5 lg:grid-cols-[17rem_minmax(0,1fr)]">
      <div>
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="text-xl font-bold">Heart rate</h2>
          <FreshnessBadge reading={reading} ageMs={age} dark />
        </div>
        <p className="mt-2">
          <span className="text-6xl leading-none font-bold tabular-nums sm:text-7xl">
            {Math.round(value)}
          </span>{" "}
          <span className="text-xl">bpm</span>
        </p>
        <p className="mt-2 text-white/85">
          Measured {formatAge(age)}. {describeWhere(reading.where)}
        </p>
      </div>
      <div>
        <h3 className="font-semibold">Last {hours} hours</h3>
        <Loaded query={history}>{(found) => <MomentChart history={found} dark />}</Loaded>
      </div>
    </div>
  );
}

const periods = [
  [6, "6 hours"],
  [24, "24 hours"],
  [72, "3 days"],
  [168, "7 days"],
] as const;
const charted: Metric[] = [
  "heart_rate",
  "spo2",
  "blood_pressure_systolic",
  "blood_pressure_diastolic",
  "respiratory_rate",
  "resting_heart_rate",
  "weight",
];

function Past() {
  const [metric, setMetric] = useState<Metric>("heart_rate");
  const [hours, setHours] = useState<number>(24);
  const history = useGet<Schemas["History"]>(
    `/patient/live/history?metric=${metric}&hours=${hours}`,
  );
  return (
    <Section title="Earlier measurements">
      <div className="mb-4 flex flex-wrap items-end gap-3">
        <label className="font-medium">
          Reading
          <select
            value={metric}
            onChange={(event) => setMetric(event.target.value as Metric)}
            className="mt-1 block control font-normal"
          >
            {charted.map((choice) => (
              <option key={choice} value={choice}>
                {metricLabels[choice]}
              </option>
            ))}
          </select>
        </label>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Period">
          {periods.map(([value, label]) => (
            <Button
              key={value}
              variant={value === hours ? "primary" : "secondary"}
              aria-pressed={value === hours}
              onClick={() => setHours(value)}
            >
              {label}
            </Button>
          ))}
        </div>
      </div>
      <Loaded query={history}>{(found) => <MomentChart history={found} />}</Loaded>
      <h3 className="mt-5 font-semibold">Newest single readings</h3>
      <SingleReadings key={metric} metric={metric} />
      <p className="mt-3 text-sm text-muted">
        For one value per day beside your usual range, open{" "}
        <Link to="/app/health" className={linkClass}>
          Health Analytics
        </Link>
        .
      </p>
    </Section>
  );
}

export function LivePage() {
  const { query, listening } = useLive();
  const now = useNow(5_000);
  return (
    <>
      <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="page-title">Live Health Monitor</h1>
          <p className="mt-2 max-w-2xl text-muted">
            The newest reading of each kind, with when and how it was measured. Only a Bluetooth
            sensor that is sending right now is marked “Live”. Everything else was synced, uploaded
            or entered earlier.
          </p>
        </div>
        <p role="status" className="text-sm text-muted">
          {listening
            ? "New readings appear here by themselves."
            : "Checking for new readings every minute."}
        </p>
      </div>
      <Loaded query={query}>
        {(live) => {
          const shown = { live, answeredAt: query.dataUpdatedAt, now };
          return (
            <div className="space-y-6">
              <section className="on-dark strip rounded-3xl bg-theatre p-5 text-white sm:p-8">
                <HeartNow shown={shown} hours={6} />
              </section>
              <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <ReadingTile label="Blood oxygen (SpO₂)" metrics={["spo2"]} shown={shown} />
                <ReadingTile
                  label="Blood pressure"
                  metrics={["blood_pressure_systolic", "blood_pressure_diastolic"]}
                  shown={shown}
                />
                <ReadingTile
                  label="Resting heart rate"
                  metrics={["resting_heart_rate"]}
                  shown={shown}
                />
                <ReadingTile label="Breathing rate" metrics={["respiratory_rate"]} shown={shown} />
              </ul>
              <section>
                <h2 className="mb-3 text-xl font-bold">Activity</h2>
                <ul className="grid gap-4 sm:grid-cols-3">
                  <TotalTile label="Steps" metrics={["steps"]} live={live} />
                  <TotalTile
                    label="Calories burned"
                    metrics={["total_energy", "active_energy"]}
                    live={live}
                  />
                  <TotalTile label="Exercise" metrics={["exercise_minutes"]} live={live} />
                </ul>
              </section>
              <Section
                title="Sleep"
                action={
                  <Link to="/app/sleep" className={linkClass}>
                    Sleep Tracker
                  </Link>
                }
              >
                {live.night ? (
                  <SleepNight night={live.night} />
                ) : (
                  <p className="text-muted">No night has been received from a device.</p>
                )}
              </Section>
              <Past />
            </div>
          );
        }}
      </Loaded>
    </>
  );
}
