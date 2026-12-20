import { useMutation } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link, Navigate, useLocation } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { formValues, toDateInput } from "../../components/format";
import { Button, ErrorMessage, Field, type FieldProps } from "../../components/ui";
import { homeFor, useMe, useSessionActions } from "./session";

const linkClass = "font-medium text-teal underline";

function AuthForm({
  title,
  note,
  submit,
  path,
  children,
  footer,
}: {
  title: string;
  note?: string;
  submit: string;
  path: string;
  children: (error: unknown) => ReactNode;
  footer: ReactNode;
}) {
  const me = useMe();
  const { start } = useSessionActions();
  const from = (useLocation().state as { from?: string } | null)?.from;
  const mutation = useMutation({
    mutationFn: async (form: HTMLFormElement) => {
      const values = formValues(form);
      if ("accept_privacy" in values) values.accept_privacy = true;
      const tokens = (await (await send("POST", path, values)).json()) as Schemas["TokenResponse"];
      await start(tokens.access_token);
    },
  });
  if (me.data) {
    const home = homeFor(me.data.role);
    // Go back to the page that asked for login only if it belongs to this kind of account.
    return <Navigate to={from?.startsWith(home) ? from : home} replace />;
  }
  return (
    <div className="mx-auto max-w-md">
      <h1 className="text-2xl font-semibold">{title}</h1>
      {note && <p className="mt-2 text-muted">{note}</p>}
      <form
        className="mt-6 space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          mutation.mutate(event.currentTarget);
        }}
      >
        <ErrorMessage error={mutation.error} />
        {children(mutation.error)}
        <Button type="submit" disabled={mutation.isPending} className="w-full">
          {mutation.isPending ? "Please wait…" : submit}
        </Button>
      </form>
      <p className="mt-6 text-muted">{footer}</p>
    </div>
  );
}

const email: FieldProps = {
  label: "Email",
  name: "email",
  type: "email",
  autoComplete: "email",
  required: true,
};

export function LoginPage() {
  return (
    <AuthForm
      title="Log in"
      submit="Log in"
      path="/auth/login"
      footer={
        <>
          New to PulseIQ?{" "}
          <Link to="/register" className={linkClass}>
            Create an account
          </Link>
        </>
      }
    >
      {(error) => (
        <>
          <Field {...email} error={error} />
          <Field
            label="Password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
            error={error}
          />
        </>
      )}
    </AuthForm>
  );
}

const name: FieldProps = {
  label: "Full name",
  name: "full_name",
  maxLength: 120,
  required: true,
};
const kinds = {
  patient: {
    title: "Create a patient account",
    note: undefined,
    fields: [
      { ...name, autoComplete: "name" },
      {
        label: "Date of birth",
        name: "date_of_birth",
        type: "date",
        hint: "You must be 18 or older.",
        required: true,
      },
    ],
  },
  doctor: {
    title: "Register as a doctor",
    note: "Patients can find you after a reviewer has checked your registration.",
    fields: [
      name,
      {
        label: "Specialization",
        name: "specialization",
        required: true,
        options: [],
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
    ],
  },
  hospital: {
    title: "Register a hospital",
    note: "Your hospital appears to patients after PulseIQ approves it.",
    fields: [
      {
        label: "Hospital name",
        name: "hospital_name",
        maxLength: 150,
        required: true,
      },
      { label: "Address", name: "address", maxLength: 300, required: true },
      { label: "City", name: "city", maxLength: 80, required: true },
      { label: "Phone", name: "phone", type: "tel", required: true },
    ],
  },
} satisfies Record<string, { title: string; note?: string; fields: FieldProps[] }>;

type Kind = keyof typeof kinds;
const others: [Kind, string, string][] = [
  ["patient", "/register", "Patient account"],
  ["doctor", "/register/doctor", "Doctor account"],
  ["hospital", "/register/hospital", "Hospital account"],
];

export function RegisterPage({ kind = "patient" }: { kind?: Kind }) {
  const { title, note, fields } = kinds[kind];
  const specializations = useGet<string[]>("/directory/specializations", kind === "doctor");
  const adult = new Date();
  adult.setFullYear(adult.getFullYear() - 18);
  const extra: Record<string, Partial<FieldProps>> = {
    date_of_birth: { max: toDateInput(adult) },
    specialization: {
      options: (specializations.data ?? []).map((s) => [s, s] as const),
    },
  };
  return (
    <AuthForm
      key={kind}
      title={title}
      note={note}
      submit="Create account"
      path={`/auth/register/${kind}`}
      footer={
        <>
          Already registered?{" "}
          <Link to="/login" className={linkClass}>
            Log in
          </Link>
          {others
            .filter(([other]) => other !== kind)
            .map(([other, to, label]) => (
              <span key={other}>
                {" · "}
                <Link to={to} className={linkClass}>
                  {label}
                </Link>
              </span>
            ))}
        </>
      }
    >
      {(error) => (
        <>
          {fields.map((field) => (
            <Field key={field.name} {...field} {...extra[field.name]} error={error} />
          ))}
          <Field {...email} error={error} />
          <Field
            label="Password"
            name="password"
            type="password"
            autoComplete="new-password"
            minLength={10}
            maxLength={128}
            hint="At least 10 characters. Three or four random words work well."
            required
            error={error}
          />
          <label className="flex gap-3">
            <input type="checkbox" name="accept_privacy" required className="mt-1 size-4" />
            <span>
              I have read the{" "}
              <Link to="/privacy" target="_blank" className={linkClass}>
                privacy notice
              </Link>{" "}
              and agree to PulseIQ storing the information I enter.
            </span>
          </label>
        </>
      )}
    </AuthForm>
  );
}
