import { useState } from "react";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { formValues } from "../../components/format";
import { Button, ErrorMessage, Field, Loaded, Section, type FieldProps } from "../../components/ui";
import { ClaimSection } from "../care/ClaimSection";
import { lockReason, useDoctorProfile } from "./DoctorHome";

type Profile = Schemas["DoctorProfileOut"];
type Rule = Schemas["AvailabilityRuleIO"];

function Saved({ show }: { show: boolean }) {
  return show ? <p role="status">Saved.</p> : null;
}

function ProfileForm({ profile }: { profile: Profile }) {
  const specializations = useGet<string[]>("/directory/specializations");
  const hospitals = useGet<Schemas["HospitalPublic"][]>("/directory/hospitals");
  const [saved, setSaved] = useState(false);
  const save = useAction(
    (form: HTMLFormElement) => send("PUT", "/doctor/profile", formValues(form)),
    () => setSaved(true),
  );
  const fields: (FieldProps & { name: keyof Profile })[] = [
    { label: "Full name", name: "full_name", maxLength: 120, required: true },
    {
      label: "Specialization",
      name: "specialization",
      required: true,
      options: (specializations.data ?? [profile.specialization]).map((s) => [s, s] as const),
    },
    { label: "Qualifications", name: "qualifications", maxLength: 200 },
    {
      label: "Years of experience",
      name: "years_experience",
      type: "number",
      min: 0,
      max: 70,
    },
    {
      label: "Medical registration number",
      name: "registration_no",
      maxLength: 40,
      required: true,
    },
    {
      label: "Medical council",
      name: "council",
      maxLength: 120,
      required: true,
    },
    {
      label: "Hospital",
      name: "hospital_id",
      options: [
        ["", "Independent practice"],
        ...(hospitals.data ?? []).map((h) => [h.id, `${h.name}, ${h.city}`] as const),
      ],
    },
    {
      label: "Consultation fee in rupees",
      name: "consultation_fee",
      type: "number",
      min: 0,
      max: 100000,
      hint: "Patients see it. They pay you, not PulseIQ.",
    },
    {
      label: "City",
      name: "city",
      maxLength: 80,
      hint: "Where you see patients, if you have no hospital here.",
    },
    { label: "About you", name: "bio", multiline: true, maxLength: 1000 },
  ];
  return (
    <form
      // Options arrive after the first render; remount so the saved choice is selected.
      key={`${specializations.isSuccess}${hospitals.isSuccess}`}
      onChange={() => setSaved(false)}
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate(event.currentTarget);
      }}
    >
      <p className="mb-4 text-muted">
        If you change your name, registration details or hospital, your profile is hidden from
        patients until it has been reviewed again.
      </p>
      <ErrorMessage error={save.error} />
      <div className="grid gap-4 sm:grid-cols-2">
        {fields.map((field) => (
          <Field
            key={field.name}
            {...field}
            defaultValue={profile[field.name]?.toString() ?? ""}
            error={save.error}
          />
        ))}
      </div>
      <div className="mt-4 flex items-center gap-4">
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save profile"}
        </Button>
        <Saved show={saved} />
      </div>
    </form>
  );
}

const days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const times = Array.from(
  { length: 49 },
  (_, i) => `${String(Math.floor(i / 2)).padStart(2, "0")}:${i % 2 ? "30" : "00"}`,
).slice(0, 48);
const control = "control";

function HoursForm({ rules }: { rules: Rule[] }) {
  const [saved, setSaved] = useState(false);
  const save = useAction(
    (form: HTMLFormElement) => {
      const data = new FormData(form);
      const next = days.flatMap((_, weekday) => {
        const start_time = data.get(`start${weekday}`);
        const end_time = data.get(`end${weekday}`);
        return start_time && end_time ? [{ weekday, start_time, end_time }] : [];
      });
      return send("PUT", "/doctor/availability", { rules: next });
    },
    () => setSaved(true),
  );
  return (
    <form
      onChange={() => setSaved(false)}
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate(event.currentTarget);
      }}
    >
      <p className="mb-4 text-muted">
        Indian Standard Time. Patients book 30-minute appointments inside these hours. Leave a day
        empty if you don't consult on it.
      </p>
      <ErrorMessage error={save.error} />
      <div className="space-y-2">
        {days.map((day, weekday) => {
          const rule = rules.find((r) => r.weekday === weekday);
          return (
            <fieldset key={day} className="flex flex-wrap items-center gap-2">
              <legend className="float-left w-28 font-medium">{day}</legend>
              {(["start", "end"] as const).map((edge) => (
                <select
                  key={edge}
                  name={`${edge}${weekday}`}
                  aria-label={`${day} ${edge}`}
                  defaultValue={rule?.[`${edge}_time`].slice(0, 5) ?? ""}
                  className={control}
                >
                  <option value="">{edge === "start" ? "From" : "To"}</option>
                  {times.map((time) => (
                    <option key={time}>{time}</option>
                  ))}
                </select>
              ))}
            </fieldset>
          );
        })}
      </div>
      <div className="mt-4 flex items-center gap-4">
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save hours"}
        </Button>
        <Saved show={saved} />
      </div>
    </form>
  );
}

function Hours() {
  const rules = useGet<Rule[]>("/doctor/availability");
  return <Loaded query={rules}>{(found) => <HoursForm rules={found} />}</Loaded>;
}

export function DoctorProfilePage() {
  const profile = useDoctorProfile();
  return (
    <>
      <h1 className="mb-6 page-title">Your profile</h1>
      <Loaded query={profile}>
        {(found) => {
          const locked = lockReason(found);
          return (
            <div className="space-y-5">
              {locked && <p className="note">{locked}</p>}
              <Section title="Professional details">
                <ProfileForm profile={found} />
              </Section>
              {!locked && (
                <Section title="Consulting hours">
                  <Hours />
                </Section>
              )}
              <ClaimSection kind="doctor" />
            </div>
          );
        }}
      </Loaded>
    </>
  );
}
