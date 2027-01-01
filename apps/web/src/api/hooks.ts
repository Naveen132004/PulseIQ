import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, send } from "./client";

/** Asking again can't fix "not found" or "not allowed"; only server and network failures. */
export const retryIfUseful = (failures: number, error: Error) =>
  failures < 2 && !(error instanceof ApiError && error.status < 500);

/** Loads JSON from an API path. The path is the cache key. */
export function useGet<T>(path: string, enabled = true, refreshEveryMs?: number) {
  return useQuery({
    queryKey: [path],
    queryFn: async () => (await (await send("GET", path)).json()) as T,
    enabled,
    refetchInterval: refreshEveryMs,
    retry: retryIfUseful,
  });
}

/** Runs a change, then reloads everything on screen so no list is left out of date. */
export function useAction<A = void>(
  action: (argument: A) => Promise<unknown>,
  onDone?: () => void,
) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: action,
    onSuccess: async () => {
      await client.invalidateQueries({
        predicate: (query) => query.queryKey[0] !== "me",
      });
      onDone?.();
    },
  });
}
