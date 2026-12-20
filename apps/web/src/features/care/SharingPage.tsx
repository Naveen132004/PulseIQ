import { useState } from "react";
import { useSearchParams } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { ConfirmButton } from "../../components/ConfirmButton";
import { formatDate, formatDateTime } from "../../components/format";
import { Button, ErrorMessage, Field, Loaded, Section } from "../../components/ui";
import { scopeLabels, scopes, type Scope } from "./labels";

type Consent = Schemas["ConsentOut"];
type Request = Schemas["ConsentRequestOut"];
interface Draft {
  doctor: string;
  scopes: Scope[];
}

const listScopes = (items: Scope[]) => items.map((scope) => scopeLabels[scope]).join(", ");

function ShareForm({ draft, doctors }: { draft: Draft; doctors: Map<string, string> }) {
  const [chosen, setChosen] = useState(new Set(draft.scopes));
  const reports = useGet<Schemas["ReportPage"]>("/patient/records?limit=100");
  const [done, setDone] = useState(false);
  const share = useAction(
    (form: HTMLFormElement) => {
      const data = new FormData(form);
      return send("POST", "/patient/consents", {
        doctor_id: data.get("doctor_id"),
        scopes: [...chosen],
        report_ids: chosen.has("reports_selected") ? data.getAll("report_ids") : [],
        days: Number(data.get("days")),
        purpose: data.get("purpose") || null,
      });
    },
    () => setDone(true),
  );
  if (doctors.size === 0) {
    return (
      <p className="text-muted">
        You can share with a doctor once you have booked an appointment with them.
      </p>
    );
  }
  function toggle(scope: Scope) {
    const next = new Set(chosen);
    if (!next.delete(scope)) next.add(scope);
    setChosen(next);
    setDone(false);
  }
  return (
    <form
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        share.mutate(event.currentTarget);
      }}
    >
      <Field
        label="Doctor"
        name="doctor_id"
        required
        options={[...doctors]}
        defaultValue={draft.doctor}
        error={share.error}
      />
      <fieldset>
        <legend className="font-medium">What this doctor can see</legend>
        {scopes.map((scope) => (
          <label key={scope} className="mt-2 flex gap-3">
            <input
              type="checkbox"
              checked={chosen.has(scope)}
              onChange={() => toggle(scope)}
              className="mt-1 size-4"
            />
            {scopeLabels[scope]}
          </label>
        ))}
      </fieldset>
      {chosen.has("reports_selected") && (
        <fieldset className="rounded-md bg-canvas p-4">
          <legend className="font-medium">Reports to share</legend>
          <Loaded query={reports}>
            {({ items }) =>
              items.length === 0 ? (
                <p className="text-muted">You have no reports. Upload one under Records first.</p>
              ) : (
                items.map((report) => (
                  <label key={report.id} className="mt-2 flex gap-3 break-words">
                    <input
                      type="checkbox"
                      name="report_ids"
                      value={report.id}
                      className="mt-1 size-4"
                    />
                    {report.title} ({formatDate(report.report_date)})
                  </label>
                ))
              )
            }
          </Loaded>
        </fieldset>
      )}
      <Field
        label="Share for"
        name="days"
        required
        defaultValue="30"
        options={[
          ["7", "7 days"],
          ["30", "30 days"],
          ["90", "90 days"],
        ]}
        error={share.error}
      />
      <Field label="Purpose" name="purpose" maxLength={200} error={share.error} />
      <ErrorMessage error={share.error} />
      {done && <p role="status">Shared. You can stop it at any time below.</p>}
      <Button type="submit" disabled={share.isPending || chosen.size === 0}>
        {share.isPending ? "Saving…" : "Share"}
      </Button>
      <p className="text-sm text-muted">
        This replaces anything you shared with the same doctor before.
      </p>
    </form>
  );
}

