import { ImageResponse } from "next/og";
import { getInsights, listCountries } from "@/lib/api";
import { placeName } from "@/lib/i18n";
import { OgCompass, OG_SIZE, ogFonts } from "@/lib/og";

export const size = OG_SIZE;
export const contentType = "image/png";
export const alt = "Where the world's politicians stand, on one political compass";
export const revalidate = 86400;

/** The picture shown when the site is shared: the headline, the totals and the largest countries on the compass. */
export default async function Image() {
  const [insights, countries, fonts] = await Promise.all([getInsights(), listCountries().catch(() => []), ogFonts()]);
  const people = countries.reduce((n, c) => n + c.politicians, 0);
  const box = 470;
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", background: "#F6F3EE", color: "#14161B", padding: 64, gap: 56, fontFamily: "Archivo" }}>
        <div style={{ flex: 1, display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
          <div style={{ fontSize: 84, fontWeight: 900, lineHeight: 0.95 }}>Where the world&apos;s politicians stand.</div>
          <div style={{ display: "flex", gap: 40 }}>
            {[
              [people.toLocaleString("en-US"), "politicians"],
              [String(countries.length), "countries"],
            ].map(([n, label]) => (
              <div key={label} style={{ display: "flex", flexDirection: "column", borderTop: "4px solid #14161B", paddingTop: 10 }}>
                <div style={{ fontSize: 56, fontWeight: 900 }}>{n}</div>
                <div style={{ fontSize: 18, textTransform: "uppercase", color: "#6A6458" }}>{label}</div>
              </div>
            ))}
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            <div style={{ fontSize: 18, color: "#6A6458" }}>Each country&apos;s average politician, zoomed to ±0.5</div>
            <div style={{ fontSize: 26, fontWeight: 800 }}>Polimap</div>
          </div>
        </div>
        <OgCompass box={box} dots={insights.countries.slice(0, 9).map((c) => ({ x: c.x * 2, y: c.y * 2, label: placeName("en", c.label) }))} />
      </div>
    ),
    { ...size, fonts },
  );
}
