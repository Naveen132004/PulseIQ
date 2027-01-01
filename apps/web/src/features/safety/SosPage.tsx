import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { formatDateTime } from "../../components/format";
import { buttonClass } from "../../components/styles";
import { Button, ErrorMessage, Field, Loaded, Section } from "../../components/ui";

type Sos = Schemas["SosOut"];
type Contact = Schemas["ContactOut"];

const COUNTDOWN_SECONDS = 5;
const REFRESH_MS = 10_000;
const LOCATION_WAIT_MS = 4000;
const callClass =
  "inline-flex min-h-14 items-center rounded-xl bg-critical px-8 py-3 text-xl font-bold text-white hover:opacity-90";
const statusText = { active: "Active", cancelled: "Cancelled", resolved: "Ended safely" };

const dialable = (phone: string) => phone.replace(/[^+\d]/g, "");

/** The position if the browser gives one in time. SOS must never wait on this or fail without it. */
function findLocation(): Promise<{ latitude: number; longitude: number } | object> {
  return new Promise((resolve) => {
    // Some browsers have the property but no working service behind it.
    if (typeof navigator.geolocation?.getCurrentPosition !== "function") return resolve({});
    const giveUp = setTimeout(() => resolve({}), LOCATION_WAIT_MS);
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        clearTimeout(giveUp);
        resolve({ latitude: coords.latitude, longitude: coords.longitude });
      },
      () => {
        clearTimeout(giveUp);
        resolve({});
      },
      { timeout: LOCATION_WAIT_MS, maximumAge: 60_000 },
    );
  });
}

function Helpers({ helpers }: { helpers: Schemas["Helper"][] }) {
  if (helpers.length === 0) return <p className="text-muted">Nobody has answered yet.</p>;
  return (
    <ul className="space-y-1">
      {helpers.map((helper) => (
        <li key={helper.name} className="break-words">
          <span className="font-medium">{helper.name}</span> answered at {formatDateTime(helper.at)}
        </li>
      ))}
    </ul>
  );
}

function Active({ event }: { event: Sos }) {
  const contacts = useGet<Contact[]>("/patient/emergency-contacts");
  const [copied, setCopied] = useState(false);
  const end = useAction((action: "cancel" | "resolve") =>
    send("POST", `/patient/sos/${event.id}/${action}`),
  );
  const link = `${window.location.origin}/sos/${event.token}`;
  const text = `I need help. Open this to see my SOS${event.has_location ? " and location" : ""}: ${link}`;
  return (
    <div className="space-y-5">
      <div role="alert" className="rounded-xl border-2 border-critical bg-surface p-5">
        <h2 className="text-xl font-semibold text-critical">SOS is active</h2>
        <p className="mt-1">
          Started {formatDateTime(event.started_at)}.{" "}
          {event.has_location ? "Your location is attached." : "No location is attached."}
        </p>
        <p className="mt-2 font-medium">
          PulseIQ has not called or messaged anyone. Use the buttons below.
        </p>
        <a href="tel:112" className={`mt-4 ${callClass}`}>
          Call 112
        </a>
      </div>
      <Section title="Your emergency contacts">
        <Loaded query={contacts}>
          {(items) =>
            items.length === 0 ? (
              <p className="text-muted">
                You have not added any. You can still share the link below.
              </p>
            ) : (
              <ul className="divide-y divide-line">
                {items.map((contact) => (
                  <li
                    key={contact.id}
                    className="flex flex-wrap items-center justify-between gap-2 py-2"
                  >
                    <span className="break-words">
                      <span className="font-medium">{contact.name}</span>{" "}
                      <span className="text-muted">({contact.relationship_label})</span>
                    </span>
                    <span className="flex gap-2">
                      <a
                        href={`tel:${dialable(contact.phone)}`}
                        className={buttonClass("secondary")}
                      >
                        Call
                      </a>
                      <a
                        href={`sms:${dialable(contact.phone)}?body=${encodeURIComponent(text)}`}
                        className={buttonClass("secondary")}
                      >
                        Text the link
                      </a>
                    </span>
                  </li>
                ))}
              </ul>
            )
          }
        </Loaded>
      </Section>
      <Section title="Share your SOS link">
        <p className="mb-3 text-muted">
          Anyone with this link can see your name, when you started the SOS and your location if
          attached. They see no health information. The link stops working 24 hours after the SOS
          ends.
        </p>
        <p className="mb-3 rounded-xl bg-canvas p-3 break-all">{link}</p>
        <div className="flex flex-wrap gap-2">
          {"share" in navigator && (
            <Button onClick={() => void navigator.share({ text }).catch(() => undefined)}>
              Share
            </Button>
          )}
          <Button
            variant="secondary"
            onClick={() => void navigator.clipboard.writeText(text).then(() => setCopied(true))}
          >
            Copy message
          </Button>
          {copied && <span role="status">Copied.</span>}
        </div>
      </Section>
      <Section title="Who has answered">
        <Helpers helpers={event.acknowledged_by} />
      </Section>
      <div className="flex flex-wrap gap-2">
        <Button disabled={end.isPending} onClick={() => end.mutate("resolve")}>
          I'm safe now
        </Button>
        <Button variant="secondary" disabled={end.isPending} onClick={() => end.mutate("cancel")}>
          Started by mistake
        </Button>
      </div>
      <ErrorMessage error={end.error} />
    </div>
  );
}