function RequestRow({ request, onReview }: { request: Request; onReview: () => void }) {
  const decline = useAction(() => send("POST", `/patient/consent-requests/${request.id}/decline`));
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 py-3">
      <div className="min-w-0 flex-1 basis-60 break-words">
        <p>
          <span className="font-medium">{request.doctor_name}</span> asks to see:{" "}
          {listScopes(request.scopes)}
        </p>
        {request.message && <p className="text-muted">“{request.message}”</p>}
        <ErrorMessage error={decline.error} />
      </div>
      <div className="flex gap-2">
        <Button onClick={onReview}>Review</Button>
        <Button variant="secondary" disabled={decline.isPending} onClick={() => decline.mutate()}>
          Decline
        </Button>
      </div>
    </li>
  );
}

function ConsentRow({ consent }: { consent: Consent }) {
  const stop = useAction(() => send("DELETE", `/patient/consents/${consent.id}`));
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 py-3">
      <div className="min-w-0 flex-1 basis-60 break-words">
        <p className="font-medium">{consent.doctor_name}</p>
        <p>{listScopes(consent.scopes)}</p>
        <p className="text-muted">
          {consent.active
            ? `Until ${formatDateTime(consent.expires_at)}`
            : consent.revoked_at
              ? `Stopped ${formatDateTime(consent.revoked_at)}`
              : `Expired ${formatDateTime(consent.expires_at)}`}
        </p>
      </div>
      {consent.active && (
        <ConfirmButton
          label="Stop sharing"
          ariaLabel={`Stop sharing with ${consent.doctor_name}`}
          question="Stop now?"
          keep="Keep sharing"
          onConfirm={() => stop.mutateAsync()}
        />
      )}
    </li>
  );
}

export function SharingPage() {
  const [params] = useSearchParams();
  const requests = useGet<Request[]>("/patient/consent-requests");
  const consents = useGet<Consent[]>("/patient/consents");
  const appointments = useGet<Schemas["PatientAppointment"][]>("/patient/appointments");
  const history = useGet<Schemas["AccessLogOut"][]>("/patient/access-history");
  const [draft, setDraft] = useState<Draft>({
    doctor: params.get("doctor") ?? "",
    scopes: [],
  });

  const doctors = new Map<string, string>();
  for (const a of appointments.data ?? []) {
    if (a.status !== "rejected" && a.status !== "cancelled")
      doctors.set(a.doctor_id, a.doctor_name);
  }
  return (
    <>
      <h1 className="text-2xl font-semibold">Sharing</h1>
      <p className="mt-2 mb-6 max-w-2xl text-muted">
        Doctors see nothing from your record unless you share it here. Each kind of information is
        shared separately and stops on the date you choose.
      </p>
      <div className="space-y-5">
        {!!requests.data?.length && (
          <Section title="Requests from doctors">
            <ul className="divide-y divide-line">
              {requests.data.map((request) => (
                <RequestRow
                  key={request.id}
                  request={request}
                  onReview={() =>
                    setDraft({
                      doctor: request.doctor_id,
                      scopes: request.scopes,
                    })
                  }
                />
              ))}
            </ul>
          </Section>
        )}
        <Section title="Share with a doctor">
          <Loaded query={appointments}>
            {() => <ShareForm key={JSON.stringify(draft)} draft={draft} doctors={doctors} />}
          </Loaded>
        </Section>
        <Section title="What you share">
          <Loaded query={consents}>
            {(items) =>
              items.length === 0 ? (
                <p className="text-muted">You are not sharing anything.</p>
              ) : (
                <ul className="divide-y divide-line">
                  {items.map((consent) => (
                    <ConsentRow key={consent.id} consent={consent} />
                  ))}
                </ul>
              )
            }
          </Loaded>
        </Section>
        <Section title="Who opened your record">
          <Loaded query={history}>
            {(items) =>
              items.length === 0 ? (
                <p className="text-muted">Nobody has opened your record.</p>
              ) : (
                <ul className="space-y-1">
                  {items.map((entry, index) => (
                    <li key={index} className="break-words">
                      {formatDateTime(entry.at)}: {entry.doctor_name} opened{" "}
                      {scopeLabels[entry.data_category as Scope]?.toLowerCase() ??
                        entry.data_category}
                    </li>
                  ))}
                </ul>
              )
            }
          </Loaded>
        </Section>
      </div>
    </>
  );
}
