/** Made-up days of resting heart rate, used only for the example on the public pages. */
const days = [
  60, 61, 59, 60, 62, 61, 60, 58, 59, 61, 60, 62, 61, 59, 60, 61, 60, 59, 61, 62, 60, 61, 73, 74,
  66, 62, 60, 61,
];
const LOW = 57;
const HIGH = 64;
const W = 640;
const H = 260;
const x = (i: number) => (i / (days.length - 1)) * W;
const y = (v: number) => 30 + ((78 - v) / 26) * (H - 50);
const path = days.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
const odd = days.indexOf(Math.max(...days));

export function Trace({ labels = false }: { labels?: boolean }) {
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full overflow-visible" aria-hidden="true">
      <rect
        x="0"
        y={y(HIGH)}
        width={W}
        height={y(LOW) - y(HIGH)}
        rx="6"
        fill="var(--color-mint)"
        opacity="0.28"
      />
      <path
        className="trace-line"
        d={path}
        pathLength="1"
        fill="none"
        stroke="#fff"
        strokeWidth="3"
        strokeLinejoin="round"
        strokeLinecap="round"
      />
      <circle
        className="trace-mark"
        cx={x(odd)}
        cy={y(days[odd] ?? 0)}
        r="9"
        fill="var(--color-marigold)"
        stroke="var(--color-theatre)"
        strokeWidth="4"
      />
      {labels && (
        <g fontSize="21" fill="#fff">
          <text x="10" y={y(LOW) + 26}>
            Your usual range
          </text>
          <text
            className="trace-mark"
            x={x(odd) - 48}
            y={y(days[odd] ?? 0) + 6}
            textAnchor="end"
            fill="var(--color-marigold)"
            fontWeight="600"
          >
            Unusual for you
          </text>
        </g>
      )}
    </svg>
  );
}
