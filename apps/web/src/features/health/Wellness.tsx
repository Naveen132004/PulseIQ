import { useState } from "react";
import { Link } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { linkClass } from "../../components/styles";
import { Button, ErrorMessage, Field, Loaded, Section, type FieldProps } from "../../components/ui";

type Settings = Schemas["WellnessOut"];
type Kind = Schemas["Suggestion"]["kind"];

const numbers: (FieldProps & { name: keyof Settings })[] = [
  { label: "Calories eaten (kcal)", name: "calories", min: 1200, max: 5000 },
  { label: "Protein (g)", name: "protein_g", min: 10, max: 300 },
  { label: "Carbohydrates (g)", name: "carbs_g", min: 20, max: 700 },
  { label: "Fat (g)", name: "fat_g", min: 10, max: 250 },
  { label: "Water (ml)", name: "water_ml", min: 500, max: 5000 },
  { label: "Activity (minutes)", name: "activity_minutes", min: 5, max: 300 },
];
const diets = [
  ["", "No particular diet"],
  ["vegetarian", "Vegetarian"],
  ["eggetarian", "Vegetarian with eggs"],
  ["vegan", "Vegan"],
  ["pescatarian", "Fish, no meat"],
] as const;
const limits = [
  ["fluids", "How much I drink"],
  ["exercise", "How much I exercise"],
  ["food", "What I eat"],
] as const;

function Form({ settings }: { settings: Settings }) {
  const [saved, setSaved] = useState(false);
  const save = useAction(
    (form: HTMLFormElement) => {
      const data = new FormData(form);
      const number = (name: string) => (data.get(name) ? Number(data.get(name)) : null);
      const sleep = number("sleep_hours");
      return send("PUT", "/patient/wellness", {
        ...Object.fromEntries(numbers.map(({ name }) => [name, number(name)])),
        sleep_minutes: sleep && Math.round(sleep * 60),
        diet: data.get("diet") || null,
        limited_by_doctor: data.getAll("limited"),
        suggestions: data.has("suggestions"),
      });
    },
    () => setSaved(true),
  );
  return (
    <form
      className="space-y-5"
      onChange={() => setSaved(false)}
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate(event.currentTarget);
      }}
    >
      <p className="max-w-2xl text-muted">
        Leave a goal empty to have none. PulseIQ doesn't work out goals for you: if you have a
        health condition, are pregnant or want to lose weight, ask a doctor or dietitian.
      </p>
      <div className="grid items-end gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {numbers.map((field) => (
          <Field
            key={field.name}
            {...field}
            type="number"
            step="1"
            defaultValue={(settings[field.name] as number | null) ?? undefined}
            error={save.error}
          />
        ))}
        <Field
          label="Sleep (hours)"
          name="sleep_hours"
          type="number"
          min={5}
          max={12}
          step="0.25"
          defaultValue={settings.sleep_minutes ? settings.sleep_minutes / 60 : undefined}
          error={save.error}
        />
        <Field
          label="What you eat"
          name="diet"
          options={diets}
          defaultValue={settings.diet ?? ""}
          error={save.error}
        />
      </div>
      <fieldset>
        <legend className="font-semibold">A doctor told me to limit</legend>
        <div className="mt-1 flex flex-wrap gap-x-6">
          {limits.map(([value, label]) => (
            <label key={value} className="flex min-h-11 items-center gap-2">
              <input
                type="checkbox"
                name="limited"
                value={value}
                defaultChecked={settings.limited_by_doctor.includes(value)}
                className="size-5"
              />
              {label}
            </label>
          ))}
        </div>
      </fieldset>
      <label className="flex items-start gap-3">
        <input
          type="checkbox"
          name="suggestions"
          defaultChecked={settings.suggestions}
          className="mt-0.5 size-5 shrink-0"
        />
        <span>
          Show me general suggestions
          <span className="block text-sm text-muted">
            Made by fixed rules from your own logs, allergies, diet and the limits above. They are
            not medical advice and no AI service is asked.
          </span>
        </span>
      </label>
      <ErrorMessage error={save.error} />
      <div className="flex items-center gap-4">
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save goals"}
        </Button>
        {saved && <p role="status">Goals saved.</p>}
      </div>
    </form>
  );
}

export function Goals() {
  const settings = useGet<Settings>("/patient/wellness");
  return (
    <div id="goals" className="scroll-mt-20">
      <Section title="Daily goals and limits">
        <Loaded query={settings}>{(found) => <Form settings={found} />}</Loaded>
      </Section>
    </div>
  );
}

/** Suggestions about one thing, each with the numbers that led to it. */
export function Suggested({ kind }: { kind: Kind }) {
  const found = useGet<Schemas["Suggestions"]>("/patient/wellness/suggestions");
  if (!found.data) return null;
  const { on, items } = found.data;
  const others = ["water", "activity", "sleep", "food"].filter((other) => other !== kind);
  const left_out = found.data.left_out.filter(
    (line) => !others.some((other) => line.toLowerCase().startsWith(`${other}:`)),
  );
  const mine = items.filter((item) => item.kind === kind);
  // Without a suggestion, only what was deliberately held back is worth a line.
  if (on && mine.length === 0 && left_out.length === 0) return null;
  return (
    <Section title="Suggestions">
      {on ? (
        <>
          {mine.length > 0 ? (
            <ul className="space-y-4">
              {mine.map((item) => (
                <li key={item.title}>
                  <h3 className="font-semibold">{item.title}</h3>
                  <p>{item.text}</p>
                  <p className="text-sm text-muted">Why: {item.because}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted">Nothing to suggest from your last 7 days.</p>
          )}
          {left_out.length > 0 && (
            <ul className="mt-4 space-y-1 text-sm text-muted">
              {left_out.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          )}
        </>
      ) : (
        <p className="text-muted">
          Turned off. You can turn them on under{" "}
          <Link to="/app/food#goals" className={linkClass}>
            Daily goals and limits
          </Link>
          .
        </p>
      )}
    </Section>
  );
}
