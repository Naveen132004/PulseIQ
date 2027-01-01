import { Link, useParams } from "react-router";

import type { Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { formatDate, formatDateTime } from "../../components/format";
import { RangeMeter } from "../../components/RangeMeter";
import { linkClass } from "../../components/styles";
import { Loaded, Section, Tip } from "../../components/ui";
import { describeWhere } from "../live/origins";
import { FreshnessBadge, type Shown } from "../live/readings";
import { SingleReadings } from "../live/SingleReadings";
import { ageOf, formatAge, useLive, useNow } from "../live/useLive";
import { GroupChart } from "./GroupChart";
import { groupOf, type Group } from "./groups";
import { describePosition, formatValue, metricLabels, metricNotes, type Metric } from "./metrics";
import { Nights } from "./Nights";

type Overview = Schemas["MetricOverview"];
type Standing = Schemas["MetricStanding"];

const trust: Record<Standing["trust"], string> = {
  good: "Plenty of recent data",
  fair: "Some recent data",
  low: "Little recent data, so read comparisons with care",
};

function Latest({ metric, shown, day }: { metric: Metric; shown: Shown; day?: Overview }) {
  const reading = shown.live.readings.find((item) => item.metric === metric);
  const newest = day?.latest;
  if (!reading && !newest) {
    return (
      <div>
        <h3 className="font-semibold">{metricLabels[metric]}</h3>
        <p className="mt-1 text-muted">Nothing received yet.</p>
      </div>
    );
  }
  const age = reading && ageOf(reading.measured_at, shown.live, shown.answeredAt, shown.now);
  return (
    <div>
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="font-semibold">{metricLabels[metric]}</h3>
        {reading && age !== undefined && <FreshnessBadge reading={reading} ageMs={age} />}
      </div>
      <p className="mt-1 text-4xl font-bold tabular-nums">
        {reading
          ? formatValue(metric, reading.value, reading.unit)
          : newest && day && formatValue(metric, newest.value, day.unit)}
      </p>
      <p className="mt-1 text-sm text-muted">
        {reading && age !== undefined
          ? `${formatDateTime(reading.measured_at)}, ${formatAge(age)}. ${describeWhere(reading.where)}`
          : newest && `${formatDate(newest.day)}, the newest day received`}
      </p>
      {newest && day && (
        <div className="mt-4 max-w-sm">
          {newest.baseline && newest.quality === "ok" && (
            <RangeMeter
              value={newest.value}
              low={newest.baseline.low}
              high={newest.baseline.high}
            />
          )}
          <p className="mt-1.5 text-sm">
            {formatDate(newest.day)}, {formatValue(metric, newest.value, day.unit)}:{" "}
            {describePosition(newest).toLowerCase()}
            {newest.baseline &&
              `, ${formatValue(metric, newest.baseline.low, day.unit)} to ${formatValue(metric, newest.baseline.high, day.unit)}`}
          </p>
        </div>
      )}
    </div>
  );
}

/** What the chosen period held, in numbers and as a table. */
function Period({ trend }: { trend: Schemas["Trend"] }) {
  const { points, metric, unit } = trend;
  const values = points.map(({ value }) => value);
  const outside = points.filter(({ position }) => position === "above" || position === "below");
  const show = (value: number) => formatValue(metric, value, unit);
  const facts = [
    ["Average day", show(values.reduce((sum, value) => sum + value, 0) / values.length)],
    ["Lowest day", show(Math.min(...values))],
    ["Highest day", show(Math.max(...values))],
    ["Days with data", String(points.length)],
    ["Outside your usual", String(outside.length)],
  ] as const;
  return (
    <>
      <dl className="mt-5 grid grid-cols-2 gap-x-6 gap-y-3 border-t border-line pt-4 sm:grid-cols-5">
        {facts.map(([label, value]) => (
          <div key={label}>
            <dt className="text-sm text-muted">{label}</dt>
            <dd className="font-bold tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-4 text-sm text-muted">
        {metricNotes[metric]} Your usual range comes from your own previous 28 days and never from
        later days. It is not a medical normal range, and a day outside it is not a diagnosis.
      </p>
      <details className="mt-3">
        <summary className={linkClass}>Show as a table</summary>
        <div className="mt-2 max-h-80 overflow-auto">
          <table className="w-full text-left tabular-nums">
            <thead>
              <tr className="border-b border-line">
                <th className="py-1 pr-3">Day</th>
                <th className="py-1 pr-3">Value</th>
                <th className="py-1">Compared with usual</th>
              </tr>
            </thead>
            <tbody>
              {[...points].reverse().map((point) => (
                <tr key={point.day} className="border-b border-line">
                  <td className="py-1 pr-3">{formatDate(point.day)}</td>
                  <td className="py-1 pr-3">{show(point.value)}</td>
                  <td className="py-1">{describePosition(point)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  );
}

function Trust({ group }: { group: Group }) {
  const whole = useGet<Schemas["Intelligence"]>("/patient/intelligence");
  return (
    <Loaded query={whole}>
      {({ standings }) => {
        const mine = standings.filter(({ metric }) => group.metrics.includes(metric));
        if (mine.length === 0) return null;
        return (
          <ul className="mb-4 space-y-2">
            {mine.map((item) => (
              <li key={item.metric}>
                <span className="font-semibold">{metricLabels[item.metric]}:</span>{" "}
                {trust[item.trust]}. {item.full_days} full, {item.partial_days} partial and{" "}
                {item.missing_days} missing of the 28 days up to {formatDate(item.latest_day)}
                {item.days_by_hand > 0 && `, ${item.days_by_hand} with readings typed in`}.
              </li>
            ))}
          </ul>
        );
      }}
    </Loaded>
  );
}

function GroupPage({ group }: { group: Group }) {
  const { query: live } = useLive();
  const now = useNow(10_000);
  const overview = useGet<Overview[]>("/patient/health/overview");
  const single = group.metrics.find((metric) =>
    live.data?.readings.some((reading) => reading.metric === metric),
  );
  return (
    <>
      <Link to="/app/health" className={linkClass}>
        Health Analytics
      </Link>
      <h1 className="mt-1 mb-6 page-title">{group.title}</h1>
      <div className="space-y-5">
        <Section title="Latest">
          <Loaded query={live}>
            {(found) => (
              <Loaded query={overview}>
                {(days) => (
                  <div className="grid gap-8 sm:grid-cols-2">
                    {group.metrics
                      // With nothing at all, one line says so for the whole group.
                      .filter(
                        (metric, i) =>
                          days.some((day) => day.metric === metric) ||
                          found.readings.some((reading) => reading.metric === metric) ||
                          (i === 0 && !days.some((day) => group.metrics.includes(day.metric))),
                      )
                      .map((metric) => (
                        <Latest
                          key={metric}
                          metric={metric}
                          shown={{ live: found, answeredAt: live.dataUpdatedAt, now }}
                          day={days.find((day) => day.metric === metric)}
                        />
                      ))}
                  </div>
                )}
              </Loaded>
            )}
          </Loaded>
        </Section>
        <Section title="History">
          <GroupChart group={group} offer={["day", "week", "month", "quarter", "year"]}>
            {(trend) => <Period trend={trend} />}
          </GroupChart>
        </Section>
        {group.slug === "sleep" && <Nights />}
        <Section
          title="How far to trust this"
          action={
            <Tip about="trust">
              {
                "PulseIQ needs at least 7 full days to know your usual range. Days with little data are never compared."
              }
            </Tip>
          }
        >
          <Trust group={group} />
          <ul className="max-w-3xl list-outside list-disc space-y-1 pl-5 text-muted">
            {group.context.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </Section>
        {single && (
          <Section title="Single readings">
            <SingleReadings metric={single} />
          </Section>
        )}
        <p className="text-muted">
          Something missing?{" "}
          <Link to="/app/health#by-hand" className={linkClass}>
            Enter a reading by hand
          </Link>{" "}
          or{" "}
          <Link to="/app/devices" className={linkClass}>
            connect a device
          </Link>
          .
        </p>
      </div>
    </>
  );
}

export function MetricPage() {
  const group = groupOf(useParams().group);
  if (!group) {
    return (
      <>
        <h1 className="page-title">Page not found</h1>
        <Link to="/app/health" className={`mt-3 inline-block ${linkClass}`}>
          Health Analytics
        </Link>
      </>
    );
  }
  return <GroupPage key={group.slug} group={group} />;
}
