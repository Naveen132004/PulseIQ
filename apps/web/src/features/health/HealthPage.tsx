import { useRef, useState } from "react";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { ConfirmButton } from "../../components/ConfirmButton";
import { formatDate, formatDateTime, formatDay } from "../../components/format";
import { RangeMeter } from "../../components/RangeMeter";
import { Button, ErrorMessage, Loaded, Section } from "../../components/ui";
import { describePosition, formatValue, metricLabels, metricNotes, type Metric } from "./metrics";
import { ManualReadings } from "./ManualReadings";
import { TrendChart } from "./TrendChart";

type Import = Schemas["ImportOut"];
type Overview = Schemas["MetricOverview"];

const reasons: Record<string, string> = {
  out_of_range: "value not physically possible",
  not_a_number: "value is not a number",
  unexpected_unit: "unexpected unit",
  ends_before_it_starts: "ends before it starts",
  in_the_future: "dated in the future",
  too_old: "dated before 2000",
  unreadable_time: "unreadable date",
  too_fast: "more steps than is possible in the time",
  longer_than_a_day: "longer than a day",
  unknown_sleep_stage: "unknown sleep stage",
  no_duration: "no duration",
};

function ImportResult({ result }: { result: Import }) {
  const rejected = Object.entries(result.rejected);
  return (
    <div role="status" className="note">
      <p className="font-medium">{result.added.toLocaleString("en-IN")} new readings added.</p>
      <ul className="mt-1 list-inside list-disc">
        <li>Already stored, so skipped: {result.duplicates.toLocaleString("en-IN")}.</li>
        <li>Of kinds PulseIQ does not use yet: {result.unsupported.toLocaleString("en-IN")}.</li>
        <li>
          {rejected.length === 0
            ? "None failed the checks."
            : `Refused: ${rejected.map(([reason, count]) => `${count} (${reasons[reason] ?? reason})`).join(", ")}.`}
        </li>
      </ul>
    </div>
  );
}

function ImportForm() {
  const input = useRef<HTMLInputElement>(null);
  const [result, setResult] = useState<Import | null>(null);
  const upload = useAction(async (file: File) => {
    const body = new FormData();
    body.append("file", file);
    setResult((await (await send("POST", "/patient/health/imports", body)).json()) as Import);
    if (input.current) input.current.value = "";
  });
  return (
    <form
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        const file = input.current?.files?.[0];
        if (file) upload.mutate(file);
      }}
    >
      <ol className="list-inside list-decimal space-y-1 text-muted">
        <li>On your iPhone, open the Health app and tap your picture, top right.</li>
        <li>Tap “Export All Health Data” and save the file.</li>
        <li>Choose that file (export.zip) here.</li>
      </ol>
      <label className="block font-medium">
        Apple Health export
        <input
          ref={input}
          type="file"
          name="file"
          required
          accept=".zip,.xml,application/zip,text/xml"
          className="mt-1 block w-full control font-normal"
        />
      </label>
      <p className="text-sm text-muted">
        The file is read once and not kept. PulseIQ stores heart rate, resting heart rate, heart
        rate variability, breathing rate, blood oxygen, steps and sleep. Importing the same file
        again adds nothing. This is not a live connection to your watch.
      </p>
      <ErrorMessage error={upload.error} />
      <Button type="submit" disabled={upload.isPending}>
        {upload.isPending ? "Reading the file… this can take a minute" : "Import"}
      </Button>
      {result && <ImportResult result={result} />}
    </form>
  );
}

const ranges = [
  [30, "30 days"],
  [90, "90 days"],
  [365, "1 year"],
] as const;

