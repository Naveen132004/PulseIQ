import { useQuery } from "@tanstack/react-query";

import { api } from "../../api/client";

const names: Record<string, string> = {
  database: "Database",
  redis: "Background queue",
  storage: "Private file storage",
};

async function fetchStatus() {
  const { data, error } = await api.GET("/ready");
  // A 503 still describes which dependency is down.
  const status = data ?? error;
  if (!status?.checks) throw new Error("Unexpected response");
  return status;
}

export function StatusPage() {
  const { data, isPending, isError, isFetching, refetch } = useQuery({
    queryKey: ["status"],
    queryFn: fetchStatus,
    retry: false,
  });

  return (
    <>
      <h1 className="text-2xl font-semibold">System status</h1>
      <div aria-live="polite" className="mt-6">
        {isPending && <p className="text-muted">Checking services…</p>}
        {isError && (
          <p role="alert" className="text-critical">
            The PulseIQ server can't be reached. Start it with{" "}
            <code>python scripts/dev.py up</code>, then check again.
          </p>
        )}
        {data && !isError && (
          <ul className="max-w-md divide-y divide-line rounded-md border border-line bg-surface">
            {Object.entries(data.checks).map(([name, ok]) => (
              <li key={name} className="flex justify-between px-4 py-3">
                <span>{names[name] ?? name}</span>
                <span className={ok ? "font-medium text-teal" : "font-medium text-critical"}>
                  {ok ? "✓ Working" : "✕ Unavailable"}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
      <button
        type="button"
        onClick={() => void refetch()}
        disabled={isFetching}
        className="mt-6 rounded-md bg-teal px-4 py-2 font-medium text-white hover:bg-teal-dark disabled:opacity-60"
      >
        {isFetching ? "Checking…" : "Check again"}
      </button>
    </>
  );
}
