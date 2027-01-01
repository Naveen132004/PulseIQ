import { useState } from "react";
import { StatusBar, View } from "react-native";

import { CheckScreen } from "./src/CheckScreen.tsx";
import { ConnectScreen } from "./src/ConnectScreen.tsx";
import "./src/sync/background.ts"; // registers the background task as soon as the app loads
import { Button, styles } from "./src/ui.tsx";

export default function App() {
  const [checking, setChecking] = useState(false);
  return (
    <View style={styles.screen}>
      <StatusBar barStyle="dark-content" />
      <View style={styles.tabs}>
        <Button label="Connect" onPress={() => setChecking(false)} quiet={checking} />
        <Button label="Watch data check" onPress={() => setChecking(true)} quiet={!checking} />
      </View>
      {checking ? <CheckScreen /> : <ConnectScreen />}
    </View>
  );
}
