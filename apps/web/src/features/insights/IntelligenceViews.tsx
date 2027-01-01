import type { Schemas } from "../../api/client";
import { formatDate } from "../../components/format";
import { RangeMeter } from "../../components/RangeMeter";
import { Section, Tip } from "../../components/ui";
import { formatValue, metricLabels, positionText } from "../health/metrics";
import { levels } from "./levels";

type Whole = Schemas["Intelligence"];
type Standing = Whole["standings"][number];
type Method = Whole["methods"][number]["method"];

const known: Record<Standing["status"], string> = {
  none: "Not compared",
  learning: "Still learning",
  young: "New, from few days",
  established: "Established",
};
const trust: Record<Standing["trust"], string> = { good: "Good", fair: "Fair", low: "Low" };

function StandingRow({ item }: { item: Standing }) {
  const show = (value: number) => formatValue(item.metric, value, item.unit);
  const { low, high, median } = item;
  return (
    <li className="grid items-center gap-x-8 gap-y-3 py-4 md:grid-cols-[minmax(0,1.1fr)_minmax(0,1.3fr)_minmax(0,1fr)]">
      <div>
        <h3 className="font-semibold">{metricLabels[item.metric]}</h3>
        <p className="text-sm text-muted">
          {known[item.status]}
          {item.status === "learning"
            ? `: ${item.days_used} of ${item.days_needed} full days`
            : `, ${item.days_used} days used`}
        </p>
      </div>
      <div>
        {low !== null && high !== null && median !== null ? (
          <>
            <RangeMeter value={item.latest} low={low} high={high} />
            <p className="mt-1.5 text-sm">
              Usual {show(low)} to {show(high)}. Latest {show(item.latest)}
              {item.position && `, ${positionText(item.position).toLowerCase()}`}
            </p>
          </>
        ) : (
          <p className="text-sm text-muted">Latest {show(item.latest)}. No usual range yet.</p>
        )}
      </div>
      <p className="text-sm">
        <span className="font-semibold">Data quality: {trust[item.trust]}.</span>{" "}
        <span className="text-muted">
          {item.full_days} full, {item.partial_days} partial, {item.missing_days} missing of 28 days
          {item.days_by_hand > 0 && `; ${item.days_by_hand} typed in`}
          {!item.raises_alerts && ". Never raises an alert"}
        </span>
      </p>
    </li>
  );
}

export function Baselines({ whole }: { whole: Whole }) {
  return (
    <Section
      title="Your usual ranges"
      action={
        <Tip about="usual ranges">
          {
            "Worked out from your own previous 28 days: the middle value, and how much your days normally differ from it. Partial days are left out."
          }
        </Tip>
      }
    >
      {whole.standings.length === 0 ? (
        <p className="text-muted">
          Nothing received yet. After 7 full days of a reading, its usual range appears here.
        </p>
      ) : (
        <ul className="divide-y divide-line">
          {whole.standings.map((item) => (
            <StandingRow key={item.metric} item={item} />
          ))}
        </ul>
      )}
    </Section>
  );
}

export function PastEvents({ whole }: { whole: Whole }) {
  return (
    <Section title="Past unusual days">
      {whole.events.length === 0 ? (
        <p className="text-muted">None found in your data.</p>
      ) : (
        <ol className="divide-y divide-line">
          {whole.events.map((event) => (
            <li key={`${event.day}${event.title}`} className="py-4">
              <p className="flex flex-wrap items-center gap-3">
                <span className="text-muted">{formatDate(event.day)}</span>
                <span
                  className={`rounded-md px-2 py-0.5 text-sm font-semibold ${event.level ? levels[event.level].style : "border border-control text-muted"}`}
                >
                  {event.level ? levels[event.level].label : "Second opinion only, no alert"}
                </span>
              </p>
              <h3 className="mt-1.5 font-semibold break-words">{event.title}</h3>
              <p className="mt-0.5 max-w-3xl break-words text-muted">{event.explanation}</p>
              {event.level && event.model_agrees !== null && (
                <p className="mt-1 text-sm">
                  {event.model_agrees
                    ? "The machine learning model also found this day unusual."
                    : "The machine learning model did not find this day unusual."}
                </p>
              )}
            </li>
          ))}
        </ol>
      )}
    </Section>
  );
}

