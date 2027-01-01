import type { Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";

/** Asked for again every minute while the page is in view. */
export const useNotifications = (enabled = true) =>
  useGet<Schemas["Notifications"]>("/me/notifications", enabled, 60_000);
