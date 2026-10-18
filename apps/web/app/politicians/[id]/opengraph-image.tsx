import { ImageResponse } from "next/og";
import { getPolitician, getPoliticianCompass } from "@/lib/api";

export const size = { width: 1200, height: 630 };
export const contentType = "image/png";
export const alt = "Where this politician stands on the political compass";

/** Archivo from Google Fonts as TTF (the image renderer can't read woff2). */
async function archivo(weight: number): Promise<ArrayBuffer | null> {
  try {
    const css = await (await fetch(`https://fonts.googleapis.com/css2?family=Archivo:wght@${weight}`, {
      headers: { "User-Agent": "Mozilla/4.0" }, // an old browser gets TTF links
    })).text();
    const url = css.match(/src: url\((.+?)\) format\('(?:truetype|opentype)'\)/)?.[1];
    return url ? await (await fetch(url)).arrayBuffer() : null;
  } catch {
    return null; // fall back to the default font rather than fail the image
  }
}

const signed = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)}`;

/** The picture shown when a profile is shared: name, role, the two scores and their compass. */
export default async function Image({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const [p, c, bold, regular] = await Promise.all([
    getPolitician(id).catch(() => null), getPoliticianCompass(id).catch(() => null), archivo(900), archivo(500),
  ]);
  const name = p?.full_name ?? "Polimap";
  const role = p ? [p.chamber, p.party_name, p.country_name].filter(Boolean).join(" · ") : "";
  const x = c?.x ?? null;
  const y = c?.y ?? null;
  const box = 470;
  const dot = x !== null && y !== null ? { left: ((x + 1) / 2) * box, top: ((1 - y) / 2) * box } : null;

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
        <div style={{ width: box, height: box, position: "relative", display: "flex", flexWrap: "wrap", border: "2px solid #D9D2C4", alignSelf: "center" }}>
          <div style={{ width: box / 2 - 2, height: box / 2 - 2, background: "#F3E6E3" }} />
          <div style={{ width: box / 2 - 2, height: box / 2 - 2, background: "#E4E9F3" }} />
          <div style={{ width: box / 2 - 2, height: box / 2 - 2, background: "#E3F0E9" }} />
          <div style={{ width: box / 2 - 2, height: box / 2 - 2, background: "#F4EFDD" }} />
          <div style={{ position: "absolute", left: box / 2 - 2, top: 0, width: 3, height: box - 4, background: "#14161B" }} />
          <div style={{ position: "absolute", top: box / 2 - 2, left: 0, height: 3, width: box - 4, background: "#14161B" }} />
          <div style={{ position: "absolute", top: 10, left: 0, width: box - 4, display: "flex", justifyContent: "center", fontSize: 16 }}><span style={{ background: "#FFFFFF", padding: "2px 8px" }}>More authoritarian</span></div>
          <div style={{ position: "absolute", bottom: 10, left: 0, width: box - 4, display: "flex", justifyContent: "center", fontSize: 16 }}><span style={{ background: "#FFFFFF", padding: "2px 8px" }}>More libertarian</span></div>
          <div style={{ position: "absolute", top: box / 2 + 8, left: 10, fontSize: 16 }}>Liberal left</div>
          <div style={{ position: "absolute", top: box / 2 + 8, right: 10, fontSize: 16 }}>Conservative right</div>
          {dot && (
            <div style={{ position: "absolute", left: dot.left - 20, top: dot.top - 20, width: 40, height: 40, borderRadius: 40, background: "#0E6A5A", border: "6px solid #FFFFFF" }} />
          )}
        </div>
      </div>
    ),
    {
      ...size,
      fonts: [
        ...(bold ? [{ name: "Archivo", data: bold, weight: 900 as const, style: "normal" as const }] : []),
        ...(regular ? [{ name: "Archivo", data: regular, weight: 500 as const, style: "normal" as const }] : []),
      ],
    },
  );
}
