import { Bluetooth, Smartphone, Watch } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { API_URL } from "../../api/session";
import { ConfirmButton } from "../../components/ConfirmButton";
import { formatDateTime } from "../../components/format";
import { buttonClass, linkButton, linkClass } from "../../components/styles";
import { Button, ErrorMessage, Field, Loaded, Section } from "../../components/ui";
import { refusals } from "../health/refusals";
import { appName } from "../live/origins";
import { canUseBluetooth, connectSensor, stopSensor, useSensor } from "./bluetooth";

type Device = Schemas["DeviceOut"];
type Sync = Schemas["SyncOut"];

const typeNames: Record<Device["permissions"][number], string> = {
  heart_rate: "heart rate",
  resting_heart_rate: "resting heart rate",
  respiratory_rate: "breathing rate",
  spo2: "blood oxygen",
  blood_pressure: "blood pressure",
  steps: "steps",
  active_energy: "active calories",
  total_energy: "total calories",
  sleep: "sleep",
  exercise: "exercise",
  weight: "weight",
};
const statuses = {
  waiting: { label: "Waiting for its code", style: "bg-marigold text-ink" },
  connected: { label: "Connected", style: "bg-leaf text-white" },
  disconnected: { label: "Disconnected", style: "border border-control text-muted" },
};
const failures: Record<string, string> = {
  permission_missing:
    "The phone isn't allowed to read anything. Open the PulseIQ app on it and choose what to share.",
  health_connect_unavailable:
    "Health Connect isn't working on the phone. Install or update it from Google Play.",
  read_failed: "The phone couldn't read its health data. Open the PulseIQ app on it and try again.",
};
const triggers = { manual: "By hand", background: "In the background", stream: "Live" };

const count = (n: number) => n.toLocaleString("en-IN");

/** Where the phone app must connect. Served from one address in the public copy. */
const serverAddress = () => API_URL || window.location.origin;
const onlyOnThisComputer = (address: string) =>
  ["localhost", "127.0.0.1", "[::1]"].includes(new URL(address).hostname);

function Code({ code, device }: { code: string; device: Device }) {
  const address = serverAddress();
  return (
    <div role="status" className="note space-y-3">
      <p>
        Code for <span className="font-semibold">{device.label}</span>, shown only now:
      </p>
      <p className="text-4xl font-bold tracking-widest tabular-nums">{code}</p>
      <ol className="list-inside list-decimal space-y-1">
        <li>Open the PulseIQ app on the phone and choose “Connect”.</li>
        <li>
          Type this address:{" "}
          {onlyOnThisComputer(address) ? (
            <>
              the one of this computer on your home network, with port {new URL(address).port}.{" "}
              <span className="break-all">{address}</span> works only on this computer.
            </>
          ) : (
            <span className="font-semibold break-all">{address}</span>
          )}
        </li>
        <li>
          Type the code
          {device.code_expires_at && ` before ${formatDateTime(device.code_expires_at)}`}.
        </li>
        <li>Choose what to share, then press “Sync now”.</li>
      </ol>
    </div>
  );
}

function Pathway({
  Icon,
  title,
  children,
}: {
  Icon: typeof Watch;
  title: string;
  children: ReactNode;
}) {
  return (
    <li className="card flex flex-col gap-3">
      <h3 className="flex items-center gap-3 text-lg font-bold">
        <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-mint text-leaf-dark">
          <Icon size={22} aria-hidden />
        </span>
        {title}
      </h3>
      {children}
    </li>
  );
}

function AddPhone({ onCode }: { onCode: (added: Schemas["NewDevice"]) => void }) {
  const add = useAction(async (form: HTMLFormElement) => {
    const label = new FormData(form).get("label");
    const response = await send("POST", "/patient/devices", { kind: "health_connect", label });
    onCode((await response.json()) as Schemas["NewDevice"]);
    form.reset();
  });
  return (
    <form
      className="mt-auto space-y-3"
      onSubmit={(event) => {
        event.preventDefault();
        add.mutate(event.currentTarget);
      }}
    >
      <Field label="Name for this phone" name="label" maxLength={60} required error={add.error} />
      <ErrorMessage error={add.error} />
      <Button type="submit" disabled={add.isPending}>
        {add.isPending ? "Adding…" : "Add a phone"}
      </Button>
    </form>
  );
}

function AddSensor({ devices }: { devices: Device[] }) {
  const sensor = useSensor();
  const connect = useAction(() => connectSensor(devices));
  const running = sensor.status === "streaming" || sensor.status === "lost";
  if (!canUseBluetooth()) {
    return (
      <p className="mt-auto note">
        This browser can't use Bluetooth. Open PulseIQ in Chrome or Edge on a computer or an Android
        phone. Safari and Firefox don't support it.
      </p>
    );
  }
  return (
    <div className="mt-auto space-y-3">
      {sensor.error && <p role="alert">{sensor.error}</p>}
      {running ? (
        <p role="status">
          {sensor.name}:{" "}
          {sensor.status === "lost"
            ? "out of reach, trying again…"
            : `${sensor.bpm ?? "–"} bpm now`}
        </p>
      ) : (
        <Button disabled={connect.isPending} onClick={() => connect.mutate()}>
          {connect.isPending ? "Connecting…" : "Connect a sensor"}
        </Button>
      )}
    </div>
  );
}

