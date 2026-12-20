import { useCallback, useEffect, useState } from "react";
import { Platform, Pressable, ScrollView, Share, StatusBar, StyleSheet, Text, View } from "react-native";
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
} from "./src/health/healthConnect.ts";

type Results = Record<DataType, Result>;

/** Phase 0 check: what does this phone and watch really share through Health Connect? */
export default function App() {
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
    <View style={styles.screen}>
      <StatusBar barStyle="dark-content" />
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
    </View>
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

function Button(props: { label: string; onPress: () => void; disabled?: boolean; quiet?: boolean }) {
  return (
    <Pressable
      accessibilityRole="button"
      onPress={props.onPress}
      disabled={props.disabled}
      style={({ pressed }) => [
        styles.button,
        props.quiet && styles.quiet,
        (pressed || props.disabled) && styles.dimmed,
      ]}
    >
      <Text style={[styles.buttonText, props.quiet && styles.quietText]}>{props.label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: "#f8fafc", paddingTop: StatusBar.currentHeight },
  content: { padding: 20, paddingBottom: 64, gap: 14 },
  title: { fontSize: 26, fontWeight: "600", color: "#0f2740" },
  muted: { fontSize: 15, lineHeight: 22, color: "#475569" },
  error: { fontSize: 15, lineHeight: 22, color: "#b91c1c" },
  row: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  button: {
    minHeight: 48,
    justifyContent: "center",
    alignItems: "center",
    paddingHorizontal: 16,
    borderRadius: 8,
    backgroundColor: "#0f766e",
  },
  quiet: { backgroundColor: "#ddf1f4" },
  dimmed: { opacity: 0.6 },
  buttonText: { color: "#ffffff", fontSize: 16, fontWeight: "600" },
  quietText: { color: "#0f2740", fontSize: 15 },
  item: { borderTopWidth: 1, borderTopColor: "#e2e8f0", paddingTop: 12, gap: 2 },
  itemTitle: { fontSize: 17, fontWeight: "600", color: "#0f2740" },
});
