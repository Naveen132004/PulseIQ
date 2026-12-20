import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { send, type Schemas } from "../../api/client";
import { formValues, toDateInput } from "../../components/format";
import { Button, ErrorMessage, Field } from "../../components/ui";

export const categories: [Schemas["ReportCategory"], string][] = [
  ["lab", "Lab result"],
  ["prescription", "Prescription"],
  ["imaging", "Scan or X-ray"],
  ["discharge", "Discharge summary"],
  ["other", "Other"],
];
const MAX_MB = 15;

/** Uploads a new report, or edits the details of an existing one. */
export function ReportForm({
  report,
  onDone,
}: {
  report?: Schemas["ReportOut"];
  onDone: () => void;
}) {
  const client = useQueryClient();
  const [tooLarge, setTooLarge] = useState(false);
  const save = useMutation({
    mutationFn: (form: HTMLFormElement) =>
      report
        ? send("PUT", `/patient/records/${report.id}`, formValues(form))
        : send("POST", "/patient/records", new FormData(form)),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["patient", "records"] });
      onDone();
    },
  });
  return (
    <form
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const file = new FormData(form).get("file");
        const large = file instanceof File && file.size > MAX_MB * 1024 * 1024;
        setTooLarge(large);
        if (!large) save.mutate(form);
      }}
    >
      <ErrorMessage error={save.error} />
      {tooLarge && (
        <p role="alert" className="text-critical">
          The file is larger than {MAX_MB} MB. Choose a smaller one.
        </p>
      )}
      {!report && (
        <Field
          label="File"
          name="file"
          type="file"
          accept="application/pdf,image/jpeg,image/png"
          hint={`PDF, JPG or PNG, up to ${MAX_MB} MB. It is encrypted before it is stored.`}
          required
          error={save.error}
        />
      )}
      <Field
        label="Title"
        name="title"
        maxLength={150}
        defaultValue={report?.title}
        required
        error={save.error}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <Field
          label="Report type"
          name="category"
          options={categories}
          defaultValue={report?.category}
          required
          error={save.error}
        />
        <Field
          label="Report date"
          name="report_date"
          type="date"
          max={toDateInput(new Date())}
          defaultValue={report?.report_date}
          required
          error={save.error}
        />
      </div>
      <Field
        label="Description"
        name="description"
        multiline
        maxLength={1000}
        defaultValue={report?.description ?? undefined}
        error={save.error}
      />
      <div className="flex gap-3">
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? "Saving…" : report ? "Save" : "Upload"}
        </Button>
        <Button variant="secondary" onClick={onDone}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
