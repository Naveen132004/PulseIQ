import { useId, type ButtonHTMLAttributes, type ReactNode } from "react";

import { ApiError, messageFor } from "../api/client";
import { buttonClass, type ButtonVariant } from "./styles";

export function Button({
  variant,
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonVariant }) {
  return <button type="button" className={`${buttonClass(variant)} ${className}`} {...props} />;
}

export interface FieldProps {
  label: string;
  name: string;
  type?: string;
  options?: readonly (readonly [value: string, label: string])[];
  multiline?: boolean;
  hint?: string;
  required?: boolean;
  defaultValue?: string | number;
  maxLength?: number;
  minLength?: number;
  min?: number | string;
  max?: number | string;
  step?: string;
  pattern?: string;
  accept?: string;
  autoComplete?: string;
  error?: unknown;
}

/** A labelled input, select or textarea that shows the server's message for its field. */
export function Field({
  label,
  name,
  options,
  multiline,
  hint,
  required,
  error,
  defaultValue,
  maxLength,
  ...inputOnly
}: FieldProps) {
  const id = useId();
  const message = error instanceof ApiError ? error.fields[name] : undefined;
  const shared = {
    id,
    name,
    required,
    defaultValue,
    "aria-invalid": message ? true : undefined,
    "aria-describedby": message || hint ? `${id}-note` : undefined,
    className:
      "mt-1 block w-full rounded-md border border-slate-400 bg-surface px-3 py-2 aria-invalid:border-critical",
  };
  return (
    <div>
      <label htmlFor={id} className="font-medium">
        {label}
      </label>
      {!required && <span className="text-muted"> (optional)</span>}
      {options ? (
        <select {...shared}>
          {options.map(([value, text]) => (
            <option key={value} value={value}>
              {text}
            </option>
          ))}
        </select>
      ) : multiline ? (
        <textarea rows={3} maxLength={maxLength} {...shared} />
      ) : (
        <input maxLength={maxLength} {...inputOnly} {...shared} />
      )}
      {(message ?? hint) && (
        <p id={`${id}-note`} className={`mt-1 text-sm ${message ? "text-critical" : "text-muted"}`}>
          {message ?? hint}
        </p>
      )}
    </div>
  );
}

export function ErrorMessage({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <p role="alert" className="rounded-md border border-critical px-4 py-3 text-critical">
      {messageFor(error)}
    </p>
  );
}

interface QueryLike<T> {
  data: T | undefined;
  error: unknown;
  refetch: () => unknown;
}

/** Shows loading and failure, and the content only when data has arrived. */
export function Loaded<T>({
  query,
  children,
}: {
  query: QueryLike<T>;
  children: (data: T) => ReactNode;
}) {
  if (query.data !== undefined) return children(query.data);
  if (!query.error) {
    return (
      <p role="status" className="text-muted">
        Loading…
      </p>
    );
  }
  return (
    <div className="space-y-3">
      <ErrorMessage error={query.error} />
      <Button variant="secondary" onClick={() => void query.refetch()}>
        Try again
      </Button>
    </div>
  );
}

export function Section({
  title,
  action,
  children,
}: {
  title: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="rounded-md border border-line bg-surface p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}
