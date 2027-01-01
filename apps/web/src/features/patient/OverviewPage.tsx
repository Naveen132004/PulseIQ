import { useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";

import type { Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { formatDateTime } from "../../components/format";
import { buttonClass, linkClass } from "../../components/styles";
import { Button, ErrorMessage, Loaded, Section } from "../../components/ui";
import { useDebounced } from "../../components/useDebounced";
import type { Doctor } from "../care/DoctorCard";
import { statusLabels } from "../care/labels";
import { Choices, GroupChart } from "../health/GroupChart";
import { cards, groupOf } from "../health/groups";
import { useAddLog } from "../health/LogPages";
import { MetricCard } from "../health/MetricCard";
import { IntelligencePanel } from "../insights/IntelligencePanel";
import type { Shown } from "../live/readings";
import { useLive, useNow } from "../live/useLive";
import { ConnectionBanner } from "./ConnectionBanner";
import { useEntries } from "./EntryList";
import type { Entry } from "./lists";
import { useProfile } from "./useProfile";

/** One line of the day: what it is, where things stand, and the one thing to do about it. */
function Line({ title, to, children }: { title: string; to: string; children: ReactNode }) {
  return (
    <li className="grid gap-x-4 py-3 sm:grid-cols-[8rem_minmax(0,1fr)]">
      <Link to={to} className={`${linkClass} self-start justify-self-start`}>
        {title}
      </Link>
      <div className="min-w-0 break-words">{children}</div>
    </li>
  );
}

function VisitLine({ now }: { now: number }) {
  const visits = useGet<Schemas["PatientAppointment"][]>("/patient/appointments");
  return (
    <Line title="Next visit" to="/app/appointments">
      <Loaded query={visits}>
        {(all) => {
          const next = all
            .filter((visit) => ["requested", "accepted"].includes(visit.status))
            .filter((visit) => Date.parse(visit.starts_at) > now)
            .sort((a, b) => a.starts_at.localeCompare(b.starts_at))[0];
          if (!next) return <span className="text-muted">Nothing booked</span>;
          return (
            <>
              <span className="font-semibold">{formatDateTime(next.starts_at)}</span> with{" "}
              {next.doctor_name}
              <span className="text-muted">, {statusLabels[next.status].toLowerCase()}</span>
            </>
          );
        }}
      </Loaded>
    </Line>
  );
}

const stillTaken = (entry: Entry) =>
  !entry.end_date || new Date(`${entry.end_date}T23:59:59`) >= new Date();

/** Reminders are set and sent in Indian time, where Monday is day 0. */
function indianNow(now: number) {
  const shifted = new Date(now + 5.5 * 3_600_000);
  return { weekday: (shifted.getUTCDay() + 6) % 7, time: shifted.toISOString().slice(11, 16) };
}

function MedicineLine({ now }: { now: number }) {
  const medicines = useEntries("/patient/medications");
  const reminders = useGet<Schemas["ReminderOut"][]>("/patient/reminders");
  const today = indianNow(now);
  return (
    <Line title="Medicines" to="/app/medications">
      <Loaded query={reminders}>
        {(all) => {
          const next = all
            .filter((item) => item.active && item.days.includes(today.weekday))
            .filter((item) => item.at_time.slice(0, 5) >= today.time)
            .sort((a, b) => a.at_time.localeCompare(b.at_time))[0];
          return next ? (
            <>
              <span className="font-semibold tabular-nums">{next.at_time.slice(0, 5)}</span>{" "}
              {next.label}
            </>
          ) : (
            <span className="text-muted">No more reminders today</span>
          );
        }}
      </Loaded>
      <Loaded query={medicines}>
        {(all) => {
          const taken = all.filter(stillTaken);
          return (
            taken.length > 0 && (
              <p className="text-sm text-muted">
                You take {taken.map(({ name }) => name).join(", ")}
              </p>
            )
          );
        }}
      </Loaded>
    </Line>
  );
}

const GLASS_ML = 250;

/** An amount so far beside the person's own goal, when there is one. */
function Toward({
  value,
  goal,
  unit,
  label,
}: {
  value: number;
  goal?: number | null;
  unit: string;
  label: string;
}) {
  return (
    <>
      {goal ? (
        <progress
          value={Math.min(value, goal)}
          max={goal}
          aria-label={label}
          className="max-w-40 min-w-20 flex-1"
        />
      ) : null}
      <span className="tabular-nums">
        {value.toLocaleString("en-IN")}
        {goal ? ` of ${goal.toLocaleString("en-IN")}` : ""} {unit}
      </span>
    </>
  );
}

const rowClass = "flex flex-wrap items-center gap-x-4 gap-y-2";

function LoggedLines() {
  const day = useGet<Schemas["LifestyleDay"]>("/patient/lifestyle");
  const add = useAddLog();
  return (
    <>
      <Line title="Water" to="/app/water">
        <Loaded query={day} lines={1}>
          {({ totals, water_goal_ml }) => (
            <div className={rowClass}>
              <Toward
                value={totals.water_ml}
                goal={water_goal_ml}
                unit="ml"
                label="Water today compared with your goal"
              />
              <Button
                variant="secondary"
                disabled={add.isPending}
                onClick={() => add.mutate({ kind: "water", amount: GLASS_ML })}
              >
                Add {GLASS_ML} ml
              </Button>
            </div>
          )}
        </Loaded>
        <ErrorMessage error={add.error} />
      </Line>
      <Line title="Food" to="/app/food">
        <Loaded query={day} lines={1}>
          {({ totals, goals }) =>
            totals.meals ? (
              <div className={rowClass}>
                <Toward
                  value={totals.calories}
                  goal={goals.calories}
                  unit="kcal"
                  label="Calories you entered today compared with your goal"
                />
                <span className="text-sm text-muted">
                  {totals.meals} {totals.meals === 1 ? "meal" : "meals"}
                </span>
              </div>
            ) : (
              <span className="text-muted">Nothing logged today</span>
            )
          }
        </Loaded>
      </Line>
      <Line title="Activity" to="/app/exercise">
        <Loaded query={day} lines={1}>
          {({ totals, goals }) =>
            totals.activity_minutes || goals.activity_minutes ? (
              <div className={rowClass}>
                <Toward
                  value={totals.activity_minutes}
                  goal={goals.activity_minutes}
                  unit="min logged"
                  label="Minutes you logged today compared with your goal"
                />
              </div>
            ) : (
              <span className="text-muted">Nothing logged today</span>
            )
          }
        </Loaded>
      </Line>
    </>
  );
}

const searches = {
  doctors: { label: "Doctor", hint: "Name, specialization or city", to: "/app/doctors" },
  hospitals: { label: "Hospital", hint: "Name, department or city", to: "/app/hospitals" },
};
type Place = keyof typeof searches;
const AT_ONCE = 3;

/** Finds registered doctors and hospitals while typing. */
function FindCare() {
  const navigate = useNavigate();
  const [place, setPlace] = useState<Place>("doctors");
  const [typed, setTyped] = useState("");
  const q = useDebounced(typed.trim());
  const { hint, to } = searches[place];
  const search = new URLSearchParams({ q });
  const doctors = useGet<Doctor[]>(
    `/directory/doctors?${q ? search.toString() : "sort=soonest"}`,
    place === "doctors",
  );
  const hospitals = useGet<Schemas["HospitalPublic"][]>(
    `/directory/hospitals?${q ? search.toString() : ""}`,
    place === "hospitals",
  );
  const rows = (items: ReactNode[], none: string) =>
    items.length === 0 ? (
      <p className="text-muted">
        {none}{" "}
        <Link to={to} className={linkClass}>
          More ways to search
        </Link>
      </p>
    ) : (
      <ul className="divide-y divide-line">{items}</ul>
    );
  return (
    <Section
      title="Find care"
      action={
        <Choices
          label="Look for a"
          options={(Object.keys(searches) as Place[]).map((key) => [key, searches[key].label])}
          value={place}
          onChange={setPlace}
        />
      }
    >
      <form
        role="search"
        className="mb-3 flex gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          const now = typed.trim();
          void navigate(now ? `${to}?${new URLSearchParams({ q: now })}` : to);
        }}
      >
        <input
          type="search"
          name="q"
          maxLength={100}
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
          aria-label={hint}
          placeholder={hint}
          className="min-w-0 flex-1 control"
        />
        <Button type="submit">Search</Button>
      </form>
      {place === "doctors" ? (
        <Loaded query={doctors}>
          {(all) =>
            rows(
              (q ? all : all.filter(({ next_free }) => next_free))
                .slice(0, AT_ONCE)
                .map((doctor) => (
                  <li key={doctor.id} className="flex items-center justify-between gap-3 py-2.5">
                    <span className="min-w-0 break-words">
                      <span className="font-semibold">{doctor.full_name}</span>
                      {doctor.is_sample && " (not a real doctor)"}
                      <span className="block text-sm text-muted">
                        {doctor.specialization},{" "}
                        {doctor.next_free
                          ? `free ${formatDateTime(doctor.next_free)}`
                          : "no free time now"}
                      </span>
                    </span>
                    <Link
                      to={`/app/doctors/${doctor.id}`}
                      aria-label={`Book ${doctor.full_name}`}
                      className={buttonClass("secondary")}
                    >
                      Book
                    </Link>
                  </li>
                )),
              q
                ? "No registered doctor matches."
                : "No registered doctor has a free time at the moment.",
            )
          }
        </Loaded>
      ) : (
        <Loaded query={hospitals}>
          {(all) =>
            rows(
              all.slice(0, AT_ONCE).map((hospital) => (
                <li key={hospital.id} className="flex items-center justify-between gap-3 py-2.5">
                  <span className="min-w-0 break-words">
                    <span className="font-semibold">{hospital.name}</span>
                    {hospital.is_sample && " (not a real hospital)"}
                    <span className="block text-sm text-muted">
                      {hospital.city}, {hospital.doctors}{" "}
                      {hospital.doctors === 1 ? "doctor" : "doctors"} to book
                    </span>
                  </span>
                  <Link
                    to={`/app/hospitals/${hospital.id}`}
                    aria-label={`Open ${hospital.name}`}
                    className={buttonClass("secondary")}
                  >
                    Open
                  </Link>
                </li>
              )),
              "No registered hospital matches.",
            )
          }
        </Loaded>
      )}
    </Section>
  );
}

