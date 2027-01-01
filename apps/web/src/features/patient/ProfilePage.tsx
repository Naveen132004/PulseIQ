import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { api, unwrap, type Schemas } from "../../api/client";
import { formatDate, formValues } from "../../components/format";
import { linkClass } from "../../components/styles";
import { Button, ErrorMessage, Field, Loaded, Section, type FieldProps } from "../../components/ui";
import { genderLabel, genders } from "../auth/genders";
import { EntryList } from "./EntryList";
import { historyLists } from "./lists";
import { PROFILE, useProfile } from "./useProfile";

type Profile = Schemas["MyProfile"];

const bloodGroups = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];
const fields: (FieldProps & { name: Exclude<keyof Profile, "cycle_available"> })[] = [
  { label: "Full name", name: "full_name", maxLength: 120, required: true },
  { label: "Date of birth", name: "date_of_birth", type: "date", required: true },
  {
    label: "Gender",
    name: "gender",
    options: [["", "Not added"], ...genders],
    hint: "Doctors don't see this. Female adds the optional Women's Health page to your menu.",
  },
  { label: "Height (cm)", name: "height_cm", type: "number", step: "0.1", min: 50, max: 260 },
  { label: "Weight (kg)", name: "weight_kg", type: "number", step: "0.1", min: 20, max: 400 },
  {
    label: "Blood group",
    name: "blood_group",
    options: [["", "Not known"], ...bloodGroups.map((g) => [g, g] as const)],
  },
  {
    label: "Care preferences",
    name: "care_preferences",
    multiline: true,
    maxLength: 2000,
    hint: "Anything a doctor should know, such as language or accessibility needs.",
  },
];

function ProfileForm({ profile, onDone }: { profile: Profile; onDone: () => void }) {
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: (form: HTMLFormElement) =>
      unwrap(
        api.PUT("/api/v1/patient/profile", { body: formValues(form) as Schemas["ProfileIn"] }),
      ),
    onSuccess: (saved) => {
      client.setQueryData(PROFILE, saved);
      onDone();
    },
  });
  return (
    <form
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
            defaultValue={profile[field.name] ?? ""}
            error={save.error}
          />
        ))}
      </div>
      <div className="mt-4 flex gap-3">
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

function ProfileSection({ profile }: { profile: Profile }) {
  const [editing, setEditing] = useState(false);
  const rows = [
    ["Name", profile.full_name],
    ["Date of birth", `${formatDate(profile.date_of_birth)} (age ${profile.age})`],
    ["Gender", genderLabel(profile.gender)],
    ["Height", profile.height_cm && `${profile.height_cm} cm`],
    ["Weight", profile.weight_kg && `${profile.weight_kg} kg`],
    ["Blood group", profile.blood_group],
    ["Care preferences", profile.care_preferences],
  ];
  return (
    <Section
      title="About you"
      action={
        !editing && (
          <Button variant="secondary" onClick={() => setEditing(true)}>
            Edit details
          </Button>
        )
      }
    >
      {editing ? (
        <ProfileForm profile={profile} onDone={() => setEditing(false)} />
      ) : (
        <dl className="grid gap-x-8 gap-y-3 sm:grid-cols-2">
          {rows.map(([label, value]) => (
            <div key={label} className="min-w-0 break-words">
              <dt className="text-sm text-muted">{label}</dt>
              <dd className="whitespace-pre-line">{value || "Not added"}</dd>
            </div>
          ))}
        </dl>
      )}
    </Section>
  );
}

export function ProfilePage() {
  const profile = useProfile();
  return (
    <>
      <h1 className="page-title">Health Profile</h1>
      <p className="mt-2 mb-6 text-muted">
        Your details and medical history.{" "}
        <Link to="/app/medications" className={linkClass}>
          Medications
        </Link>{" "}
        and{" "}
        <Link to="/app/contacts" className={linkClass}>
          emergency contacts
        </Link>{" "}
        have their own pages.
      </p>
      <div className="space-y-5">
        <Loaded query={profile}>{(data) => <ProfileSection profile={data} />}</Loaded>
        {historyLists.map((config) => (
          <EntryList key={config.path} config={config} />
        ))}
      </div>
    </>
  );
}
