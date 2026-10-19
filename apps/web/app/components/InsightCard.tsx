"use client";

import { useEffect, useState } from "react";
import type { InsightPair, InsightPoint } from "@/lib/api";
import { placeName } from "@/lib/i18n";
import { useLang, useT } from "./I18n";

const fmt = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)}`;

/** Zoom so the furthest point (in any year) sits comfortably inside: national
 *  averages cluster near the centre and would otherwise overlap. */
function zoomFor(values: number[]): number {
  const far = Math.max(0.2, ...values.map(Math.abs));
  return Math.min(1, Math.ceil((far * 1.25) / 0.25) * 0.25);
}

const flat = (pts: InsightPoint[], prs: InsightPair[]) => [...pts.flatMap((p) => [p.x, p.y]), ...prs.flatMap((p) => [p.a.x, p.a.y, p.b.x, p.b.y])];

/** One home page chart: a question, the standard compass and a line on how to
 *  read it. Points are labelled chips; pairs are two linked dots (filled =
 *  first, hollow = second). With a year series, a timeline under the compass
 *  moves through history; its right end is today's full picture. */
export default function InsightCard({
  kicker,
  title,
  note,
  points = [],
  pairs = [],
  pairNames,
  pointYears,
  pairYears,
}: {
  kicker: string;
  title: string;
  note: string;
  points?: InsightPoint[];
  pairs?: InsightPair[];
  pairNames?: [string, string];
  pointYears?: Record<string, InsightPoint[]>;
  pairYears?: Record<string, InsightPair[]>;
}) {
  const t = useT();
  const lang = useLang();
  const full = (label: string) => placeName(lang, label);
  const years = Object.keys(pointYears ?? pairYears ?? {}).sort();
  const stops = [...years, "now"];
  const [i, setI] = useState(stops.length - 1);
  const [playing, setPlaying] = useState(false);
  const [focus, setFocus] = useState<string | null>(null); // a clicked label: show only that one
  const stop = stops[i];
  const only = <T extends { label: string }>(rows: T[]) => (focus ? rows.filter((r) => r.label === focus) : rows);
  const shownPoints = only(stop === "now" || !pointYears ? points : pointYears[stop] ?? []);
  const shownPairs = only(stop === "now" || !pairYears ? pairs : pairYears[stop] ?? []);
  const pick = (label: string) => setFocus((f) => (f === label ? null : label));
  const chip = "rounded-full border-2 border-accent bg-white px-2 py-0.5 text-[11px] font-bold hover:bg-accent-soft focus-visible:z-10";

  useEffect(() => {
    if (!playing) return;
    if (i >= stops.length - 1) {
      setPlaying(false);
      return;
    }
    const t = setTimeout(() => setI((n) => n + 1), 350);
    return () => clearTimeout(t);
  }, [playing, i, stops.length]);

  const r = zoomFor([
    ...flat(points, pairs),
    ...Object.values(pointYears ?? {}).flatMap((p) => flat(p, [])),
    ...Object.values(pairYears ?? {}).flatMap((p) => flat([], p)),
  ]);
  const pctX = (x: number) => ((x + r) / (2 * r)) * 100;
  const pctY = (y: number) => ((r - y) / (2 * r)) * 100;
  const clamp = (v: number) => `${Math.min(96, Math.max(4, v))}%`;
  // Labels go just above their dot; one that would cover an earlier label takes the nearest clear spot
  // above, below, left or right of the dot (half widths in % from the name's length), with a line back to it.
  const placed: { x: number; y: number; w: number }[] = [];
  const settle = (label: string, dx0: number, dy0: number) => {
    const w = full(label).length * 0.75 + 2.5;
    const free = (x: number, y: number) =>
      x - w >= 0 && x + w <= 100 && y >= 4 && y <= 96 && !placed.some((q) => Math.abs(q.x - x) < q.w + w && Math.abs(q.y - y) < 4.5);
    const spots: [number, number][] = [];
    for (let k = 0; k < 20; k++) for (const dy of [-4 - 4.5 * k, -4 + 4.5 * k]) for (const dx of [0, w + 1.5, -(w + 1.5)]) spots.push([dx, dy]);
    spots.sort((a, b) => Math.hypot(a[0], a[1] + 4) - Math.hypot(b[0], b[1] + 4));
    const [dx, dy] = spots.find(([dx, dy]) => free(dx0 + dx, dy0 + dy)) ?? [0, -4];
    placed.push({ x: dx0 + dx, y: dy0 + dy, w });
    return { x: dx0 + dx, y: dy0 + dy, moved: dx !== 0 || dy !== -4 };
  };
  // each point is a dot at its true place with its label
  const chips = shownPoints.map((p) => {
    const dot = { x: pctX(p.x), y: pctY(p.y) };
    const at = settle(p.label, dot.x, dot.y);
    return { ...p, left: clamp(at.x), top: clamp(at.y), at, dot };
  });
  // pair labels belong to their filled dot
  const pairChips = shownPairs.map((p) => {
    const dot = { x: pctX(p.a.x), y: pctY(p.a.y) };
    const at = settle(p.label, dot.x, dot.y);
    return { ...p, left: clamp(at.x), top: clamp(at.y), at, dot };
  });
  const move = "transition-[left,top] duration-300 ease-out";

  return (
    <section className="flex flex-col gap-3.5 border-t-2 border-ink pt-4">
      <div className="font-mono text-xs uppercase tracking-[0.08em] text-[#6A6458]">{kicker}</div>
      <h2 className="font-display text-[26px] font-extrabold leading-tight">{title}</h2>
      <div className="flex min-h-8 items-center justify-between gap-3 text-sm">
        <span className="text-[#6A6458]" suppressHydrationWarning>{focus ? t("chart.showing", { label: full(focus) }) : t("chart.clickHint")}</span>
        {focus && (
          <button type="button" onClick={() => setFocus(null)} className="flex-none border-2 border-ink bg-white px-3 py-0.5 font-semibold hover:bg-[#FBFAF7]">
            {t("chart.showAll")}
          </button>
        )}
      </div>
      <div
        role="group"
        aria-label={`${title}, ${stop === "now" ? t("chart.today") : stop}: ${[
          ...shownPoints.map((p) => `${full(p.label)} ${fmt(p.x)}, ${fmt(p.y)}`),
          ...shownPairs.map((p) => `${full(p.label)}: ${pairNames?.[0]} ${fmt(p.a.x)}, ${fmt(p.a.y)}; ${pairNames?.[1]} ${fmt(p.b.x)}, ${fmt(p.b.y)}`),
        ].join("; ")}`}
        className="relative aspect-square w-full border border-[#D9D2C4] bg-white"
      >
        <div aria-hidden className="absolute inset-0 grid grid-cols-2 grid-rows-2">
          <div className="bg-[#F3E6E3]" />
          <div className="bg-[#E4E9F3]" />
          <div className="bg-[#E3F0E9]" />
          <div className="bg-[#F4EFDD]" />
        </div>
        <div aria-hidden className="absolute inset-y-0 left-1/2 w-0.5 -translate-x-1/2 bg-ink" />
        <div aria-hidden className="absolute inset-x-0 top-1/2 h-0.5 -translate-y-1/2 bg-ink" />
        <span className="absolute left-1/2 top-2.5 -translate-x-1/2 whitespace-nowrap bg-white px-2 py-0.5 text-xs font-semibold">{t("compass.auth")}</span>
        <span className="absolute bottom-2.5 left-1/2 -translate-x-1/2 whitespace-nowrap bg-white px-2 py-0.5 text-xs font-semibold">{t("compass.lib")}</span>
        <span className="absolute left-2.5 top-[calc(50%+8px)] text-xs font-semibold">{t("compass.left")}</span>
        <span className="absolute right-2.5 top-[calc(50%+8px)] text-xs font-semibold">{t("compass.right")}</span>

        {shownPairs.map((p) => (
          <span key={`${p.label}-pair`} aria-hidden>
            <svg className="pointer-events-none absolute inset-0 h-full w-full" viewBox="0 0 100 100" preserveAspectRatio="none">
              <line x1={pctX(p.a.x)} y1={pctY(p.a.y)} x2={pctX(p.b.x)} y2={pctY(p.b.y)} stroke="#8B8273" strokeWidth="0.5" vectorEffect="non-scaling-stroke" />
            </svg>
            <span className={`absolute h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-accent ${move}`} style={{ left: clamp(pctX(p.a.x)), top: clamp(pctY(p.a.y)) }} />
            <span className={`absolute h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-accent bg-white ${move}`} style={{ left: clamp(pctX(p.b.x)), top: clamp(pctY(p.b.y)) }} />
          </span>
        ))}
        <svg aria-hidden className="pointer-events-none absolute inset-0 h-full w-full" viewBox="0 0 100 100" preserveAspectRatio="none">
          {[...pairChips, ...chips].filter((p) => p.at.moved).map((p) => (  // moved labels point back to their dot
            <line key={p.label} x1={p.at.x} y1={p.at.y} x2={p.dot.x} y2={p.dot.y} stroke="#0E6A5A" strokeWidth="0.75" strokeDasharray="2 2" vectorEffect="non-scaling-stroke" />
          ))}
        </svg>
        {chips.map((p) => (
          <span key={`${p.label}-dot`} aria-hidden className={`absolute h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-accent ${move}`}
            style={{ left: clamp(p.dot.x), top: clamp(p.dot.y) }} />
        ))}
        {pairChips.map((p) => (
          <button
            type="button"
            key={`${p.label}-chip`}
            onClick={() => pick(p.label)}
            aria-pressed={focus === p.label}
            suppressHydrationWarning // country names come from the runtime's list, which can differ server/browser
            aria-label={focus === p.label ? t("chart.showAll") : t("chart.only", { label: full(p.label) })}
            className={`absolute -translate-x-1/2 -translate-y-1/2 whitespace-nowrap ${chip} ${move}`}
            style={{ left: p.left, top: p.top }}
          >
            {full(p.label)}
          </button>
        ))}
        {chips.map((p) => (
          <button
            type="button"
            key={p.label}
            onClick={() => pick(p.label)}
            aria-pressed={focus === p.label}
            suppressHydrationWarning // country names come from the runtime's list, which can differ server/browser
            title={`${full(p.label)}: ${fmt(p.x)} · ${fmt(p.y)}`}
            aria-label={`${full(p.label)} ${fmt(p.x)}, ${fmt(p.y)}. ${focus === p.label ? t("chart.showAll") : t("chart.only", { label: full(p.label) })}`}
            className={`absolute -translate-x-1/2 -translate-y-1/2 whitespace-nowrap ${chip} ${move}`}
            style={{ left: p.left, top: p.top }}
          >
            {full(p.label)}
          </button>
        ))}
        {shownPoints.length === 0 && shownPairs.length === 0 && (
          <span className="absolute inset-x-0 top-[calc(50%-34px)] text-center text-sm text-[#6A6458]">{t("chart.noRecords", { year: stop })}</span>
        )}
      </div>

      {years.length > 0 && (
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => {
              if (i >= stops.length - 1) setI(0);
              setPlaying((p) => !p);
            }}
            aria-label={playing ? t("chart.pause") : t("chart.play")}
            className="flex h-11 w-11 flex-none items-center justify-center border-2 border-ink bg-white hover:bg-[#FBFAF7]"
          >
            {playing ? (
              <svg aria-hidden width="14" height="14" viewBox="0 0 14 14"><rect x="2" y="1" width="3.5" height="12" fill="currentColor" /><rect x="8.5" y="1" width="3.5" height="12" fill="currentColor" /></svg>
            ) : (
              <svg aria-hidden width="14" height="14" viewBox="0 0 14 14"><path d="M3 1 L13 7 L3 13 Z" fill="currentColor" /></svg>
            )}
          </button>
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            <input
              type="range"
              min={0}
              max={stops.length - 1}
              value={i}
              onChange={(e) => {
                setPlaying(false);
                setI(Number(e.target.value));
              }}
              aria-label={t("chart.year")}
              aria-valuetext={stop === "now" ? t("chart.today") : stop}
              className="w-full accent-[#0E6A5A]"
            />
            <div className="flex justify-between font-mono text-[11px] text-[#6A6458]">
              <span>{years[0]}</span>
              <span>{t("chart.today")}</span>
            </div>
          </div>
          <span className="w-20 flex-none text-right font-display text-[28px] font-black tabular-nums">{stop === "now" ? t("chart.now") : stop}</span>
        </div>
      )}

      {pairNames && (
        <div className="flex gap-4 text-[13px]">
          <span className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-full bg-accent" />{pairNames[0]}</span>
          <span className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-full border-2 border-accent bg-white" />{pairNames[1]}</span>
        </div>
      )}
      <p className="text-sm leading-relaxed text-[#6A6458]">
        {note}
        {r < 1 && ` ${t("chart.zoom", { r: r.toFixed(2) })}`}
      </p>
    </section>
  );
}
