"use client";

import { useEffect, useState } from "react";
import type { Compass as CompassData, HistoryPoint } from "@/lib/api";
import Compass from "./Compass";
import { signed } from "@/lib/format";
import { useT } from "../../components/I18n";

/** The profile compass with a time slider under it: each stop is a year of
 *  their record, the right end is today. The two scores follow the slider. */
export default function CompassTimeline({ data, history, name }: { data: CompassData; history: HistoryPoint[]; name: string }) {
  const t = useT();
  const [i, setI] = useState(history.length); // the last stop is "now"
  const [playing, setPlaying] = useState(false);
  const now = i >= history.length;
  const shown: CompassData = now ? data : { ...data, x: history[i].x, y: history[i].y, label_x: null, label_y: null };

  useEffect(() => {
    if (!playing) return;
    if (i >= history.length) {
      setPlaying(false);
      return;
    }
    const t = setTimeout(() => setI((n) => n + 1), 450);
    return () => clearTimeout(t);
  }, [playing, i, history.length]);

  return (
    <div className="flex max-w-[620px] flex-col gap-5">
      <Compass data={shown} name={name} />
      {now && data.label_party && (
        <div className="flex flex-wrap gap-5 text-sm">
          <span className="flex items-center gap-2"><span className="h-3.5 w-3.5 rounded-full bg-accent" />{t("profile.ownVotes")}</span>
          <span className="flex items-center gap-2"><span className="h-3.5 w-3.5 rounded-full border-[3px] border-accent bg-white" />{t("profile.partyLabel", { party: data.label_party })}</span>
        </div>
      )}
      {history.length > 1 && (
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => {
              if (now) setI(0);
              setPlaying((p) => !p);
            }}
            aria-label={playing ? t("chart.pause") : t("profile.playCareer")}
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
              max={history.length}
              value={i}
              onChange={(e) => {
                setPlaying(false);
                setI(Number(e.target.value));
              }}
              aria-label={t("chart.year")}
              aria-valuetext={now ? t("chart.today") : String(history[i].year)}
              className="w-full accent-[#0E6A5A]"
            />
            <div className="flex justify-between font-mono text-[11px] text-[#6A6458]">
              <span>{history[0].year}</span>
              <span>{t("chart.today")}</span>
            </div>
          </div>
          <span className="w-20 flex-none text-right font-display text-[28px] font-black tabular-nums">{now ? t("chart.now") : history[i].year}</span>
        </div>
      )}
      <dl className="grid gap-6 sm:grid-cols-2">
        {[
          { label: t("profile.lr"), value: shown.x },
          { label: t("profile.la"), value: shown.y },
        ].map((s) => (
          <div key={s.label} className="flex flex-col gap-1 border-t-2 border-ink pt-3">
            <dt className="font-mono text-xs uppercase tracking-[0.08em] text-[#6A6458]">{s.label}</dt>
            <dd className="font-display text-[44px] font-black leading-none">{s.value !== null ? signed(s.value) : "—"}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
