"use client";

import Link from "next/link";
import { useState } from "react";
import { coverageLabel, type Country } from "@/lib/api";
import type { Key } from "@/lib/i18n";
import { useNum, useT } from "./I18n";

const CONTINENTS = ["Africa", "Americas", "Asia", "Europe", "Oceania"];

/** Every country as a card; continent buttons and a name/ISO box narrow it down. */
export default function CountryGrid({ countries }: { countries: Country[] }) {
  const t = useT();
  const num = useNum();
  const [filter, setFilter] = useState("");
  const [continent, setContinent] = useState<string | null>(null);
  const f = filter.trim().toLowerCase();
  const shown = countries.filter(
    (c) => (!continent || c.continent === continent) && (!f || c.name.toLowerCase().includes(f) || c.iso2.toLowerCase() === f),
  );

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div role="group" aria-label="Continent" className="flex flex-wrap gap-2">
          {[null, ...CONTINENTS].map((c) => (
            <button
              key={c ?? "all"}
              type="button"
              aria-pressed={continent === c}
              onClick={() => setContinent(c)}
              className={`min-h-11 border-2 border-ink px-4 font-semibold ${continent === c ? "bg-ink text-white" : "bg-transparent text-ink hover:bg-white"}`}
            >
              {c ? t(`cont.${c}` as Key) : t("grid.all")}
            </button>
          ))}
        </div>
        <div className="flex flex-col gap-1.5">
          <label htmlFor="country-filter" className="font-mono text-xs uppercase tracking-[0.08em] text-[#6A6458]">
            {t("grid.filter")}
          </label>
          <input
            id="country-filter"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder={t("grid.filterPlaceholder")}
            className="h-11 w-72 max-w-full border border-[#B9B1A2] bg-white px-3"
          />
        </div>
      </div>

      <ul className="grid grid-cols-[repeat(auto-fill,minmax(250px,1fr))] gap-4">
        {shown.map((c) => {
          const coverage = coverageLabel(c);
          return (
            <li key={c.iso2}>
              <Link
                href={`/countries/${c.iso2}`}
                className="flex h-full flex-col gap-3 border-t-4 border-ink bg-white p-5 hover:bg-[#FBFAF7]"
              >
                <span className="flex items-baseline justify-between gap-2">
                  <span className="font-display text-[22px] font-extrabold leading-tight">{c.name}</span>
                  <span className="font-mono text-xs text-[#6A6458]">{c.iso2}</span>
                </span>
                <span className="flex items-baseline gap-2">
                  <span className="font-mono text-[22px]">{num(c.politicians)}</span>
                  <span className="text-sm text-[#6A6458]">{t("grid.politicians")}</span>
                </span>
                {coverage && <span className="font-mono text-xs uppercase tracking-[0.08em] text-accent">{t("grid.votes")} · {t("coverage.since", { year: coverage })}</span>}
              </Link>
            </li>
          );
        })}
      </ul>
      {shown.length === 0 && <p className="text-[#6A6458]">{t("grid.none")}</p>}
    </div>
  );
}
