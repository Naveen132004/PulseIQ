import { Pressable, StatusBar, StyleSheet, Text } from "react-native";

export function Button(props: { label: string; onPress: () => void; disabled?: boolean; quiet?: boolean }) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: props.disabled }}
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

export const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: "#ffffff", paddingTop: StatusBar.currentHeight },
  tabs: { flexDirection: "row", gap: 8, paddingHorizontal: 20, paddingTop: 12 },
  content: { padding: 20, paddingBottom: 64, gap: 14 },
  title: { fontSize: 26, fontWeight: "600", color: "#0c3a38" },
  label: { fontSize: 15, fontWeight: "600", color: "#10262b" },
  input: {
    minHeight: 48,
    borderWidth: 1,
    borderColor: "#7d9792",
    borderRadius: 8,
    paddingHorizontal: 12,
    fontSize: 17,
    color: "#10262b",
  },
  muted: { fontSize: 15, lineHeight: 22, color: "#4a6265" },
  good: { fontSize: 15, lineHeight: 22, color: "#0b6e63", fontWeight: "600" },
  error: { fontSize: 15, lineHeight: 22, color: "#b91c1c" },
  row: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  button: {
    minHeight: 48,
    justifyContent: "center",
    alignItems: "center",
    paddingHorizontal: 16,
    borderRadius: 8,
    backgroundColor: "#0b6e63",
  },
  quiet: { backgroundColor: "#dcefe9" },
  dimmed: { opacity: 0.6 },
  buttonText: { color: "#ffffff", fontSize: 16, fontWeight: "600" },
  quietText: { color: "#0c3a38", fontSize: 15 },
  item: { borderTopWidth: 1, borderTopColor: "#d5e3df", paddingTop: 12, gap: 2 },
  itemTitle: { fontSize: 17, fontWeight: "600", color: "#10262b" },
});
