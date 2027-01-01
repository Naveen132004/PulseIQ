import { useState } from "react";
import { Link } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { ConfirmButton } from "../../components/ConfirmButton";
import { formatDate, toDateInput } from "../../components/format";
import { linkClass } from "../../components/styles";
import { Button, ErrorMessage, Field, Loaded, Section } from "../../components/ui";
import { useProfile } from "../patient/useProfile";

type State = Schemas["CycleState"];
type Log = Schemas["CycleLogOut"];

const flows: Record<Log["flow"], string> = {
  none: "No bleeding",
  spotting: "Spotting",
  light: "Light",
  medium: "Medium",
  heavy: "Heavy",
};
const symptoms: Record<NonNullable<Log["symptoms"]>[number], string> = {
  cramps: "Cramps",
  headache: "Headache",
  back_pain: "Back pain",
  bloating: "Bloating",
  tender_breasts: "Tender breasts",
  fatigue: "Tiredness",
  mood_changes: "Mood changes",
  acne: "Acne",
};
const symptomCodes = Object.keys(symptoms) as (keyof typeof symptoms)[];
const privacy = [
  "Only you can see it. Doctors can't, even ones you share other records with.",
  "It is not part of anything you can share, and the assistant can't read it.",
  "It is not shown on your SOS link.",
  "Entries are stored encrypted. Turning the log off deletes all of them.",
];

function TurnOn() {
  const enable = useAction(() => send("PUT", "/patient/cycle", { accept: true }));
  return (
    <Section title="This is off">
      <p className="mb-3">The cycle log is optional. If you turn it on:</p>
      <ul className="mb-4 list-inside list-disc space-y-1">
        {privacy.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      <Button disabled={enable.isPending} onClick={() => enable.mutate()}>
        Turn the cycle log on
      </Button>
      <ErrorMessage error={enable.error} />
    </Section>
  );
}

function Entry({ logs }: { logs: Log[] }) {
  const today = toDateInput(new Date());
  const [day, setDay] = useState(today);
  const existing = logs.find((log) => log.day === day);
  const save = useAction((form: HTMLFormElement) => {
    const data = new FormData(form);
    return send("PUT", `/patient/cycle/logs/${day}`, {
      flow: data.get("flow"),
      symptoms: data.getAll("symptoms"),
      notes: data.get("notes"),
    });
  });
  return (
    <Section title="Log a day">
      <form
        key={`${day}-${existing ? "saved" : "new"}`}
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(event.currentTarget);
        }}
      >
        <label className="block">
          <span className="mb-1 block font-medium">Day</span>
          <input
            type="date"
            className="control"
            max={today}
            value={day}
            onChange={(event) => setDay(event.target.value || today)}
            required
          />
        </label>
        <Field
          label="Bleeding"
          name="flow"
          options={Object.entries(flows)}
          defaultValue={existing?.flow ?? "none"}
          required
          error={save.error}
        />
        <fieldset>
          <legend className="mb-1 font-medium">Symptoms</legend>
          <div className="flex flex-wrap gap-x-5 gap-y-2">
            {symptomCodes.map((code) => (
              <label key={code} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  name="symptoms"
                  value={code}
                  className="size-4"
                  defaultChecked={existing?.symptoms?.includes(code)}
                />
                {symptoms[code]}
              </label>
            ))}
          </div>
        </fieldset>
        <Field
          label="Notes"
          name="notes"
          multiline
          maxLength={1000}
          defaultValue={existing?.notes ?? ""}
          error={save.error}
        />
        <ErrorMessage error={save.error} />
        <Button type="submit" disabled={save.isPending}>
          {existing ? "Save changes" : "Save"}
        </Button>
        {save.isSuccess && <span role="status"> Saved.</span>}
      </form>
    </Section>
  );
}

function Summary({ summary }: { summary: NonNullable<State["summary"]> }) {
  return (
    <Section title="From your entries">
      {summary.last_period_start ? (
        <dl className="grid gap-3 sm:grid-cols-2">
          <div>
            <dt className="text-muted">Last period started</dt>
            <dd className="text-lg font-semibold">{formatDate(summary.last_period_start)}</dd>
          </div>
          <div>
            <dt className="text-muted">Average cycle</dt>
            <dd className="text-lg font-semibold">
              {summary.average_cycle_days
                ? `${summary.average_cycle_days} days (${summary.shortest_cycle_days} to ${summary.longest_cycle_days})`
                : "Needs two full cycles"}
            </dd>
          </div>
        </dl>
      ) : (
        <p className="text-muted">No period logged yet.</p>
      )}
      <p className="mt-3 text-sm text-muted">
        Counted from what you logged ({summary.cycles_counted}{" "}
        {summary.cycles_counted === 1 ? "cycle" : "cycles"}). PulseIQ does not predict periods or
        fertile days, and this is not medical advice.
      </p>
    </Section>
  );
}

function History({ logs }: { logs: Log[] }) {
  const remove = useAction((day: string) => send("DELETE", `/patient/cycle/logs/${day}`));
  if (logs.length === 0) return null;
  return (
    <Section title="Your entries">
      <ul className="divide-y divide-line">
        {logs.map((log) => (
          <li key={log.day} className="flex flex-wrap items-start justify-between gap-2 py-2">
            <div className="min-w-0 break-words">
              <span className="font-medium">{formatDate(log.day)}</span>, {flows[log.flow]}
              {(log.symptoms ?? []).length > 0 && (
                <span className="text-muted">
                  {" "}
                  ({(log.symptoms ?? []).map((code) => symptoms[code]).join(", ")})
                </span>
              )}
              {log.notes && <p className="text-muted">{log.notes}</p>}
            </div>
            <ConfirmButton
              label="Delete"
              ariaLabel={`Delete the entry for ${formatDate(log.day)}`}
              question="Delete this entry?"
              onConfirm={() => remove.mutateAsync(log.day)}
            />
          </li>
        ))}
      </ul>
    </Section>
  );
}

export function CyclePage() {
  const profile = useProfile();
  const state = useGet<State>("/patient/cycle");
  const off = useAction(() => send("DELETE", "/patient/cycle"));
  return (
    <div className="max-w-3xl">
      <h1 className="mb-6 page-title">Women's Health</h1>
      <Loaded query={state}>
        {(data) =>
          data.enabled ? (
            <div className="space-y-5">
              {data.summary && <Summary summary={data.summary} />}
              <Entry logs={data.logs} />
              <History logs={data.logs} />
              <Section title="Privacy">
                <ul className="mb-4 list-inside list-disc space-y-1">
                  {privacy.map((line) => (
                    <li key={line}>{line}</li>
                  ))}
                </ul>
                <ConfirmButton
                  label="Turn off and delete all entries"
                  question="Delete every cycle entry and turn the log off?"
                  onConfirm={() => off.mutateAsync()}
                />
              </Section>
            </div>
          ) : profile.data && !profile.data.cycle_available ? (
            <p className="note">
              The cycle log is offered when your gender is Female. You can change it in your{" "}
              <Link to="/app/profile" className={linkClass}>
                health profile
              </Link>
              .
            </p>
          ) : (
            <TurnOn />
          )
        }
      </Loaded>
    </div>
  );
}
