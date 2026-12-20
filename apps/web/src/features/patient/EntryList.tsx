import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { send } from "../../api/client";
import { formValues, toDateInput, toDateTimeInput } from "../../components/format";
import { linkButton } from "../../components/styles";
import { Button, ErrorMessage, Field, Loaded, Section } from "../../components/ui";
import { DeleteButton } from "./DeleteButton";
import type { Entry, ListConfig } from "./lists";

export function useEntries(path: string) {
  return useQuery({
    queryKey: ["patient", path],
    queryFn: async () => (await (await send("GET", path)).json()) as Entry[],
  });
}

function EntryForm({
  config,
  entry,
  onDone,
}: {
  config: ListConfig;
  entry?: Entry;
  onDone: () => void;
}) {
  const client = useQueryClient();
  // Fixed while the form is open, so typing never changes a default or a limit.
  const [now] = useState(() => new Date());
  const save = useMutation({
    mutationFn: (form: HTMLFormElement) => {
      const values = formValues(form);
      for (const { name, type } of config.fields) {
        // The picker gives local time; the server needs an exact moment.
        if (type === "datetime-local") values[name] = new Date(String(values[name])).toISOString();
      }
      return entry
        ? send("PUT", `${config.path}/${entry.id}`, values)
        : send("POST", config.path, values);
    },
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["patient", config.path] });
      onDone();
    },
  });

  function initial(name: string, type?: string) {
    const value = entry?.[name];
    if (type === "datetime-local") return toDateTimeInput(value ? new Date(value) : now);
    return value ?? undefined;
  }
  function latest(name: string, type?: string) {
    if (type === "datetime-local") return toDateTimeInput(now);
    return type === "date" && name !== "end_date" ? toDateInput(now) : undefined;
  }

  return (
    <form
      className="my-3 space-y-4 rounded-md bg-canvas p-4"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate(event.currentTarget);
      }}
    >
      <ErrorMessage error={save.error} />
      {config.fields.map((field) => (
        <Field
          key={field.name}
          {...field}
          defaultValue={initial(field.name, field.type)}
          max={latest(field.name, field.type)}
          error={save.error}
        />
      ))}
      <div className="flex gap-3">
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save"}
        </Button>
        <Button variant="secondary" onClick={onDone}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

function EntryRow({
  config,
  entry,
  onEdit,
}: {
  config: ListConfig;
  entry: Entry;
  onEdit: () => void;
}) {
  const client = useQueryClient();
  const [name, ...details] = config.describe(entry);
  return (
    <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
      <div className="min-w-0 flex-1 basis-60 break-words">
        <p className="font-medium">{name}</p>
        <p className="whitespace-pre-line text-muted">{details.filter(Boolean).join(" · ")}</p>
      </div>
      <div className="flex items-center gap-1">
        <button type="button" onClick={onEdit} aria-label={`Edit ${name}`} className={linkButton}>
          Edit
        </button>
        <DeleteButton
          name={name}
          onDelete={async () => {
            await send("DELETE", `${config.path}/${entry.id}`);
            await client.invalidateQueries({ queryKey: ["patient", config.path] });
          }}
        />
      </div>
    </div>
  );
}

export function EntryList({ config }: { config: ListConfig }) {
  const entries = useEntries(config.path);
  /** "new", or the ID of the entry being edited. */
  const [editing, setEditing] = useState<string | null>(null);
  const close = () => setEditing(null);
  return (
    <Section
      title={config.title}
      action={
        editing !== "new" && (
          <Button variant="secondary" onClick={() => setEditing("new")}>
            Add {config.noun}
          </Button>
        )
      }
    >
      {editing === "new" && <EntryForm config={config} onDone={close} />}
      <Loaded query={entries}>
        {(items) =>
          items.length === 0 ? (
            <p className="text-muted">None added.</p>
          ) : (
            <ul className="divide-y divide-line">
              {items.map((entry) => (
                <li key={entry.id} className="py-3">
                  {editing === entry.id ? (
                    <EntryForm config={config} entry={entry} onDone={close} />
                  ) : (
                    <EntryRow config={config} entry={entry} onEdit={() => setEditing(entry.id)} />
                  )}
                </li>
              ))}
            </ul>
          )
        }
      </Loaded>
    </Section>
  );
}
