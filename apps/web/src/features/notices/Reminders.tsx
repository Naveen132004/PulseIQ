import { useState } from "react";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { linkButton } from "../../components/styles";
import { Button, ErrorMessage, Field, Loaded, Section } from "../../components/ui";
import { DeleteButton } from "../patient/DeleteButton";

type Reminder = Schemas["ReminderOut"];
const PATH = "/patient/reminders";
const dayNames = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

const describeDays = (days: number[]) =>
  days.length === 7 ? "every day" : days.map((day) => dayNames[day]).join(", ");

function ReminderForm({ onDone }: { onDone: () => void }) {
  const [days, setDays] = useState<number[]>([0, 1, 2, 3, 4, 5, 6]);
  const save = useAction((form: HTMLFormElement) => {
    const values = new FormData(form);
    return send("POST", PATH, {
      label: values.get("label"),
      at_time: values.get("at_time"),
      days,
    });
  }, onDone);
  return (
    <form
      className="my-3 space-y-4 rounded-xl bg-canvas p-4"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate(event.currentTarget);
      }}
    >
      <Field
        label="Remind me to"
        name="label"
        required
        maxLength={120}
        hint="For example: take my evening tablet, or go for a walk."
        error={save.error}
      />
      <Field
        label="At (Indian time)"
        name="at_time"
        type="time"
        defaultValue="09:00"
        required
        error={save.error}
      />
      <fieldset>
        <legend className="font-medium">On</legend>
        <div className="mt-1 flex flex-wrap gap-x-5 gap-y-2">
          {dayNames.map((name, day) => (
            <label key={name} className="flex items-center gap-2">
              <input
                type="checkbox"
                className="size-4"
                checked={days.includes(day)}
                onChange={() =>
                  setDays(days.includes(day) ? days.filter((d) => d !== day) : [...days, day])
                }
              />
              {name}
            </label>
          ))}
        </div>
      </fieldset>
      <ErrorMessage error={save.error} />
      <div className="flex gap-3">
        <Button type="submit" disabled={save.isPending || days.length === 0}>
          {save.isPending ? "Saving…" : "Save"}
        </Button>
        <Button variant="secondary" onClick={onDone}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

export function Reminders() {
  const reminders = useGet<Reminder[]>(PATH);
  const [adding, setAdding] = useState(false);
  const toggle = useAction(({ id, label, at_time, days, active }: Reminder) =>
    send("PUT", `${PATH}/${id}`, { label, at_time, days, active: !active }),
  );
  const remove = useAction((id: string) => send("DELETE", `${PATH}/${id}`));
  return (
    <Section
      title="Your reminders"
      action={
        !adding && (
          <Button variant="secondary" onClick={() => setAdding(true)}>
            Add reminder
          </Button>
        )
      }
    >
      {adding && <ReminderForm onDone={() => setAdding(false)} />}
      <ErrorMessage error={toggle.error} />
      <Loaded query={reminders}>
        {(items) =>
          items.length === 0 ? (
            <p className="text-muted">None set.</p>
          ) : (
            <ul className="divide-y divide-line">
              {items.map((item) => (
                <li
                  key={item.id}
                  className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2 py-3"
                >
                  <div className="min-w-0 flex-1 basis-60 break-words">
                    <p className="font-medium">{item.label}</p>
                    <p className="text-muted">
                      {item.at_time.slice(0, 5)}, {describeDays(item.days)}
                      {!item.active && ", paused"}
                    </p>
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      className={linkButton}
                      aria-label={`${item.active ? "Pause" : "Resume"} ${item.label}`}
                      disabled={toggle.isPending}
                      onClick={() => toggle.mutate(item)}
                    >
                      {item.active ? "Pause" : "Resume"}
                    </button>
                    <DeleteButton name={item.label} onDelete={() => remove.mutateAsync(item.id)} />
                  </div>
                </li>
              ))}
            </ul>
          )
        }
      </Loaded>
    </Section>
  );
}
