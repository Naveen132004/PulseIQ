import type { ReactNode } from "react";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { formatDate } from "../../components/format";
import { Button, ErrorMessage, Field, Loaded, Section, type FieldProps } from "../../components/ui";
import { DeleteButton } from "../patient/DeleteButton";
import { formatTime } from "../care/labels";

type Day = Schemas["LifestyleDay"];
type Log = Schemas["LogOut"];

const hours = (minutes: number) => `${Math.floor(minutes / 60)} h ${Math.round(minutes % 60)} min`;

function describe(log: Log): string {
  const amount = log.amount ?? 0;
  switch (log.kind) {
    case "water":
      return `Water, ${amount} ml`;
    case "meal":
      return `${log.label} (${log.detail})${log.amount == null ? "" : `, ${amount} kcal`}`;
    case "activity":
      return `${log.label}, ${amount} min, ${log.detail}`;
    case "sleep":
      return `Sleep, ${hours(amount)}, quality ${log.detail} of 5`;
  }
}

function useAdd() {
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
  const add = useAdd();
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

function Water({ day }: { day: Day }) {
  const add = useAdd();
  const { water_ml } = day.totals;
  const goal = day.water_goal_ml;
  return (
    <Section title="Water">
      <p className="text-xl font-semibold">
        {water_ml} ml <span className="text-base font-normal text-muted">of {goal} ml</span>
      </p>
      <progress
        value={Math.min(water_ml, goal)}
        max={goal}
        aria-label="Water today compared with the guide amount"
        className="mt-2 h-3 w-full accent-teal"
      />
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
      <p className="mt-3 text-sm text-muted">
        {goal} ml is a general guide for adults, not medical advice. Follow your doctor's advice if
        you have been told to drink more or less.
      </p>
    </Section>
  );
}

const forms: { title: string; summary: (day: Day) => string; form: ReactNode }[] = [
  {
    title: "Meals",
    summary: ({ totals }) =>
      `${totals.meals} logged today${totals.calories ? `, ${totals.calories} kcal entered` : ""}`,
    form: (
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
          { label: "Calories, if you know", name: "amount", type: "number", min: 0, max: 5000 },
        ]}
        toBody={(v) => ({ ...v, amount: v.amount ? Number(v.amount) : null })}
      />
    ),
  },
  {
    title: "Activity",
    summary: ({ totals }) => `${totals.activity_minutes} minutes today`,
    form: (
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
    ),
  },
  {
    title: "Sleep",
    summary: ({ totals }) =>
      totals.sleep_minutes ? `${hours(totals.sleep_minutes)} logged today` : "Not logged today",
    form: (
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
    ),
  },
];

function Entries({ entries }: { entries: Log[] }) {
  const remove = useAction((id: string) => send("DELETE", `/patient/lifestyle/${id}`));
  if (entries.length === 0) return <p className="text-muted">Nothing logged today.</p>;
  return (
    <ul className="divide-y divide-line">
      {entries.map((log) => (
        <li key={log.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
          <span className="min-w-0 flex-1 basis-52 break-words">
            <span className="text-muted">{formatTime(log.logged_at)}</span> {describe(log)}
          </span>
          <DeleteButton name={describe(log)} onDelete={() => remove.mutateAsync(log.id)} />
        </li>
      ))}
    </ul>
  );
}

function Week() {
  const week = useGet<Schemas["DayTotals"][]>("/patient/lifestyle/week");
  return (
    <Loaded query={week}>
      {(days) => (
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead>
              <tr className="border-b border-line">
                {["Day", "Water", "Meals", "Activity", "Sleep"].map((heading) => (
                  <th key={heading} className="py-1 pr-4 whitespace-nowrap">
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {[...days].reverse().map((d) => (
                <tr key={d.day} className="border-b border-line">
                  <td className="py-1 pr-4 whitespace-nowrap">{formatDate(d.day)}</td>
                  <td className="py-1 pr-4 whitespace-nowrap">{d.water_ml} ml</td>
                  <td className="py-1 pr-4">{d.meals}</td>
                  <td className="py-1 pr-4 whitespace-nowrap">{d.activity_minutes} min</td>
                  <td className="py-1 whitespace-nowrap">
                    {d.sleep_minutes ? hours(d.sleep_minutes) : "–"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Loaded>
  );
}

export function LifestylePage() {
  const day = useGet<Day>("/patient/lifestyle");
  return (
    <>
      <h1 className="text-2xl font-semibold">Lifestyle</h1>
      <p className="mt-2 mb-6 max-w-2xl text-muted">
        A simple daily log that you fill in yourself. Days are counted in Indian Standard Time.
      </p>
      <Loaded query={day}>
        {(today) => (
          <div className="space-y-5">
            <Water day={today} />
            {forms.map(({ title, summary, form }) => (
              <Section key={title} title={title}>
                <p className="mb-3 text-muted">{summary(today)}</p>
                {form}
              </Section>
            ))}
            <Section title="Logged today">
              <Entries entries={today.entries} />
            </Section>
            <Section title="Last 7 days">
              <Week />
            </Section>
          </div>
        )}
      </Loaded>
    </>
  );
}
