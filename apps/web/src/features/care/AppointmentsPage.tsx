import { useState } from "react";
import { Link } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { ConfirmButton } from "../../components/ConfirmButton";
import { formatDate, formatDateTime } from "../../components/format";
import { buttonClass, linkButton } from "../../components/styles";
import { Loaded, Section } from "../../components/ui";
import { statusLabels } from "./labels";

type Appointment = Schemas["PatientAppointment"];

export function Notes({ path }: { path: string }) {
  const notes = useGet<Schemas["ConsultationOut"]>(path);
  return (
    <div className="mt-3 rounded-xl bg-canvas p-4">
      <Loaded query={notes}>
        {(found) => (
          <dl className="space-y-2">
            <dt className="font-medium">Doctor's notes</dt>
            <dd className="whitespace-pre-line">{found.notes}</dd>
            {found.recommendations && (
              <>
                <dt className="font-medium">Recommendations</dt>
                <dd className="whitespace-pre-line">{found.recommendations}</dd>
              </>
            )}
            {found.prescription && (
              <>
                <dt className="font-medium">Prescription</dt>
                <dd className="whitespace-pre-line">{found.prescription}</dd>
              </>
            )}
            {found.follow_up_on && (
              <>
                <dt className="font-medium">Follow-up</dt>
                <dd>{formatDate(found.follow_up_on)}</dd>
              </>
            )}
          </dl>
        )}
      </Loaded>
    </div>
  );
}

function Row({ appointment }: { appointment: Appointment }) {
  const [open, setOpen] = useState(false);
  const cancel = useAction(() => send("POST", `/patient/appointments/${appointment.id}/cancel`));
  const live = appointment.status === "requested" || appointment.status === "accepted";
  return (
    <li className="py-4">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="min-w-0 flex-1 basis-60 break-words">
          <p className="font-medium">
            {formatDateTime(appointment.starts_at)} with {appointment.doctor_name}
          </p>
          <p className="text-muted">
            {[appointment.specialization, appointment.hospital_name].filter(Boolean).join(", ")}
          </p>
          <p>{statusLabels[appointment.status]}</p>
        </div>
        <div className="flex flex-wrap items-center gap-1">
          {appointment.has_consultation && (
            <button type="button" className={linkButton} onClick={() => setOpen(!open)}>
              {open ? "Hide notes" : "View notes"}
            </button>
          )}
          {live && (
            <>
              <Link to={`/app/sharing?doctor=${appointment.doctor_id}`} className={linkButton}>
                Share records
              </Link>
              <Link
                to={`/app/doctors/${appointment.doctor_id}?move=${appointment.id}`}
                className={linkButton}
              >
                Reschedule
              </Link>
              <ConfirmButton
                label="Cancel"
                ariaLabel={`Cancel appointment with ${appointment.doctor_name}`}
                question="Cancel this appointment?"
                onConfirm={() => cancel.mutateAsync()}
              />
            </>
          )}
        </div>
      </div>
      {open && <Notes path={`/patient/appointments/${appointment.id}/consultation`} />}
    </li>
  );
}

function Lists({ items }: { items: Appointment[] }) {
  const [now] = useState(() => Date.now());
  const isAhead = (visit: Appointment) =>
    ["requested", "accepted"].includes(visit.status) && Date.parse(visit.starts_at) > now;
  const byTime = (a: Appointment, b: Appointment) => a.starts_at.localeCompare(b.starts_at);
  const groups = [
    { title: "Coming up", empty: "Nothing coming up.", visits: items.filter(isAhead).sort(byTime) },
    {
      title: "Earlier",
      empty: "No earlier appointments.",
      visits: items
        .filter((visit) => !isAhead(visit))
        .sort(byTime)
        .reverse(),
    },
  ];
  return (
    <div className="space-y-5">
      {groups.map(({ title, empty, visits }) => (
        <Section key={title} title={title}>
          {visits.length === 0 ? (
            <p className="text-muted">{empty}</p>
          ) : (
            <ul className="divide-y divide-line">
              {visits.map((visit) => (
                <Row key={visit.id} appointment={visit} />
              ))}
            </ul>
          )}
        </Section>
      ))}
    </div>
  );
}

export function AppointmentsPage() {
  const appointments = useGet<Appointment[]>("/patient/appointments");
  return (
    <>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <h1 className="page-title">Appointments</h1>
        <Link to="/app/doctors" className={buttonClass()}>
          Find a doctor
        </Link>
      </div>
      <Loaded query={appointments}>
        {(items) =>
          items.length === 0 ? (
            <p className="note">
              No appointments yet. Choose a doctor and a free time to ask for one.
            </p>
          ) : (
            <Lists items={items} />
          )
        }
      </Loaded>
    </>
  );
}
