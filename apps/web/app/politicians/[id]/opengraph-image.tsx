import { ImageResponse } from "next/og";
import { getPolitician, getPoliticianCompass } from "@/lib/api";
import { OgCompass, OG_SIZE, ogFonts } from "@/lib/og";

export const size = OG_SIZE;
export const contentType = "image/png";
export const alt = "Where this politician stands on the political compass";

const signed = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)}`;

/** The picture shown when a profile is shared: name, role, the two scores and their compass. */
export default async function Image({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const [p, c, fonts] = await Promise.all([
    getPolitician(id).catch(() => null), getPoliticianCompass(id).catch(() => null), ogFonts(),
  ]);
  const name = p?.full_name ?? "Polimap";
  const role = p ? [p.chamber, p.party_name, p.country_name].filter(Boolean).join(" · ") : "";
  const x = c?.x ?? null;
  const y = c?.y ?? null;
  const box = 470;

  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", background: "#F6F3EE", color: "#14161B", padding: 64, gap: 56, fontFamily: "Archivo" }}>
        <div style={{ flex: 1, display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
          <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
            <div style={{ fontSize: 22, letterSpacing: 2, textTransform: "uppercase", color: "#6A6458" }}>{role}</div>
            <div style={{ fontSize: name.length > 22 ? 64 : 84, fontWeight: 900, lineHeight: 0.95 }}>{name}</div>
          </div>
          <div style={{ display: "flex", gap: 40 }}>
            {[
              ["Left – right", x],
              ["Libertarian – authoritarian", y],
            ].map(([label, v]) => (
              <div key={label as string} style={{ display: "flex", flexDirection: "column", borderTop: "4px solid #14161B", paddingTop: 10 }}>
                <div style={{ fontSize: 18, textTransform: "uppercase", color: "#6A6458" }}>{label}</div>
                <div style={{ fontSize: 64, fontWeight: 900 }}>{typeof v === "number" ? signed(v) : "—"}</div>
              </div>
            ))}
          </div>
          <div style={{ fontSize: 26, fontWeight: 800 }}>Polimap</div>
        </div>
        <OgCompass box={box} dots={x !== null && y !== null ? [{ x, y }] : []} />
      </div>
    ),
    {
      ...size,
      fonts,
    },
  );
}
