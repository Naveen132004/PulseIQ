import { useState } from "react";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { formatDateTime, formValues } from "../../components/format";
import { Button, ErrorMessage, Field, Loaded, Section, type FieldProps } from "../../components/ui";
import { ClaimSection } from "../care/ClaimSection";
import { DeleteButton } from "../patient/DeleteButton";

type Hospital = Schemas["HospitalOut"];
type Doctor = Schemas["HospitalDoctorOut"];
type Department = Schemas["DepartmentOut"];

const statusNotes: Record<Hospital["status"], string | null> = {
  pending: "Your hospital is waiting for approval. You can set up departments now.",
  rejected: "Your hospital's registration was not approved.",
  approved: null,
};
const reviewLabels = {
  pending: "Waiting for review",
  verified: "Verified",
  rejected: "Not accepted",
};

function ProfileForm({ hospital }: { hospital: Hospital }) {
  const [saved, setSaved] = useState(false);
  const save = useAction(
    (form: HTMLFormElement) => send("PUT", "/hospital/profile", formValues(form)),
    () => setSaved(true),
  );
  const fields: (FieldProps & { name: keyof Hospital })[] = [
    { label: "Hospital name", name: "name", maxLength: 150, required: true },
    { label: "City", name: "city", maxLength: 80, required: true },
    { label: "Address", name: "address", maxLength: 300, required: true },
    { label: "Phone", name: "phone", type: "tel", required: true },
    {
      label: "Website",
      name: "website",
      type: "url",
      maxLength: 200,
      hint: "Starts with https://",
    },
    {
      label: "Latitude",
      name: "latitude",
      type: "number",
      step: "any",
      min: -90,
      max: 90,
      hint: "With both, patients can find you under “Near me” and get exact directions.",
    },
    { label: "Longitude", name: "longitude", type: "number", step: "any", min: -180, max: 180 },
  ];
  return (
    <form
      onChange={() => setSaved(false)}
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate(event.currentTarget);
      }}
    >
      <ErrorMessage error={save.error} />
      <div className="grid gap-4 sm:grid-cols-2">
        {fields.map((field) => (
          <Field
            key={field.name}
            {...field}
            defaultValue={hospital[field.name] ?? undefined}
            error={save.error}
          />
        ))}
      </div>
      <div className="mt-4 flex items-center gap-4">
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save"}
        </Button>
        {saved && <p role="status">Saved.</p>}
      </div>
    </form>
  );
}

function Departments({ items }: { items: Department[] }) {
  const add = useAction((form: HTMLFormElement) =>
    send("POST", "/hospital/departments", formValues(form)).then(() => form.reset()),
  );
  const remove = useAction((id: string) => send("DELETE", `/hospital/departments/${id}`));
  return (
    <>
      {items.length === 0 ? (
        <p className="text-muted">No departments yet.</p>
      ) : (
        <ul className="divide-y divide-line">
          {items.map((department) => (
            <li
              key={department.id}
              className="flex flex-wrap items-center justify-between gap-2 py-2"
            >
              <span className="break-words">{department.name}</span>
              <DeleteButton
                name={department.name}
                onDelete={() => remove.mutateAsync(department.id)}
              />
            </li>
          ))}
        </ul>
      )}
      <form
        className="mt-4 flex flex-wrap items-end gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          add.mutate(event.currentTarget);
        }}
      >
        <div className="min-w-0 flex-1 basis-52">
          <Field label="New department" name="name" maxLength={80} required error={add.error} />
        </div>
        <Button type="submit" variant="secondary" disabled={add.isPending}>
          Add department
        </Button>
      </form>
      <ErrorMessage error={add.error} />
    </>
  );
}

