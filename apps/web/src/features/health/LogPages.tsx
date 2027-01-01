import { useEffect, type ReactNode } from "react";
import { Link, useLocation } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { linkClass } from "../../components/styles";
import { Button, ErrorMessage, Field, Loaded, Section, type FieldProps } from "../../components/ui";
import { formatTime } from "../care/labels";
import { TotalTile } from "../live/readings";
import type { Live } from "../live/useLive";
import { DeleteButton } from "../patient/DeleteButton";
import { formatHours } from "./metrics";
import { Nights } from "./Nights";
import { WeekBars } from "./WeekBars";
import { Goals, Suggested } from "./Wellness";

type Day = Schemas["LifestyleDay"];
type Log = Schemas["LogOut"];

const macros = [
  ["protein_g", "Protein"],
  ["carbs_g", "Carbohydrates"],
  ["fat_g", "Fat"],
] as const;
const macrosOf = (log: Log) =>
  macros
    .filter(([name]) => log[name] != null)
    .map(([name, label]) => `${label.toLowerCase()} ${log[name]} g`)
    .join(", ");

function describe(log: Log): string {
  const amount = log.amount ?? 0;
  switch (log.kind) {
    case "water":
      return `Water, ${amount} ml`;
    case "meal":
      return [`${log.label} (${log.detail})`, log.amount != null && `${amount} kcal`, macrosOf(log)]
        .filter(Boolean)
        .join(", ");
    case "activity":
      return `${log.label}, ${amount} min, ${log.detail}`;
    case "sleep":
      return `Sleep, ${formatHours(amount)}, quality ${log.detail} of 5`;
  }
}

export function useAddLog() {
  return useAction((body: Record<string, unknown>) => send("POST", "/patient/lifestyle", body));
}

/** A small form for one kind of log. `toBody` turns the fields into what the API expects. */
function LogForm({
  kind,
  fields,
  submit,
  toBody = (values) => values,
}: {
  kind: Log["kind"];
  fields: FieldProps[];
  submit: string;
  toBody?: (values: Record<string, FormDataEntryValue>) => Record<string, unknown>;
}) {
  const add = useAddLog();
  return (
    <form
      className="space-y-3"
      onSubmit={(event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const values = Object.fromEntries(
          [...new FormData(form)].filter(([, value]) => value !== ""),
        );
        add.mutate({ kind, ...toBody(values) }, { onSuccess: () => form.reset() });
      }}
    >
      <div className="grid gap-3 sm:grid-cols-3">
        {fields.map((field) => (
          <Field key={field.name} {...field} error={add.error} />
        ))}
      </div>
      <ErrorMessage error={add.error} />
      <Button type="submit" variant="secondary" disabled={add.isPending}>
        {submit}
      </Button>
    </form>
  );
}

