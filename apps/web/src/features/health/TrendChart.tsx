import { useState } from "react";

import { formatDate } from "../../components/format";
import { describePosition, formatValue, type DayPoint, type Metric } from "./metrics";

const H = 260;
const PAD = { top: 12, right: 16, bottom: 28, left: 56 };
const DAY = 86_400_000;
const GAP_DAYS = 7; // the line is broken across longer gaps instead of implying data

/** A round gap between axis labels: 1, 2 or 5 times a power of ten, or parts of an hour for sleep. */
function roundStep(rough: number, hours: boolean): number {
  if (hours) return [15, 30, 60, 120, 240].find((minutes) => minutes >= rough) ?? 480;
  const power = 10 ** Math.floor(Math.log10(rough));
  return power * ([1, 2, 5, 10].find((m) => m * power >= rough) ?? 10);
}

const time = (day: string) => Date.parse(`${day}T00:00:00Z`);

/** Daily values as a line over the band of the person's usual range. One series, one axis. */
export function TrendChart({
  metric,
  unit,
  points,
}: {
  metric: Metric;
  unit: string;
  points: DayPoint[];
}) {
  // On a phone the drawing is narrower, so its labels are not shrunk until they can't be read.
  const W = window.innerWidth < 640 ? 380 : 720;
  const [hovered, setHovered] = useState<number | null>(null);
  const first = points[0];
  const last = points[points.length - 1];
  if (!first || !last) return <p className="text-muted">No data in this period.</p>;

  const t0 = time(first.day);
  const span = Math.max(time(last.day) - t0, DAY);
  const all = points.flatMap((p) =>
    p.baseline ? [p.value, p.baseline.low, p.baseline.high] : [p.value],
  );
  const lowest = Math.min(...all);
  const highest = Math.max(...all);
  const margin = (highest - lowest || Math.abs(highest) || 1) * 0.08;
  const y0 = lowest >= 0 ? Math.max(lowest - margin, 0) : lowest - margin;
  const y1 = highest + margin;
  const y = (v: number) => PAD.top + (1 - (v - y0) / (y1 - y0)) * (H - PAD.top - PAD.bottom);
  const placed = points.map((point) => {
    const t = time(point.day);
    return {
      point,
      t,
      x: PAD.left + ((t - t0) / span) * (W - PAD.left - PAD.right),
      y: y(point.value),
      range: point.baseline && ([y(point.baseline.high), y(point.baseline.low)] as const),
    };
  });

  // Runs of days close enough to join with a line.
  const runs: (typeof placed)[] = [];
  let previous = -Infinity;
  for (const item of placed) {
    const run = runs[runs.length - 1];
    if (run && item.t - previous <= GAP_DAYS * DAY) run.push(item);
    else runs.push([item]);
    previous = item.t;
  }
  const line = runs
    .map((run) => run.map((item, n) => `${n ? "L" : "M"}${item.x},${item.y}`).join(""))
    .join("");
  const bands = runs.flatMap((run) => {
    const edges = run.flatMap((item) => (item.range ? [{ x: item.x, range: item.range }] : []));
    if (edges.length < 2) return [];
    const top = edges.map((edge) => `${edge.x},${edge.range[0]}`);
    const bottom = edges.map((edge) => `${edge.x},${edge.range[1]}`).reverse();
    return [`M${top.join("L")}L${bottom.join("L")}Z`];
  });
  const step = roundStep((y1 - y0) / 4, metric === "sleep");
  const ticks: number[] = [];
  for (let tick = Math.ceil(y0 / step) * step; tick <= y1; tick += step) ticks.push(tick);
  const active = (hovered !== null && placed[hovered]) || placed[placed.length - 1];
  if (!active) return null;
  const shown = active.point;

  function onMove(event: React.PointerEvent<SVGRectElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const t = t0 + ((event.clientX - box.left) / box.width) * span;
    let nearest = 0;
    let distance = Infinity;
    placed.forEach((item, i) => {
      if (Math.abs(item.t - t) < distance) [nearest, distance] = [i, Math.abs(item.t - t)];
    });
    setHovered(nearest);
  }

  return (
    <figure>
      <p className="mb-2 min-h-12" data-testid="readout">
        <span className="font-medium">{formatDate(shown.day)}:</span>{" "}
        {formatValue(metric, shown.value, unit)}
        <span className="block text-muted">
          {describePosition(shown)}
          {shown.baseline &&
            ` (${formatValue(metric, shown.baseline.low, unit)} to ${formatValue(metric, shown.baseline.high, unit)})`}
        </span>
      </p>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full"
        role="img"
        aria-label={`Daily values from ${formatDate(first.day)} to ${formatDate(last.day)}. The table below has every value.`}
      >
        {ticks.map((tick) => (
          <g key={tick}>
            <line
              x1={PAD.left}
              x2={W - PAD.right}
              y1={y(tick)}
              y2={y(tick)}
              stroke="var(--color-line)"
            />
            <text
              x={PAD.left - 8}
              y={y(tick) + 4}
              textAnchor="end"
              fontSize="12"
              fill="var(--color-muted)"
            >
              {metric === "sleep" ? `${tick / 60} h` : Math.round(tick * 100) / 100}
            </text>
          </g>
        ))}
        <text x={PAD.left} y={H - 8} fontSize="12" fill="var(--color-muted)">
          {formatDate(first.day)}
        </text>
        {points.length > 1 && (
          <text
            x={W - PAD.right}
            y={H - 8}
            textAnchor="end"
            fontSize="12"
            fill="var(--color-muted)"
          >
            {formatDate(last.day)}
          </text>
        )}
        {bands.map((d, i) => (
          <path key={i} d={d} fill="var(--color-mint)" />
        ))}
        <path
          d={line}
          fill="none"
          stroke="var(--color-leaf)"
          strokeWidth="2.5"
          strokeLinejoin="round"
        />
        {placed.map(({ point, x, y }) =>
          // A dot marks a day outside the usual range. A lone day needs one to be visible at all.
          point.position === "above" || point.position === "below" || points.length === 1 ? (
            <circle
              key={point.day}
              cx={x}
              cy={y}
              r="4.5"
              fill="var(--color-marigold)"
              stroke="var(--color-ink)"
              strokeWidth="1.5"
            />
          ) : null,
        )}
        {hovered !== null && (
          <g>
            <line
              x1={active.x}
              x2={active.x}
              y1={PAD.top}
              y2={H - PAD.bottom}
              stroke="var(--color-muted)"
              strokeDasharray="3 3"
            />
            <circle
              cx={active.x}
              cy={active.y}
              r="5"
              fill="var(--color-leaf)"
              stroke="var(--color-surface)"
              strokeWidth="2"
            />
          </g>
        )}
        <rect
          x={PAD.left}
          y={PAD.top}
          width={W - PAD.left - PAD.right}
          height={H - PAD.top - PAD.bottom}
          fill="transparent"
          onPointerMove={onMove}
          onPointerDown={onMove}
          onPointerLeave={() => setHovered(null)}
        />
      </svg>
      <figcaption className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted">
        <span>
          <span className="mr-2 inline-block h-0.5 w-5 bg-leaf align-middle" />
          Daily value
        </span>
        <span>
          <span className="mr-2 inline-block h-3 w-5 bg-mint align-middle" />
          Your usual range
        </span>
        <span>
          <span className="mr-2 inline-block size-2.5 rounded-full border border-ink bg-marigold align-middle" />
          Outside the range
        </span>
      </figcaption>
    </figure>
  );
}
