import { formatDate } from "../../components/format";
import { RangeMeter } from "../../components/RangeMeter";
import { formatValue, metricLabels, positionText, type Metric } from "../health/metrics";
import { arrival, describeWhere } from "./origins";
import { ageOf, formatAge, freshnessNow, type Live, type Reading } from "./useLive";

const styles = {
  live: "bg-marigold text-ink",
  light: "bg-mint text-leaf-dark",
  dark: "bg-white/15 text-white",
};

/**
 * "Live" is only for a sensor that is sending right now. A synced reading says so, however new it
 * is, and an old one says that it is old.
 */
export function FreshnessBadge({
  reading,
  ageMs,
  dark = false,
}: {
  reading: Reading;
  ageMs: number;
  dark?: boolean;
}) {
  const freshness = freshnessNow(reading, ageMs);
  const text = {
    streaming: "Live",
    recent: { "By hand": "Entered by hand", Uploaded: "Uploaded file", Synced: "Synced, not live" }[
      arrival(reading.where)
    ],
    old: "Not recent",
  }[freshness];
  return (
    <span
      className={`inline-block rounded-md px-2 py-0.5 text-sm font-semibold ${freshness === "streaming" ? styles.live : dark ? styles.dark : styles.light}`}
    >
      {text}
    </span>
  );
}

export interface Shown {
  live: Live;
  answeredAt: number;
  now: number;
}

/** One kind of reading: value, how fresh, from where, and beside the person's usual range. */
export function ReadingTile({
  metrics,
  label,
  shown,
}: {
  /** Two for blood pressure. */
  metrics: Metric[];
  label: string;
  shown: Shown;
}) {
  const found = metrics.flatMap((metric) =>
    shown.live.readings.filter((reading) => reading.metric === metric),
  );
  const first = found[0];
  if (!first || found.length < metrics.length) {
    return (
      <li className="card">
        <h3 className="text-muted">{label}</h3>
        <p className="mt-1 text-xl font-bold">No reading yet</p>
        <p className="mt-1 text-sm text-muted">No connected source has sent this.</p>
      </li>
    );
  }
  const age = ageOf(first.measured_at, shown.live, shown.answeredAt, shown.now);
  const value =
    found.length === 2
      ? `${found.map((reading) => Math.round(reading.value)).join("/")} ${first.unit}`
      : formatValue(first.metric, first.value, first.unit);
  return (
    <li className="card">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-muted">{label}</h3>
        <FreshnessBadge reading={first} ageMs={age} />
      </div>
      <p className="mt-1 text-3xl font-bold tabular-nums">{value}</p>
      <p className="text-sm text-muted">
        Measured {formatAge(age)}. {describeWhere(first.where)}
      </p>
      {found.map(
        (reading) =>
          reading.baseline &&
          reading.position && (
            <div key={reading.metric} className="mt-3">
              <RangeMeter
                value={reading.value}
                low={reading.baseline.low}
                high={reading.baseline.high}
              />
              <p className="mt-1 text-sm">
                {found.length === 2 && `${metricLabels[reading.metric]}: `}
                {positionText(reading.position)}
              </p>
            </div>
          ),
      )}
      {!first.baseline && (
        <p className="mt-2 text-sm text-muted">Not enough earlier days to know your usual range.</p>
      )}
    </li>
  );
}

/** A count that grows through the day. */
export function TotalTile({
  metrics,
  label,
  live,
}: {
  /** The first one that has a value is shown. */
  metrics: Metric[];
  label: string;
  live: Live;
}) {
  const total = metrics
    .map((metric) => live.totals.find((item) => item.metric === metric))
    .find(Boolean);
  if (!total) {
    return (
      <li className="card">
        <h3 className="text-muted">{label}</h3>
        <p className="mt-1 text-xl font-bold">No data yet</p>
        <p className="mt-1 text-sm text-muted">No connected source has sent this.</p>
      </li>
    );
  }
  return (
    <li className="card">
      <h3 className="text-muted">{label}</h3>
      <p className="mt-1 text-3xl font-bold tabular-nums">
        {formatValue(total.metric, total.value, total.unit)}
      </p>
      <p className="text-sm text-muted">
        {total.is_today ? "So far today" : `On ${formatDate(total.day)}, the newest day received`}
        {total.metric === "active_energy" && ", from moving only"}
        {total.metric === "total_energy" && ", rest included"}
      </p>
      {total.baseline && total.position && total.complete && !total.is_today && (
        <div className="mt-3">
          <RangeMeter value={total.value} low={total.baseline.low} high={total.baseline.high} />
          <p className="mt-1 text-sm">{positionText(total.position)}</p>
        </div>
      )}
    </li>
  );
}
