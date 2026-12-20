import type { ReactNode } from "react";
import { useParams } from "react-router";

import { download, send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { formatDate, formatDateTime } from "../../components/format";
import { linkButton } from "../../components/styles";
import { Button, ErrorMessage, Loaded, Section } from "../../components/ui";
import { scopeLabels, scopes, type Scope } from "../care/labels";
import { describePosition, formatValue, metricLabels } from "../health/metrics";
import { lists, type Entry } from "../patient/lists";

type Access = Schemas["PatientAccess"];

/** Reuses the patient's own wording for each kind of entry. */
function Entries({ kind, items }: { kind: string; items: unknown[] }) {
  const config = lists.find((list) => list.path === `/patient/${kind}`);
  if (!config) return null;
  return (
    <div className="mt-3 first:mt-0">
      <h3 className="font-medium">{config.title}</h3>
      {items.length === 0 ? (
        <p className="text-muted">None recorded.</p>
      ) : (
        <ul className="space-y-1">
          {(items as Entry[]).map((entry) => {
            const [name, ...details] = config.describe(entry);
            return (
              <li key={entry.id} className="break-words">
                {name}
                <span className="text-muted"> {details.filter(Boolean).join(" · ")}</span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

function Shared<T>({ path, children }: { path: string; children: (data: T) => ReactNode }) {
  const data = useGet<T>(path);
  return <Loaded query={data}>{children}</Loaded>;
}

function view(scope: Scope, base: string): ReactNode {
  switch (scope) {
    case "profile_basic":
      return (
        <Shared<Schemas["ProfileOut"]> path={`${base}/summary`}>
          {(p) => (
            <p className="break-words whitespace-pre-line">
              {[
                `Age ${p.age}`,
                p.height_cm && `${p.height_cm} cm`,
                p.weight_kg && `${p.weight_kg} kg`,
                p.blood_group && `Blood group ${p.blood_group}`,
              ]
                .filter(Boolean)
                .join(" · ")}
              {p.care_preferences && `\nCare preferences: ${p.care_preferences}`}
            </p>
          )}
        </Shared>
      );
    case "conditions_history":
      return (
        <Shared<Schemas["HistoryOut"]> path={`${base}/history`}>
          {(h) => (
            <>
              <Entries kind="conditions" items={h.conditions} />
              <Entries kind="surgeries" items={h.surgeries} />
            </>
          )}
        </Shared>
      );
    case "allergies_medications":
      return (
        <Shared<Schemas["MedicationsOut"]> path={`${base}/medications`}>
          {(m) => (
            <>
              <Entries kind="allergies" items={m.allergies} />
              <Entries kind="medications" items={m.medications} />
            </>
          )}
        </Shared>
      );
    case "symptoms":
      return (
        <Shared<unknown[]> path={`${base}/symptoms`}>
          {(items) => <Entries kind="symptoms" items={items} />}
        </Shared>
      );
    case "measurements":
      return (
        <Shared<Schemas["MetricOverview"][]> path={`${base}/measurements`}>
          {(lines) =>
            lines.length === 0 ? (
              <p className="text-muted">No readings have been imported.</p>
            ) : (
              <ul className="space-y-1">
                {lines.map((line) => (
                  <li key={line.metric} className="break-words">
                    <span className="font-medium">{metricLabels[line.metric]}:</span>{" "}
                    {formatValue(line.metric, line.latest.value, line.unit)} on{" "}
                    {formatDate(line.latest.day)}
                    <span className="text-muted">
                      {" "}
                      · {describePosition(line.latest).replace("your", "the patient's own")} ·{" "}
                      {line.days} days of data
                    </span>
                  </li>
                ))}
              </ul>
            )
          }
        </Shared>
      );
    case "reports_selected":
      return (
        <Shared<Schemas["ReportOut"][]> path={`${base}/records`}>
          {(reports) =>
            reports.length === 0 ? (
              <p className="text-muted">No reports are shared.</p>
            ) : (
              <ul className="space-y-1">
                {reports.map((report) => (
                  <li key={report.id} className="break-words">
                    {report.title} ({formatDate(report.report_date)})
                    <button
                      type="button"
                      className={linkButton}
                      aria-label={`Download ${report.title}`}
                      onClick={() =>
                        void download(`${base}/records/${report.id}/content`, report.filename)
                      }
                    >
                      Download
                    </button>
                  </li>
                ))}
              </ul>
            )
          }
        </Shared>
      );
  }
}

function RequestAccess({ access, base }: { access: Access; base: string }) {
  const missing = scopes.filter((scope) => !access.scopes.includes(scope));
  const ask = useAction(() => send("POST", `${base}/consent-requests`, { scopes: missing }));
  if (missing.length === 0) return null;
  if (access.pending_request) {
    return <p role="status">You have asked for access. The patient has not answered yet.</p>;
  }
  return (
    <div>
      <Button disabled={ask.isPending} onClick={() => ask.mutate()}>
        Ask the patient to share the rest
      </Button>
      <ErrorMessage error={ask.error} />
    </div>
  );
}

export function PatientViewPage() {
  const { patientId = "" } = useParams();
  const base = `/doctor/patients/${patientId}`;
  const access = useGet<Access>(base);
  return (
    <Loaded query={access}>
      {(found) => (
        <>
          <h1 className="text-2xl font-semibold break-words">{found.full_name}</h1>
          <p className="mt-2 mb-6 text-muted">
            {found.expires_at
              ? `Sharing with you until ${formatDateTime(found.expires_at)}. Each time you open a section, the patient can see that you did.`
              : "This patient has not shared any records with you."}
          </p>
          <div className="space-y-5">
            {scopes.map((scope) => (
              <Section
                key={scope}
                title={scopeLabels[scope].replace("Reports you choose", "Reports")}
              >
                {found.scopes.includes(scope) ? (
                  view(scope, base)
                ) : (
                  <p className="text-muted">Not shared.</p>
                )}
              </Section>
            ))}
            <RequestAccess access={found} base={base} />
          </div>
        </>
      )}
    </Loaded>
  );
}
