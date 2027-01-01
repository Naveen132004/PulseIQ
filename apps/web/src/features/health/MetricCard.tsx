import type { Schemas } from "../../api/client";
import { formatDate } from "../../components/format";
import { RangeMeter } from "../../components/RangeMeter";
import { arrival } from "../live/origins";
import type { Shown } from "../live/readings";
import { ageOf, formatAge, freshnessNow } from "../live/useLive";
import type { CardSpec } from "./groups";
import { formatHours, formatValue, positionText, type Metric } from "./metrics";

type Overview = Schemas["MetricOverview"];

interface Found {
  metric: Metric;
  value: string;
  unit: string;
  note: string;
  live?: boolean;
  /** Missing when there is nothing fair to compare with. */
  usual?: { value: number; low: number; high: number; text: string };
}

const bare = (metric: Metric, value: number) => formatValue(metric, value, "").trim();

/** What a card shows, or nothing when no reading has been received. Never a stand-in number. */
function find({ kind, metrics }: CardSpec, shown: Shown, days: Overview[]): Found | undefined {
  const { live, answeredAt, now } = shown;
  if (kind === "sleep") {
    const slept = days.find(({ metric }) => metric === "sleep")?.latest;
    if (!slept) return;
    const compared = slept.quality !== "partial" && slept.baseline;
    return {
      metric: "sleep",
      value: formatHours(slept.value),
      unit: "",
      note: `Night ending ${formatDate(slept.day)}`,
      usual: compared
        ? {
            value: slept.value,
            ...compared,
            text: positionText(slept.position ?? "within"),
          }
        : undefined,
    };
  }
  if (kind === "total") {
    const total = metrics
      .map((metric) => live.totals.find((item) => item.metric === metric))
      .find(Boolean);
    if (!total) return;
    const { baseline, position, complete, is_today } = total;
    return {
      metric: total.metric,
      value: bare(total.metric, total.value),
      unit: total.metric === "steps" ? "" : total.unit,
      note: is_today ? "So far today" : `On ${formatDate(total.day)}`,
      usual:
        complete && !is_today && baseline
          ? { value: total.value, ...baseline, text: positionText(position) }
          : undefined,
    };
  }
  const found = metrics.flatMap((metric) => live.readings.filter((r) => r.metric === metric));
  const first = found[0];
  if (!first || (kind === "pair" && found.length < 2)) return;
  // Of an upper and a lower pressure, the one that stands out is the one compared.
  const compared =
    kind === "pair" ? (found.find((r) => r.position && r.position !== "within") ?? first) : first;
  const age = ageOf(first.measured_at, live, answeredAt, now);
  const isLive = freshnessNow(first, age) === "streaming";
  return {
    metric: first.metric,
    value:
      kind === "pair"
        ? found.map((r) => Math.round(r.value)).join("/")
        : bare(first.metric, first.value),
    unit: first.unit,
    note: isLive ? "Arriving now" : `${arrival(first.where)}, ${formatAge(age)}`,
    live: isLive,
    usual: compared.baseline
      ? { value: compared.value, ...compared.baseline, text: positionText(compared.position) }
      : undefined,
  };
}

/** One kind of reading. It keeps its place, and says so plainly, when nothing has been received. */
export function MetricCard({
  card,
  shown,
  days,
}: {
  card: CardSpec;
  shown: Shown;
  days: Overview[];
}) {
  const { label, Icon } = card;
  const found = find(card, shown, days);
  return (
    <span className="flex h-full flex-col">
      <span className="flex items-center gap-2 text-sm font-medium text-muted">
        <Icon size={18} aria-hidden className="shrink-0 text-leaf" />
        {label}
        {found?.live && (
          <span className="ml-auto rounded bg-marigold px-1.5 text-xs font-bold text-ink">
            Live
          </span>
        )}
      </span>
      {found ? (
        <>
          <span className="mt-1.5 block text-2xl font-bold tabular-nums">
            {found.value}
            {found.unit && <span className="text-sm font-medium text-muted"> {found.unit}</span>}
          </span>
          <span className="mb-3 block text-xs text-muted">{found.note}</span>
        </>
      ) : (
        <span className="mt-1.5 mb-3 block font-medium text-muted">No reading yet</span>
      )}
      <span className="mt-auto block">
        {found?.usual && (
          <>
            <RangeMeter {...found.usual} />
            <span className="mt-1.5 block text-xs">{found.usual.text}</span>
          </>
        )}
      </span>
    </span>
  );
}
