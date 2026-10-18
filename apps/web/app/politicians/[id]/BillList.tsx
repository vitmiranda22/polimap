"use client";

import { useState } from "react";
import { BILL_PAGE_SIZE, getPoliticianBills, type BillListKind, type BillOut } from "@/lib/api";
import { useT } from "../../components/I18n";

/** Bills (sponsored, enacted, or signed as president), 50 at a time. */
export default function BillList({ personId, kind, initial }: { personId: string; kind: BillListKind; initial: BillOut[] }) {
  const t = useT();
  const [bills, setBills] = useState(initial);
  const [more, setMore] = useState(initial.length === BILL_PAGE_SIZE);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadMore = async () => {
    setLoading(true);
    setError(null);
    try {
      const page = await getPoliticianBills(personId, kind, bills.length);
      setBills((b) => [...b, ...page]);
      setMore(page.length === BILL_PAGE_SIZE);
    } catch {
      setError(t("error.load"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col gap-3">
      <ol className="flex flex-col">
        {bills.map((b) => (
          <li key={b.id} className="flex gap-5 border-b border-hairline py-3.5">
            <span className="w-24 flex-none font-mono text-sm text-muted">{b.enacted_date ?? b.introduced_date ?? ""}</span>
            <div className="flex min-w-0 flex-col">
              {b.url ? (
                <a href={b.url} target="_blank" rel="noreferrer" className="font-semibold text-ink hover:underline">
                  {b.title}
                </a>
              ) : (
                <span className="font-semibold">{b.title}</span>
              )}
              <span className="text-[13px] text-muted">
                {[b.bill_number, b.policy_area, b.law_number && `Public Law ${b.law_number}`].filter(Boolean).join(" · ")}
              </span>
              {!b.enacted_date && b.status && <span className="text-[13px] text-muted">Latest: {b.status}</span>}
            </div>
          </li>
        ))}
      </ol>
      {error && <p className="text-[#A23434]">{error}</p>}
      {more && (
        <button onClick={loadMore} disabled={loading} className="self-start rounded-xl border border-line bg-white px-5 py-2.5 hover:border-accent disabled:opacity-50">
          {loading ? t("list.loading") : t("list.loadMore")}
        </button>
      )}
    </div>
  );
}
