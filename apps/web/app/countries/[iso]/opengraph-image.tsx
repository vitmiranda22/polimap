import { ImageResponse } from "next/og";
import { coverageLabel, getInsights, listCountries } from "@/lib/api";
import { OgCompass, OG_SIZE, ogFonts } from "@/lib/og";

export const size = OG_SIZE;
export const contentType = "image/png";
export const alt = "Where this country's politicians stand on the political compass";
export const revalidate = 86400;

/** The picture shown when a country page is shared: its name, how many politicians, and where its average one stands. */
export default async function Image({ params }: { params: Promise<{ iso: string }> }) {
  const { iso } = await params;
  const [countries, insights, fonts] = await Promise.all([listCountries().catch(() => []), getInsights(), ogFonts()]);
  const country = countries.find((c) => c.iso2 === iso.toUpperCase());
  // the latest year that has this country: its average politician seated in parliament
  const latest = Object.keys(insights.countriesYears).sort().reverse()
    .map((y) => insights.countriesYears[y].find((p) => p.label === country?.iso2)).find(Boolean)
    ?? insights.countries.find((p) => p.label === country?.iso2);
  const coverage = country ? coverageLabel(country) : null;
  const box = 470;
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", background: "#F6F3EE", color: "#14161B", padding: 64, gap: 56, fontFamily: "Archivo" }}>
        <div style={{ flex: 1, display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
          <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
            <div style={{ fontSize: 22, letterSpacing: 2, textTransform: "uppercase", color: "#6A6458" }}>Politicians of</div>
            <div style={{ fontSize: (country?.name.length ?? 0) > 16 ? 72 : 96, fontWeight: 900, lineHeight: 0.95 }}>{country?.name ?? "Polimap"}</div>
          </div>
          <div style={{ display: "flex", flexDirection: "column", borderTop: "4px solid #14161B", paddingTop: 10 }}>
            <div style={{ fontSize: 56, fontWeight: 900 }}>{(country?.politicians ?? 0).toLocaleString("en-US")}</div>
            <div style={{ fontSize: 18, textTransform: "uppercase", color: "#6A6458" }}>
              {`politicians${coverage ? ` · votes since ${coverage}` : ""}` /* one text child: the renderer needs flex for several */}
            </div>
          </div>
          <div style={{ fontSize: 26, fontWeight: 800 }}>Polimap</div>
        </div>
        <OgCompass box={box} dots={latest ? [{ x: latest.x, y: latest.y }] : []} />
      </div>
    ),
    { ...size, fonts },
  );
}
