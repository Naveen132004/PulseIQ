import type { Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { formatDate } from "../../components/format";
import { Loaded } from "../../components/ui";

type Totals = Schemas["DayTotals"];

const weekday = (day: string) =>
  new Date(`${day}T00:00:00`).toLocaleDateString("en-IN", { weekday: "short" });

/** The last seven days of one thing the person logs. Every bar carries its own number. */
export function WeekBars({
  value,
  format,
  label,
}: {
  value: (day: Totals) => number;
  format: (value: number) => string;
  label: string;
}) {
  const week = useGet<Totals[]>("/patient/lifestyle/week");
  return (
    <Loaded query={week}>
      {(days) => {
        const highest = Math.max(...days.map(value), 0);
        if (highest === 0) return <p className="text-muted">Nothing logged in the last 7 days.</p>;
        return (
          <ul aria-label={label} className="flex items-end gap-2 sm:gap-4">
            {days.map((day) => {
              const amount = value(day);
              return (
                <li key={day.day} className="flex min-w-0 flex-1 flex-col items-center gap-1">
                  <span className="text-xs tabular-nums sm:text-sm">
                    <span className="sr-only">{formatDate(day.day)}: </span>
                    {amount ? format(amount) : "–"}
                  </span>
                  <span aria-hidden="true" className="flex h-32 w-full max-w-10 items-end">
                    <span
                      className="block w-full rounded-t bg-leaf"
                      style={{ height: `${(amount / highest) * 100}%` }}
                    />
                  </span>
                  <span aria-hidden="true" className="text-sm text-muted">
                    {weekday(day.day)}
                  </span>
                </li>
              );
            })}
          </ul>
        );
      }}
    </Loaded>
  );
}
