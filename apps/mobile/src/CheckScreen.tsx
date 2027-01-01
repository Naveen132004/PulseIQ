import { useCallback, useEffect, useState } from "react";
import { Platform, ScrollView, Share, Text, View } from "react-native";
import { openHealthConnectSettings } from "react-native-health-connect";

import {
  askForAccess,
  connect,
  DATA_TYPES,
  dataTypes,
  readEverything,
  WINDOW_DAYS,
  type Availability,
  type DataType,
  type Result,
} from "./health/healthConnect.ts";
import { Button, styles } from "./ui.tsx";

type Results = Record<DataType, Result>;

/** What do this phone and watch really share through Health Connect? */
export function CheckScreen() {
  const [availability, setAvailability] = useState<Availability>();
  const [results, setResults] = useState<Results>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  const run = useCallback(async (action: () => Promise<void>) => {
    setBusy(true);
    setError(undefined);
    try {
      await action();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void run(async () => {
      const status = await connect();
      setAvailability(status);
      if (status === "ready") setResults(await readEverything());
    });
  }, [run]);

  const read = () => run(async () => setResults(await readEverything()));
  const allow = () =>
    run(async () => {
      await askForAccess();
      setResults(await readEverything());
    });

  return (
    <ScrollView contentContainerStyle={styles.content}>
      <Text style={styles.title} accessibilityRole="header">
        Watch data check
      </Text>
      <Text style={styles.muted}>
        Shows which readings Health Connect shares with PulseIQ from the last {WINDOW_DAYS} days.
        Nothing leaves this phone unless you share the summary.
      </Text>

      {availability === "needs_update" && (
        <Text style={styles.error}>Install or update Health Connect from Google Play first.</Text>
      )}
      {availability === "unavailable" && (
        <Text style={styles.error}>Health Connect isn't available on this phone.</Text>
      )}
      {error && <Text style={styles.error}>{error}</Text>}

      {availability === "ready" && (
        <>
          <Button label={busy ? "Working…" : "Choose what to allow"} onPress={allow} disabled={busy} />
          <View style={styles.row}>
            <Button label="Read again" onPress={read} disabled={busy} quiet />
            <Button label="Open settings" onPress={openHealthConnectSettings} quiet />
            {results && (
              <Button
                label="Share summary"
                onPress={() => void Share.share({ message: report(results) })}
                quiet
              />
            )}
          </View>
        </>
      )}

      {results &&
        dataTypes.map((type) => (
          <View key={type} style={styles.item}>
            <Text style={styles.itemTitle}>{DATA_TYPES[type]}</Text>
            <Text style={styles.muted}>{describe(results[type])}</Text>
          </View>
        ))}
    </ScrollView>
  );
}

function describe(result: Result): string {
  if (result.state === "not_allowed") return "Not allowed";
  if (result.state === "failed") return `Couldn't be read: ${result.message}`;
  const { readings, days, latest, sources, devices, medianDelayMinutes } = result.summary;
  if (!latest) return "Allowed, but no readings found";
  return [
    `${readings}${result.truncated ? "+" : ""} readings on ${days} of ${WINDOW_DAYS} days`,
    `Latest: ${new Date(latest).toLocaleString()}`,
    `From: ${sources.join(", ") || "unknown app"}`,
    devices.length > 0 && `Device: ${devices.join(", ")}`,
    medianDelayMinutes !== undefined && `Usual delay: ${medianDelayMinutes} min`,
  ]
    .filter(Boolean)
    .join("\n");
}

/** Availability only. Health values are never included. */
function report(results: Results): string {
  const lines = dataTypes.map((type) => `${DATA_TYPES[type]}\n${describe(results[type])}`);
  return [`PulseIQ watch data check, Android API ${Platform.Version}`, ...lines].join("\n\n");
}
