import { useEffect, useState } from "react";
import { ActivityIndicator, Image, Linking, Pressable, Text, TextInput, View } from "react-native";
import { SITE_URL, searchPoliticians, type PoliticianSummary } from "../lib/api";
import { C } from "../lib/theme";

/** Name box with suggestions as you type; `onPick` gets the chosen politician. */
export default function SearchBox({
  onPick,
  placeholder = "Search by name",
}: {
  onPick: (p: PoliticianSummary) => void;
  placeholder?: string;
}) {
  const [q, setQ] = useState("");
  const [items, setItems] = useState<PoliticianSummary[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const query = q.trim();
    if (query.length < 2) {
      setItems([]);
      return;
    }
    let cancelled = false;
    setLoading(true);
    const timer = setTimeout(() => {
      searchPoliticians(query)
        .then((r) => !cancelled && setItems(r))
        .catch(() => !cancelled && setItems([]))
        .finally(() => !cancelled && setLoading(false));
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [q]);

  return (
    <View style={{ gap: 6 }}>
      <TextInput
        value={q}
        onChangeText={setQ}
        placeholder={placeholder}
        placeholderTextColor={C.muted}
        accessibilityLabel={placeholder}
        autoCorrect={false}
        returnKeyType="search"
        onSubmitEditing={() => {
          // submitting a name nobody matches opens the site's suggest form
          if (!loading && q.trim().length >= 2 && items.length === 0) Linking.openURL(`${SITE_URL}/suggest?name=${encodeURIComponent(q.trim())}`);
        }}
        style={{ minHeight: 48, borderWidth: 2, borderColor: C.ink, backgroundColor: C.white, paddingHorizontal: 14, fontSize: 17, color: C.ink }}
      />
      {loading && <ActivityIndicator color={C.accent} />}
      {!loading && q.trim().length >= 2 && items.length === 0 && (
        <Text style={{ color: C.muted, fontSize: 15 }}>
          No politician matches.{" "}
          <Text
            accessibilityRole="link"
            onPress={() => Linking.openURL(`${SITE_URL}/suggest?name=${encodeURIComponent(q.trim())}`)}
            style={{ color: C.accent, textDecorationLine: "underline" }}
          >
            Missing someone? Suggest them
          </Text>
        </Text>
      )}
      {items.map((p) => (
        <Pressable
          key={p.id}
          onPress={() => {
            setQ("");
            setItems([]);
            onPick(p);
          }}
          accessibilityRole="button"
          style={{ flexDirection: "row", gap: 12, alignItems: "center", paddingVertical: 8, borderBottomWidth: 1, borderColor: C.rule, minHeight: 48 }}
        >
          <Image source={p.photo_url ? { uri: p.photo_url } : undefined} style={{ width: 36, height: 44, backgroundColor: "#DDD5C7" }} />
          <View style={{ flex: 1 }}>
            <Text style={{ fontWeight: "700", fontSize: 16, color: C.ink }}>{p.full_name}</Text>
            <Text numberOfLines={1} style={{ color: C.muted, fontSize: 13 }}>
              {[p.chamber, p.party_name, p.country_name].filter(Boolean).join(" · ")}
            </Text>
          </View>
        </Pressable>
      ))}
    </View>
  );
}
