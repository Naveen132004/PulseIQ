import type { Schemas } from "../../api/client";
import { formatDate } from "../../components/format";
import { formatTime } from "../care/labels";
import { formatHours } from "../health/metrics";
import { describeWhere } from "./origins";

type Night = Schemas["Night"];
type Stage = Night["parts"][number]["stage"];

export const stageNames: Record<Stage, string> = {
  awake: "Awake",
  rem: "REM",
  core: "Light",
  deep: "Deep",
  asleep: "Asleep",
  in_bed: "In bed",
};
/** From awake at the top to the deepest sleep at the bottom. */
const rows: Stage[] = ["in_bed", "awake", "rem", "asleep", "core", "deep"];
const fills: Record<Stage, string> = {
  in_bed: "var(--color-line)",
  awake: "var(--color-marigold)",
  rem: "#5fb3a4",
  asleep: "var(--color-leaf)",
  core: "var(--color-leaf)",
  deep: "var(--color-theatre)",
};
const ROW = 30;
const LEFT = 64;

/** One night. Each row is a stage, so the colours only repeat what the position says. */
export function SleepNight({ night }: { night: Night }) {
  const W = window.innerWidth < 640 ? 380 : 720;
  const used = rows.filter((stage) => night.parts.some((part) => part.stage === stage));
  const t0 = Date.parse(night.start);
  const t1 = Date.parse(night.end);
  const x = (time: string) => LEFT + ((Date.parse(time) - t0) / (t1 - t0 || 1)) * (W - LEFT);
  const H = used.length * ROW + 24;
  const amounts = rows
    .filter((stage) => night.minutes[stage])
    .map((stage) => `${stageNames[stage]} ${formatHours(night.minutes[stage] ?? 0)}`);
  return (
    <div>
      <p className="text-3xl font-bold tabular-nums">{formatHours(night.asleep_minutes)} asleep</p>
      <p className="text-muted">
        Night ending {formatDate(night.day)}, {formatTime(night.start)} to {formatTime(night.end)}.{" "}
        {describeWhere(night.where)}.
      </p>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="mt-3 w-full"
        role="img"
        aria-label={`Sleep through the night. ${amounts.join(", ")}`}
      >
        {used.map((stage, row) => (
          <g key={stage}>
            <text x="0" y={row * ROW + 20} fontSize="13" fill="var(--color-muted)">
              {stageNames[stage]}
            </text>
            <line
              x1={LEFT}
              x2={W}
              y1={(row + 1) * ROW}
              y2={(row + 1) * ROW}
              stroke="var(--color-line)"
            />
            {night.parts
              .filter((part) => part.stage === stage)
              .map((part) => (
                <rect
                  key={part.start}
                  x={x(part.start)}
                  y={row * ROW + 6}
                  width={Math.max(x(part.end) - x(part.start), 1.5)}
                  height={ROW - 12}
                  rx="2"
                  fill={fills[stage]}
                />
              ))}
          </g>
        ))}
        <text x={LEFT} y={H - 6} fontSize="12" fill="var(--color-muted)">
          {formatTime(night.start)}
        </text>
        <text x={W} y={H - 6} textAnchor="end" fontSize="12" fill="var(--color-muted)">
          {formatTime(night.end)}
        </text>
      </svg>
      <p className="mt-2">{amounts.join(", ")}</p>
      {!night.has_stages && (
        <p className="mt-1 text-sm text-muted">
          The device recorded that you slept, but not the stages.
        </p>
      )}
    </div>
  );
}
