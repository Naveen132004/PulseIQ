import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";

import { send, type Schemas } from "../../api/client";
import { CodeField } from "../../components/CodeField";
import { formValues } from "../../components/format";
import { linkButton, linkClass } from "../../components/styles";
import { Button, ErrorMessage, Field } from "../../components/ui";
import { AuthFrame } from "./AuthFrame";
import { useSessionActions } from "./session";

const WAIT_SECONDS = 30;

/** Sends another code, but not again straight away. */
export function SendAgain({ ask }: { ask: () => Promise<unknown> }) {
  const [wait, setWait] = useState(WAIT_SECONDS);
  const again = useMutation({ mutationFn: ask, onSuccess: () => setWait(WAIT_SECONDS) });
  useEffect(() => {
    if (wait === 0) return;
    const timer = setTimeout(() => setWait(wait - 1), 1000);
    return () => clearTimeout(timer);
  }, [wait]);
  return (
    <div className="space-y-2">
      <button
        type="button"
        disabled={wait > 0 || again.isPending}
        onClick={() => again.mutate()}
        className={`-ml-2 ${linkButton}`}
      >
        {wait > 0 ? `Send a new code in ${wait} s` : "Send a new code"}
      </button>
      {again.isSuccess && <p role="status">A new code was sent. Older ones no longer work.</p>}
      <ErrorMessage error={again.error} />
    </div>
  );
}

/** Confirms the signed-in account's address. Six digits are sent off as soon as they are typed. */
export function ConfirmEmail({ email }: { email: string }) {
  const client = useQueryClient();
  const form = useRef<HTMLFormElement>(null);
  const verify = useMutation({
    mutationFn: (values: Record<string, unknown>) => send("POST", "/me/email/verify", values),
    // Everything the server refused until now can be loaded.
    onSuccess: () => client.invalidateQueries(),
  });
  return (
    <form
      ref={form}
      className="space-y-5"
      onSubmit={(event) => {
        event.preventDefault();
        if (!verify.isPending) verify.mutate(formValues(event.currentTarget));
      }}
    >
      <p className="break-words">
        We sent a code to <strong>{email}</strong>.
      </p>
      <CodeField error={verify.error} onFull={() => form.current?.requestSubmit()} />
      <ErrorMessage error={verify.error} />
      <Button type="submit" disabled={verify.isPending} className="w-full">
        {verify.isPending ? "Checking…" : "Confirm email"}
      </Button>
      <SendAgain ask={() => send("POST", "/me/email/verification")} />
    </form>
  );
}

/** Shown in place of the whole app until a new account's address is confirmed. */
export function ConfirmSignUp({ me }: { me: Schemas["Me"] }) {
  const { end } = useSessionActions();
  const navigate = useNavigate();
  const leave = useMutation({
    mutationFn: async () => {
      await end();
      await navigate("/register");
    },
  });
  return (
    <AuthFrame title="Check your email" note="One last step before your account is ready.">
      <ConfirmEmail email={me.email} />
      <p className="mt-6 text-muted">
        Not your address?{" "}
        <button
          type="button"
          disabled={leave.isPending}
          onClick={() => leave.mutate()}
          className={linkClass}
        >
          Sign up with a different one
        </button>
      </p>
      <ErrorMessage error={leave.error} />
    </AuthFrame>
  );
}

function NewPassword({ email, restart }: { email: string; restart: () => void }) {
  const save = useMutation({
    mutationFn: (values: Record<string, unknown>) =>
      send("POST", "/auth/password/reset", { ...values, email }),
  });
  let content: ReactNode;
  if (save.isSuccess) {
    content = (
      <div role="status" className="space-y-3">
        <p>Your password was changed and every device was logged out.</p>
        <Link to="/login" className={linkClass}>
          Go to the login page
        </Link>
      </div>
    );
  } else {
    content = (
      <form
        className="space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(formValues(event.currentTarget));
        }}
      >
        <p role="status" className="break-words">
          If {email} has a PulseIQ account, a code is on its way to it.
        </p>
        <CodeField error={save.error} />
        <Field
          label="New password"
          name="password"
          type="password"
          autoComplete="new-password"
          minLength={10}
          maxLength={128}
          hint="At least 10 characters. Three or four random words work well."
          required
          error={save.error}
        />
        <ErrorMessage error={save.error} />
        <Button type="submit" disabled={save.isPending} className="w-full">
          {save.isPending ? "Please wait…" : "Save the new password"}
        </Button>
        <SendAgain ask={() => send("POST", "/auth/password/forgot", { email })} />
        <button type="button" onClick={restart} className={linkClass}>
          Use a different address
        </button>
      </form>
    );
  }
  return <AuthFrame title="Choose a new password">{content}</AuthFrame>;
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState<string | null>(null);
  const ask = useMutation({
    mutationFn: async (address: string) => {
      await send("POST", "/auth/password/forgot", { email: address });
      setEmail(address);
    },
  });
  if (email) return <NewPassword email={email} restart={() => setEmail(null)} />;
  return (
    <AuthFrame title="Forgot your password?" note="We'll email you a code to choose a new one.">
      <form
        className="space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          ask.mutate(String(new FormData(event.currentTarget).get("email")));
        }}
      >
        <Field
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          required
          error={ask.error}
        />
        <ErrorMessage error={ask.error} />
        <Button type="submit" disabled={ask.isPending} className="w-full">
          {ask.isPending ? "Please wait…" : "Send the code"}
        </Button>
        <Link to="/login" className={`inline-block ${linkClass}`}>
          Back to log in
        </Link>
      </form>
    </AuthFrame>
  );
}