function History({ device }: { device: Device }) {
  const syncs = useGet<Sync[]>(`/patient/devices/${device.id}/syncs`);
  return (
    <Loaded query={syncs}>
      {(items) =>
        items.length === 0 ? (
          <p className="text-muted">Nothing received yet.</p>
        ) : (
          <ul className="divide-y divide-line">
            {items.map((sync) => {
              const refused = Object.entries(sync.rejected);
              const numbers = [
                `${count(sync.added)} new`,
                sync.updated > 0 && `${count(sync.updated)} corrected`,
                `${count(sync.duplicates)} already stored`,
                sync.removed > 0 && `${count(sync.removed)} removed`,
                refused.length > 0 &&
                  `refused ${refused.map(([why, n]) => `${count(n)} (${refusals[why] ?? why})`).join(", ")}`,
              ];
              return (
                <li key={sync.id} className="py-2 break-words">
                  <p>
                    <span className="font-medium">{formatDateTime(sync.updated_at)}</span>{" "}
                    <span className="text-muted">{triggers[sync.trigger]}</span>
                  </p>
                  {sync.error ? (
                    <p className="text-critical">{failures[sync.error] ?? "The sync failed."}</p>
                  ) : (
                    <p className="text-muted">
                      {numbers.filter(Boolean).join(", ")}
                      {sync.origins.length > 0 && `. From ${sync.origins.map(appName).join(", ")}`}
                    </p>
                  )}
                </li>
              );
            })}
          </ul>
        )
      }
    </Loaded>
  );
}

