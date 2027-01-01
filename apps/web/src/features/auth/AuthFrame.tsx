import { Building2, Stethoscope, UserRound, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { Trace } from "../../components/Trace";

/** The three kinds of account a person can choose. */
export const kinds = [
  { kind: "patient", role: "patient", to: "/register", label: "Patient", Icon: UserRound },
  {
    kind: "doctor",
    role: "doctor",
    to: "/register/doctor",
    label: "Doctor",
    Icon: Stethoscope,
  },
  {
    kind: "hospital",
    role: "hospital_admin",
    to: "/register/hospital",
    label: "Hospital",
    Icon: Building2,
  },
] as const satisfies {
  kind: string;
  role: string;
  to: string;
  label: string;
  Icon: LucideIcon;
}[];

export type Kind = (typeof kinds)[number]["kind"];

export const choiceClass =
  "flex min-h-20 flex-col items-center justify-center gap-1 rounded-xl border-2 border-line bg-surface px-2 py-3 text-center font-semibold transition-colors hover:border-leaf";

/** The page around logging in, signing up and codes: a form beside a picture of the idea. */
export function AuthFrame({
  title,
  note,
  children,
}: {
  title: string;
  note?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="grid overflow-clip rounded-3xl bg-surface lg:grid-cols-[5fr_6fr]">
      <aside className="on-dark strip hidden bg-theatre text-white lg:block">
        <div className="sticky top-0 flex max-h-dvh min-h-[36rem] flex-col justify-between gap-10 p-10">
          <p className="max-w-xs text-3xl leading-tight font-bold [font-stretch:112%]">
            Know what is unusual for you
          </p>
          <Trace labels />
          <p className="max-w-sm text-white/85">
            PulseIQ compares each day with your own past days and tells you what changed. The line
            above is an example, not a real person.
          </p>
        </div>
      </aside>
      <div className="px-5 py-8 sm:px-10 sm:py-12">
        <div className="mx-auto max-w-md">
          <h1 className="page-title">{title}</h1>
          {note && <div className="mt-2 text-muted">{note}</div>}
          <div className="mt-6">{children}</div>
        </div>
      </div>
    </div>
  );
}
