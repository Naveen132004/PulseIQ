import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { formatDate, formatDateTime } from "../../components/format";
import { RangeMeter } from "../../components/RangeMeter";
import { Button, ErrorMessage, Loaded } from "../../components/ui";
import { formatValue, metricLabels, type Metric } from "../health/metrics";

type Alert = Schemas["AlertOut"];
interface Signal {
  metric: Metric;
  value: number;
  median: number;
  low: number;
  high: number;
  days_in_a_row: number;
  baseline_days: number;
}

const levels: Record<Alert["level"], { label: string; style: string }> = {
  notice: { label: "For your awareness", style: "bg-mint text-leaf-dark" },
  attention: { label: "Worth a look", style: "bg-marigold text-ink" },
  important: { label: "Important", style: "bg-critical text-white" },
};
const contexts: Record<string, string> = {
  more_steps_than_usual: "You walked more than usual around this day.",
  logged_vigorous_activity: "You logged vigorous activity around this day.",
  logged_symptoms: "You logged symptoms around this day.",
};
const units: Record<Metric, string> = {
  heart_rate: "bpm",
  resting_heart_rate: "bpm",
  hrv_sdnn: "ms",
  respiratory_rate: "breaths/min",
  spo2: "%",
  steps: "steps",
  sleep: "min",
};

function Evidence({ alert }: { alert: Alert }) {
  const signals = (alert.evidence.signals ?? []) as Signal[];
  const context = (alert.evidence.context ?? []) as string[];
  const steps = (alert.evidence.steps ?? []) as string[];
  const show = (metric: Metric, value: number) => formatValue(metric, value, units[metric]);
  return (
    <details className="mt-3">
      <summary className="cursor-pointer text-leaf underline underline-offset-4 hover:text-leaf-dark">
        Why am I seeing this?
      </summary>
      <div className="mt-2 space-y-3 rounded-xl bg-canvas p-4">
        <ul className="space-y-2">
          {signals.map((signal) => (
            <li key={signal.metric}>
              <span className="mb-2 block max-w-xs pt-1">
                <RangeMeter value={signal.value} low={signal.low} high={signal.high} />
              </span>
              <span className="font-medium">{metricLabels[signal.metric]}:</span>{" "}
              {show(signal.metric, signal.value)}. Your usual range was{" "}
              {show(signal.metric, signal.low)} to {show(signal.metric, signal.high)} (middle{" "}
              {show(signal.metric, signal.median)}), worked out from the {signal.baseline_days}{" "}
              usable days before it.
              {signal.days_in_a_row > 1 &&
                ` Outside the range ${signal.days_in_a_row} days in a row.`}
            </li>
          ))}
        </ul>
        {context.length > 0 && (
          <ul className="list-inside list-disc">
            {context.map((code) => (
              <li key={code}>{contexts[code] ?? code}</li>
            ))}
          </ul>
        )}
        <p className="text-sm text-muted">
          How the level was decided: {steps.join("; then ")}. Fixed rules decided this (version{" "}
          {alert.engine_version}); no AI model was involved.
        </p>
      </div>
    </details>
  );
}

function Card({ alert }: { alert: Alert }) {
  const acknowledge = useAction((feedback: Alert["feedback"]) =>
    send("POST", `/patient/alerts/${alert.id}/acknowledge`, { feedback }),
  );
  const level = levels[alert.level];
  return (
    <li className="card">
      <p className="flex flex-wrap items-center gap-3 text-muted">
        <span className={`rounded-lg px-2.5 py-0.5 font-semibold ${level.style}`}>
          {level.label}
        </span>
        {formatDate(alert.day)}
      </p>
      <h2 className="mt-3 text-xl font-bold break-words">{alert.title}</h2>
      <p className="mt-2 break-words">{alert.message}</p>
      <Evidence alert={alert} />
      <div className="mt-4 flex flex-wrap items-center gap-2">
        {alert.acknowledged_at ? (
          <p className="text-muted">
            Read {formatDateTime(alert.acknowledged_at)}
            {alert.feedback && `. You said this was ${alert.feedback}`}
          </p>
        ) : (
          <>
            <Button disabled={acknowledge.isPending} onClick={() => acknowledge.mutate("expected")}>
              I know why
            </Button>
            <Button
              variant="secondary"
              disabled={acknowledge.isPending}
              onClick={() => acknowledge.mutate("unexpected")}
            >
              I don't know why
            </Button>
            <Button
              variant="secondary"
              disabled={acknowledge.isPending}
              onClick={() => acknowledge.mutate(null)}
            >
              Mark as read
            </Button>
          </>
        )}
      </div>
      <ErrorMessage error={acknowledge.error} />
    </li>
  );
}

export function AlertsPage() {
  const alerts = useGet<Alert[]>("/patient/alerts");
  return (
    <>
      <h1 className="page-title">Alerts</h1>
      <p className="mt-2 mb-6 max-w-2xl text-muted">
        PulseIQ compares each day of readings with your own usual range. An alert is information,
        not a diagnosis, and it never contacts anyone. Alerts are worked out when you import data or
        enter a reading by hand.
      </p>
      <Loaded query={alerts}>
        {(items) =>
          items.length === 0 ? (
            <p className="text-muted">
              No alerts. Nothing in your latest 30 days of data was far enough outside your usual
              range, or there isn't enough data yet.
            </p>
          ) : (
            <ul className="space-y-4">
              {items.map((alert) => (
                <Card key={alert.id} alert={alert} />
              ))}
            </ul>
          )
        }
      </Loaded>
    </>
  );
}
