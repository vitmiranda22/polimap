"use client";

import type { Compass as CompassData } from "@/lib/api";
import { useT } from "../../components/I18n";

// x -1..1 -> 0..100% across; y +1 (authoritarian) at the top
const left = (x: number) => `${((x + 1) / 2) * 100}%`;
const top = (y: number) => `${((1 - y) / 2) * 100}%`;

export const signed = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)}`;

/** The one political compass every politician is shown on, with the same
 *  labels in every country: left/right across, libertarian/authoritarian up.
 *  Only the politician is drawn; an unknown axis is a dashed line, not a guess. */
export default function Compass({
  data,
  name,
  other,
}: {
  data: CompassData;
  name: string;
  other?: { name: string; x: number; y: number }; // a second person, drawn in orange (compare page)
}) {
  const t = useT();
  const { x, y } = data;
  const placed = x !== null || y !== null;
  const labelLeft = (x ?? 0) > 0.4; // keep the name inside the square

  return (
    <div
      role="img"
      aria-label={
        placed
          ? `${name}: ${x !== null ? `${signed(x)} on Liberal Left to Conservative Right` : "left–right unknown"}, ${
              y !== null ? `${signed(y)} on More Libertarian to More Authoritarian` : "libertarian–authoritarian unknown"
            }`
          : `${name}: no data on record`
      }
      className="relative aspect-square w-full max-w-[620px] border border-[#D9D2C4] bg-white"
    >
      <div aria-hidden className="absolute inset-0 grid grid-cols-2 grid-rows-2">
        <div className="bg-[#F3E6E3]" />
        <div className="bg-[#E4E9F3]" />
        <div className="bg-[#E3F0E9]" />
        <div className="bg-[#F4EFDD]" />
      </div>
      <div aria-hidden className="absolute inset-y-0 left-1/2 w-0.5 -translate-x-1/2 bg-ink" />
      <div aria-hidden className="absolute inset-x-0 top-1/2 h-0.5 -translate-y-1/2 bg-ink" />
      <span className="absolute left-1/2 top-3 -translate-x-1/2 whitespace-nowrap bg-white px-2 py-0.5 text-sm font-semibold">{t("compass.auth")}</span>
      <span className="absolute bottom-3 left-1/2 -translate-x-1/2 whitespace-nowrap bg-white px-2 py-0.5 text-sm font-semibold">{t("compass.lib")}</span>
      <span className="absolute left-3 top-[calc(50%+10px)] text-sm font-semibold">{t("compass.left")}</span>
      <span className="absolute right-3 top-[calc(50%+10px)] text-sm font-semibold">{t("compass.right")}</span>

      {x !== null && y === null && (
        <div aria-hidden className="absolute inset-y-0 border-l-2 border-dashed border-accent" style={{ left: left(x) }} />
      )}
      {y !== null && x === null && (
        <div aria-hidden className="absolute inset-x-0 border-t-2 border-dashed border-accent" style={{ top: top(y) }} />
      )}
      {placed && data.label_x != null && data.label_y != null && (
        <>
          <svg aria-hidden className="pointer-events-none absolute inset-0 h-full w-full" viewBox="0 0 100 100" preserveAspectRatio="none">
            <line
              x1={((data.label_x + 1) / 2) * 100} y1={((1 - data.label_y) / 2) * 100}
              x2={(((x ?? 0) + 1) / 2) * 100} y2={((1 - (y ?? 0)) / 2) * 100}
              stroke="#0E6A5A" strokeWidth="1.5" strokeDasharray="4 4" vectorEffect="non-scaling-stroke"
            />
          </svg>
          <span
            aria-hidden
            className="absolute h-[22px] w-[22px] -translate-x-1/2 -translate-y-1/2 rounded-full border-[3px] border-accent bg-white"
            style={{ left: left(data.label_x), top: top(data.label_y) }}
          />
        </>
      )}
      {other && (
        <>
          <span
            aria-hidden
            className="absolute h-[26px] w-[26px] -translate-x-1/2 -translate-y-1/2 rounded-full border-4 border-white bg-[#C2571A] shadow-[0_0_0_2px_#C2571A] transition-[left,top] duration-300 ease-out"
            style={{ left: left(other.x), top: top(other.y) }}
          />
          <span
            className="absolute whitespace-nowrap bg-white px-2 py-0.5 font-display text-base font-extrabold text-[#9A4413] transition-[left,top] duration-300 ease-out"
            style={{ left: left(other.x), top: top(other.y), transform: `translate(${other.x > 0.4 ? "calc(-100% - 22px)" : "22px"}, 50%)` }}
          >
            {other.name}
          </span>
        </>
      )}
      {placed ? (
        <>
          <span
            aria-hidden
            className="absolute h-[26px] w-[26px] -translate-x-1/2 -translate-y-1/2 rounded-full border-4 border-white bg-accent shadow-[0_0_0_2px_#0E6A5A] transition-[left,top] duration-300 ease-out"
            style={{ left: left(x ?? 0), top: top(y ?? 0) }}
          />
          <span
            className="absolute whitespace-nowrap bg-white px-2 py-0.5 font-display text-base font-extrabold transition-[left,top] duration-300 ease-out"
            style={{
              left: left(x ?? 0),
              top: top(y ?? 0),
              transform: `translate(${labelLeft ? "calc(-100% - 22px)" : "22px"}, -50%)`,
            }}
          >
            {name}
          </span>
        </>
      ) : (
        <span className="absolute inset-x-0 top-[calc(50%-34px)] text-center text-sm text-muted">{t("compass.noData")}</span>
      )}
    </div>
  );
}