const methods: Record<Method, { name: string; how: string }> = {
  context_aware: {
    name: "PulseIQ's rules",
    how: "Your usual range, then how long it lasts, what else changed, activity, symptoms and data quality. This one decides your alerts.",
  },
  personal_baseline: {
    name: "Usual range alone",
    how: "Any day outside your usual range, with nothing else weighed.",
  },
  fixed_limits: { name: "Fixed limits", how: "The same limits for everybody." },
  machine_learning: {
    name: "Machine learning",
    how: "An isolation forest trained only on your own earlier days, looking at all readings together.",
  },
};

function SecondOpinion({ model }: { model: Whole["model"] }) {
  if (model.status === "learning") {
    return (
      <p>
        The model is still learning: {model.days_learned} of the {model.days_needed} days it needs,
        each with at least three kinds of readings.
      </p>
    );
  }
  if (model.status === "not_enough_that_day" || model.score === null || model.needed === null) {
    return <p>Your newest day has too few kinds of readings for the model to judge it.</p>;
  }
  return (
    <>
      <p className="text-lg font-semibold">
        {model.unusual
          ? "It finds this day unusual for you."
          : "It finds this day ordinary for you."}
      </p>
      <p className="mt-1 text-muted">
        {model.day && `${formatDate(model.day)}. `}Score {model.score.toFixed(2)}; it counts as
        unusual from {model.needed.toFixed(2)}. Learned from {model.days_learned} of your earlier
        days. The score says how different the day is, not how ill you are.
      </p>
      {model.parts.length > 0 && (
        <>
          <h3 className="mt-4 font-semibold">What differed most</h3>
          <ul className="mt-2 max-w-lg space-y-2">
            {model.parts.map((part) => (
              <li key={part.metric} className="grid grid-cols-[11rem_1fr_3rem] items-center gap-3">
                <span>{metricLabels[part.metric]}</span>
                <span aria-hidden="true" className="h-2 rounded-full bg-canvas">
                  <span
                    className="block h-full rounded-full bg-leaf"
                    style={{ width: `${Math.round(part.share * 100)}%` }}
                  />
                </span>
                <span className="text-right text-sm tabular-nums">
                  {Math.round(part.share * 100)}%
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  );
}

export function HowItDecides({ whole }: { whole: Whole }) {
  const order: Method[] = [
    "context_aware",
    "personal_baseline",
    "fixed_limits",
    "machine_learning",
  ];
  return (
    <div className="space-y-5">
      <Section title="A second opinion from machine learning">
        <SecondOpinion model={whole.model} />
        <p className="mt-4 max-w-3xl text-sm text-muted">
          This model never raises an alert and never starts an SOS. In PulseIQ's tests on made-up
          data it missed most of the events when used alone, so the rules decide.
        </p>
      </Section>
      <Section title="Four methods on your last 30 days">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[34rem] text-left">
            <thead>
              <tr className="border-b border-line text-sm text-muted">
                <th className="py-2 pr-4 font-medium">Method</th>
                <th className="py-2 pr-4 font-medium">Days judged</th>
                <th className="py-2 font-medium">Days marked</th>
              </tr>
            </thead>
            <tbody>
              {order.map((method) => {
                const count = whole.methods.find((item) => item.method === method);
                return (
                  <tr key={method} className="border-b border-line align-top last:border-0">
                    <td className="py-3 pr-4">
                      <span className="font-semibold">{methods[method].name}</span>
                      <span className="block max-w-xl text-sm text-muted">
                        {methods[method].how}
                      </span>
                    </td>
                    <td className="py-3 pr-4 tabular-nums">{count?.days_judged ?? 0}</td>
                    <td className="py-3 font-bold tabular-nums">{count?.days_flagged ?? 0}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="mt-3 max-w-3xl text-sm text-muted">
          These are counts, not accuracy. Nobody can tell from your data alone which marked days
          really meant something, so more or fewer days is not better or worse.
        </p>
        <p className="mt-2 text-sm text-muted">
          Rules version {whole.engine_version}, model version {whole.model_version}.
        </p>
      </Section>
    </div>
  );
}
