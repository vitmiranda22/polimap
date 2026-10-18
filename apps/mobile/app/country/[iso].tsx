import { router, Stack, useLocalSearchParams } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, FlatList, Image, Pressable, Text, View } from "react-native";
import { listPoliticians, type PoliticianSummary } from "../../lib/api";
import { C } from "../../lib/theme";

/** Everyone in a country, A–Z, loading more as you scroll. */
export default function CountryScreen() {
  const { iso } = useLocalSearchParams<{ iso: string }>();
  const [items, setItems] = useState<PoliticianSummary[]>([]);
  const [cursor, setCursor] = useState<string | null | undefined>(undefined); // null: no more pages
  const [loading, setLoading] = useState(false);

  const more = useCallback(() => {
    if (loading || cursor === null) return;
    setLoading(true);
    listPoliticians(iso, cursor)
      .then((page) => {
        setItems((prev) => [...prev, ...page.items]);
        setCursor(page.next_cursor);
      })
      .finally(() => setLoading(false));
  }, [iso, cursor, loading]);

  useEffect(() => {
    more(); // first page; later pages come from scrolling
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [iso]);

  return (
    <>
      <Stack.Screen options={{ title: items[0]?.country_name ?? iso }} />
      <FlatList
        data={items}
        keyExtractor={(p) => p.id}
        onEndReached={more}
        onEndReachedThreshold={0.5}
        contentContainerStyle={{ padding: 16 }}
        ListFooterComponent={loading ? <ActivityIndicator color={C.accent} style={{ margin: 16 }} /> : null}
        renderItem={({ item: p }) => (
          <Pressable
            onPress={() => router.push(`/politician/${p.id}`)}
            accessibilityRole="button"
            style={{ flexDirection: "row", gap: 12, alignItems: "center", paddingVertical: 10, borderBottomWidth: 1, borderColor: C.rule, minHeight: 56 }}
          >
            <Image source={p.photo_url ? { uri: p.photo_url } : undefined} style={{ width: 40, height: 48, backgroundColor: "#DDD5C7" }} />
            <View style={{ flex: 1 }}>
              <Text style={{ fontWeight: "700", fontSize: 16, color: C.ink }}>{p.full_name}</Text>
              <Text numberOfLines={1} style={{ color: C.muted, fontSize: 13 }}>
                {[p.chamber, p.party_name].filter(Boolean).join(" · ") || "No office on record"}
              </Text>
            </View>
          </Pressable>
        )}
      />
    </>
  );
}