/** What was logged today of one kind, with a way to take a mistake back. */
function Today({ kind }: { kind: Log["kind"] }) {
  const day = useGet<Day>("/patient/lifestyle");
  const remove = useAction((id: string) => send("DELETE", `/patient/lifestyle/${id}`));
  return (
    <Section title="Logged today">
      <Loaded query={day}>
        {({ entries }) => {
          const mine = entries.filter((log) => log.kind === kind);
          return mine.length === 0 ? (
            <p className="text-muted">Nothing logged today.</p>
          ) : (
            <ul className="divide-y divide-line">
              {mine.map((log) => (
                <li key={log.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                  <span className="min-w-0 flex-1 basis-52 break-words">
                    <span className="text-muted">{formatTime(log.logged_at)}</span> {describe(log)}
                  </span>
                  <DeleteButton name={describe(log)} onDelete={() => remove.mutateAsync(log.id)} />
                </li>
              ))}
            </ul>
          );
        }}
      </Loaded>
    </Section>
  );
}

function LogPage({
  title,
  intro,
  children,
}: {
  title: string;
  intro: string;
  children: ReactNode;
}) {
  return (
    <>
      <h1 className="page-title">{title}</h1>
      <p className="mt-2 mb-6 max-w-2xl text-muted">{intro}</p>
      <div className="space-y-5">{children}</div>
    </>
  );
}

/** Today's amount against the general guide, with one tap for a glass or a bottle. */
export function WaterToday({ day }: { day: Day }) {
  const add = useAddLog();
  const { water_ml } = day.totals;
  const goal = day.water_goal_ml;
  return (
    <>
      <p className="text-3xl font-bold tabular-nums">
        {water_ml} ml
        {goal !== null && <span className="text-base font-normal text-muted"> of {goal} ml</span>}
      </p>
      {goal !== null && (
        <progress
          value={Math.min(water_ml, goal)}
          max={goal}
          aria-label="Water today compared with your goal"
          className="mt-3"
        />
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        {[150, 250, 500].map((amount) => (
          <Button
            key={amount}
            variant="secondary"
            disabled={add.isPending}
            onClick={() => add.mutate({ kind: "water", amount })}
          >
            Add {amount} ml
          </Button>
        ))}
      </div>
      <ErrorMessage error={add.error} />
    </>
  );
}

export function WaterPage() {
  const day = useGet<Day>("/patient/lifestyle");
  return (
    <LogPage title="Water Intake" intro="Log what you drink. Days are counted in Indian time.">
      <Section title="Today">
        <Loaded query={day}>
          {(today) => (
            <>
              <WaterToday day={today} />
              <p className="mt-3 text-sm text-muted">
                {today.goals.water_ml
                  ? "This is the goal you set."
                  : today.water_goal_ml
                    ? `${today.water_goal_ml} ml is a general guide for adults, not medical advice.`
                    : "No amount is shown, because your profile has a health condition or a doctor's limit on fluids. Ask your doctor how much to drink."}{" "}
                <Link to="/app/food#goals" className={linkClass}>
                  Change goals
                </Link>
              </p>
            </>
          )}
        </Loaded>
      </Section>
      <Section title="Last 7 days">
        <WeekBars
          label="Water on each of the last 7 days"
          value={(d) => d.water_ml}
          format={(ml) => `${(ml / 1000).toFixed(1)} L`}
        />
      </Section>
      <Suggested kind="water" />
      <Today kind="water" />
    </LogPage>
  );
}

/** What was eaten today beside the person's own goals. */
function EatenToday({ day }: { day: Day }) {
  const { totals, goals } = day;
  const rows = [
    ["Calories", totals.calories, goals.calories, "kcal"],
    ...macros.map(([name, label]) => [label, totals[name], goals[name], "g"] as const),
  ] as const;
  return (
    <>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-5 lg:grid-cols-4">
        {rows.map(([label, value, goal, unit]) => (
          <div key={label}>
            <dt className="text-sm text-muted">{label}</dt>
            <dd>
              {value > 0 || goal ? (
                <>
                  <span className="text-2xl font-bold tabular-nums">
                    {Math.round(value).toLocaleString("en-IN")}
                  </span>{" "}
                  <span className="text-sm text-muted">
                    {goal ? `of ${goal.toLocaleString("en-IN")} ${unit}` : unit}
                  </span>
                </>
              ) : (
                <span className="text-muted">Not entered</span>
              )}
              {goal ? (
                <progress
                  value={Math.min(value, goal)}
                  max={goal}
                  aria-label={`${label} today compared with your goal`}
                  className="mt-1.5 block"
                />
              ) : null}
            </dd>
          </div>
        ))}
      </dl>
      <p className="mt-4 text-sm text-muted">
        {totals.meals} {totals.meals === 1 ? "meal" : "meals"} logged today. Only numbers you
        entered are counted.
      </p>
      {day.allergy_notes.length > 0 && (
        <ul role="alert" className="mt-4 space-y-1 rounded-xl border border-attention px-4 py-3">
          {day.allergy_notes.map((note) => (
            <li key={note} className="font-medium text-attention">
              {note}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

export function FoodPage() {
  const day = useGet<Day>("/patient/lifestyle");
  const { hash } = useLocation();
  const ready = day.isSuccess;
  useEffect(() => {
    if (ready && hash) document.getElementById(hash.slice(1))?.scrollIntoView();
  }, [ready, hash]);
  const number = (value: FormDataEntryValue | undefined) => (value ? Number(value) : null);
  return (
    <LogPage
      title="Food and Nutrition"
      intro="Write down what you eat. PulseIQ doesn't look up or guess calories or nutrients: a meal without numbers is counted as a meal only."
    >
      <Section title="Today">
        <Loaded query={day}>{(today) => <EatenToday day={today} />}</Loaded>
      </Section>
      <Section title="Add a meal">
        <LogForm
          kind="meal"
          submit="Add meal"
          fields={[
            { label: "What you ate", name: "label", maxLength: 200, required: true },
            {
              label: "Meal",
              name: "detail",
              required: true,
              options: ["breakfast", "lunch", "dinner", "snack"].map((m) => [m, m] as const),
            },
            { label: "Calories (kcal)", name: "amount", type: "number", min: 0, max: 5000 },
            ...macros.map(([name, label]) => ({
              label: `${label} (g)`,
              name,
              type: "number",
              min: 0,
              max: 500,
              step: "0.1",
            })),
          ]}
          toBody={(v) => ({
            ...v,
            amount: number(v.amount),
            ...Object.fromEntries(macros.map(([name]) => [name, number(v[name])])),
          })}
        />
      </Section>
      <Suggested kind="food" />
      <Goals />
      <Section title="Calories you entered, last 7 days">
        <WeekBars
          label="Calories entered on each of the last 7 days"
          value={(d) => d.calories}
          format={(kcal) => kcal.toLocaleString("en-IN")}
        />
      </Section>
      <Today kind="meal" />
    </LogPage>
  );
}

export function ExercisePage() {
  const live = useGet<Live>("/patient/live");
  return (
    <LogPage
      title="Exercise and Activity"
      intro="What your devices counted, and workouts you write down yourself. The two are kept apart and never added together."
    >
      <section>
        <h2 className="mb-3 text-xl font-bold">From your devices</h2>
        <Loaded query={live}>
          {(found) =>
            found.totals.length === 0 ? (
              <p className="note">
                No device has sent steps or calories.{" "}
                <Link to="/app/devices" className={linkClass}>
                  Connect a device
                </Link>
              </p>
            ) : (
              <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <TotalTile label="Steps" metrics={["steps"]} live={found} />
                <TotalTile label="Active calories" metrics={["active_energy"]} live={found} />
                <TotalTile label="Total calories" metrics={["total_energy"]} live={found} />
                <TotalTile label="Exercise" metrics={["exercise_minutes"]} live={found} />
              </ul>
            )
          }
        </Loaded>
      </section>
      <Section title="Add an activity">
        <LogForm
          kind="activity"
          submit="Add activity"
          fields={[
            { label: "Activity", name: "label", maxLength: 200, required: true },
            {
              label: "Effort",
              name: "detail",
              required: true,
              options: ["light", "moderate", "vigorous"].map((m) => [m, m] as const),
            },
            { label: "Minutes", name: "amount", type: "number", min: 1, max: 600, required: true },
          ]}
          toBody={(v) => ({ ...v, amount: Number(v.amount) })}
        />
      </Section>
      <Section title="Minutes you logged, last 7 days">
        <WeekBars
          label="Activity logged on each of the last 7 days"
          value={(d) => d.activity_minutes}
          format={(minutes) => `${minutes} min`}
        />
      </Section>
      <Suggested kind="activity" />
      <Today kind="activity" />
    </LogPage>
  );
}

export function SleepPage() {
  return (
    <LogPage
      title="Sleep Tracker"
      intro="Nights recorded by your watch or phone, with their stages when it sends them, and nights you write down yourself. Stages from a watch are estimates, not a sleep study."
    >
      <Nights />
      <Section title="Write down a night">
        <LogForm
          kind="sleep"
          submit="Add sleep"
          fields={[
            {
              label: "Hours slept",
              name: "amount",
              type: "number",
              min: 0.5,
              max: 16,
              step: "0.25",
              required: true,
              hint: "Enter this only if your watch didn't record the night.",
            },
            {
              label: "How well",
              name: "detail",
              required: true,
              defaultValue: "3",
              options: [
                ["1", "1 – very poor"],
                ["2", "2 – poor"],
                ["3", "3 – fair"],
                ["4", "4 – good"],
                ["5", "5 – very good"],
              ],
            },
          ]}
          toBody={(v) => ({ ...v, amount: Math.round(Number(v.amount) * 60) })}
        />
      </Section>
      <Section title="Sleep you logged, last 7 days">
        <WeekBars
          label="Sleep logged on each of the last 7 days"
          value={(d) => d.sleep_minutes}
          format={(minutes) => `${(minutes / 60).toFixed(1)} h`}
        />
      </Section>
      <Suggested kind="sleep" />
      <Today kind="sleep" />
    </LogPage>
  );
}
