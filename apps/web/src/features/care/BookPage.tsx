import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";

import { send } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { formatDate, formatDateTime, formValues, toDateInput } from "../../components/format";
import { linkClass } from "../../components/styles";
import { Button, ErrorMessage, Field, Loaded, Section } from "../../components/ui";
import { experience, formatFee, SampleBadge, type Doctor } from "./DoctorCard";
import { formatTime } from "./labels";

const DAYS_AHEAD = 60;

function DoctorProfile({ doctor }: { doctor: Doctor }) {
  const facts = [
    ["Qualifications", doctor.qualifications],
    ["Experience", experience(doctor)],
    ["Consultation fee", formatFee(doctor.consultation_fee)],
    ["Department", doctor.department_name],
    ["City", doctor.city],
    ["Next free time", doctor.next_free ? formatDateTime(doctor.next_free) : "None at the moment"],
  ];
  return (
    <div className="card">
      <p className="text-lg font-semibold text-leaf-dark">{doctor.specialization}</p>
      <p>
        {doctor.hospital_id ? (
          <Link to={`/app/hospitals/${doctor.hospital_id}`} className={linkClass}>
            {doctor.hospital_name}
          </Link>
        ) : (
          "Independent practice"
        )}
      </p>
      <dl className="mt-4 grid gap-x-8 gap-y-3 sm:grid-cols-2 lg:grid-cols-3">
        {facts.map(
          ([label, value]) =>
            value && (
              <div key={String(label)} className="min-w-0 break-words">
                <dt className="text-sm text-muted">{label}</dt>
                <dd>{value}</dd>
              </div>
            ),
        )}
      </dl>
      {doctor.bio && <p className="mt-4 max-w-2xl whitespace-pre-line">{doctor.bio}</p>}
      <p className="mt-4 text-sm text-muted">
        The doctor gave these details. The fee is paid to the doctor, not through PulseIQ.
      </p>
    </div>
  );
}

export function BookPage() {
  const { doctorId = "" } = useParams();
  const navigate = useNavigate();
  // Set when the patient is moving an appointment they already have.
  const move = useSearchParams()[0].get("move");
  const [today] = useState(() => new Date());
  const [chosen, setDay] = useState<string | null>(null);
  const doctor = useGet<Doctor>(`/directory/doctors/${doctorId}`);
  // Opens on the first day with a free time, so the first thing shown can be booked.
  const firstFree = doctor.data?.next_free
    ? new Date(doctor.data.next_free)
    : new Date(today.getTime() + 86_400_000);
  const day = chosen ?? toDateInput(firstFree);
  const slots = useGet<string[]>(
    `/directory/doctors/${doctorId}/slots?day=${day}`,
    doctor.isSuccess && day !== "",
  );
  const book = useAction(
    (form: HTMLFormElement) =>
      move
        ? send("POST", `/patient/appointments/${move}/reschedule`, {
            starts_at: formValues(form).starts_at,
          })
        : send("POST", "/patient/appointments", { doctor_id: doctorId, ...formValues(form) }),
    () => void navigate("/app/appointments"),
  );
  return (
    <Loaded query={doctor}>
      {(found) => (
        <>
          <h1 className="page-title break-words">
            {move && "Reschedule with "}
            {found.full_name}
          </h1>
          {found.is_sample && (
            <p className="mt-2">
              <SampleBadge what="doctor" />
            </p>
          )}
          <div className="mt-4">
            <DoctorProfile doctor={found} />
          </div>
          <form
            className="mt-6 max-w-2xl space-y-5"
            onSubmit={(event) => {
              event.preventDefault();
              book.mutate(event.currentTarget);
            }}
          >
            <Section title="Choose a time">
              <label className="font-medium">
                Date
                <input
                  type="date"
                  required
                  value={day}
                  min={toDateInput(today)}
                  max={toDateInput(new Date(today.getTime() + DAYS_AHEAD * 86_400_000))}
                  onChange={(event) => setDay(event.target.value)}
                  className="mt-1 block control font-normal"
                />
              </label>
              <div className="mt-4">
                <Loaded query={slots}>
                  {(times) =>
                    times.length === 0 ? (
                      <p className="text-muted">
                        No free times on {day ? formatDate(day) : "this day"}. Try another date.
                      </p>
                    ) : (
                      <fieldset>
                        <legend className="font-medium">
                          Free 30-minute times, shown in your local time
                        </legend>
                        <div className="mt-2 flex flex-wrap gap-2">
                          {times.map((time) => (
                            <label
                              key={time}
                              className="cursor-pointer control has-checked:border-leaf has-checked:bg-mint"
                            >
                              <input
                                type="radio"
                                name="starts_at"
                                value={time}
                                required
                                className="mr-2"
                              />
                              {formatTime(time)}
                            </label>
                          ))}
                        </div>
                      </fieldset>
                    )
                  }
                </Loaded>
              </div>
            </Section>
            {move ? (
              <p className="text-muted">The doctor will be asked to accept the new time.</p>
            ) : (
              <Field
                label="Reason for the visit"
                name="reason"
                multiline
                maxLength={1000}
                hint="The doctor sees this. Booking does not share your health records; you choose that under Privacy and Sharing."
                error={book.error}
              />
            )}
            <ErrorMessage error={book.error} />
            <Button type="submit" disabled={book.isPending || !slots.data?.length}>
              {book.isPending ? "Saving…" : move ? "Move appointment" : "Request appointment"}
            </Button>
          </form>
        </>
      )}
    </Loaded>
  );
}
