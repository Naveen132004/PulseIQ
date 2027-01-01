import { Eye, EyeOff } from "lucide-react";
import { useId, useState, type ButtonHTMLAttributes, type ReactNode } from "react";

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
  const [visible, setVisible] = useState(false);
  const message = error instanceof ApiError ? error.fields[name] : undefined;
  const shared = {
    id,
    name,
    required,
    defaultValue,
    "aria-invalid": message ? true : undefined,
    "aria-describedby": message || hint ? `${id}-note` : undefined,
    className: "mt-1 block w-full control aria-invalid:border-critical",
  };
  return (
    <div>
      <label htmlFor={id} className="font-semibold">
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
      ) : inputOnly.type === "password" ? (
        <div className="relative">
          <input
            maxLength={maxLength}
            {...inputOnly}
            {...shared}
            type={visible ? "text" : "password"}
            className={`${shared.className} pr-12`}
          />
          <button
            type="button"
            aria-label={visible ? "Hide what I typed" : "Show what I typed"}
            onClick={() => setVisible(!visible)}
            className="absolute inset-y-0 right-0 grid w-11 place-items-center rounded-lg text-muted hover:text-ink"
          >
            {visible ? <EyeOff size={20} aria-hidden /> : <Eye size={20} aria-hidden />}
          </button>
        </div>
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
    <p
      role="alert"
      className="rounded-xl border border-critical bg-surface px-4 py-3 font-medium text-critical"
    >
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
  dark = false,
  children,
}: {
  query: QueryLike<T>;
  /** On the dark panel. */
  dark?: boolean;
  children: (data: T) => ReactNode;
}) {
  if (query.data !== undefined) return children(query.data);
  if (!query.error) {
    return (
      <p role="status" className={dark ? "text-white/85" : "text-muted"}>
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
    <section className="card">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-bold">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}
