import { useState } from "react";

import type { Schemas } from "../../api/client";
import { roundStep } from "../../components/chart";
import { formatDateTime } from "../../components/format";
import { formatValue, type Metric } from "../health/metrics";

type History = Schemas["History"];

const H = 240;
const PAD = { top: 12, right: 12, bottom: 28, left: 46 };
const SHORTEST_GAP_MS = 30 * 60_000;

/** Readings through the day. The line breaks where nothing was measured, so no value is implied. */
export function MomentChart({ history, dark = false }: { history: History; dark?: boolean }) {
  const W = window.innerWidth < 640 ? 380 : 720;
  const [hovered, setHovered] = useState<number | null>(null);
  const { points, metric, unit } = history;
  const t0 = Date.parse(history.since);
  const t1 = Date.parse(history.until);
  if (points.length === 0) {
    return (
      <p className={dark ? "text-white/85" : "text-muted"}>Nothing was measured in this period.</p>
    );
  }
  const ink = dark ? "rgb(255 255 255 / 0.85)" : "var(--color-muted)";
  const grid = dark ? "var(--color-theatre-line)" : "var(--color-line)";
  const stroke = dark ? "#fff" : "var(--color-leaf)";
  const band = dark ? "rgb(255 255 255 / 0.18)" : "var(--color-mint)";

  const lowest = Math.min(...points.map((point) => point.low));
  const highest = Math.max(...points.map((point) => point.high));
  const margin = Math.max((highest - lowest) * 0.1, 2);
  const y0 = Math.max(lowest - margin, 0);
  const y1 = unit === "%" ? Math.min(highest + margin, 100) : highest + margin;
  const x = (t: number) => PAD.left + ((t - t0) / (t1 - t0)) * (W - PAD.left - PAD.right);
  const y = (v: number) => PAD.top + (1 - (v - y0) / (y1 - y0 || 1)) * (H - PAD.top - PAD.bottom);
  const placed = points.map((point) => ({ point, t: Date.parse(point.at) }));

  const gap = Math.max(SHORTEST_GAP_MS, (t1 - t0) / 40);
  const runs: (typeof placed)[] = [];
  for (const item of placed) {
    const run = runs[runs.length - 1];
    const before = run?.[run.length - 1];
    if (run && before && item.t - before.t <= gap) run.push(item);
    else runs.push([item]);
  }
  const step = roundStep((y1 - y0) / 4, false);
  const ticks: number[] = [];
  for (let tick = Math.ceil(y0 / step) * step; tick <= y1; tick += step) ticks.push(tick);
  const shown = hovered === null ? null : (placed[hovered] ?? null);
  const marks = [0, 0.5, 1].map((part) => t0 + part * (t1 - t0));
  const longerThanADay = t1 - t0 > 25 * 3_600_000;
  const describe = (t: number) =>
    new Date(t).toLocaleString(
      "en-IN",
      longerThanADay ? { day: "numeric", month: "short" } : { timeStyle: "short" },
    );

  function onMove(event: React.PointerEvent<SVGRectElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const t = t0 + ((event.clientX - box.left) / box.width) * (t1 - t0);
    let nearest = 0;
    placed.forEach((item, i) => {
      if (Math.abs(item.t - t) < Math.abs((placed[nearest]?.t ?? 0) - t)) nearest = i;
    });
    setHovered(nearest);
  }

  return (
    <figure>
      <p className={`min-h-7 ${dark ? "text-white/85" : "text-muted"}`}>
        {shown
          ? `${formatDateTime(shown.point.at)}: ${reading(metric, shown.point, unit)}`
          : `Lowest ${formatValue(metric, lowest, unit)}, highest ${formatValue(metric, highest, unit)}`}
      </p>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full"
        role="img"
        aria-label={`${points.length} points between ${formatDateTime(history.since)} and ${formatDateTime(history.until)}, lowest ${formatValue(metric, lowest, unit)}, highest ${formatValue(metric, highest, unit)}`}
      >
        {ticks.map((tick) => (
          <g key={tick}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(tick)} y2={y(tick)} stroke={grid} />
            <text x={PAD.left - 8} y={y(tick) + 4} textAnchor="end" fontSize="12" fill={ink}>
              {Math.round(tick * 10) / 10}
            </text>
          </g>
        ))}
        {marks.map((t, i) => (
          <text
            key={t}
            x={x(t)}
            y={H - 8}
            textAnchor={i === 0 ? "start" : i === 2 ? "end" : "middle"}
            fontSize="12"
            fill={ink}
          >
            {describe(t)}
          </text>
        ))}
        {runs.map((run) => {
          const first = run[0];
          if (!first) return null;
          if (run.length === 1) {
            return (
              <circle key={first.t} cx={x(first.t)} cy={y(first.point.value)} r="4" fill={stroke} />
            );
          }
          const top = run.map(({ t, point }) => `${x(t)},${y(point.high)}`);
          const bottom = run.map(({ t, point }) => `${x(t)},${y(point.low)}`).reverse();
          return (
            <g key={first.t}>
              <path d={`M${top.join("L")}L${bottom.join("L")}Z`} fill={band} />
              <path
                d={`M${run.map(({ t, point }) => `${x(t)},${y(point.value)}`).join("L")}`}
                fill="none"
                stroke={stroke}
                strokeWidth="2"
                strokeLinejoin="round"
              />
            </g>
          );
        })}
        {shown && (
          <g>
            <line
              x1={x(shown.t)}
              x2={x(shown.t)}
              y1={PAD.top}
              y2={H - PAD.bottom}
              stroke={ink}
              strokeDasharray="3 3"
            />
            <circle cx={x(shown.t)} cy={y(shown.point.value)} r="5" fill={stroke} />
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
    </figure>
  );
}

function reading(metric: Metric, point: History["points"][number], unit: string) {
  const value = formatValue(metric, point.value, unit);
  return point.samples === 1
    ? value
    : `${value} on average, ${formatValue(metric, point.low, unit)} to ${formatValue(metric, point.high, unit)}`;
}
