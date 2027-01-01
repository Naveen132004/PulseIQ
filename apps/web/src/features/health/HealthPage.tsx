import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { ConfirmButton } from "../../components/ConfirmButton";
import { formatDateTime, formatDay } from "../../components/format";
import { Button, ErrorMessage, Loaded, Section } from "../../components/ui";
import { useLive, useNow } from "../live/useLive";
import { breathingCard, cards } from "./groups";
import { ManualReadings } from "./ManualReadings";
import { MetricCard } from "./MetricCard";
import { refusals } from "./refusals";

type Import = Schemas["ImportOut"];
type Overview = Schemas["MetricOverview"];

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
            : `Refused: ${rejected.map(([reason, count]) => `${count} (${refusals[reason] ?? reason})`).join(", ")}.`}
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
        rate variability, breathing rate, blood oxygen, blood pressure, steps, calories burned,
        exercise, sleep and weight. Importing the same file again adds nothing. This is not a live
        connection to your watch.
      </p>
      <ErrorMessage error={upload.error} />
      <Button type="submit" disabled={upload.isPending}>
        {upload.isPending ? "Reading the file… this can take a minute" : "Import"}
      </Button>
      {result && <ImportResult result={result} />}
    </form>
  );
}

export function HealthPage() {
  const { query: live } = useLive();
  const now = useNow(10_000);
  const overview = useGet<Overview[]>("/patient/health/overview");
  const imports = useGet<Import[]>("/patient/health/imports");
  const remove = useAction(() => send("DELETE", "/patient/health/data"));
  const { hash } = useLocation();
  const ready = overview.isSuccess && imports.isSuccess;
  useEffect(() => {
    // Links from other pages lead to the upload or to typing in a reading.
    if (ready && hash) document.getElementById(hash.slice(1))?.scrollIntoView();
  }, [ready, hash]);
  return (
    <>
      <h1 className="page-title">Health Analytics</h1>
      <p className="mt-2 mb-6 max-w-2xl text-muted">
        Open a reading for its history, its source and your own usual range. PulseIQ is for
        awareness and does not diagnose.
      </p>
      <div className="space-y-5">
        <Loaded query={live} lines={8}>
          {(found) => (
            <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {[...cards, breathingCard].map((card) => (
                <li key={card.label}>
                  <Link
                    to={`/app/health/${card.group}`}
                    className="block h-full rounded-xl border border-line bg-surface p-4 transition-colors hover:border-ink"
                  >
                    <MetricCard
                      card={card}
                      shown={{ live: found, answeredAt: live.dataUpdatedAt, now }}
                      days={overview.data ?? []}
                    />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Loaded>
        <div id="import" className="scroll-mt-20">
          <Section title="Import from Apple Health">
            <ImportForm />
          </Section>
        </div>
        <div id="by-hand" className="scroll-mt-20">
          <ManualReadings />
        </div>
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
