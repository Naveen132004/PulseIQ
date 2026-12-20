import { useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { Navigate, Outlet, useLocation } from "react-router";

import { api, ApiError, unwrap } from "../../api/client";
import { onSessionEnded, setAccessToken } from "../../api/session";
import { Loaded } from "../../components/ui";

const ME = ["me"];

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

/** Forgets everything loaded for the previous user. */
function forget(client: QueryClient) {
  client.setQueryData(ME, null);
  client.removeQueries({ predicate: (query) => query.queryKey[0] !== ME[0] });
}

export function connectSession(client: QueryClient) {
  onSessionEnded(() => forget(client));
}

export function useSessionActions() {
  const client = useQueryClient();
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
      setAccessToken(null);
      forget(client);
    },
  };
}

/** Convenience only: the server checks the role again on every request. */
export function RequirePatient() {
  const me = useMe();
  const location = useLocation();
  return (
    <Loaded query={me}>
      {(user) => {
        if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
        if (user.role !== "patient") return <p>This area is for patient accounts.</p>;
        return <Outlet />;
      }}
    </Loaded>
  );
}
