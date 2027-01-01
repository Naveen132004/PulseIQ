import { afterEach, expect, test, vi } from "vitest";

import { setAccessToken } from "../../api/session";
import { connectSensor, parseHeartRate, stopSensor } from "./bluetooth";

const bytes = (...values: number[]) => new DataView(Uint8Array.from(values).buffer);

test("heart rate is read from the standard Bluetooth format", () => {
  expect(parseHeartRate(bytes(0b000, 72))).toBe(72);
  expect(parseHeartRate(bytes(0b110, 72))).toBe(72); // in contact with the skin
  expect(parseHeartRate(bytes(0b001, 0x2c, 0x01))).toBe(300); // two bytes, low one first
});

test("a value is refused without skin contact, or when it is empty or cut short", () => {
  expect(parseHeartRate(bytes(0b100, 72))).toBeNull();
  expect(parseHeartRate(bytes(0b000, 0))).toBeNull();
  expect(parseHeartRate(bytes(0b001, 72))).toBeNull();
  expect(parseHeartRate(bytes(0))).toBeNull();
});

afterEach(() => {
  stopSensor();
  setAccessToken(null);
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

test("a sensor's readings are thinned, sent in batches, and stop when it is stopped", async () => {
  vi.useFakeTimers();
  const characteristic = Object.assign(new EventTarget(), {
    value: bytes(0, 70),
    startNotifications: () => Promise.resolve(),
  });
  const gatt = {
    connected: true,
    connect: () =>
      Promise.resolve({
        getPrimaryService: () =>
          Promise.resolve({ getCharacteristic: () => Promise.resolve(characteristic) }),
      }),
    disconnect: vi.fn(),
  };
  const sensor = Object.assign(new EventTarget(), { name: "Strap", gatt });
  vi.stubGlobal("navigator", { bluetooth: { requestDevice: () => Promise.resolve(sensor) } });
  setAccessToken("t");
  const sent: { path: string; body: { samples?: { value: number }[] } }[] = [];
  vi.stubGlobal("fetch", async (request: Request) => {
    sent.push({
      path: new URL(request.url).pathname.replace("/api/v1", ""),
      body: (await request.json()) as { samples?: { value: number }[] },
    });
    return Response.json({ device: { id: "d1" }, code: null });
  });

  await connectSensor([]);
  expect(sent[0]).toEqual({
    path: "/patient/devices",
    body: { kind: "bluetooth", label: "Strap" },
  });
  const beat = async (seconds: number) => {
    for (let second = 0; second < seconds; second += 1) {
      characteristic.dispatchEvent(new Event("characteristicvaluechanged"));
      await vi.advanceTimersByTimeAsync(1000);
    }
  };
  await vi.advanceTimersByTimeAsync(0);
  await beat(16);
  // One reading a second came in; one in five seconds is kept.
  expect(sent[1]?.path).toBe("/patient/devices/d1/samples");
  expect(sent[1]?.body.samples).toHaveLength(3);

  stopSensor();
  expect(gatt.disconnect).toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(0);
  const before = sent.length;
  await beat(20);
  expect(sent).toHaveLength(before);
});
