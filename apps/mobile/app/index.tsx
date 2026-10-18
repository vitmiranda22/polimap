import { router } from "expo-router";
import { useEffect, useState } from "react";
import { FlatList, Pressable, Text, View } from "react-native";
import SearchBox from "../components/SearchBox";
import { listCountries, type Country } from "../lib/api";
import { C } from "../lib/theme";

export default function HomeScreen() {
  const [countries, setCountries] = useState<Country[]>([]);
  const [error, setError] = useState(false);
  useEffect(() => {
    listCountries().then(setCountries).catch(() => setError(true));
  }, []);
  const total = countries.reduce((n, c) => n + c.politicians, 0);

  return (
    <FlatList
      data={countries}
      keyExtractor={(c) => c.iso2}
      contentContainerStyle={{ padding: 16, gap: 10 }}
      keyboardShouldPersistTaps="handled"
      ListHeaderComponent={
        <View style={{ gap: 14, paddingBottom: 18, marginBottom: 6, borderBottomWidth: 2, borderColor: C.ink }}>
          <Text style={{ fontSize: 42, fontWeight: "900", lineHeight: 42, color: C.ink, letterSpacing: -1 }}>
            Where the world's politicians stand.
          </Text>
          {total > 0 && (
            <Text style={{ fontSize: 16, lineHeight: 23, color: C.body }}>
              {total.toLocaleString()} politicians in {countries.length} countries on one compass.
            </Text>
          )}
          <SearchBox onPick={(p) => router.push(`/politician/${p.id}`)} />
          <Pressable onPress={() => router.push("/compare")} accessibilityRole="button" style={{ minHeight: 44, justifyContent: "center" }}>
            <Text style={{ color: C.accent, fontWeight: "700", fontSize: 16 }}>Compare two politicians →</Text>
          </Pressable>
          {error && <Text style={{ color: "#A23434" }}>Couldn't reach Polimap. Check your connection.</Text>}
        </View>
      }
      renderItem={({ item: c }) => (
        <Pressable
          onPress={() => router.push(`/country/${c.iso2}`)}
          accessibilityRole="button"
          style={{ backgroundColor: C.white, borderTopWidth: 4, borderColor: C.ink, padding: 16, gap: 4 }}
        >
          <View style={{ flexDirection: "row", justifyContent: "space-between" }}>
            <Text style={{ fontSize: 20, fontWeight: "800", color: C.ink }}>{c.name}</Text>
            <Text style={{ color: C.muted, fontSize: 12 }}>{c.iso2}</Text>
          </View>
          <Text style={{ color: C.body }}>
            {c.politicians.toLocaleString()} politicians{c.votes_since ? ` · votes since ${c.votes_since.slice(0, 4)}` : ""}
          </Text>
        </Pressable>
      )}
    />
  );
}
