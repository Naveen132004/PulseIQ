import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";

import { api, unwrap, type Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { formatDate, formatDateTime } from "../../components/format";
import { RangeMeter } from "../../components/RangeMeter";
import { buttonClass, linkClass } from "../../components/styles";
import { Loaded, Section } from "../../components/ui";
import { statusLabels } from "../care/labels";
import { describePosition, formatValue, metricLabels, type Metric } from "../health/metrics";
import { useEntries } from "./EntryList";
import { lists, type Entry } from "./lists";
import { useProfile } from "./ProfilePage";

const SHOWN = 4;

function ItemLines({ items }: { items: { id: string; title: string; detail: string }[] }) {
  return (
    <ul className="space-y-2">
      {items.slice(0, SHOWN).map(({ id, title, detail }) => (
        <li key={id} className="break-words">
          <span className="font-medium">{title}</span>
          <span className="block text-muted">{detail}</span>
        </li>
      ))}
      {items.length > SHOWN && <li className="text-muted">and {items.length - SHOWN} more</li>}
    </ul>
  );
}

function Summary({
  path,
  empty,
  keep = () => true,
}: {
  path: string;
  empty: string;
  keep?: (entry: Entry) => boolean;
}) {
  const entries = useEntries(path);
  const config = lists.find((list) => list.path === path);
  if (!config) return null;
  return (
    <Section
      title={config.title}
      action={
        <Link
          to="/app/profile"
          aria-label={`Manage ${config.title.toLowerCase()}`}
          className={linkClass}
        >
          Manage
        </Link>
      }
    >
      <Loaded query={entries}>
        {(all) => {
          const items = all.filter(keep).map((entry) => {
            const [title, ...details] = config.describe(entry);
            return { id: entry.id, title, detail: details.filter(Boolean).slice(0, 2).join(", ") };
          });
          return items.length ? <ItemLines items={items} /> : <p className="text-muted">{empty}</p>;
        }}
      </Loaded>
    </Section>
  );
}

/** The few most telling readings, each beside the person's own usual range. */
const shownFirst: Metric[] = ["resting_heart_rate", "sleep", "hrv_sdnn", "steps"];

function Readings() {
  const overview = useGet<Schemas["MetricOverview"][]>("/patient/health/overview");
  const alerts = useGet<Schemas["AlertOut"][]>("/patient/alerts");
  const open = (alerts.data ?? []).filter((alert) => !alert.acknowledged_at).length;
  return (
    <section className="on-dark strip mt-6 mb-6 rounded-3xl bg-theatre p-5 text-white sm:p-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-bold">You, compared with your usual</h2>
        {open > 0 ? (
          <Link to="/app/alerts" className={buttonClass("bright")}>
            {open === 1 ? "1 new alert to read" : `${open} new alerts to read`}
          </Link>
        ) : (
          alerts.isSuccess && <p className="text-white/85">No new alerts.</p>
        )}
      </div>
      <div className="mt-5">
        <Loaded query={overview} dark>
          {(all) => {
            const lines = shownFirst.flatMap((metric) => all.filter((l) => l.metric === metric));
            return lines.length === 0 ? (
              <div className="max-w-xl">
                <p className="mb-4 text-white/85">
                  Add readings from your watch or by hand. After enough days, PulseIQ knows your
                  usual range and shows it here.
                </p>
                <Link to="/app/health" className={buttonClass("ghost")}>
                  Add readings
                </Link>
              </div>
            ) : (
              <>
                <ul className="grid gap-x-10 gap-y-7 sm:grid-cols-2">
                  {lines.map(({ metric, unit, latest }) => (
                    <li key={metric}>
                      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-4">
                        <span className="text-white/85">{metricLabels[metric]}</span>
                        <span className="text-2xl font-bold tabular-nums">
                          {formatValue(metric, latest.value, unit)}
                        </span>
                      </div>
                      {latest.position && latest.baseline && (
                        <RangeMeter
                          dark
                          value={latest.value}
                          low={latest.baseline.low}
                          high={latest.baseline.high}
                        />
                      )}
                      <p className="mt-2 text-sm text-white/85">
                        {describePosition(latest)}, {formatDate(latest.day)}
                      </p>
                    </li>
                  ))}
                </ul>
                <Link
                  to="/app/health"
                  className="mt-6 inline-block font-semibold underline underline-offset-4"
                >
                  See all readings and trends
                </Link>
              </>
            );
          }}
        </Loaded>
      </div>
    </section>
  );
}

function NextVisit() {
  const visits = useGet<Schemas["PatientAppointment"][]>("/patient/appointments");
  const now = new Date();
  return (
    <Section
      title="Next appointment"
      action={
        <Link to="/app/doctors" className={linkClass}>
          Find a doctor
        </Link>
      }
    >
      <Loaded query={visits}>
        {(all) => {
          const next = all
            .filter((v) => ["requested", "accepted"].includes(v.status))
            .filter((v) => new Date(v.starts_at) > now)
            .sort((a, b) => a.starts_at.localeCompare(b.starts_at))[0];
          return next ? (
            <>
              <p className="text-lg font-bold">{formatDateTime(next.starts_at)}</p>
              <p className="break-words">
                {next.doctor_name}, {next.specialization}
              </p>
              <p className="text-muted">{statusLabels[next.status]}</p>
            </>
          ) : (
            <p className="text-muted">Nothing booked.</p>
          );
        }}
      </Loaded>
    </Section>
  );
}

const stillTaken = (entry: Entry) =>
  !entry.end_date || new Date(`${entry.end_date}T23:59:59`) >= new Date();

export function OverviewPage() {
  const profile = useProfile();
  const records = useQuery({
    queryKey: ["patient", "records", "recent"],
    queryFn: () =>
      unwrap(api.GET("/api/v1/patient/records", { params: { query: { limit: SHOWN } } })),
  });
  return (
    <>
      <h1 className="page-title break-words">
        {profile.data ? `Hello, ${profile.data.full_name}` : "Hello"}
      </h1>
      <Readings />
      <div className="grid items-start gap-5 md:grid-cols-2">
        <NextVisit />
        <Summary
          path="/patient/medications"
          keep={stillTaken}
          empty="No current medications added."
        />
        <Summary path="/patient/allergies" empty="No allergies added." />
        <Summary path="/patient/symptoms" empty="No symptoms logged." />
        <Summary
          path="/patient/emergency-contacts"
          empty="Nobody added yet. Add someone to reach in an emergency."
        />
        <Section
          title="Recent reports"
          action={
            <Link to="/app/records" className={linkClass}>
              All records
            </Link>
          }
        >
          <Loaded query={records}>
            {({ items }) =>
              items.length ? (
                <ItemLines
                  items={items.map((report) => ({
                    id: report.id,
                    title: report.title,
                    detail: formatDate(report.report_date),
                  }))}
                />
              ) : (
                <p className="text-muted">No reports uploaded.</p>
              )
            }
          </Loaded>
        </Section>
      </div>
    </>
  );
}
