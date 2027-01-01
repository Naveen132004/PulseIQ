import { Link, useSearchParams } from "react-router";

import type { Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { formatDate } from "../../components/format";
import { RangeMeter } from "../../components/RangeMeter";
import { linkClass } from "../../components/styles";
import { Loaded, Section } from "../../components/ui";
import { Choices } from "../health/GroupChart";
import { formatValue, metricLabels, type Metric } from "../health/metrics";
import { Baselines, HowItDecides, PastEvents } from "./IntelligenceViews";
import { levels } from "./levels";

type Insights = Schemas["Insights"];
type Change = Insights["changes"][number];

const Names = ({ metrics }: { metrics: Metric[] }) =>
  metrics.map((metric) => metricLabels[metric]).join(", ");

function ChangeRow({ change }: { change: Change }) {
  const show = (value: number) => formatValue(change.metric, value, change.unit);
  return (
    <li className="py-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <h3 className="text-lg font-semibold">
          {metricLabels[change.metric]} {change.direction} your usual range
        </h3>
        <span className="text-2xl font-bold tabular-nums">{show(change.value)}</span>
      </div>
      <div className="my-3 max-w-md">
        <RangeMeter value={change.value} low={change.low} high={change.high} />
      </div>
      <p>
        Your usual range was {show(change.low)} to {show(change.high)}, with {show(change.median)}{" "}
        in the middle.
        {(change.days_in_a_row ?? 0) > 1 &&
          ` It has been outside it ${change.days_in_a_row} days in a row.`}
      </p>
      <p className="mt-1 text-muted">
        <span className="font-semibold">
          {change.reliability.level === "good" ? "Reliable data." : "Limited data."}
        </span>{" "}
        {change.reliability.reasons.join(". ")}
      </p>
      {!change.raises_alerts && (
        <p className="mt-1 text-sm text-muted">This kind of reading never raises an alert.</p>
      )}
    </li>
  );
}

function Found({ insights }: { insights: Insights }) {
  if (!insights.day) {
    return (
      <p className="note">
        {insights.summary}{" "}
        <Link to="/app/devices" className={linkClass}>
          Connect a device
        </Link>{" "}
        or{" "}
        <Link to="/app/health#by-hand" className={linkClass}>
          enter a reading by hand
        </Link>
        .
      </p>
    );
  }
  const level = insights.level && levels[insights.level];
  return (
    <div className="space-y-5">
      <section className="on-dark strip rounded-3xl bg-theatre p-5 text-white sm:p-8">
        <p className="flex flex-wrap items-center gap-3 text-white/85">
          {level && (
            <span className={`rounded-lg px-2.5 py-0.5 font-semibold ${level.style}`}>
              {level.label}
            </span>
          )}
          {formatDate(insights.day)}, the newest day that could be compared
        </p>
        <p className="mt-3 max-w-3xl text-xl font-semibold sm:text-2xl">{insights.summary}</p>
      </section>
      <Section title="What changed">
        {insights.changes.length === 0 ? (
          <p className="text-muted">Nothing was outside your usual range that day.</p>
        ) : (
          <ul className="divide-y divide-line">
            {insights.changes.map((change) => (
              <ChangeRow key={change.metric} change={change} />
            ))}
          </ul>
        )}
        {insights.steady.length > 0 && (
          <p className="mt-3">
            <span className="font-semibold">Within your usual range:</span>{" "}
            <Names metrics={insights.steady} />
          </p>
        )}
        {insights.learning.length > 0 && (
          <p className="mt-2 text-muted">
            <span className="font-semibold">Not enough days yet to know your usual range:</span>{" "}
            <Names metrics={insights.learning} />
          </p>
        )}
      </Section>
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Section title="What was weighed">
          {insights.context.length > 0 && (
            <ul className="mb-3 list-inside list-disc space-y-1">
              {insights.context.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          )}
          {insights.steps.length > 0 ? (
            <ol className="list-inside list-decimal space-y-1">
              {insights.steps.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ol>
          ) : (
            <p className="text-muted">No reading was unusual enough to weigh anything.</p>
          )}
          <p className="mt-3 text-sm text-muted">
            These are the same fixed rules that decide your{" "}
            <Link to="/app/alerts" className={linkClass}>
              Health Alerts
            </Link>
            .
          </p>
        </Section>
        <Section title="Also on record around that day">
          {insights.background.length === 0 ? (
            <p className="text-muted">
              Nothing. Medicines, conditions, symptoms, food, water and activity you add are shown
              here.
            </p>
          ) : (
            <ul className="list-inside list-disc space-y-1">
              {insights.background.map(({ text }) => (
                <li key={text} className="break-words">
                  {text}
                </li>
              ))}
            </ul>
          )}
          <p className="mt-3 text-sm text-muted">
            PulseIQ can't tell whether any of this is connected with the change. It may help you
            remember the day, or explain it to a doctor.
          </p>
        </Section>
      </div>
      <Section title="This week and the four weeks before">
        {insights.week.length === 0 ? (
          <p className="text-muted">Not enough complete days to compare yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[30rem] text-left">
              <thead>
                <tr className="border-b border-line">
                  <th className="py-2 pr-4">Reading</th>
                  <th className="py-2 pr-4">This week, on average</th>
                  <th className="py-2 pr-4">Four weeks before</th>
                  <th className="py-2">Difference</th>
                </tr>
              </thead>
              <tbody>
                {insights.week.map((row) => (
                  <tr key={row.metric} className="border-b border-line tabular-nums">
                    <td className="py-2 pr-4 font-medium">{metricLabels[row.metric]}</td>
                    <td className="py-2 pr-4">
                      {formatValue(row.metric, row.this_week, row.unit)}
                      <span className="text-muted">
                        {" "}
                        ({row.days} {row.days === 1 ? "day" : "days"})
                      </span>
                    </td>
                    <td className="py-2 pr-4">{formatValue(row.metric, row.earlier, row.unit)}</td>
                    <td className="py-2">{signed(row.percent)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>
    </div>
  );
}

const signed = (percent: number) => {
  const whole = Math.round(percent);
  return whole === 0 ? "About the same" : `${Math.abs(whole)}% ${whole > 0 ? "higher" : "lower"}`;
};

const views = [
  ["day", "Latest day"],
  ["ranges", "Your usual ranges"],
  ["past", "Past unusual days"],
  ["method", "How it decides"],
] as const;
type View = (typeof views)[number][0];

/** Insights and the whole picture are loaded apart, so the first view doesn't wait for both. */
function WholePicture({ view }: { view: Exclude<View, "day"> }) {
  const whole = useGet<Schemas["Intelligence"]>("/patient/intelligence");
  const View = { ranges: Baselines, past: PastEvents, method: HowItDecides }[view];
  return (
    <Loaded query={whole} lines={6}>
      {(found) => <View whole={found} />}
    </Loaded>
  );
}

function LatestDay() {
  const insights = useGet<Insights>("/patient/insights");
  return (
    <Loaded query={insights} lines={6}>
      {(found) => <Found insights={found} />}
    </Loaded>
  );
}

export function InsightsPage() {
  const [params, setParams] = useSearchParams();
  const view = views.find(([key]) => key === params.get("view"))?.[0] ?? "day";
  return (
    <>
      <h1 className="page-title">PulseIQ Intelligence</h1>
      <p className="mt-2 mb-5 max-w-2xl text-muted">
        What changed in your readings, what it was compared with, and how far to trust it. This is
        worked out from your own data, not written by an AI model, and it is not a diagnosis. To ask
        about it in your own words, open the{" "}
        <Link to="/app/assistant" className={linkClass}>
          AI Health Assistant
        </Link>
        .
      </p>
      <div className="mb-5">
        <Choices
          label="Show"
          options={views}
          value={view}
          onChange={(next) => setParams(next === "day" ? {} : { view: next })}
        />
      </div>
      {view === "day" ? <LatestDay /> : <WholePicture view={view} />}
    </>
  );
}
