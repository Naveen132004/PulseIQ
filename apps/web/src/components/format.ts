/** A plain date has no time zone, so it must not be shifted into the local one. */
export const formatDate = (value: string) =>
  new Date(`${value}T00:00:00`).toLocaleDateString("en-IN", { dateStyle: "medium" });

/** The local calendar day of a moment in time. */
export const formatDay = (value: string) =>
  new Date(value).toLocaleDateString("en-IN", { dateStyle: "medium" });

export const formatDateTime = (value: string) =>
  new Date(value).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });

const pad = (n: number) => String(n).padStart(2, "0");

/** Local date and time in the form that date inputs expect. */
export const toDateInput = (d: Date) =>
  `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

export const toDateTimeInput = (d: Date) =>
  `${toDateInput(d)}T${pad(d.getHours())}:${pad(d.getMinutes())}`;

/** Form fields as a request body. Blank fields become null. */
export function formValues(form: HTMLFormElement): Record<string, unknown> {
  return Object.fromEntries(
    [...new FormData(form)].map(([name, value]) => [name, value === "" ? null : value]),
  );
}
