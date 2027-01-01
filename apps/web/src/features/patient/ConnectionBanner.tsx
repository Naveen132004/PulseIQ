import { Watch } from "lucide-react";
import { Link } from "react-router";

import type { Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { linkClass } from "../../components/styles";
import { Tip } from "../../components/ui";
import { useSensor } from "../devices/bluetooth";
import { formatAge } from "../live/useLive";

type Device = Schemas["DeviceOut"];

function describe(device: Device, sending: boolean, now: number) {
  if (device.last_error) return "connected, but the last sync failed";
  if (sending) return "sending now";
  if (!device.last_sync_at) return "connected, nothing received yet";
  return `last sync ${formatAge(now - Date.parse(device.last_sync_at))}`;
}

/** One line: what is connected, when it last synced, and the way to change that. */
export function ConnectionBanner({ now, listening }: { now: number; listening: boolean }) {
  const devices = useGet<Device[]>("/patient/devices");
  const sensor = useSensor();
  const connected = devices.data?.filter(({ status }) => status === "connected") ?? [];
  const broken = connected.some(({ last_error }) => last_error);
  return (
    <section
      aria-label="Connection"
      className="mb-6 flex min-h-14 flex-wrap items-center gap-x-4 gap-y-1 rounded-xl border border-line bg-surface px-4 py-2.5"
    >
      <Watch
        size={20}
        aria-hidden
        className={`shrink-0 ${connected.length ? "text-leaf" : "text-muted"}`}
      />
      <p className="min-w-0 flex-1 basis-64 break-words">
        {devices.isPending ? (
          <span className="text-muted">Checking your devices…</span>
        ) : devices.error ? (
          "Your devices couldn't be checked."
        ) : connected.length === 0 ? (
          <>
            <span className="font-semibold">No device connected.</span>{" "}
            <span className="text-muted">You can also upload a file or type readings in.</span>
          </>
        ) : (
          connected.map((device, i) => (
            <span key={device.id}>
              {i > 0 && "; "}
              <span className="font-semibold">{device.label}</span>{" "}
              <span className={device.last_error ? "font-medium text-critical" : "text-muted"}>
                {describe(
                  device,
                  sensor.status === "streaming" && sensor.deviceId === device.id,
                  now,
                )}
              </span>
            </span>
          ))
        )}
      </p>
      {connected.length > 0 && (
        <p className="flex items-center text-sm text-muted">
          {listening ? "This page updates by itself" : "Checked every minute"}
          <Tip about="updates">
            {
              "New readings appear here as soon as PulseIQ receives them. A watch sends them when it syncs, which can be minutes or hours after it measured. Only a Bluetooth heart rate sensor is live."
            }
          </Tip>
        </p>
      )}
      <p className="flex flex-wrap gap-x-4">
        <Link to="/app/devices" className={linkClass}>
          {broken ? "Fix it" : connected.length ? "Manage" : "Connect a device"}
        </Link>
        {connected.length === 0 && !devices.isPending && (
          <Link to="/app/health#import" className={linkClass}>
            Upload Apple Health
          </Link>
        )}
      </p>
    </section>
  );
}
