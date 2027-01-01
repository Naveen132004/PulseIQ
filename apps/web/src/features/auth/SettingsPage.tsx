import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "../../api/client";
import { formatDateTime } from "../../components/format";
import { Button, ErrorMessage, Loaded, Section } from "../../components/ui";
import { DeleteAccountSection, EmailSection } from "./AccountSections";
import { useMe, useSessionActions } from "./session";

const SESSIONS = ["sessions"];

// Order matters: Edge also calls itself Chrome, and Android calls itself Linux.
const browsers: [RegExp, string][] = [
  [/Edg/, "Edge"],
  [/Firefox/, "Firefox"],
  [/Chrome/, "Chrome"],
  [/Safari/, "Safari"],
];
const systems: [RegExp, string][] = [
  [/iPhone|iPad/, " on iPhone or iPad"],
  [/Android/, " on Android"],
  [/Windows/, " on Windows"],
  [/Mac OS/, " on Mac"],
  [/Linux/, " on Linux"],
];

function deviceName(agent: string | null) {
  const find = (names: [RegExp, string][]) => names.find(([re]) => re.test(agent ?? ""))?.[1];
  const browser = find(browsers);
  return browser ? browser + (find(systems) ?? "") : "Unknown device";
}

export function SettingsPage() {
  const me = useMe();
  const client = useQueryClient();
  const { end } = useSessionActions();
  const sessions = useQuery({
    queryKey: SESSIONS,
    queryFn: () => unwrap(api.GET("/api/v1/me/sessions")),
  });
  const endOne = useMutation({
    mutationFn: (session_id: string) =>
      unwrap(api.DELETE("/api/v1/me/sessions/{session_id}", { params: { path: { session_id } } })),
    onSuccess: () => client.invalidateQueries({ queryKey: SESSIONS }),
  });
  const endAll = useMutation({ mutationFn: () => end(true) });

  return (
    <>
      <h1 className="page-title">Settings</h1>
      <p className="mt-1 mb-6 break-words text-muted">Logged in as {me.data?.email}</p>
      <div className="space-y-5">
        {me.data && <EmailSection me={me.data} />}
        <Section
          title="Where you're logged in"
          action={
            <Button variant="danger" disabled={endAll.isPending} onClick={() => endAll.mutate()}>
              Log out everywhere
            </Button>
          }
        >
          <ErrorMessage error={endOne.error ?? endAll.error} />
          <Loaded query={sessions}>
            {(items) => (
              <ul className="divide-y divide-line">
                {items.map((session) => (
                  <li
                    key={session.id}
                    className="flex flex-wrap items-center justify-between gap-3 py-3"
                  >
                    <div>
                      <p className="font-medium">
                        {deviceName(session.user_agent)}
                        {session.current && <span className="text-leaf"> (this device)</span>}
                      </p>
                      <p className="text-muted">
                        Last active {formatDateTime(session.last_used_at)}
                      </p>
                    </div>
                    {!session.current && (
                      <Button
                        variant="secondary"
                        disabled={endOne.isPending}
                        onClick={() => endOne.mutate(session.id)}
                      >
                        Log out
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Loaded>
        </Section>
        {me.data && <DeleteAccountSection me={me.data} />}
      </div>
    </>
  );
}
