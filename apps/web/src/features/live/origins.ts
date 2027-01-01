import type { Schemas } from "../../api/client";

/** Package names of the apps that write to Health Connect, as people know them. */
const apps: Record<string, string> = {
  "com.sec.android.app.shealth": "Samsung Health",
  "com.google.android.apps.fitness": "Google Fit",
  "com.fitbit.FitbitMobile": "Fitbit",
  "com.garmin.android.apps.connectmobile": "Garmin Connect",
  "com.huami.watch.hmwatchmanager": "Zepp",
  "com.xiaomi.wearable": "Mi Fitness",
  "pulseiq.web.bluetooth": "Bluetooth sensor",
};
const sources = {
  watch: "Watch",
  phone: "Phone",
  other: "Another device",
  manual: "Entered by hand",
};

export const appName = (origin: string) => apps[origin] ?? origin;

/** How a reading got here. Only a device that PulseIQ knows can sync. */
export const arrival = ({ source, device }: Schemas["Where"]) =>
  source === "manual" ? "By hand" : device ? "Synced" : "Uploaded";

/** Who recorded a reading and how it got here. */
export function describeWhere({ source, origin, device }: Schemas["Where"]): string {
  if (source === "manual") return sources.manual;
  if (origin === "pulseiq.web.bluetooth") return device ?? appName(origin);
  const parts = [
    sources[source],
    origin && `from ${appName(origin)}`,
    device ? `through ${device}` : "from an uploaded file",
  ];
  return parts.filter(Boolean).join(" ");
}
