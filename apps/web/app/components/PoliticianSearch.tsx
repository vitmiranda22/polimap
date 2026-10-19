"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { searchPoliticians, type PoliticianSummary } from "@/lib/api";
import Avatar from "./Avatar";
import { useT } from "./I18n";

/** Name box with suggestions as you type (typos tolerated by the API).
 *  `country` scopes it to one country; `dark` styles the label for a dark band;
 *  `hrefTemplate` ("/compare?a=X&b={id}") changes where picking someone goes. */
export default function PoliticianSearch({
  country,
  label,
  placeholder,
  dark = false,
  hrefTemplate = "/politicians/{id}",
}: {
  country?: string;
  label: string;
  placeholder: string;
  dark?: boolean;
  hrefTemplate?: string;
}) {
  const t = useT();
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [suggestions, setSuggestions] = useState<PoliticianSummary[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [error, setError] = useState<string | null>(null);
  const [resultsFor, setResultsFor] = useState(""); // the query the current suggestions answer

  useEffect(() => {
    const q = query.trim();
    if (q.length < 2) {
      setSuggestions([]);
      return;
    }
    let cancelled = false;
    const timer = setTimeout(() => {
      searchPoliticians(q, country)
        .then((page) => {
          if (cancelled) return;
          setSuggestions(page.items);
          setResultsFor(q);
          setActive(-1);
          setOpen(true);
          setError(null);
        })
        .catch(() => {
          if (!cancelled) setError(t("error.search"));
        });
    }, 200);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [query, country]);

  const choose = (p: PoliticianSummary) => router.push(hrefTemplate.replace("{id}", p.id));

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    // Enter on a name nobody matches: straight to suggesting them (only once the search has answered for this exact text)
    if (e.key === "Enter" && suggestions.length === 0 && query.trim().length >= 2 && resultsFor === query.trim()) {
      e.preventDefault();
      router.push(`/suggest?name=${encodeURIComponent(query.trim())}`);
      return;
    }
    if (!open || suggestions.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((i) => (i + 1) % suggestions.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((i) => (i <= 0 ? suggestions.length - 1 : i - 1));
    } else if (e.key === "Enter" && active >= 0) {
      e.preventDefault();
      choose(suggestions[active]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  };

  const listId = `suggestions-${country ?? "all"}`;
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={`search-${country ?? "all"}`} className={`text-[13px] font-semibold ${dark ? "text-[#C3C8D2]" : "text-body"}`}>
        {label}
      </label>
      <div className="relative">
        <input
          id={`search-${country ?? "all"}`}
          type="text"
          role="combobox"
          aria-expanded={open && suggestions.length > 0}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={active >= 0 ? `${listId}-${active}` : undefined}
          autoComplete="off"
          placeholder={placeholder}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={onKeyDown}
          onFocus={() => setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 150)}
          className="h-[52px] w-full rounded-xl border border-line bg-white px-4 text-base text-ink placeholder:text-muted"
        />
        {open && suggestions.length > 0 && (
          <ul
            id={listId}
            role="listbox"
            className="absolute z-20 mt-1.5 w-full overflow-hidden rounded-xl border border-line bg-white p-1.5 shadow-[0_8px_24px_rgba(18,21,28,0.12)]"
          >
            {suggestions.map((p, i) => (
              <li
                key={p.id}
                id={`${listId}-${i}`}
                role="option"
                aria-selected={i === active}
                onMouseDown={() => choose(p)}
                onMouseEnter={() => setActive(i)}
                className={`flex cursor-pointer items-center gap-3 rounded-lg px-3 py-2.5 text-ink ${i === active ? "bg-accent-soft" : ""}`}
              >
                <Avatar src={p.photo_url} className="h-10 w-10 flex-none rounded-full" />
                <span className="flex min-w-0 flex-col">
                  <span className="font-semibold">{p.full_name}</span>
                  <span className="truncate text-[13px] text-muted">
                    {[p.chamber, p.party_name, p.country_name].filter(Boolean).join(" · ")}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
      {open && query.trim().length >= 2 && suggestions.length === 0 && !error && (
        <p className={`text-sm ${dark ? "text-[#C3C8D2]" : "text-muted"}`}>
          {t("search.noMatch")}.{" "}
          <a href={`/suggest?name=${encodeURIComponent(query.trim())}`} onMouseDown={(e) => e.preventDefault()}
            className={`underline ${dark ? "text-white" : "text-accent"}`}>
            {t("search.suggest")}
          </a>
        </p>
      )}
      {error && <p className={`text-sm ${dark ? "text-[#F2A7A7]" : "text-[#A23434]"}`}>{error}</p>}
    </div>
  );
}
