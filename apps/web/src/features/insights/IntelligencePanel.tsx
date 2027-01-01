import { BrainCircuit } from "lucide-react";
import { Link } from "react-router";

import type { Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { formatDate } from "../../components/format";
import { buttonClass } from "../../components/styles";
import { Loaded } from "../../components/ui";

const RECENT = 3;

/** The overview's short answer: is anything unusual for this person, and can that be trusted. */
export function IntelligencePanel() {
  const insights = useGet<Schemas["Insights"]>("/patient/insights");
  const whole = useGet<Schemas["Intelligence"]>("/patient/intelligence");
  const alerts = useGet<Schemas["AlertOut"][]>("/patient/alerts");
  return (
    <section className="on-dark flex flex-col rounded-2xl bg-theatre p-5 text-white sm:p-7">
      <h2 className="flex items-center gap-2.5 text-lg font-bold">
        <BrainCircuit size={22} aria-hidden />
        PulseIQ Intelligence
      </h2>
      <div className="mt-3">
        <Loaded query={insights} lines={2}>
          {({ summary, day }) => (
            <>
              <p className="text-xl leading-snug font-semibold">{summary}</p>
              {day && (
                <p className="mt-1 text-sm text-white/80">
                  {formatDate(day)}, compared with your own earlier days. Not a diagnosis.
                </p>
              )}
            </>
          )}
        </Loaded>
      </div>
      <Loaded query={whole} lines={2}>
        {({ standings }) => {
          const known = standings.filter(({ low }) => low !== null).length;
          const weak = standings.filter(({ trust }) => trust === "low").length;
          if (standings.length === 0) return null;
          return (
            <dl className="mt-5 grid grid-cols-2 gap-4 border-y border-theatre-line py-4">
              <div>
                <dt className="text-sm text-white/80">Usual range known</dt>
                <dd className="text-lg font-bold tabular-nums">
                  {known} of {standings.length} readings
                </dd>
              </div>
              <div>
                <dt className="text-sm text-white/80">Too little recent data</dt>
                <dd className="text-lg font-bold tabular-nums">
                  {weak === 0 ? "None" : `${weak} ${weak === 1 ? "reading" : "readings"}`}
                </dd>
              </div>
            </dl>
          );
        }}
      </Loaded>
      <h3 className="mt-5 font-semibold">Recent alerts</h3>
      <Loaded query={alerts} lines={2}>
        {(all) =>
          all.length === 0 ? (
            <p className="text-white/80">None in your latest 30 days of data.</p>
          ) : (
            <ul className="divide-y divide-theatre-line">
              {all.slice(0, RECENT).map((alert) => (
                <li key={alert.id} className="flex justify-between gap-4 py-2">
                  <span className="min-w-0 break-words">
                    {!alert.acknowledged_at && (
                      <span className="mr-2 rounded bg-marigold px-1.5 text-xs font-bold text-ink">
                        New
                      </span>
                    )}
                    {alert.title}
                  </span>
                  <span className="shrink-0 text-sm text-white/80">{formatDate(alert.day)}</span>
                </li>
              ))}
            </ul>
          )
        }
      </Loaded>
      <div className="mt-auto flex flex-wrap gap-3 pt-5">
        <Link to="/app/insights" className={buttonClass("ghost")}>
          See why
        </Link>
        <Link to="/app/alerts" className={buttonClass("ghost")}>
          All alerts
        </Link>
      </div>
    </section>
  );
}
