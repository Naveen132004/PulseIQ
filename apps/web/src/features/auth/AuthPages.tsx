import { useMutation } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link, Navigate, useLocation } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { formValues, toDateInput } from "../../components/format";
import { linkClass } from "../../components/styles";
import { Button, ErrorMessage, Field, type FieldProps } from "../../components/ui";
import { AuthFrame, choiceClass, kinds, type Kind } from "./AuthFrame";
import { genders } from "./genders";
import { homeFor, useMe, useSessionActions } from "./session";

function AuthForm({
  title,
  note,
  submit,
  path,
  before,
  children,
  footer,
}: {
  title: string;
  note?: string;
  submit: string;
  path: string;
  before?: ReactNode;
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
    <AuthFrame title={title} note={note}>
      {before}
      <form
        className="space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          mutation.mutate(event.currentTarget);
        }}
      >
        {children(mutation.error)}
        <ErrorMessage error={mutation.error} />
        <Button type="submit" disabled={mutation.isPending} className="w-full">
          {mutation.isPending ? "Please wait…" : submit}
        </Button>
      </form>
      <p className="mt-6 text-muted">{footer}</p>
    </AuthFrame>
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
          <fieldset>
            <legend className="mb-2 font-semibold">I am a</legend>
            <div className="grid grid-cols-3 gap-2">
              {kinds.map(({ role, label, Icon }, index) => (
                <label
                  key={role}
                  className={`${choiceClass} cursor-pointer has-checked:border-leaf has-checked:bg-mint has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-leaf`}
                >
                  <input
                    type="radio"
                    name="role"
                    value={role}
                    defaultChecked={index === 0}
                    className="sr-only"
                  />
                  <Icon size={24} aria-hidden className="text-leaf" />
                  {label}
                </label>
              ))}
            </div>
          </fieldset>
          <Field {...email} error={error} />
          <div>
            <Field
              label="Password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
              error={error}
            />
            <Link to="/forgot-password" className={`mt-2 inline-block ${linkClass}`}>
              Forgot your password?
            </Link>
          </div>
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
const forms = {
  patient: {
    title: "Create a patient account",
    note: "Track your readings, keep your reports and share them only when you choose.",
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
} satisfies Record<Kind, { title: string; note: string; fields: FieldProps[] }>;

function GenderChoice() {
  return (
    <fieldset>
      <legend className="mb-2 font-semibold">Gender</legend>
      <div className="grid grid-cols-2 gap-2">
        {genders.map(([value, label]) => (
          <label
            key={value}
            className="flex min-h-11 cursor-pointer items-center gap-3 rounded-lg border border-control bg-surface px-3 py-2 hover:border-ink has-checked:border-leaf has-checked:bg-mint"
          >
            <input type="radio" name="gender" value={value} required className="size-4" />
            {label}
          </label>
        ))}
      </div>
      <p className="mt-2 text-sm text-muted">
        Choosing Female adds an optional, private period log. Doctors don&apos;t see your answer,
        and you can change it later.
      </p>
    </fieldset>
  );
}

export function RegisterPage({ kind = "patient" }: { kind?: Kind }) {
  const { title, note, fields } = forms[kind];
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
      before={
        <nav aria-label="Kind of account" className="mb-6 grid grid-cols-3 gap-2">
          {kinds.map(({ kind: other, to, label, Icon }) => (
            <Link
              key={other}
              to={to}
              replace
              aria-current={other === kind ? "page" : undefined}
              className={`${choiceClass} aria-[current=page]:border-leaf aria-[current=page]:bg-mint`}
            >
              <Icon size={24} aria-hidden className="text-leaf" />
              {label}
            </Link>
          ))}
        </nav>
      }
      footer={
        <>
          Already registered?{" "}
          <Link to="/login" className={linkClass}>
            Log in
          </Link>
        </>
      }
    >
      {(error) => (
        <>
          {fields.map((field) => (
            <Field key={field.name} {...field} {...extra[field.name]} error={error} />
          ))}
          {kind === "patient" && <GenderChoice />}
          <Field
            {...email}
            hint="Use your own address, such as your Gmail. We'll send a code to it."
            error={error}
          />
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
            <input
              type="checkbox"
              name="accept_privacy"
              required
              className="mt-1 size-5 shrink-0"
            />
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
