import { useSyncExternalStore } from "react";

import { ApiError, messageFor, send, type Schemas } from "../../api/client";

/**
 * Heart rate straight from a Bluetooth sensor, through the standard heart-rate service. Chrome and
 * Edge only. It runs while PulseIQ is open and carries on when another PulseIQ page is opened.
 */

// The parts of Web Bluetooth used here. TypeScript doesn't ship types for it.
interface Characteristic extends EventTarget {
  value?: DataView;
  startNotifications(): Promise<unknown>;
}
interface Sensor extends EventTarget {
  name?: string;
  gatt: {
    connected: boolean;
    connect(): Promise<{
      getPrimaryService(
        name: string,
      ): Promise<{ getCharacteristic(name: string): Promise<Characteristic> }>;
    }>;
    disconnect(): void;
  };
}
interface Bluetooth {
  requestDevice(options: object): Promise<Sensor>;
}

export interface SensorState {
  status: "idle" | "connecting" | "streaming" | "lost";
  deviceId: string | null;
  name: string;
  /** The newest value the sensor gave, and when. */
  bpm: number | null;
  at: number | null;
  error: string | null;
}

const KEEP_EVERY_MS = 5_000;
const SEND_EVERY_MS = 15_000;
/** As many as one request may carry: ten minutes of readings while the server is away. */
const MOST_WAITING = 120;
const RECONNECT_AFTER_MS = [2_000, 5_000, 10_000, 30_000];
const LONGEST_LABEL = 60;

const idle: SensorState = {
  status: "idle",
  deviceId: null,
  name: "",
  bpm: null,
  at: null,
  error: null,
};
let state = idle;
const listeners = new Set<() => void>();
/** Ends the running connection and its timers. */
let end: () => void = () => undefined;

function change(next: Partial<SensorState>) {
  state = { ...state, ...next };
  listeners.forEach((listener) => listener());
}

const bluetooth = () => (navigator as Navigator & { bluetooth?: Bluetooth }).bluetooth;
export const canUseBluetooth = () => bluetooth() !== undefined;

/** The value in one notification, or null while the sensor has no contact with the skin. */
export function parseHeartRate(data: DataView): number | null {
  if (data.byteLength < 2) return null;
  const flags = data.getUint8(0);
  const sensesContact = (flags & 0b100) !== 0;
  const hasContact = (flags & 0b010) !== 0;
  if (sensesContact && !hasContact) return null;
  const isLong = (flags & 0b001) !== 0;
  if (isLong && data.byteLength < 3) return null;
  const value = isLong ? data.getUint16(1, true) : data.getUint8(1);
  return value > 0 ? value : null;
}

/** Opens the browser's own list of sensors. Must be called from a click. */
export async function connectSensor(known: Schemas["DeviceOut"][]) {
  const found = bluetooth();
  if (!found) return;
  stopSensor();
  change({ ...idle, status: "connecting" });
  try {
    const sensor = await found.requestDevice({ filters: [{ services: ["heart_rate"] }] });
    const name = (sensor.name?.trim() || "Heart rate sensor").slice(0, LONGEST_LABEL);
    change({ name });
    await sensor.gatt.connect();
    const same = known.find((device) => device.kind === "bluetooth" && device.label === name);
    const response = same
      ? await send("POST", `/patient/devices/${same.id}/connect`)
      : await send("POST", "/patient/devices", { kind: "bluetooth", label: name });
    const answer = (await response.json()) as Schemas["DeviceOut"] | Schemas["NewDevice"];
    run(sensor, "device" in answer ? answer.device.id : answer.id);
  } catch (error) {
    change({ ...idle, error: explain(error) });
  }
}

function explain(error: unknown): string | null {
  if (error instanceof ApiError) return error.message;
  if (error instanceof DOMException) {
    // Closing the list without choosing is not a failure.
    if (error.name === "NotFoundError") return null;
    if (error.name === "SecurityError" || error.name === "NotAllowedError") {
      return "The browser didn't allow Bluetooth. Allow it for this site and try again.";
    }
    return "The sensor didn't answer. Wear it, keep it close and make sure no other app is using it.";
  }
  return messageFor(error);
}

function run(sensor: Sensor, deviceId: string) {
  let waiting: { at: string; value: number }[] = [];
  let lastKept = 0;
  let stopped = false;
  let tries = 0;
  let retry: ReturnType<typeof setTimeout> | undefined;
  let characteristic: Characteristic | undefined;

  function onValue() {
    const value = characteristic?.value && parseHeartRate(characteristic.value);
    if (!value) return;
    const now = Date.now();
    change({ bpm: value, at: now, status: "streaming" });
    if (now - lastKept < KEEP_EVERY_MS) return;
    lastKept = now;
    waiting = [...waiting, { at: new Date(now).toISOString(), value }].slice(-MOST_WAITING);
  }

  async function subscribe() {
    const server = await sensor.gatt.connect();
    const service = await server.getPrimaryService("heart_rate");
    characteristic?.removeEventListener("characteristicvaluechanged", onValue);
    characteristic = await service.getCharacteristic("heart_rate_measurement");
    characteristic.addEventListener("characteristicvaluechanged", onValue);
    await characteristic.startNotifications();
    tries = 0;
  }

  function onLost() {
    if (stopped) return;
    const pause = RECONNECT_AFTER_MS[tries];
    tries += 1;
    change({ status: "lost", bpm: null, at: null });
    if (pause === undefined) {
      end();
      change({ ...idle, error: "The sensor was out of reach for too long. Connect it again." });
      return;
    }
    clearTimeout(retry);
    retry = setTimeout(() => void subscribe().catch(onLost), pause);
  }

  async function flush() {
    if (waiting.length === 0) return;
    const samples = waiting;
    waiting = [];
    try {
      await send("POST", `/patient/devices/${deviceId}/samples`, { samples });
      if (!stopped) change({ error: null });
    } catch (error) {
      if (stopped) return;
      const refused = error instanceof ApiError && [401, 404, 409].includes(error.status);
      if (refused) {
        end();
        change({ ...idle, error: error.message });
        return;
      }
      waiting = [...samples, ...waiting].slice(-MOST_WAITING);
      change({ error: "Readings aren't reaching PulseIQ. They are kept here and sent again." });
    }
  }

  const timer = setInterval(() => void flush(), SEND_EVERY_MS);
  sensor.addEventListener("gattserverdisconnected", onLost);
  end = () => {
    void flush();
    stopped = true;
    clearInterval(timer);
    clearTimeout(retry);
    sensor.removeEventListener("gattserverdisconnected", onLost);
    characteristic?.removeEventListener("characteristicvaluechanged", onValue);
    if (sensor.gatt.connected) sensor.gatt.disconnect();
    end = () => undefined;
  };
  change({ deviceId, error: null });
  void subscribe().catch(onLost);
}

export function stopSensor() {
  end();
  change(idle);
}

const subscribeToState = (listener: () => void) => {
  listeners.add(listener);
  return () => listeners.delete(listener);
};
export const useSensor = () => useSyncExternalStore(subscribeToState, () => state);
