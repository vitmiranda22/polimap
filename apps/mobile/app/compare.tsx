import { useLocalSearchParams } from "expo-router";
import { useEffect, useState } from "react";
import { ScrollView, Text, View } from "react-native";
import Compass from "../components/Compass";
import SearchBox from "../components/SearchBox";
import { getCompass, getPolitician, signed, type Compass as CompassData, type PoliticianSummary } from "../lib/api";
import { C } from "../lib/theme";

type Side = { p: PoliticianSummary; c: CompassData } | null;

const load = (id: string): Promise<Side> =>
  Promise.all([getPolitician(id), getCompass(id)])
    .then(([p, c]) => ({ p, c }))
    .catch(() => null);

/** Two politicians on one compass (teal and orange), scores side by side. */
export default function CompareScreen() {
  const params = useLocalSearchParams<{ a?: string }>();
  const [a, setA] = useState<Side>(null);
  const [b, setB] = useState<Side>(null);
  useEffect(() => {
    if (params.a) load(params.a).then(setA);
  }, [params.a]);

  const points = [
    a && a.c.x !== null && a.c.y !== null ? { name: a.p.full_name, x: a.c.x, y: a.c.y, color: C.accent } : null,
    b && b.c.x !== null && b.c.y !== null ? { name: b.p.full_name, x: b.c.x, y: b.c.y, color: C.orange } : null,
  ].filter((x): x is NonNullable<typeof x> => x !== null);

  return (
    <ScrollView contentContainerStyle={{ padding: 16, gap: 18 }} keyboardShouldPersistTaps="handled">
      {[
        { side: a, set: setA, color: C.accent },
        { side: b, set: setB, color: C.orange },
      ].map(({ side, set, color }, i) => (
        <View key={i} style={{ gap: 8, backgroundColor: C.white, borderTopWidth: 4, borderColor: color, padding: 14 }}>
          <Text style={{ fontSize: 20, fontWeight: "800", color: C.ink }}>{side ? side.p.full_name : "Pick a politician"}</Text>
          <SearchBox onPick={(p) => load(p.id).then(set)} placeholder={side ? "Change" : "Search by name"} />
        </View>
      ))}
      {(a || b) && (
        <>
          <Compass points={points} />
          {(
            [
              ["Left – right", a?.c.x, b?.c.x],
              ["Libertarian – authoritarian", a?.c.y, b?.c.y],
            ] as const
          ).map(([label, va, vb]) => (
            <View key={label} style={{ flexDirection: "row", alignItems: "center", borderBottomWidth: 1, borderColor: C.rule, paddingVertical: 8 }}>
              <Text style={{ flex: 1.4, fontWeight: "600", color: C.ink }}>{label}</Text>
              <Text style={{ flex: 1, fontSize: 26, fontWeight: "900", color: C.accent }}>{typeof va === "number" ? signed(va) : "—"}</Text>
              <Text style={{ flex: 1, fontSize: 26, fontWeight: "900", color: C.orange }}>{typeof vb === "number" ? signed(vb) : "—"}</Text>
            </View>
          ))}
        </>
      )}
    </ScrollView>
  );
}
