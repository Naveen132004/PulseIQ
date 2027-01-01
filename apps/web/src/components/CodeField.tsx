import { useId } from "react";

import { ApiError } from "../api/client";

/** The six-digit code from an email. One real input, so pasting and phone autofill work. */
export function CodeField({ error, onFull }: { error?: unknown; onFull?: () => void }) {
  const id = useId();
  const message = error instanceof ApiError ? error.fields.code : undefined;
  return (
    <div>
      <label htmlFor={id} className="font-semibold">
        6-digit code
      </label>
      <input
        id={id}
        name="code"
        inputMode="numeric"
        autoComplete="one-time-code"
        pattern="[0-9]{6}"
        title="The 6 digits from the email"
        required
        aria-invalid={message ? true : undefined}
        aria-describedby={`${id}-note`}
        onChange={(event) => {
          const digits = event.target.value.replace(/\D/g, "").slice(0, 6);
          event.target.value = digits;
          if (digits.length === 6) onFull?.();
        }}
        className="control mt-1 block w-full py-3 text-center text-3xl font-bold tracking-[0.4em] tabular-nums aria-invalid:border-critical"
      />
      <p id={`${id}-note`} className={`mt-1 text-sm ${message ? "text-critical" : "text-muted"}`}>
        {message ?? "It works for 10 minutes. Check your spam folder if you can't see it."}
      </p>
      {import.meta.env.DEV && (
        <p className="mt-1 text-sm text-muted">
          This is a development copy. If it has no mail server, read the code with: python
          scripts/dev.py mail
        </p>
      )}
    </div>
  );
}
