/** One value beside the person's own usual range. Decoration: the same facts are always in text. */
export function RangeMeter({
  value,
  low,
  high,
  dark = false,
}: {
  value: number;
  low: number;
  high: number;
  dark?: boolean;
}) {
  // The usual range fills the middle half, so every metric reads the same way.
  const width = high - low || Math.abs(high) || 1;
  const place = 25 + ((value - low) / width) * 50;
  const outside = value < low || value > high;
  return (
    <span
      aria-hidden="true"
      className={`relative block h-3 w-full rounded-full ${dark ? "bg-white/10" : "bg-canvas"}`}
    >
      <span
        className={`absolute inset-y-0 left-1/4 w-1/2 rounded-full ${dark ? "bg-white/25" : "bg-mint"}`}
      />
      <span
        style={{ left: `${Math.min(Math.max(place, 2), 98)}%` }}
        className={`absolute top-1/2 size-4 -translate-1/2 rounded-full border-2 ${dark ? "border-theatre" : "border-surface"} ${
          outside ? "bg-marigold" : dark ? "bg-white" : "bg-leaf"
        }`}
      />
    </span>
  );
}
