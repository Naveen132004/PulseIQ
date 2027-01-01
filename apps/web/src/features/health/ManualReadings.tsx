import { useState } from "react";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { formatDate, formatDateTime, toDateInput, toDateTimeInput } from "../../components/format";
import { Button, ErrorMessage, Field, Loaded, Section } from "../../components/ui";
import { DeleteButton } from "../patient/DeleteButton";
import { formatValue, metricLabels, metricUnits } from "./metrics";

type Reading = Schemas["ReadingOut"];
/** What a person can measure and type in. Blood pressure is two numbers from one measurement. */
type Entered =
  | "resting_heart_rate"
  | "heart_rate"
  | "spo2"
  | "respiratory_rate"
  | "blood_pressure"
  | "weight"
  | "steps"
  | "sleep";
const PATH = "/patient/health/readings";

/** Label, lowest, highest, step. The server checks the same limits. */
const inputs: Record<
  Exclude<Entered, "sleep" | "blood_pressure">,
  [string, number, number, string]
> = {
  resting_heart_rate: ["Beats per minute, at rest", 25, 150, "1"],
  heart_rate: ["Beats per minute", 25, 250, "1"],
  spo2: ["Percent", 50, 100, "0.1"],
  respiratory_rate: ["Breaths per minute", 4, 70, "0.1"],
  weight: ["Kilograms", 20, 400, "0.1"],
  steps: ["Steps in the whole day", 0, 100000, "1"],
};
const choices: Entered[] = [
  "resting_heart_rate",
  "heart_rate",
  "spo2",
  "blood_pressure",
  "respiratory_rate",
  "weight",
  "steps",
  "sleep",
];
const nameOf = (choice: Entered) =>
  choice === "blood_pressure" ? "Blood pressure" : metricLabels[choice];
const notes: Partial<Record<Entered, string>> = {
  heart_rate:
    "A few heart rate readings don't show a whole day's average, so such a day is not compared with your usual range. Your resting heart rate is.",
  steps: "If your watch counted more steps that day, the watch's number is used.",
};

function ReadingForm() {
  const [metric, setMetric] = useState<Entered>("resting_heart_rate");
  const [saved, setSaved] = useState(0);
  const [now] = useState(() => new Date());
  const yesterday = new Date(now);
  yesterday.setDate(now.getDate() - 1);
  const wholeDay = metric === "steps" || metric === "sleep";
  const latest = toDateInput(metric === "steps" ? yesterday : now);
  const save = useAction(
    (form: HTMLFormElement) => {
      const get = (name: string) => String(new FormData(form).get(name));
      const at = () => new Date(get("at")).toISOString();
      if (metric === "blood_pressure") {
        return send("POST", PATH, {
          metric,
          systolic: Number(get("systolic")),
          diastolic: Number(get("diastolic")),
          at: at(),
        });
      }
      const value =
        metric === "sleep"
          ? Number(get("hours")) * 60 + Number(get("minutes"))
          : Number(get("value"));
      return send(
        "POST",
        PATH,
        wholeDay ? { metric, value, day: get("day") } : { metric, value, at: at() },
      );
    },
    () => setSaved((count) => count + 1),
  );
  const number = metric === "sleep" || metric === "blood_pressure" ? null : inputs[metric];
  return (
    <form
      // A saved reading or another choice starts again with empty fields.
      key={`${metric}${saved}`}
      className="grid gap-4 sm:grid-cols-2"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate(event.currentTarget);
      }}
    >
      <label className="block font-medium">
        What you measured
        <select
          value={metric}
          onChange={(event) => {
            save.reset();
            setMetric(event.target.value as Entered);
          }}
          className="mt-1 block w-full control font-normal"
        >
          {choices.map((choice) => (
            <option key={choice} value={choice}>
              {nameOf(choice)}
            </option>
          ))}
        </select>
      </label>
      {number ? (
        <Field
          label={number[0]}
          name="value"
          type="number"
          min={number[1]}
          max={number[2]}
          step={number[3]}
          required
          error={save.error}
        />
      ) : metric === "blood_pressure" ? (
        <div className="grid grid-cols-2 gap-3">
          <Field
            label="Upper (systolic)"
            name="systolic"
            type="number"
            min={50}
            max={260}
            required
            error={save.error}
          />
          <Field
            label="Lower (diastolic)"
            name="diastolic"
            type="number"
            min={30}
            max={180}
            required
            error={save.error}
          />
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-3">
          <Field label="Hours asleep" name="hours" type="number" min={0} max={16} required />
          <Field
            label="Minutes"
            name="minutes"
            type="number"
            min={0}
            max={59}
            defaultValue={0}
            required
          />
        </div>
      )}
      {wholeDay ? (
        <Field
          label={metric === "sleep" ? "Day you woke up" : "Day"}
          name="day"
          type="date"
          defaultValue={latest}
          max={latest}
          required
          error={save.error}
        />
      ) : (
        <Field
          label="When"
          name="at"
          type="datetime-local"
          defaultValue={toDateTimeInput(now)}
          max={toDateTimeInput(now)}
          required
          error={save.error}
        />
      )}
      <div className="space-y-3 sm:col-span-2">
        {notes[metric] && <p className="text-sm text-muted">{notes[metric]}</p>}
        <ErrorMessage error={save.error} />
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save reading"}
        </Button>
        {saved > 0 && !save.error && !save.isPending && <p role="status">Reading saved.</p>}
      </div>
    </form>
  );
}

export function ManualReadings() {
  const readings = useGet<Reading[]>(PATH);
  const remove = useAction((id: string) => send("DELETE", `${PATH}/${id}`));
  return (
    <Section title="Enter a reading by hand">
      <p className="mb-4 max-w-2xl text-sm text-muted">
        For a blood pressure monitor, a pulse oximeter, a fitness band or your own count. It joins
        your trends and is marked as entered by hand.
      </p>
      <ReadingForm />
      <Loaded query={readings}>
        {(items) =>
          items.length > 0 && (
            <>
              <h3 className="mt-6 font-semibold">Entered by hand</h3>
              <ul className="divide-y divide-line">
                {items.map((item) => {
                  const name = `${metricLabels[item.metric]}, ${formatValue(item.metric, item.value, metricUnits[item.metric])}`;
                  const wholeDay = item.metric === "steps" || item.metric === "sleep";
                  return (
                    <li
                      key={item.id}
                      className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-2"
                    >
                      <span>
                        {name}
                        <span className="block text-sm text-muted">
                          {wholeDay ? formatDate(item.local_day) : formatDateTime(item.start_at)}
                        </span>
                      </span>
                      <DeleteButton name={name} onDelete={() => remove.mutateAsync(item.id)} />
                    </li>
                  );
                })}
              </ul>
            </>
          )
        }
      </Loaded>
    </Section>
  );
}
