import { Stack } from "expo-router";
import { C } from "../lib/theme";

export default function Layout() {
  return (
    <Stack
      screenOptions={{
        headerStyle: { backgroundColor: C.ground },
        headerShadowVisible: false,
        headerTintColor: C.ink,
        headerTitleStyle: { fontWeight: "800" },
        contentStyle: { backgroundColor: C.ground },
      }}
    >
      <Stack.Screen name="index" options={{ title: "Polimap" }} />
      <Stack.Screen name="country/[iso]" options={{ title: "" }} />
      <Stack.Screen name="politician/[id]" options={{ title: "" }} />
      <Stack.Screen name="compare" options={{ title: "Compare" }} />
    </Stack>
  );
}
