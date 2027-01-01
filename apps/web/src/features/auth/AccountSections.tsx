import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router";

import { send, type Schemas } from "../../api/client";
import { formValues } from "../../components/format";
import { Button, ErrorMessage, Field, Section } from "../../components/ui";
import { ConfirmEmail } from "./CodePages";
import { useSessionActions } from "./session";

type Me = Schemas["Me"];

export function EmailSection({ me }: { me: Me }) {
  const ask = useMutation({ mutationFn: () => send("POST", "/me/email/verification") });
  if (!me.email_verified && ask.isSuccess) {
    return (
      <Section title="Email address">
        <div className="max-w-md">
          <ConfirmEmail email={me.email} />
        </div>
      </Section>
    );
  }
  return (
    <Section title="Email address">
      <p className="break-words">
        {me.email}: {me.email_verified ? "confirmed" : "not confirmed yet"}
      </p>
      {!me.email_verified && (
        <div className="mt-3 space-y-3">
          <p className="text-muted">
            Confirming it makes sure that a code to reset your password can reach you.
          </p>
          <ErrorMessage error={ask.error} />
          <Button variant="secondary" disabled={ask.isPending} onClick={() => ask.mutate()}>
            {ask.isPending ? "Sending…" : "Send me a code"}
          </Button>
        </div>
      )}
    </Section>
  );
}

const consequences: Record<string, string> = {
  patient:
    "This deletes your profile, reports, readings, alerts, logs, reminders, conversations, appointments and sharing. Doctors lose access at once.",
  doctor:
    "This removes your login, profile and hours, cancels open appointments and ends your access to patients. If patients booked you or shared with you, your name stays on their appointments and notes, because those belong to them.",
  hospital_admin:
    "This deletes the hospital's page and departments. Its doctors keep their own accounts, without a hospital.",
};

export function DeleteAccountSection({ me }: { me: Me }) {
  const [asking, setAsking] = useState(false);
  const { closed } = useSessionActions();
  const navigate = useNavigate();
  const remove = useMutation({
    mutationFn: (form: HTMLFormElement) => send("POST", "/me/delete", formValues(form)),
    onSuccess: async () => {
      await navigate("/account-deleted", { replace: true });
      closed();
    },
  });
  const text = consequences[me.role];
  if (!text) return null;
  return (
    <Section title="Delete your account">
      <p>{text} It can't be undone.</p>
      {asking ? (
        <form
          className="mt-4 max-w-md space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            remove.mutate(event.currentTarget);
          }}
        >
          <Field
            label="Your password, to confirm"
            name="password"
            type="password"
            autoComplete="current-password"
            required
            error={remove.error}
          />
          <ErrorMessage error={remove.error} />
          <div className="flex flex-wrap gap-3">
            <Button type="submit" variant="danger" disabled={remove.isPending}>
              {remove.isPending ? "Deleting…" : "Delete for ever"}
            </Button>
            <Button variant="secondary" onClick={() => setAsking(false)}>
              Keep my account
            </Button>
          </div>
        </form>
      ) : (
        <div className="mt-4">
          <Button variant="danger" onClick={() => setAsking(true)}>
            Delete my account
          </Button>
        </div>
      )}
    </Section>
  );
}
