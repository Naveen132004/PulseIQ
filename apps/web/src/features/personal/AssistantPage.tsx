import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { ConfirmButton } from "../../components/ConfirmButton";
import { Button, ErrorMessage, Loaded, Section } from "../../components/ui";

type State = Schemas["AssistantState"];
type Message = Schemas["ChatMessageOut"];

const toolLabels: Record<string, string> = {
  get_readings_overview: "your latest readings",
  get_trend: "a reading's recent days",
  get_alerts: "your alerts",
  get_lifestyle_week: "your lifestyle logs",
  get_health_background: "your health profile",
};
const kindNotes: Partial<Record<Message["kind"], string>> = {
  urgent: "Fixed safety message. Not written by AI.",
  refused: "Fixed message. The AI's draft was stopped by a safety check.",
  answer: "Written by AI. It can be wrong. Not medical advice.",
};
const providers: Record<NonNullable<State["provider"]>, { name: string; note?: string }> = {
  anthropic: { name: "Anthropic's Claude" },
  google: {
    name: "Google's Gemini",
    note: "This server uses Google's free tier, where Google may keep what is sent and use it to improve its products. Enter made-up information only.",
  },
};
const urgentLink = "font-semibold text-critical underline";

function Consent({
  current,
  provider,
}: {
  current: State["consent"];
  provider: State["provider"];
}) {
  const service = provider ? providers[provider] : null;
  const [useData, setUseData] = useState(current?.use_health_data ?? true);
  const agree = useAction(() =>
    send("PUT", "/patient/assistant/consent", { accept: true, use_health_data: useData }),
  );
  return (
    <Section title={current ? "What the assistant may read" : "Before you start"}>
      {!current && (
        <ul className="mb-4 list-inside list-disc space-y-1">
          <li>
            Your questions are sent to an AI service outside PulseIQ
            {service ? ` (${service.name})` : ""} to write the answers.
          </li>
          {service?.note && <li className="font-semibold">{service.note}</li>}
          <li>Your name, email, phone and address are never sent.</li>
          <li>The assistant can't diagnose, advise on medicines, book or contact anyone.</li>
          <li>It never sees your cycle log or your uploaded reports.</li>
          <li>You can turn it off and delete the conversation at any time.</li>
        </ul>
      )}
      <label className="flex gap-3">
        <input
          type="checkbox"
          className="mt-1 size-4"
          checked={useData}
          onChange={(event) => setUseData(event.target.checked)}
        />
        <span>
          Let the assistant read my readings, alerts, lifestyle logs and health profile to answer.
          Without this it answers general questions only.
        </span>
      </label>
      <Button className="mt-4" disabled={agree.isPending} onClick={() => agree.mutate()}>
        {current ? "Save" : "I agree, turn the assistant on"}
      </Button>
      <ErrorMessage error={agree.error} />
    </Section>
  );
}

function Bubble({ message }: { message: Message }) {
  const mine = message.role === "user";
  const read = message.tools_used.map((tool) => toolLabels[tool] ?? tool);
  const style = mine
    ? "bg-teal text-white"
    : message.kind === "urgent"
      ? "border-2 border-critical bg-surface"
      : "border border-line bg-surface";
  return (
    <li className={mine ? "ml-auto max-w-[85%]" : "mr-auto max-w-[85%]"}>
      <div className={`rounded-md p-3 break-words whitespace-pre-wrap ${style}`}>
        {message.content}
        {message.kind === "urgent" && (
          <div className="mt-3 flex flex-wrap gap-4">
            <a href="tel:112" className={urgentLink}>
              Call 112
            </a>
            <Link to="/app/sos" className={urgentLink}>
              Open SOS
            </Link>
          </div>
        )}
      </div>
      {!mine && (
        <p className="mt-1 text-sm text-muted">
          {kindNotes[message.kind]}
          {read.length > 0 && ` It read: ${read.join(", ")}.`}
        </p>
      )}
    </li>
  );
}

function Chat({ state }: { state: State }) {
  const [text, setText] = useState("");
  const end = useRef<HTMLLIElement>(null);
  const ask = useAction(
    (message: string) => send("POST", "/patient/assistant/messages", { message }),
    () => setText(""),
  );
  const clear = useAction(() => send("DELETE", "/patient/assistant/messages"));
  const count = state.messages.length;
  useEffect(() => {
    end.current?.scrollIntoView?.({ block: "nearest" });
  }, [count, ask.isPending]);

  return (
    <>
      {!state.configured && (
        <p role="status" className="mb-4 rounded-md bg-cyan-soft px-4 py-3">
          The assistant is not set up on this server yet, so it can't answer questions. Messages
          that sound urgent still get the emergency information.
        </p>
      )}
      <ul className="mb-4 flex flex-col gap-3" aria-live="polite">
        {count === 0 && (
          <li className="text-muted">
            Try: "How was my resting heart rate this week?", "Why did I get an alert?" or "What is
            heart rate variability?"
          </li>
        )}
        {state.messages.map((message) => (
          <Bubble key={message.id} message={message} />
        ))}
        {ask.isPending && (
          <li role="status" className="text-muted">
            Thinking…
          </li>
        )}
        <li ref={end} />
      </ul>
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          if (text.trim()) ask.mutate(text);
        }}
      >
        <label className="min-w-0 flex-1 basis-64">
          <span className="mb-1 block font-medium">Your question</span>
          <textarea
            className="w-full rounded-md border border-line bg-surface p-2"
            rows={2}
            maxLength={2000}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
        </label>
        <Button type="submit" disabled={ask.isPending || !text.trim()}>
          Ask
        </Button>
      </form>
      <ErrorMessage error={ask.error} />
      {count > 0 && (
        <div className="mt-4">
          <ConfirmButton
            label="Delete this conversation"
            question="Delete the whole conversation?"
            onConfirm={() => clear.mutateAsync()}
          />
        </div>
      )}
    </>
  );
}

export function AssistantPage() {
  const state = useGet<State>("/patient/assistant");
  const [settings, setSettings] = useState(false);
  const off = useAction(() => send("DELETE", "/patient/assistant/consent"));
  return (
    <div className="max-w-3xl">
      <h1 className="text-2xl font-semibold">Assistant</h1>
      <p className="mt-2 mb-6 text-muted">
        Ask about your readings, alerts and habits. The assistant is an AI: it does not diagnose,
        prescribe or contact anyone. In an emergency call{" "}
        <a href="tel:112" className={urgentLink}>
          112
        </a>
        .
      </p>
      <Loaded query={state}>
        {(data) =>
          data.consent ? (
            <div className="space-y-6">
              <Chat state={data} />
              <div className="flex flex-wrap items-center gap-2 border-t border-line pt-4">
                <Button variant="secondary" onClick={() => setSettings(!settings)}>
                  {settings ? "Hide settings" : "Settings"}
                </Button>
                <ConfirmButton
                  label="Turn the assistant off"
                  question="Turn it off and delete the conversation?"
                  onConfirm={() => off.mutateAsync()}
                />
              </div>
              {settings && <Consent current={data.consent} provider={data.provider} />}
            </div>
          ) : (
            <Consent current={null} provider={data.provider} />
          )
        }
      </Loaded>
    </div>
  );
}
