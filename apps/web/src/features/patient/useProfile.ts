import { useQuery } from "@tanstack/react-query";

import { api, unwrap } from "../../api/client";
import { retryIfUseful } from "../../api/hooks";

export const PROFILE = ["patient", "profile"];

export const useProfile = (enabled = true) =>
  useQuery({
    queryKey: PROFILE,
    queryFn: () => unwrap(api.GET("/api/v1/patient/profile")),
    enabled,
    retry: retryIfUseful,
  });
