import { useMutation } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link, Navigate, useLocation } from "react-router";

import { api, unwrap, type Schemas } from "../../api/client";
import { formValues, toDateInput } from "../../components/format";
import { Button, ErrorMessage, Field } from "../../components/ui";
import { useMe, useSessionActions } from "./session";

const linkClass = "font-medium text-teal underline";

function AuthForm({
  title,
  submit,
  action,
  children,
  footer,
}: {
  title: string;
  submit: string;
  action: (values: Record<string, unknown>) => Promise<Schemas["TokenResponse"]>;
  children: (error: unknown) => ReactNode;
  footer: ReactNode;
}) {
  const me = useMe();
  const { start } = useSessionActions();
  const from = (useLocation().state as { from?: string } | null)?.from ?? "/app";
  const mutation = useMutation({
    mutationFn: async (form: HTMLFormElement) => {
      const tokens = await action(formValues(form));
      await start(tokens.access_token);
    },
  });
  if (me.data) return <Navigate to={from} replace />;
  return (
    <div className="mx-auto max-w-md">
      <h1 className="text-2xl font-semibold">{title}</h1>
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

export function LoginPage() {
  return (
    <AuthForm
      title="Log in"
      submit="Log in"
      action={(values) =>
        unwrap(api.POST("/api/v1/auth/login", { body: values as Schemas["Login"] }))
      }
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
          <Field
            label="Email"
            name="email"
            type="email"
            autoComplete="email"
            required
            error={error}
          />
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

export function RegisterPage() {
  const latestBirthDate = new Date();
  latestBirthDate.setFullYear(latestBirthDate.getFullYear() - 18);
  return (
    <AuthForm
      title="Create a patient account"
      submit="Create account"
      action={(values) => {
        const body = { ...values, accept_privacy: values.accept_privacy === "on" };
        return unwrap(
          api.POST("/api/v1/auth/register/patient", {
            body: body as unknown as Schemas["RegisterPatient"],
          }),
        );
      }}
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
          <Field
            label="Full name"
            name="full_name"
            autoComplete="name"
            maxLength={120}
            required
            error={error}
          />
          <Field
            label="Date of birth"
            name="date_of_birth"
            type="date"
            max={toDateInput(latestBirthDate)}
            hint="You must be 18 or older."
            required
            error={error}
          />
          <Field
            label="Email"
            name="email"
            type="email"
            autoComplete="email"
            required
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
            <input type="checkbox" name="accept_privacy" required className="mt-1 size-4" />
            <span>
              I have read the{" "}
              <Link to="/privacy" target="_blank" className={linkClass}>
                privacy notice
              </Link>{" "}
              and agree to PulseIQ storing my health information.
            </span>
          </label>
        </>
      )}
    </AuthForm>
  );
}
