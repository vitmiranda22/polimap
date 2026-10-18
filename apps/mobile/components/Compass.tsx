import { Text, View } from "react-native";
import { C } from "../lib/theme";

type Point = { name: string; x: number; y: number; color?: string };

/** The standard compass, same labels as the website: one or two people on it. */
export default function Compass({ points }: { points: Point[] }) {
  const pos = (p: Point) => ({ left: `${((p.x + 1) / 2) * 100}%` as const, top: `${((1 - p.y) / 2) * 100}%` as const });
  return (
    <View
      accessible
      accessibilityLabel={points.map((p) => `${p.name}: ${p.x.toFixed(2)} left–right, ${p.y.toFixed(2)} libertarian–authoritarian`).join("; ") || "No data on record"}
      style={{ width: "100%", aspectRatio: 1, borderWidth: 1, borderColor: C.rule, backgroundColor: C.white }}
    >
      <View style={{ position: "absolute", inset: 0, flexDirection: "row", flexWrap: "wrap" }}>
        {C.quadrants.map((bg) => (
          <View key={bg} style={{ width: "50%", height: "50%", backgroundColor: bg }} />
        ))}
      </View>
      <View style={{ position: "absolute", left: "50%", top: 0, bottom: 0, width: 2, marginLeft: -1, backgroundColor: C.ink }} />
      <View style={{ position: "absolute", top: "50%", left: 0, right: 0, height: 2, marginTop: -1, backgroundColor: C.ink }} />
      <Label style={{ top: 8, alignSelf: "center" }} text="More authoritarian" />
      <Label style={{ bottom: 8, alignSelf: "center" }} text="More libertarian" />
      <Text style={{ position: "absolute", left: 8, top: "52%", fontSize: 11, fontWeight: "600", color: C.ink }}>Liberal left</Text>
      <Text style={{ position: "absolute", right: 8, top: "52%", fontSize: 11, fontWeight: "600", color: C.ink }}>Conservative right</Text>
      {points.map((p) => (
        <View key={p.name} style={{ position: "absolute", ...pos(p), transform: [{ translateX: -11 }, { translateY: -11 }] }}>
          <View style={{ width: 22, height: 22, borderRadius: 11, backgroundColor: p.color ?? C.accent, borderWidth: 3, borderColor: C.white }} />
        </View>
      ))}
      {points.length === 0 && (
        <Text style={{ position: "absolute", top: "40%", alignSelf: "center", color: C.muted }}>No data on record</Text>
      )}
    </View>
  );
}

function Label({ text, style }: { text: string; style: object }) {
  return (
    <View style={{ position: "absolute", left: 0, right: 0, alignItems: "center", ...style }}>
      <Text style={{ backgroundColor: C.white, paddingHorizontal: 6, paddingVertical: 1, fontSize: 11, fontWeight: "600", color: C.ink }}>{text}</Text>
    </View>
  );
}
