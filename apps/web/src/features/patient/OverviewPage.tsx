import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";

import { api, unwrap } from "../../api/client";
import { formatDate } from "../../components/format";
import { Loaded, Section } from "../../components/ui";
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
          className="text-teal underline"
        >
          Manage
        </Link>
      }
    >
      <Loaded query={entries}>
        {(all) => {
          const items = all.filter(keep).map((entry) => {
            const [title, ...details] = config.describe(entry);
            return { id: entry.id, title, detail: details.filter(Boolean).slice(0, 2).join(" · ") };
          });
          return items.length ? <ItemLines items={items} /> : <p className="text-muted">{empty}</p>;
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
      <h1 className="text-2xl font-semibold break-words">
        {profile.data ? `Hello, ${profile.data.full_name}` : "Hello"}
      </h1>
      <p className="mt-2 mb-6 text-muted">
        No watch data yet. Importing readings and alerts are still being built.
      </p>
      <div className="grid gap-5 md:grid-cols-2">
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
            <Link to="/app/records" className="text-teal underline">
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
