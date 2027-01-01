import { useState } from "react";
import { Link } from "react-router";

import type { Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { formatDate } from "../../components/format";
import { linkClass } from "../../components/styles";
import { Button, Loaded, Section } from "../../components/ui";
import { formatTime } from "../care/labels";
import { SleepNight } from "../live/SleepNight";
import { formatHours } from "./metrics";

const MORE = 14;
const MOST = 56; // the server gives at most 60

/** Nights from a device: bedtime, waking, and the stages when the device sends them. */
export function Nights() {
  const [count, setCount] = useState(MORE);
  const [chosen, setChosen] = useState<string>();
  const nights = useGet<Schemas["Night"][]>(`/patient/health/sleep?nights=${count}`);
  return (
    <Loaded query={nights} lines={6}>
      {(all) => {
        const night = all.find(({ day }) => day === chosen) ?? all[0];
        if (!night) {
          return (
            <p className="note">
              No night has been received from a device.{" "}
              <Link to="/app/devices" className={linkClass}>
                Connect a device
              </Link>{" "}
              or write down your sleep in the{" "}
              <Link to="/app/sleep" className={linkClass}>
                Sleep Tracker
              </Link>
              .
            </p>
          );
        }
        const staged = all.some(({ has_stages }) => has_stages);
        const stage = ({ has_stages, minutes }: Schemas["Night"], name: string) =>
          has_stages ? formatHours(minutes[name] ?? 0) : "–";
        return (
          <div className="grid grid-cols-1 gap-5">
            <Section title={night === all[0] ? "Latest night" : formatDate(night.day)}>
              <SleepNight night={night} />
            </Section>
            <Section title="Night by night">
              <div className="overflow-x-auto">
                <table className="w-full text-left tabular-nums">
                  <thead>
                    <tr className="border-b border-line text-sm text-muted">
                      <th className="py-2 pr-4 font-medium">Woke up on</th>
                      <th className="py-2 pr-4 font-medium">Asleep</th>
                      <th className="py-2 pr-4 font-medium">Bedtime</th>
                      <th className="py-2 pr-4 font-medium">Woke up</th>
                      {staged && (
                        <>
                          <th className="py-2 pr-4 font-medium max-sm:hidden">Deep</th>
                          <th className="py-2 font-medium max-sm:hidden">REM</th>
                        </>
                      )}
                    </tr>
                  </thead>
                  <tbody>
                    {all.map((item) => (
                      <tr key={item.day} className="border-b border-line last:border-0">
                        <td className="py-1 pr-4">
                          <button
                            type="button"
                            aria-pressed={item === night}
                            onClick={() => setChosen(item.day)}
                            className={`min-h-9 text-left ${linkClass} aria-pressed:font-bold aria-pressed:no-underline`}
                          >
                            {formatDate(item.day)}
                          </button>
                        </td>
                        <td className="py-1 pr-4 whitespace-nowrap">
                          {formatHours(item.asleep_minutes)}
                        </td>
                        <td className="py-1 pr-4 whitespace-nowrap">{formatTime(item.start)}</td>
                        <td className="py-1 pr-4 whitespace-nowrap">{formatTime(item.end)}</td>
                        {staged && (
                          <>
                            <td className="py-1 pr-4 whitespace-nowrap max-sm:hidden">
                              {stage(item, "deep")}
                            </td>
                            <td className="py-1 whitespace-nowrap max-sm:hidden">
                              {stage(item, "rem")}
                            </td>
                          </>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {all.length === count && count < MOST && (
                <Button
                  className="mt-3"
                  variant="secondary"
                  onClick={() => setCount(Math.min(count + MORE, MOST))}
                >
                  Show more nights
                </Button>
              )}
            </Section>
          </div>
        );
      }}
    </Loaded>
  );
}
