"use client";

import Link from "next/link";
import { useState } from "react";
import { listPoliticians, type PoliticianListPage } from "@/lib/api";
import Avatar from "../../components/Avatar";
import { useT } from "../../components/I18n";

/** A country's politicians A–Z, 50 per page. */
export default function PoliticianList({ country, initial }: { country: string; initial: PoliticianListPage }) {
  const t = useT();
  const [items, setItems] = useState(initial.items);
  const [cursor, setCursor] = useState(initial.next_cursor);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadMore = async () => {
    setLoading(true);
    setError(null);
    try {
      const page = await listPoliticians(country, cursor);
      setItems((xs) => [...xs, ...page.items]);
      setCursor(page.next_cursor);
    } catch {
      setError(t("error.load"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col gap-4">
      <ul className="grid grid-cols-[repeat(auto-fill,minmax(300px,1fr))] gap-2.5">
        {items.map((p) => (
          <li key={p.id}>
            <Link href={`/politicians/${p.id}`} className="flex items-center gap-3 rounded-xl border border-line bg-white p-3 hover:border-accent">
              <Avatar src={p.photo_url} className="h-11 w-11 flex-none rounded-full" />
              <span className="flex min-w-0 flex-col">
                <span className="truncate font-semibold">{p.full_name}</span>
                <span className="truncate text-[13px] text-muted">{[p.chamber, p.party_name].filter(Boolean).join(" · ") || t("list.noOffice")}</span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
      {error && <p className="text-[#A23434]">{error}</p>}
      {cursor && (
        <button
          onClick={loadMore}
          disabled={loading}
          className="self-start rounded-xl border border-line bg-white px-5 py-2.5 hover:border-accent disabled:opacity-50"
        >
          {loading ? t("list.loading") : t("list.loadMore")}
        </button>
      )}
    </div>
  );
}
