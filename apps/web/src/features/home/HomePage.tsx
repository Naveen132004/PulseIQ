import { Building2, Stethoscope, UserRound } from "lucide-react";
import { Link } from "react-router";

import { buttonClass, linkClass } from "../../components/styles";
import { Trace } from "../../components/Trace";

const people = [
  {
    Icon: UserRound,
    title: "Patients",
    text: "Bring in watch readings, keep reports in one place, book doctors and see what is unusual for you.",
    to: "/register",
    action: "Create a patient account",
  },
  {
    Icon: Stethoscope,
    title: "Doctors",
    text: "Set your hours, take appointments and read only what each patient has shared with you.",
    to: "/register/doctor",
    action: "Register as a doctor",
  },
  {
    Icon: Building2,
    title: "Hospitals",
    text: "Manage departments and doctors, and see appointments without opening anyone's records.",
    to: "/register/hospital",
    action: "Register a hospital",
  },
];

const principles = [
  ["Your own baseline", "Readings are compared with your usual range, not only a general one."],
  ["Context first", "Exercise, sleep, symptoms and medication are considered before an alert."],
  ["Reasons included", "Every alert says what changed, what was checked and what to do next."],
  ["You decide who sees it", "Doctors see only what you share, for as long as you allow."],
] as const;

export function HomePage() {
  return (
    <>
      <section className="on-dark strip grid items-center gap-10 rounded-3xl bg-theatre px-6 py-10 text-white sm:px-12 sm:py-16 lg:grid-cols-2">
        <div>
          <h1 className="text-4xl leading-[1.08] font-bold sm:text-6xl">
            Know what is unusual for you
          </h1>
          <p className="mt-5 max-w-md text-lg text-white/85">
            PulseIQ learns your usual range from your own past days, then explains any day that
            falls outside it.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/register" className={buttonClass("bright")}>
              Create an account
            </Link>
            <Link to="/login" className={buttonClass("ghost")}>
              Log in
            </Link>
          </div>
        </div>
        <figure>
          <Trace labels />
          <figcaption className="mt-3 text-sm text-white/75">
            Example with made-up data: resting heart rate over four weeks.
          </figcaption>
        </figure>
      </section>

      <section className="mt-14 px-2">
        <h2 className="text-2xl font-bold">Who it is for</h2>
        <ul className="mt-6 grid gap-8 md:grid-cols-3">
          {people.map(({ Icon, title, text, to, action }) => (
            <li key={title} className="flex flex-col items-start">
              <Icon size={32} strokeWidth={1.75} aria-hidden className="text-leaf" />
              <h3 className="mt-3 text-xl font-bold">{title}</h3>
              <p className="mt-1 mb-3 flex-1 text-muted">{text}</p>
              <Link to={to} className={linkClass}>
                {action}
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <section className="mt-14 grid gap-8 rounded-3xl bg-surface px-6 py-10 sm:px-12 lg:grid-cols-[1fr_2fr]">
        <h2 className="text-2xl font-bold">How it treats your data</h2>
        <dl className="grid gap-x-10 gap-y-6 sm:grid-cols-2">
          {principles.map(([title, text]) => (
            <div key={title}>
              <dt className="font-bold">{title}</dt>
              <dd className="mt-1 text-muted">{text}</dd>
            </div>
          ))}
        </dl>
      </section>
    </>
  );
}
