import { useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { formValues, formatDate, toDateInput } from "../../components/format";
import { Button, ErrorMessage, Field, Loaded, Section } from "../../components/ui";
import { describeDoctor } from "./FindDoctorsPage";
import { formatTime } from "./labels";

const DAYS_AHEAD = 60;

export function BookPage() {
  const { doctorId = "" } = useParams();
  const navigate = useNavigate();
  // Set when the patient is moving an appointment they already have.
  const move = useSearchParams()[0].get("move");
  const [today] = useState(() => new Date());
  const [day, setDay] = useState(() => toDateInput(new Date(today.getTime() + 86_400_000)));
  const doctor = useGet<Schemas["DoctorPublic"]>(`/directory/doctors/${doctorId}`);
  const slots = useGet<string[]>(`/directory/doctors/${doctorId}/slots?day=${day}`, day !== "");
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
          <h1 className="text-2xl font-semibold break-words">
            {move ? "Reschedule with" : "Book"} {found.full_name}
          </h1>
          <p className="mt-2 text-muted">{describeDoctor(found)}</p>
          {found.bio && <p className="mt-3 max-w-2xl whitespace-pre-line">{found.bio}</p>}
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
                  className="mt-1 block rounded-md border border-slate-400 bg-surface px-3 py-2 font-normal"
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
                              className="cursor-pointer rounded-md border border-slate-400 bg-surface px-3 py-2 has-checked:border-teal has-checked:bg-cyan-soft"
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
                hint="The doctor sees this. Booking does not share your health records; you choose that under Sharing."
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
