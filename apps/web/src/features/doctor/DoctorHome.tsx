import { useState } from "react";
import { Link } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { formatDateTime, formValues } from "../../components/format";
import { linkButton } from "../../components/styles";
import { Button, ErrorMessage, Field, Loaded, Section } from "../../components/ui";
import { statusLabels } from "../care/labels";

type Appointment = Schemas["DoctorAppointment"];
type Profile = Schemas["DoctorProfileOut"];

export const useDoctorProfile = () => useGet<Profile>("/doctor/profile");

/** Explains why the doctor's tools are locked, or null when they are open. */
export function lockReason(profile: Profile): string | null {
  if (!profile.is_active) return "Your hospital has deactivated your profile.";
  if (profile.verification_status === "pending") {
    return "Your registration is waiting for review. Patients can't find you yet.";
  }
  if (profile.verification_status === "rejected") {
    return "Your registration was not accepted. Correct your details in your profile to send them for review again.";
  }
  return null;
}

function NotesForm({ appointment, onDone }: { appointment: Appointment; onDone: () => void }) {
  const path = `/doctor/appointments/${appointment.id}/consultation`;
  const existing = useGet<Schemas["ConsultationOut"]>(path, appointment.has_consultation);
  const save = useAction((form: HTMLFormElement) => send("PUT", path, formValues(form)), onDone);
  if (appointment.has_consultation && !existing.data)
    return <Loaded query={existing}>{() => null}</Loaded>;
  return (
    <form
      className="mt-3 space-y-4 rounded-xl bg-canvas p-4"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate(event.currentTarget);
      }}
    >
      <ErrorMessage error={save.error} />
      <Field
        label="Notes"
        name="notes"
        multiline
        maxLength={4000}
        required
        defaultValue={existing.data?.notes}
        error={save.error}
        hint="The patient can read these."
      />
      <Field
        label="Recommendations"
        name="recommendations"
        multiline
        maxLength={2000}
        defaultValue={existing.data?.recommendations ?? undefined}
        error={save.error}
      />
      <Field
        label="Prescription"
        name="prescription"
        multiline
        maxLength={2000}
        defaultValue={existing.data?.prescription ?? undefined}
        error={save.error}
        hint="Medicine, dose and how long. You are responsible for what you prescribe."
      />
      <Field
        label="Follow-up date"
        name="follow_up_on"
        type="date"
        defaultValue={existing.data?.follow_up_on ?? undefined}
        error={save.error}
      />
      <div className="flex gap-3">
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save notes"}
        </Button>
        <Button variant="secondary" onClick={onDone}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

const actions: Record<string, [action: string, label: string][]> = {
  requested: [
    ["accept", "Accept"],
    ["reject", "Decline"],
  ],
  accepted: [
    ["complete", "Mark completed"],
    ["cancel", "Cancel"],
  ],
};

function Row({ appointment }: { appointment: Appointment }) {
  const [writing, setWriting] = useState(false);
  const change = useAction((action: string) =>
    send("POST", `/doctor/appointments/${appointment.id}/${action}`),
  );
  const canWrite = appointment.status === "accepted" || appointment.status === "completed";
  return (
    <li className="py-4">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="min-w-0 flex-1 basis-60 break-words">
          <p className="font-medium">
            {formatDateTime(appointment.starts_at)},{" "}
            <Link
              to={`/doctor/patients/${appointment.patient_id}`}
              className="text-leaf underline underline-offset-4 hover:text-leaf-dark"
            >
              {appointment.patient_name}
            </Link>
          </p>
          {appointment.reason && (
            <p className="whitespace-pre-line">Reason: {appointment.reason}</p>
          )}
          <p className="text-muted">
            {appointment.status === "requested"
              ? "Waiting for you"
              : statusLabels[appointment.status]}
          </p>
          <ErrorMessage error={change.error} />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {actions[appointment.status]?.map(([action, label]) => (
            <Button
              key={action}
              variant={action === "accept" ? "primary" : "secondary"}
              disabled={change.isPending}
              aria-label={`${label}: ${appointment.patient_name}`}
              onClick={() => change.mutate(action)}
            >
              {label}
            </Button>
          ))}
          {canWrite && !writing && (
            <button type="button" className={linkButton} onClick={() => setWriting(true)}>
              {appointment.has_consultation ? "Edit notes" : "Write notes"}
            </button>
          )}
        </div>
      </div>
      {writing && <NotesForm appointment={appointment} onDone={() => setWriting(false)} />}
    </li>
  );
}

function Appointments() {
  const appointments = useGet<Appointment[]>("/doctor/appointments");
  const patients = useGet<Schemas["PatientAccess"][]>("/doctor/patients");
  return (
    <div className="space-y-5">
      <Section title="Appointments">
        <Loaded query={appointments}>
          {(items) =>
            items.length === 0 ? (
              <p className="text-muted">
                No appointments yet. Set your consulting hours in your profile so patients can book.
              </p>
            ) : (
              <ul className="divide-y divide-line">
                {items.map((appointment) => (
                  <Row key={appointment.id} appointment={appointment} />
                ))}
              </ul>
            )
          }
        </Loaded>
      </Section>
      <Section title="Patients sharing with you">
        <Loaded query={patients}>
          {(items) =>
            items.length === 0 ? (
              <p className="text-muted">No patient is sharing records with you now.</p>
            ) : (
              <ul className="space-y-2">
                {items.map((patient) => (
                  <li key={patient.patient_id}>
                    <Link
                      to={`/doctor/patients/${patient.patient_id}`}
                      className="text-leaf underline underline-offset-4 hover:text-leaf-dark"
                    >
                      {patient.full_name}
                    </Link>
                    {patient.expires_at && (
                      <span className="text-muted">
                        {" "}
                        until {formatDateTime(patient.expires_at)}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            )
          }
        </Loaded>
      </Section>
    </div>
  );
}

export function DoctorHome() {
  const profile = useDoctorProfile();
  return (
    <Loaded query={profile}>
      {(found) => {
        const locked = lockReason(found);
        return (
          <>
            <h1 className="mb-6 page-title break-words">Hello, {found.full_name}</h1>
            {locked ? <p className="note">{locked}</p> : <Appointments />}
          </>
        );
      }}
    </Loaded>
  );
}
