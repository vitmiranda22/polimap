/** Shared pieces of the share images (opengraph-image.tsx files): the font and the compass. */

/** Archivo from Google Fonts as TTF (the image renderer can't read woff2). */
export async function archivo(weight: number): Promise<ArrayBuffer | null> {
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

export async function ogFonts() {
  const [bold, regular] = await Promise.all([archivo(900), archivo(500)]);
  return [
    ...(bold ? [{ name: "Archivo", data: bold, weight: 900 as const, style: "normal" as const }] : []),
    ...(regular ? [{ name: "Archivo", data: regular, weight: 500 as const, style: "normal" as const }] : []),
  ];
}

export const OG_SIZE = { width: 1200, height: 630 };

/** The standard compass with its four tints and labels; dots at (x, y) in -1..1, optionally labelled. */
export function OgCompass({ box, dots }: { box: number; dots: { x: number; y: number; label?: string }[] }) {
  const half = box / 2 - 2;
  const placed: { left: number; top: number; w: number }[] = [];
  return (
    <div style={{ width: box, height: box, position: "relative", display: "flex", flexWrap: "wrap", border: "2px solid #D9D2C4", alignSelf: "center" }}>
      <div style={{ width: half, height: half, background: "#F3E6E3" }} />
      <div style={{ width: half, height: half, background: "#E4E9F3" }} />
      <div style={{ width: half, height: half, background: "#E3F0E9" }} />
      <div style={{ width: half, height: half, background: "#F4EFDD" }} />
      <div style={{ position: "absolute", left: half, top: 0, width: 3, height: box - 4, background: "#14161B" }} />
      <div style={{ position: "absolute", top: half, left: 0, height: 3, width: box - 4, background: "#14161B" }} />
      <div style={{ position: "absolute", top: 10, left: 0, width: box - 4, display: "flex", justifyContent: "center", fontSize: 16 }}>
        <span style={{ background: "#FFFFFF", padding: "2px 8px" }}>More authoritarian</span>
      </div>
      <div style={{ position: "absolute", bottom: 10, left: 0, width: box - 4, display: "flex", justifyContent: "center", fontSize: 16 }}>
        <span style={{ background: "#FFFFFF", padding: "2px 8px" }}>More libertarian</span>
      </div>
      <div style={{ position: "absolute", top: half + 10, left: 10, fontSize: 16 }}>Liberal left</div>
      <div style={{ position: "absolute", top: half + 10, right: 10, fontSize: 16 }}>Conservative right</div>
      {dots.map((d, i) => {
        const left = ((Math.max(-1, Math.min(1, d.x)) + 1) / 2) * (box - 4);
        let top = ((1 - Math.max(-1, Math.min(1, d.y))) / 2) * (box - 4);
        const dotTop = top;
        if (d.label) {  // label just above its dot; one that would cover an earlier one takes the nearest clear spot
          const w = d.label.length * 5.5 + 12;
          top -= 26;
          const y0 = top;
          for (let k = 1; placed.some((q) => Math.abs(q.left - left) < q.w + w && Math.abs(q.top - top) < 28) && k < 30; k++) {
            top = y0 + (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 28;  // nearest clear spot, below or above
          }
          placed.push({ left, top, w });
        }
        return d.label ? (
          <div key={i} style={{ position: "absolute", left: 0, top: 0, width: box - 4, height: box - 4, display: "flex" }}>
            {Math.abs(top - (dotTop - 26)) > 2 && (
              <div style={{ position: "absolute", left: left - 1, top: Math.min(top, dotTop), width: 2, height: Math.abs(dotTop - top), background: "#0E6A5A" }} />
            )}
            <div style={{ position: "absolute", left: left - 7, top: dotTop - 7, width: 14, height: 14, borderRadius: 14, background: "#0E6A5A", border: "3px solid #FFFFFF" }} />
            <div style={{ position: "absolute", left: left - 80, top: top - 14, width: 160, display: "flex", justifyContent: "center" }}>
              <span style={{ background: "#FFFFFF", border: "2px solid #0E6A5A", borderRadius: 20, padding: "1px 8px", fontSize: 16, fontWeight: 900 }}>{d.label}</span>
            </div>
          </div>
        ) : (
          <div key={i} style={{ position: "absolute", left: left - 20, top: top - 20, width: 40, height: 40, borderRadius: 40, background: "#0E6A5A", border: "6px solid #FFFFFF" }} />
        );
      })}
    </div>
  );
}