function Start() {
  const [left, setLeft] = useState<number | null>(null);
  const location = useRef<ReturnType<typeof findLocation> | null>(null);
  const start = useAction(async (clientEventId: string) => {
    const position = await (location.current ?? findLocation());
    return send("POST", "/patient/sos", { client_event_id: clientEventId, ...position });
  });
  const { mutate } = start;
  // One ID per press, so a retry after a network failure can't start a second SOS.
  const eventId = useRef("");

  useEffect(() => {
    if (left === null) return;
    if (left === 0) {
      mutate(eventId.current);
      return;
    }
    const timer = setTimeout(() => setLeft(left - 1), 1000);
    return () => clearTimeout(timer);
  }, [left, mutate]);

  if (left !== null && left > 0) {
    return (
      <div role="alert" className="rounded-xl border-2 border-critical bg-surface p-5">
        <p className="text-xl font-semibold">Starting SOS in {left}…</p>
        <Button variant="secondary" className="mt-3" onClick={() => setLeft(null)}>
          Cancel
        </Button>
      </div>
    );
  }
  return (
    <div className="card space-y-5">
      <button
        type="button"
        disabled={start.isPending}
        className={callClass}
        onClick={() => {
          eventId.current = crypto.randomUUID();
          location.current = findLocation();
          setLeft(COUNTDOWN_SECONDS);
        }}
      >
        {start.isPending ? "Starting…" : "Start SOS"}
      </button>
      {start.isError && (
        <div>
          <ErrorMessage error={start.error} />
          <Button className="mt-2" onClick={() => mutate(eventId.current)}>
            Try again
          </Button>
          <p className="mt-2">
            If you are in danger, don't wait:{" "}
            <a href="tel:112" className="font-semibold text-critical underline">
              call 112
            </a>
            .
          </p>
        </div>
      )}
      <ul className="max-w-2xl list-inside list-disc space-y-1 text-muted">
        <li>You get a 5-second countdown that you can cancel.</li>
        <li>
          Then you get a one-tap call to 112, your contacts, and a link to send to people you trust.
        </li>
        <li>PulseIQ does not call emergency services or send messages for you.</li>
        <li>Only you can start an SOS. Alerts and the assistant can't.</li>
      </ul>
    </div>
  );
}

export function SosPage() {
  const events = useGet<Sos[]>("/patient/sos", true, REFRESH_MS);
  return (
    <>
      <h1 className="mb-2 page-title">Emergency SOS</h1>
      <p className="mb-6">
        In an emergency in India, call{" "}
        <a href="tel:112" className="font-semibold text-critical underline">
          112
        </a>{" "}
        first.
      </p>
      <Loaded query={events}>
        {(items) => {
          const active = items.find((event) => event.status === "active");
          const past = items.filter((event) => event.status !== "active");
          return (
            <div className="space-y-5">
              {active ? <Active event={active} /> : <Start />}
              {past.length > 0 && (
                <Section title="Earlier">
                  <ul className="space-y-1">
                    {past.map((event) => (
                      <li key={event.id}>
                        {formatDateTime(event.started_at)}, {statusText[event.status]}
                        {event.acknowledged_by.length > 0 &&
                          `, answered by ${event.acknowledged_by.map((h) => h.name).join(", ")}`}
                      </li>
                    ))}
                  </ul>
                </Section>
              )}
            </div>
          );
        }}
      </Loaded>
    </>
  );
}

/** What someone sees when they open an SOS link. They need no account. */
export function HelperPage() {
  const { token = "" } = useParams();
  const path = `/public/sos/${token}`;
  const view = useGet<Schemas["SosPublic"]>(path, true, REFRESH_MS);
  const answer = useAction((form: HTMLFormElement) =>
    send("POST", `${path}/acknowledge`, { name: new FormData(form).get("name") }),
  );
  return (
    <div className="mx-auto max-w-xl">
      <Loaded query={view}>
        {(sos) => (
          <div className="space-y-5">
            <div
              className={`rounded-xl border-2 bg-surface p-5 ${sos.status === "active" ? "border-critical" : "border-line"}`}
            >
              <h1 className="page-title break-words">
                {sos.status === "active"
                  ? `${sos.patient_name} needs help`
                  : `${sos.patient_name}'s SOS has ended`}
              </h1>
              <p className="mt-2">
                Started {formatDateTime(sos.started_at)}.
                {sos.ended_at &&
                  ` ${sos.status === "resolved" ? "They said they are safe" : "They said it was started by mistake"} at ${formatDateTime(sos.ended_at)}.`}
              </p>
              {sos.latitude != null && sos.longitude != null ? (
                <a
                  href={`https://www.google.com/maps?q=${sos.latitude},${sos.longitude}`}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-3 inline-block font-medium text-leaf underline underline-offset-4 hover:text-leaf-dark"
                >
                  Open their location in Google Maps
                </a>
              ) : (
                <p className="mt-3 text-muted">No location was shared.</p>
              )}
              {sos.status === "active" && (
                <p className="mt-4">
                  Try to reach them. If they may be in danger, call{" "}
                  <a href="tel:112" className="font-semibold text-critical underline">
                    112
                  </a>
                  . PulseIQ has not contacted emergency services.
                </p>
              )}
            </div>
            {sos.status === "active" && (
              <Section title="Let them know you've seen this">
                <form
                  className="space-y-3"
                  onSubmit={(event) => {
                    event.preventDefault();
                    answer.mutate(event.currentTarget);
                  }}
                >
                  <Field
                    label="Your name"
                    name="name"
                    maxLength={80}
                    required
                    error={answer.error}
                  />
                  <ErrorMessage error={answer.error} />
                  <Button type="submit" disabled={answer.isPending}>
                    I've seen this
                  </Button>
                </form>
              </Section>
            )}
            <Section title="Who has answered">
              <Helpers helpers={sos.acknowledged_by} />
            </Section>
          </div>
        )}
      </Loaded>
    </div>
  );
}
