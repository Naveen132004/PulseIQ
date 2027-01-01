import { useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { Navigate, Outlet, useLocation } from "react-router";

import { api, ApiError, unwrap } from "../../api/client";
import { onSessionEnded, setAccessToken } from "../../api/session";
import { Loaded } from "../../components/ui";

const ME = ["me"];

const homes: Record<string, string> = {
  patient: "/app",
  doctor: "/doctor",
  hospital_admin: "/hospital",
  platform_admin: "/admin",
};

/** Where each kind of account starts. */
export const homeFor = (role: string) => homes[role] ?? "/";

async function fetchMe() {
  try {
    return await unwrap(api.GET("/api/v1/me"));
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    throw error;
  }
}

/** The logged-in user, or null. */
export const useMe = () => useQuery({ queryKey: ME, queryFn: fetchMe, retry: false });

/** Not personal, and shown on logged-out pages, so it survives the end of a session. */
const KEPT: unknown[] = [ME[0], "/directory/specializations"];

/** Forgets everything loaded for the previous user. */
function forget(client: QueryClient) {
  client.setQueryData(ME, null);
  client.removeQueries({ predicate: (query) => !KEPT.includes(query.queryKey[0]) });
}

export function connectSession(client: QueryClient) {
  onSessionEnded(() => forget(client));
}

export function useSessionActions() {
  const client = useQueryClient();
  /** For when the server has already ended the session. */
  const closed = () => {
    setAccessToken(null);
    forget(client);
  };
  return {
    async start(accessToken: string) {
      forget(client);
      setAccessToken(accessToken);
      await client.fetchQuery({ queryKey: ME, queryFn: fetchMe });
    },
    async end(everywhere = false) {
      await unwrap(
        everywhere ? api.POST("/api/v1/auth/logout-all") : api.POST("/api/v1/auth/logout"),
      );
      closed();
    },
    closed,
  };
}

/** Convenience only: the server checks the role again on every request. */
export function RequireRole({ role }: { role: string }) {
  const me = useMe();
  const location = useLocation();
  return (
    <Loaded query={me}>
      {(user) => {
        if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
        if (user.role !== role) return <Navigate to={homeFor(user.role)} replace />;
        return <Outlet />;
      }}
    </Loaded>
  );
}
