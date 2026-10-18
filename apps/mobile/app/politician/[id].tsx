import { router, useLocalSearchParams } from "expo-router";
import { useEffect, useState } from "react";
import { ActivityIndicator, Image, Pressable, ScrollView, Share, Text, View } from "react-native";
import Compass from "../../components/Compass";
import { getCompass, getPolitician, getVotes, signed, type Compass as CompassData, type PoliticianSummary, type Vote } from "../../lib/api";
import { C, VOTE } from "../../lib/theme";

export default function PoliticianScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const [p, setP] = useState<PoliticianSummary | null>(null);
  const [compass, setCompass] = useState<CompassData | null>(null);
  const [votes, setVotes] = useState<Vote[]>([]);
  const [error, setError] = useState(false);

  useEffect(() => {
    Promise.all([getPolitician(id), getCompass(id), getVotes(id)])
      .then(([pp, cc, vv]) => {
        setP(pp);
        setCompass(cc);
        setVotes(vv);
      })
      .catch(() => setError(true));
  }, [id]);

  if (error) return <Text style={{ padding: 16, color: "#A23434" }}>Couldn't load this politician.</Text>;
  if (!p || !compass) return <ActivityIndicator color={C.accent} style={{ marginTop: 40 }} />;
  const placed = compass.x !== null && compass.y !== null;
  const button = { flex: 1, minHeight: 48, borderWidth: 2, borderColor: C.ink, alignItems: "center", justifyContent: "center", backgroundColor: C.white } as const;

  return (
    <ScrollView contentContainerStyle={{ padding: 16, gap: 22 }}>
      <View style={{ flexDirection: "row", gap: 14, alignItems: "flex-end", paddingBottom: 18, borderBottomWidth: 2, borderColor: C.ink }}>
        <Image source={p.photo_url ? { uri: p.photo_url } : undefined} style={{ width: 110, height: 132, backgroundColor: "#DDD5C7" }} />
        <View style={{ flex: 1, gap: 6 }}>
          <Text style={{ fontSize: 11, letterSpacing: 1, textTransform: "uppercase", color: C.muted }}>
            {[p.chamber, p.party_name, p.country_name].filter(Boolean).join(" · ")}
          </Text>
          <Text style={{ fontSize: 34, fontWeight: "900", lineHeight: 34, color: C.ink, letterSpacing: -0.5 }}>{p.full_name}</Text>
        </View>
      </View>

      <View style={{ gap: 12 }}>
        <Text style={{ fontSize: 24, fontWeight: "800", color: C.ink }}>Where they stand</Text>
        <Compass points={placed ? [{ name: p.full_name, x: compass.x!, y: compass.y! }] : []} />
        <View style={{ flexDirection: "row", gap: 16 }}>
          {(
            [
              ["Left – right", compass.x],
              ["Libertarian – authoritarian", compass.y],
            ] as const
          ).map(([label, v]) => (
            <View key={label} style={{ flex: 1, borderTopWidth: 2, borderColor: C.ink, paddingTop: 8 }}>
              <Text style={{ fontSize: 11, textTransform: "uppercase", color: C.muted }}>{label}</Text>
              <Text style={{ fontSize: 34, fontWeight: "900", color: C.ink }}>{v !== null ? signed(v) : "—"}</Text>
            </View>
          ))}
        </View>
        <View style={{ flexDirection: "row", gap: 12 }}>
          <Pressable onPress={() => router.push({ pathname: "/compare", params: { a: id } })} accessibilityRole="button" style={button}>
            <Text style={{ fontWeight: "700", color: C.ink }}>Compare</Text>
          </Pressable>
          <Pressable onPress={() => Share.share({ message: `${p.full_name} — where they stand on Polimap` })} accessibilityRole="button" style={button}>
            <Text style={{ fontWeight: "700", color: C.ink }}>Share</Text>
          </Pressable>
        </View>
      </View>

      <View style={{ gap: 4 }}>
        <Text style={{ fontSize: 12, letterSpacing: 1, textTransform: "uppercase", color: C.muted, borderTopWidth: 2, borderColor: C.ink, paddingTop: 8 }}>
          Latest votes
        </Text>
        {votes.length === 0 && <Text style={{ fontSize: 16, color: C.ink, paddingVertical: 8 }}>No votes on record.</Text>}
        {votes.map((v) => {
          const b = VOTE[v.option as keyof typeof VOTE] ?? VOTE.absent;
          return (
            <View key={v.vote_event_id} style={{ flexDirection: "row", gap: 10, paddingVertical: 10, borderBottomWidth: 1, borderColor: C.rule }}>
              <Text style={{ alignSelf: "flex-start", backgroundColor: b.bg, color: b.fg, fontWeight: "800", paddingHorizontal: 6, paddingVertical: 2 }}>{b.label}</Text>
              <View style={{ flex: 1, gap: 2 }}>
                <Text numberOfLines={3} style={{ fontWeight: "600", color: C.ink }}>{v.description ?? v.question ?? "Untitled vote"}</Text>
                <Text style={{ fontSize: 12, color: C.muted }}>{[v.date, v.result].filter(Boolean).join(" · ")}</Text>
              </View>
            </View>
          );
        })}
      </View>
    </ScrollView>
  );
}