function DoctorRow({ doctor, departments }: { doctor: Doctor; departments: Department[] }) {
  const path = `/hospital/doctors/${doctor.id}`;
  const decide = useAction((approve: boolean) => send("POST", `${path}/decision`, { approve }));
  const update = useAction((change: Partial<Schemas["HospitalDoctorUpdate"]>) =>
    send("PUT", path, {
      department_id: doctor.department_id,
      is_active: doctor.is_active,
      ...change,
    }),
  );
  const busy = decide.isPending || update.isPending;
  return (
    <li className="py-4">
      <p className="font-medium break-words">
        {doctor.full_name} <span className="font-normal text-muted">({doctor.specialization})</span>
      </p>
      <p className="break-words text-muted">
        Registration {doctor.registration_no}, {doctor.council},{" "}
        {reviewLabels[doctor.verification_status]}
        {!doctor.is_active && ", deactivated"}
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        {doctor.verification_status !== "verified" && (
          <Button
            disabled={busy}
            aria-label={`Verify ${doctor.full_name}`}
            onClick={() => decide.mutate(true)}
          >
            Verify
          </Button>
        )}
        {doctor.verification_status === "pending" && (
          <Button
            variant="secondary"
            disabled={busy}
            aria-label={`Reject ${doctor.full_name}`}
            onClick={() => decide.mutate(false)}
          >
            Reject
          </Button>
        )}
        <select
          aria-label={`Department for ${doctor.full_name}`}
          value={doctor.department_id ?? ""}
          disabled={busy}
          onChange={(event) => update.mutate({ department_id: event.target.value || null })}
          className="control"
        >
          <option value="">No department</option>
          {departments.map((department) => (
            <option key={department.id} value={department.id}>
              {department.name}
            </option>
          ))}
        </select>
        <Button
          variant="secondary"
          disabled={busy}
          aria-label={`${doctor.is_active ? "Deactivate" : "Reactivate"} ${doctor.full_name}`}
          onClick={() => update.mutate({ is_active: !doctor.is_active })}
        >
          {doctor.is_active ? "Deactivate" : "Reactivate"}
        </Button>
      </div>
      <ErrorMessage error={decide.error ?? update.error} />
    </li>
  );
}

function Running({ departments }: { departments: Department[] }) {
  const summary = useGet<Schemas["HospitalSummary"]>("/hospital/summary");
  const doctors = useGet<Doctor[]>("/hospital/doctors");
  const appointments = useGet<Schemas["HospitalAppointment"][]>("/hospital/appointments");
  return (
    <>
      <Section title="Summary">
        <Loaded query={summary}>
          {(s) => {
            const count = (status: string) => s.appointments[status] ?? 0;
            const figures = [
              ["Doctors", `${s.verified_doctors} verified of ${s.doctors}`],
              ["Departments", s.departments],
              ["Open appointments", count("requested") + count("accepted")],
              ["Completed appointments", count("completed")],
            ];
            return (
              <dl className="grid gap-4 sm:grid-cols-4">
                {figures.map(([label, value]) => (
                  <div key={label}>
                    <dt className="text-sm text-muted">{label}</dt>
                    <dd className="text-3xl font-bold tabular-nums">{value}</dd>
                  </div>
                ))}
              </dl>
            );
          }}
        </Loaded>
      </Section>
      <Section title="Doctors">
        <Loaded query={doctors}>
          {(items) =>
            items.length === 0 ? (
              <p className="text-muted">
                No doctors yet. A doctor joins by choosing your hospital in their PulseIQ profile.
              </p>
            ) : (
              <ul className="divide-y divide-line">
                {items.map((doctor) => (
                  <DoctorRow key={doctor.id} doctor={doctor} departments={departments} />
                ))}
              </ul>
            )
          }
        </Loaded>
      </Section>
      <Section title="Appointments">
        <p className="mb-3 text-muted">
          Scheduling details only. Patient names, reasons and records are never shown here.
        </p>
        <Loaded query={appointments}>
          {(items) =>
            items.length === 0 ? (
              <p className="text-muted">No appointments yet.</p>
            ) : (
              <ul className="space-y-1">
                {items.map((a) => (
                  <li key={a.id} className="break-words">
                    {formatDateTime(a.starts_at)}, {a.doctor_name}, {a.status}
                  </li>
                ))}
              </ul>
            )
          }
        </Loaded>
      </Section>
    </>
  );
}

export function HospitalPage() {
  const hospital = useGet<Hospital>("/hospital/profile");
  const departments = useGet<Department[]>("/hospital/departments");
  return (
    <Loaded query={hospital}>
      {(found) => (
        <>
          <h1 className="mb-6 page-title break-words">{found.name}</h1>
          <div className="space-y-5">
            {statusNotes[found.status] && <p className="note">{statusNotes[found.status]}</p>}
            {found.status === "approved" && <Running departments={departments.data ?? []} />}
            <Section title="Departments">
              <Loaded query={departments}>{(items) => <Departments items={items} />}</Loaded>
            </Section>
            <Section title="Hospital details">
              <ProfileForm hospital={found} />
            </Section>
            <ClaimSection kind="hospital" />
          </div>
        </>
      )}
    </Loaded>
  );
}
