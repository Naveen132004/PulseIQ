import { useState } from "react";

import type { Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { Loaded } from "../../components/ui";
import { MomentChart } from "../live/MomentChart";
import { SleepNight } from "../live/SleepNight";
import type { Group } from "./groups";
import { metricLabels, type Metric } from "./metrics";
import { TrendChart } from "./TrendChart";

export const periods = {
  day: { label: "Day", days: 1 },
  week: { label: "Week", days: 7 },
  month: { label: "Month", days: 30 },
  quarter: { label: "3 months", days: 90 },
  year: { label: "Year", days: 365 },
};
export type Period = keyof typeof periods;

/** Measured many times a day, so a single day has a shape. The others are one value per day. */
const throughTheDay: Metric[] = [
  "heart_rate",
  "spo2",
  "blood_pressure_systolic",
  "blood_pressure_diastolic",
  "respiratory_rate",
  "sleep",
];

/** A row of choices of which one is on. */
export function Choices<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly (readonly [value: T, label: string])[];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <div role="group" aria-label={label} className="flex max-w-full flex-wrap gap-1">
      {options.map(([option, text]) => (
        <button
          key={option}
          type="button"
          aria-pressed={option === value}
          onClick={() => onChange(option)}
          className="min-h-9 rounded-lg px-3 text-sm font-semibold text-muted transition-colors hover:bg-mint hover:text-ink aria-pressed:bg-ink aria-pressed:text-white"
        >
          {text}
        </button>
      ))}
    </div>
  );
}

function Day({ metric }: { metric: Metric }) {
  const history = useGet<Schemas["History"]>(
    `/patient/live/history?metric=${metric}&hours=24`,
    true,
    60_000,
  );
  return (
    <Loaded query={history} lines={5}>
      {(found) =>
        found.points.length ? (
          <MomentChart history={found} />
        ) : (
          <p className="text-muted">
            Nothing was measured in the last 24 hours. Choose a longer period to see earlier days.
          </p>
        )
      }
    </Loaded>
  );
}

function LastNight() {
  const nights = useGet<Schemas["Night"][]>("/patient/health/sleep?nights=1");
  return (
    <Loaded query={nights} lines={5}>
      {([night]) =>
        night ? (
          <SleepNight night={night} />
        ) : (
          <p className="text-muted">No night has been received from a device.</p>
        )
      }
    </Loaded>
  );
}

function Days({
  metric,
  days,
  children,
}: {
  metric: Metric;
  days: number;
  children?: (trend: Schemas["Trend"]) => React.ReactNode;
}) {
  const trend = useGet<Schemas["Trend"]>(
    `/patient/health/trends/${metric}?days=${Math.max(days, 7)}`,
  );
  return (
    <Loaded query={trend} lines={5}>
      {(found) =>
        found.points.length ? (
          <>
            <TrendChart metric={metric} unit={found.unit} points={found.points} />
            {children?.(found)}
          </>
        ) : (
          <p className="text-muted">
            Nothing received yet. Connect a device, upload an Apple Health export or enter a reading
            by hand.
          </p>
        )
      }
    </Loaded>
  );
}

/** One group of readings over a chosen time, beside the person's usual range. */
export function GroupChart({
  group,
  offer,
  first,
  children,
}: {
  group: Group;
  offer: Period[];
  /** The reading to start with. */
  first?: Metric;
  children?: (trend: Schemas["Trend"]) => React.ReactNode;
}) {
  const [metric, setMetric] = useState<Metric>(first ?? group.metrics[0] ?? "steps");
  const [wanted, setPeriod] = useState<Period>(offer.includes("month") ? "month" : "week");
  const offered = offer.filter((period) => period !== "day" || throughTheDay.includes(metric));
  const period = offered.includes(wanted) ? wanted : "week";
  return (
    <>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
        {group.metrics.length > 1 ? (
          <Choices
            label="Reading"
            options={group.metrics.map((choice) => [choice, metricLabels[choice]])}
            value={metric}
            onChange={setMetric}
          />
        ) : (
          <span />
        )}
        <Choices
          label="Period"
          options={offered.map((choice) => [choice, periods[choice].label])}
          value={period}
          onChange={setPeriod}
        />
      </div>
      {period !== "day" ? (
        <Days metric={metric} days={periods[period].days}>
          {children}
        </Days>
      ) : metric === "sleep" ? (
        <LastNight />
      ) : (
        <Day metric={metric} />
      )}
    </>
  );
}
