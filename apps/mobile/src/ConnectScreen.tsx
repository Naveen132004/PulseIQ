import { useCallback, useEffect, useState } from "react";
import { AppState, ScrollView, Text, TextInput, View } from "react-native";
import { openHealthConnectSettings } from "react-native-health-connect";

import { allowed, askForAccess, connect, DATA_TYPES, type Availability, type DataType } from "./health/healthConnect.ts";
import { EVERY_MINUTES, matchBackground } from "./sync/background.ts";
import { Disconnected, forget, load, pair, send, type Connection } from "./sync/connection.ts";
import { reportState, syncNow, type Outcome } from "./sync/sync.ts";
import { Button, styles } from "./ui.tsx";

/** Connects this phone to one PulseIQ account and sends it the readings the owner allows. */
export function ConnectScreen() {
  const [availability, setAvailability] = useState<Availability>();
  const [connection, setConnection] = useState<Connection>();
  const [types, setTypes] = useState<DataType[]>([]);
  const [background, setBackground] = useState(false);
  const [address, setAddress] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(true);
  const [message, setMessage] = useState<string>();
  const [error, setError] = useState<string>();

  const refresh = useCallback(async () => {
    const status = await connect();
    setAvailability(status);
    const found = await load();
    setConnection(found);
    if (status !== "ready") return;
    setTypes((await allowed()).types);
    setBackground(await matchBackground(Boolean(found)));
    // Permissions can change in Health Connect while this app is closed.
    if (found) await reportState(found);
  }, []);

  const run = useCallback(
    async (action: () => Promise<string | void>) => {
      setBusy(true);
      setError(undefined);
      setMessage(undefined);
      try {
        setMessage((await action()) ?? undefined);
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : "Something went wrong.");
        if (cause instanceof Disconnected) setConnection(undefined);
      } finally {
        setBusy(false);
      }
    },
    [],
  );

  useEffect(() => {
    void run(refresh);
    const back = AppState.addEventListener("change", (state) => {
      if (state === "active") refresh().catch(() => undefined);
    });
    return () => back.remove();
  }, [run, refresh]);

  const join = () =>
    run(async () => {
      await pair(address, code);
      setCode("");
      await refresh();
      return "Connected. Now choose what to share, then sync.";
    });
  const choose = () =>
    run(async () => {
      await askForAccess();
      await refresh();
    });
  const sync = () =>
    run(async () => {
      const outcome = await syncNow("manual");
      await refresh();
      return describe(outcome);
    });
  const leave = () =>
    run(async () => {
      if (!connection) return;
      await send(connection, "POST", "/disconnect");
      await forget();
      await matchBackground(false);
      setConnection(undefined);
      return "Disconnected. To remove this app's access too, open Health Connect settings.";
    });

  return (
    <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
      <Text style={styles.title} accessibilityRole="header">
        {connection ? "Connected to PulseIQ" : "Connect this phone"}
      </Text>
      {availability === "needs_update" && (
        <Text style={styles.error}>Install or update Health Connect from Google Play first.</Text>
      )}
      {availability === "unavailable" && (
        <Text style={styles.error}>Health Connect isn't available on this phone.</Text>
      )}
      {error && (
        <Text style={styles.error} accessibilityLiveRegion="polite">
          {error}
        </Text>
      )}
      {message && (
        <Text style={styles.good} accessibilityLiveRegion="polite">
          {message}
        </Text>
      )}

      {!connection && (
        <>
          <Text style={styles.muted}>
            Open Connected Devices on the PulseIQ website and choose Add a phone. Type the address of
            that website and the code it shows.
          </Text>
          <Text style={styles.label}>PulseIQ address</Text>
          <TextInput
            style={styles.input}
            value={address}
            onChangeText={setAddress}
            placeholder="https://"
            accessibilityLabel="PulseIQ address"
            autoCapitalize="none"
            autoCorrect={false}
            keyboardType="url"
          />
          <Text style={styles.label}>Code</Text>
          <TextInput
            style={styles.input}
            value={code}
            onChangeText={setCode}
            accessibilityLabel="Code"
            autoCapitalize="characters"
            autoCorrect={false}
            autoComplete="off"
          />
          <Button label={busy ? "Working…" : "Connect"} onPress={join} disabled={busy || !address || !code} />
        </>
      )}

      {connection && availability === "ready" && (
        <>
          <Text style={styles.muted}>
            {`Connected as ${connection.label} at ${connection.server}\n`}
            {connection.lastSync
              ? `Last sync: ${new Date(connection.lastSync).toLocaleString()}`
              : "Not synced yet"}
          </Text>
          <Button
            label={busy ? "Working…" : "Sync now"}
            onPress={sync}
            disabled={busy || types.length === 0}
          />
          <View style={styles.row}>
            <Button label="Choose what to share" onPress={choose} disabled={busy} quiet />
            <Button label="Health Connect settings" onPress={openHealthConnectSettings} quiet />
            <Button label="Disconnect" onPress={leave} disabled={busy} quiet />
          </View>
          <View style={styles.item}>
            <Text style={styles.itemTitle}>Shared with PulseIQ</Text>
            <Text style={styles.muted}>
              {types.length > 0 ? types.map((type) => DATA_TYPES[type]).join("\n") : "Nothing yet"}
            </Text>
          </View>
          <View style={styles.item}>
            <Text style={styles.itemTitle}>Background sync</Text>
            <Text style={styles.muted}>
              {background
                ? `On. Android runs it about every ${EVERY_MINUTES} minutes when it has battery and internet, sometimes later.`
                : "Off. Allow background access in Choose what to share to turn it on. Until then, readings are sent only when you press Sync now."}
            </Text>
          </View>
        </>
      )}
    </ScrollView>
  );
}

function describe({ added, updated, duplicates, rejected }: Outcome): string {
  const parts = [`${added} new readings`];
  if (updated) parts.push(`${updated} changed`);
  if (duplicates) parts.push(`${duplicates} already there`);
  if (rejected) parts.push(`${rejected} left out because they didn't look right`);
  return `Synced: ${parts.join(", ")}.`;
}