/** Always eight cards. Choosing one shows its chart under them. */
function Readings({ shown, days }: { shown: Shown; days: Schemas["MetricOverview"][] }) {
  const [label, setLabel] = useState(cards[0]?.label);
  const card = cards.find((item) => item.label === label);
  const group = groupOf(card?.group);
  if (!card || !group) return null;
  return (
    <section aria-labelledby="readings">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-4">
        <h2 id="readings" className="text-lg font-bold">
          Your readings
        </h2>
        <p className="text-sm text-muted">The shaded middle of each bar is your own usual range</p>
      </div>
      <ul className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {cards.map((item) => (
          <li key={item.label}>
            <button
              type="button"
              aria-pressed={item === card}
              aria-controls="chosen-reading"
              onClick={() => setLabel(item.label)}
              className="h-full w-full rounded-xl border border-line bg-surface p-4 text-left transition-colors hover:border-control aria-pressed:border-ink aria-pressed:ring-1 aria-pressed:ring-ink"
            >
              <MetricCard card={item} shown={shown} days={days} />
            </button>
          </li>
        ))}
      </ul>
      <section id="chosen-reading" aria-label={card.label} className="mt-3 card">
        <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-4">
          <h3 className="font-bold">{group.title}</h3>
          <Link to={`/app/health/${group.slug}`} className={linkClass}>
            All {group.title.toLowerCase()} details
          </Link>
        </div>
        <GroupChart
          key={card.label}
          group={group}
          first={card.metrics[0]}
          offer={["day", "week", "month"]}
        />
      </section>
    </section>
  );
}

export function OverviewPage() {
  const profile = useProfile();
  const { query: live, listening } = useLive();
  const days = useGet<Schemas["MetricOverview"][]>("/patient/health/overview");
  const now = useNow(10_000);
  return (
    <>
      <h1 className="mb-4 page-title break-words">
        {profile.data ? `Hello, ${profile.data.full_name}` : "Hello"}
      </h1>
      <ConnectionBanner now={now} listening={listening} />
      <Loaded query={live} lines={8}>
        {(found) => (
          <Loaded query={days} lines={8}>
            {(lines) => (
              <Readings shown={{ live: found, answeredAt: live.dataUpdatedAt, now }} days={lines} />
            )}
          </Loaded>
        )}
      </Loaded>
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <IntelligencePanel />
        <Section title="Your day">
          <ul className="-my-2 divide-y divide-line">
            <VisitLine now={now} />
            <MedicineLine now={now} />
            <LoggedLines />
          </ul>
        </Section>
      </div>
      <div className="mt-6">
        <FindCare />
      </div>
    </>
  );
}
