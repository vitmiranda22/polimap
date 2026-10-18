"use client";

import { useState } from "react";
import { getPoliticianVotes, VOTE_PAGE_SIZE, type VoteCastOut } from "@/lib/api";
import { VOTE_BADGE as BADGE } from "@/lib/votes";
import { useT } from "../../components/I18n";

/** Every vote, newest first, 100 at a time. */
export default function VoteLog({ personId, initial, total }: { personId: string; initial: VoteCastOut[]; total: number }) {
  const t = useT();
  const [votes, setVotes] = useState(initial);
  const [more, setMore] = useState(initial.length === VOTE_PAGE_SIZE);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadMore = async () => {
    setLoading(true);
    setError(null);
    try {
      const page = await getPoliticianVotes(personId, votes.length);
      setVotes((v) => [...v, ...page]);
      setMore(page.length === VOTE_PAGE_SIZE);
    } catch {
      setError(t("error.load"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col gap-3">
      <ul className="rounded-xl border border-line bg-white">
        {votes.map((v) => {
          const badge = BADGE[v.option] ?? BADGE.absent;
          return (
            <li key={v.vote_event_id} className="flex items-start justify-between gap-4 border-b border-hairline px-5 py-3.5 last:border-b-0">
              <div className="min-w-0">
                <div className="font-semibold">{v.description ?? v.question ?? t("votes.untitled")}</div>
                <div className="text-[13px] text-muted">
                  {[v.bill_number, v.description ? v.question : null, v.date, v.result].filter(Boolean).join(" · ")}
                </div>
              </div>
              <span className={`shrink-0 rounded-md px-2.5 py-0.5 text-[13px] font-semibold ${badge.className}`}>{t(badge.label)}</span>
            </li>
          );
        })}
      </ul>
      <div className="flex flex-wrap items-center gap-4">
        {more && (
          <button onClick={loadMore} disabled={loading} className="rounded-xl border border-line bg-white px-5 py-2.5 hover:border-accent disabled:opacity-50">
            {loading ? t("list.loading") : t("votes.loadMore")}
          </button>
        )}
        <span className="text-sm text-muted">
          {t("votes.showing", { shown: votes.length, total })}
        </span>
      </div>
      {error && <p className="text-[#A23434]">{error}</p>}
    </div>
  );
}