function Trend({ line }: { line: Overview }) {
  const [days, setDays] = useState<number>(90);
  const trend = useGet<Schemas["Trend"]>(`/patient/health/trends/${line.metric}?days=${days}`);
  return (
    <Section title={metricLabels[line.metric]}>
      <div className="mb-3 flex flex-wrap items-center gap-2" role="group" aria-label="Period">
        {ranges.map(([value, label]) => (
          <Button
            key={value}
            variant={value === days ? "primary" : "secondary"}
            aria-pressed={value === days}
            onClick={() => setDays(value)}
          >
            {label}
          </Button>
        ))}
      </div>
      <Loaded query={trend}>
        {({ points, unit }) => (
          <>
            <TrendChart metric={line.metric} unit={unit} points={points} />
            <p className="mt-3 text-sm text-muted">
              {metricNotes[line.metric]} The usual range is worked out from your own previous 28
              days and never from later days. It is not a medical normal range, and a day outside it
              is not a diagnosis.
              {line.missing_days > 0 &&
                ` ${line.missing_days} days between ${formatDate(line.first_day)} and ${formatDate(line.last_day)} have no data.`}
            </p>
            <details className="mt-3">
              <summary className="cursor-pointer text-leaf underline underline-offset-4 hover:text-leaf-dark">
                Show as a table
              </summary>
              <div className="mt-2 max-h-80 overflow-auto">
                <table className="w-full text-left">
                  <thead>
                    <tr className="border-b border-line">
                      <th className="py-1 pr-3">Day</th>
                      <th className="py-1 pr-3">Value</th>
                      <th className="py-1">Compared with usual</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[...points].reverse().map((point) => (
                      <tr key={point.day} className="border-b border-line">
                        <td className="py-1 pr-3">{formatDate(point.day)}</td>
                        <td className="py-1 pr-3">{formatValue(line.metric, point.value, unit)}</td>
                        <td className="py-1">{describePosition(point)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          </>
        )}
      </Loaded>
    </Section>
  );
}

function Readings({ lines }: { lines: Overview[] }) {
  const [chosen, setChosen] = useState<Metric | null>(null);
  const line = lines.find((item) => item.metric === chosen) ?? lines[0];
  if (!line) return null;
  return (
    <>
      <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {lines.map((item) => (
          <li key={item.metric}>
            <button
              type="button"
              aria-pressed={item.metric === line.metric}
              onClick={() => setChosen(item.metric)}
              className="h-full w-full rounded-2xl border-2 border-transparent bg-surface p-4 text-left transition-colors hover:border-line aria-pressed:border-leaf"
            >
              <span className="block text-muted">{metricLabels[item.metric]}</span>
              <span className="mb-3 block text-2xl font-bold tabular-nums">
                {formatValue(item.metric, item.latest.value, item.unit)}
              </span>
              {item.latest.position && item.latest.baseline && (
                <RangeMeter
                  value={item.latest.value}
                  low={item.latest.baseline.low}
                  high={item.latest.baseline.high}
                />
              )}
              <span className="mt-2 block font-medium">{describePosition(item.latest)}</span>
              <span className="block text-sm text-muted">{formatDate(item.latest.day)}</span>
            </button>
          </li>
        ))}
      </ul>
      <Trend key={line.metric} line={line} />
    </>
  );
}

export function HealthPage() {
  const overview = useGet<Overview[]>("/patient/health/overview");
  const imports = useGet<Import[]>("/patient/health/imports");
  const remove = useAction(() => send("DELETE", "/patient/health/data"));
  return (
    <>
      <h1 className="page-title">Health data</h1>
      <p className="mt-2 mb-6 max-w-2xl text-muted">
        Readings from your watch and phone or entered by hand, one value per day, beside your own
        usual range. PulseIQ is for awareness and does not diagnose.
      </p>
      <div className="space-y-5">
        <Loaded query={overview}>
          {(lines) =>
            lines.length === 0 ? (
              <p className="note">
                No readings yet. Import an Apple Health export below, or enter a reading by hand, to
                see your trends.
              </p>
            ) : (
              <Readings lines={lines} />
            )
          }
        </Loaded>
        <Section title="Import from Apple Health">
          <ImportForm />
        </Section>
        <ManualReadings />
        <Section title="Imports">
          <Loaded query={imports}>
            {(items) =>
              items.length === 0 ? (
                <p className="text-muted">Nothing imported yet.</p>
              ) : (
                <ul className="space-y-1">
                  {items.map((item) => (
                    <li key={item.id} className="break-words">
                      {formatDateTime(item.created_at)}: {item.added.toLocaleString("en-IN")} added,{" "}
                      {item.duplicates.toLocaleString("en-IN")} already stored
                      {item.first_at &&
                        item.last_at &&
                        `, covers ${formatDay(item.first_at)} to ${formatDay(item.last_at)}`}
                    </li>
                  ))}
                </ul>
              )
            }
          </Loaded>
          {overview.data?.length || imports.data?.length ? (
            <div className="mt-4">
              <ConfirmButton
                label="Delete all health data"
                question="Delete every reading, imported or entered by hand? This can't be undone."
                onConfirm={() => remove.mutateAsync()}
              />
            </div>
          ) : null}
        </Section>
      </div>
    </>
  );
}