function DeviceCard({
  device,
  onCode,
}: {
  device: Device;
  onCode: (added: Schemas["NewDevice"]) => void;
}) {
  const [open, setOpen] = useState(false);
  const sensor = useSensor();
  const path = `/patient/devices/${device.id}`;
  const isPhone = device.kind === "health_connect";
  const inThisPage = sensor.deviceId === device.id;
  const renew = useAction(async () =>
    onCode((await (await send("POST", `${path}/code`)).json()) as Schemas["NewDevice"]),
  );
  const disconnect = useAction(() => {
    if (inThisPage) stopSensor();
    return send("POST", `${path}/disconnect`);
  });
  const remove = useAction(() => {
    if (inThisPage) stopSensor();
    return send("DELETE", path);
  });
  const status = statuses[device.status];
  const facts: [string, ReactNode][] = [
    ["Type", isPhone ? "Android phone, through Health Connect" : "Bluetooth heart rate sensor"],
    [
      "Last sync",
      device.last_sync_at ? formatDateTime(device.last_sync_at) : "Nothing received yet",
    ],
    [
      "Allowed to share",
      device.permissions.length
        ? device.permissions.map((type) => typeNames[type]).join(", ")
        : "Nothing chosen on the phone yet",
    ],
    [
      "Syncing by itself",
      isPhone
        ? device.background
          ? "On, about once an hour while the phone allows it"
          : "Off. It syncs when you press “Sync now” in the phone app"
        : "Sends while PulseIQ is open in this browser",
    ],
  ];
  return (
    <li className="card">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-lg font-bold break-words">{device.label}</h3>
        <span className={`rounded-lg px-2.5 py-0.5 font-semibold ${status.style}`}>
          {status.label}
        </span>
      </div>
      {device.last_error && (
        <p role="alert" className="mt-3 font-medium text-critical">
          Last sync failed. {failures[device.last_error] ?? "Try again from the phone app."}
        </p>
      )}
      <dl className="mt-3 grid gap-x-8 gap-y-3 sm:grid-cols-2">
        {facts.map(([label, value]) => (
          <div key={label} className="min-w-0 break-words">
            <dt className="text-sm text-muted">{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      {isPhone && device.status === "connected" && (
        <p className="mt-3 text-sm text-muted">
          A website can't make your phone sync. Press “Sync now” in the PulseIQ app. To change what
          it may share, use “Choose what to share” there or Health Connect's own settings.
        </p>
      )}
      <ErrorMessage error={renew.error ?? disconnect.error} />
      <div className="mt-3 flex flex-wrap items-center gap-1">
        <button
          type="button"
          className={linkButton}
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {open ? "Hide sync history" : "Sync history"}
        </button>
        {isPhone && device.status !== "connected" && (
          <button
            type="button"
            className={linkButton}
            disabled={renew.isPending}
            onClick={() => renew.mutate()}
          >
            {device.status === "waiting" ? "New code" : "Connect again"}
          </button>
        )}
        {device.status === "connected" && (
          <ConfirmButton
            label="Disconnect"
            ariaLabel={`Disconnect ${device.label}`}
            question="Stop receiving from this device? Readings already here stay."
            keep="Keep connected"
            onConfirm={() => disconnect.mutateAsync()}
          />
        )}
        <ConfirmButton
          label="Remove"
          ariaLabel={`Remove ${device.label}`}
          question="Remove it and delete every reading it sent? This can't be undone."
          onConfirm={() => remove.mutateAsync()}
        />
      </div>
      {open && (
        <div className="mt-3 rounded-xl bg-canvas p-4">
          <History device={device} />
        </div>
      )}
    </li>
  );
}

const watches: [name: string, how: string, basis: string][] = [
  [
    "Samsung, Fitbit and Pixel, Garmin, Amazfit (Zepp), Xiaomi (Mi Fitness)",
    "The watch's own app, then Health Connect, then the PulseIQ Android app",
    "Listed by the makers or Google. Each shares only some readings. Not tested with PulseIQ yet",
  ],
  ["Apple Watch", "Apple Health export file, uploaded by you", "Tested with a real export"],
  [
    "Chest straps, and watches that broadcast heart rate",
    "Bluetooth, in Chrome or Edge",
    "Bluetooth's standard heart rate service. Not tested with a real sensor yet",
  ],
  ["Noise, boAt", "Not confirmed", "Sources disagree on whether their apps use Health Connect"],
  ["realme", "None", "Reported not to write to Health Connect"],
];

export function DevicesPage() {
  const devices = useGet<Device[]>("/patient/devices");
  const [added, setAdded] = useState<Schemas["NewDevice"] | null>(null);
  const shown = devices.data?.find((device) => device.id === added?.device.id);
  return (
    <>
      <h1 className="page-title">Connected Devices</h1>
      <p className="mt-2 mb-6 max-w-2xl text-muted">
        Choose how your readings reach PulseIQ. Nothing is received until you connect a device, and
        you can stop it at any time.
      </p>
      <div className="space-y-8">
        {added?.code && shown?.status === "waiting" && (
          <Code code={added.code} device={added.device} />
        )}
        {added?.code && shown?.status === "connected" && (
          <p role="status" className="note font-medium">
            {shown.label} is connected.
          </p>
        )}
        <section>
          <h2 className="mb-3 text-xl font-bold">Your devices</h2>
          <Loaded query={devices}>
            {(items) =>
              items.length === 0 ? (
                <p className="note">No device is connected. Choose one of the ways below.</p>
              ) : (
                <ul className="space-y-4">
                  {items.map((device) => (
                    <DeviceCard key={device.id} device={device} onCode={setAdded} />
                  ))}
                </ul>
              )
            }
          </Loaded>
        </section>
        <section>
          <h2 className="mb-3 text-xl font-bold">Connect a device</h2>
          <ul className="grid gap-4 lg:grid-cols-3">
            <Pathway Icon={Smartphone} title="Android phone and its watch">
              <p className="text-muted">
                A watch syncs to its own app, which shares with Health Connect on the phone. The
                PulseIQ Android app reads it there, with your permission, and sends it here. It
                syncs from time to time, so it is not live.
              </p>
              <p className="text-sm text-muted">
                The app is not in Google Play. It is installed from this project's files.
              </p>
              <AddPhone onCode={setAdded} />
            </Pathway>
            <Pathway Icon={Bluetooth} title="Bluetooth heart rate sensor">
              <p className="text-muted">
                A chest strap, or a watch set to broadcast its heart rate. This is the only live
                connection: a new value arrives every few seconds while PulseIQ stays open.
              </p>
              <AddSensor devices={devices.data ?? []} />
            </Pathway>
            <Pathway Icon={Watch} title="iPhone and Apple Watch">
              <p className="text-muted">
                There is no direct connection. Only an iPhone app can read Apple Health, and PulseIQ
                doesn't have one. You can upload the export file that the Health app makes.
              </p>
              <Link to="/app/health#import" className={`mt-auto self-start ${buttonClass()}`}>
                Upload an export
              </Link>
            </Pathway>
          </ul>
        </section>
        <Section title="Which watches work">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[36rem] text-left align-top">
              <thead>
                <tr className="border-b border-line">
                  <th className="py-2 pr-4">Watch</th>
                  <th className="py-2 pr-4">How it connects</th>
                  <th className="py-2">What that is based on</th>
                </tr>
              </thead>
              <tbody>
                {watches.map(([name, how, basis]) => (
                  <tr key={name} className="border-b border-line align-top">
                    <td className="py-2 pr-4 font-medium">{name}</td>
                    <td className="py-2 pr-4">{how}</td>
                    <td className="py-2 text-muted">{basis}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-sm text-muted">
            Checked on 1 January 2027. No device of yours fits? You can{" "}
            <Link to="/app/health#by-hand" className={linkClass}>
              enter readings by hand
            </Link>
            .
          </p>
        </Section>
      </div>
    </>
  );
}
