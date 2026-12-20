import { Link } from "react-router";

import { buttonClass } from "../../components/styles";

const principles = [
  ["Your own baseline", "Readings are compared with your usual range, not only a general one."],
  ["Context first", "Exercise, sleep, symptoms and medication are considered before an alert."],
  ["Reasons included", "Every alert says what changed, what was checked and what to do next."],
  ["You decide who sees it", "Doctors see only what you share, for as long as you allow."],
] as const;

export function HomePage() {
  return (
    <>
      <h1 className="max-w-2xl text-3xl leading-tight font-semibold tracking-tight sm:text-4xl">
        Understand your health readings in context
      </h1>
      <p className="mt-4 max-w-xl text-lg text-muted">
        PulseIQ brings wearable readings, medical records and daily habits together, and explains
        what is unusual for you.
      </p>
      <div className="mt-7 flex flex-wrap gap-3">
        <Link to="/register" className={buttonClass()}>
          Create an account
        </Link>
        <Link to="/login" className={buttonClass("secondary")}>
          Log in
        </Link>
      </div>
      <dl className="mt-10 grid gap-x-10 gap-y-6 border-t border-line pt-8 sm:grid-cols-2">
        {principles.map(([title, text]) => (
          <div key={title}>
            <dt className="font-semibold">{title}</dt>
            <dd className="mt-1 text-muted">{text}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-10 rounded-md bg-cyan-soft px-4 py-3">
        In development: health profile, medical records, appointments, sharing with doctors, Apple
        Health import, lifestyle logs, explained alerts, SOS, an optional cycle log and the
        assistant work now. The assistant needs an AI key on the server; a free one works.
      </p>
    </>
  );
}
