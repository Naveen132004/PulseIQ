import { Eye, EyeOff, Info } from "lucide-react";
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

const widths = ["w-1/3", "w-5/6", "w-2/3", "w-3/4", "w-1/2"];

/** Grey lines in the place of what is coming. */
export function Skeleton({ lines = 3, className = "" }: { lines?: number; className?: string }) {
  return (
    <div role="status" className={`skeleton space-y-3 py-1 ${className}`}>
      <p className="sr-only">Loading…</p>
      {Array.from({ length: lines }, (_, i) => (
        <span key={i} aria-hidden="true" className={widths[i % widths.length]} />
      ))}
    </div>
  );
}

/** Shows loading and failure, and the content only when data has arrived. */
export function Loaded<T>({
  query,
  lines,
  children,
}: {
  query: QueryLike<T>;
  /** How many grey lines stand in while loading: about as many as will come. */
  lines?: number;
  children: (data: T) => ReactNode;
}) {
  if (query.data !== undefined) return children(query.data);
  if (!query.error) return <Skeleton lines={lines} />;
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

/** A short explanation that opens on a tap, a click or keyboard focus. */
export function Tip({ about, children }: { about: string; children: string }) {
  const id = useId();
  return (
    <span className="group relative inline-flex align-middle">
      <button
        type="button"
        aria-label={`About ${about}`}
        aria-describedby={id}
        className="grid size-6 place-items-center rounded-full text-muted hover:text-ink"
      >
        <Info size={16} aria-hidden />
      </button>
      <span
        id={id}
        role="tooltip"
        className="absolute top-full right-0 z-10 mt-1 hidden w-64 rounded-lg bg-ink px-3 py-2 text-left text-sm font-normal text-white group-focus-within:block group-hover:block max-sm:fixed max-sm:inset-x-4 max-sm:top-auto max-sm:bottom-4 max-sm:w-auto"
      >
        {children}
      </span>
    </span>
  );
}
