import Link from "next/link";
import { notFound } from "next/navigation";
import {
  getPolitician,
  getPoliticianBills,
  getPoliticianCompass,
  getPoliticianHistory,
  getPoliticianStats,
  getPoliticianTerms,
  getPoliticianVotes,
  type Term,
} from "@/lib/api";
import Avatar from "../../components/Avatar";
import SiteNav from "../../components/SiteNav";
import BillList from "./BillList";
import type { Metadata } from "next";
import CompassTimeline from "./CompassTimeline";
import { signed } from "@/lib/format";
import ReportForm from "../../components/ReportForm";
import ShareButton from "../../components/ShareButton";
import EmbedButton from "../../components/EmbedButton";
import { SITE_URL } from "@/lib/site";
import { VOTE_BADGE as BADGE } from "@/lib/votes";
import { getNum, getT } from "@/lib/i18n-server";
import VoteLog from "./VoteLog";

export const revalidate = 604800; // a week: the data changes monthly, and 750k profiles being crawled would otherwise keep the database busy

const DEM = { color: "#2A78D6", tint: "#F3F7FD", text: "#1C5CAB" };
const REP = { color: "#E34948", tint: "#FDF4F4", text: "#A23434" };
// career timeline colors, matching the strip's lanes (PT red and PL blue, as in Brazil)
const PARTY_COLORS: [RegExp, string][] = [
  [/Democratic/, DEM.color],
  [/Republican/, REP.color],
  [/^PT$/, REP.color],
  [/^PL$/, DEM.color],
];

const STALE_YEARS = 12; // an open-ended term older than this is a missing end date, not a seat held today

/** Consecutive terms in the same office merge into one line: "US House, 1987–today". */
function offices(terms: Term[], today: string): { office: string; from: string; to: string }[] {
  const out: { office: string; from: string; to: string }[] = [];
  const staleBefore = new Date().getFullYear() - STALE_YEARS;
  for (const t of terms.filter((t) => t.start_date)) {
    const to = t.end_date ? t.end_date.slice(0, 4) : Number(t.start_date!.slice(0, 4)) < staleBefore ? "?" : today;
    const last = out[out.length - 1];
    if (last && last.office === t.office) last.to = to;
    else out.push({ office: t.office, from: t.start_date!.slice(0, 4), to });
  }
  return out;
}

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id } = await params;
  const [p, compass] = await Promise.all([getPolitician(id).catch(() => null), getPoliticianCompass(id).catch(() => null)]);
  if (!p) return {};
  const where = compass && compass.x !== null && compass.y !== null
    ? ` Left–right ${signed(compass.x)}, libertarian–authoritarian ${signed(compass.y)}.`
    : "";
  const role = [p.chamber, p.party_name, p.country_name].filter(Boolean).join(" · ");
  const description = `${role ? `${role}. ` : ""}Where ${p.full_name} stands on the political compass.${where} Every vote, bill and office on record.`;
  return {
    title: `${p.full_name} — where they stand`,
    description,
    alternates: { canonical: `/politicians/${id}` },
    openGraph: { title: `${p.full_name} — where they stand`, description, type: "profile" },
  };
}

export default async function PoliticianPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;

  let politician;
  try {
    politician = await getPolitician(id);
  } catch {
    notFound();
  }

  const isPresident = politician.chamber === "US President";
  const t = await getT();
  const num = await getNum();
  const [votes, compass, history, stats, terms, sponsored, enacted, laws] = await Promise.all([
    getPoliticianVotes(id),
    getPoliticianCompass(id),
    getPoliticianHistory(id),
    getPoliticianStats(id),
    getPoliticianTerms(id),
    getPoliticianBills(id, "sponsored"),
    getPoliticianBills(id, "enacted"),
    isPresident ? getPoliticianBills(id, "laws") : Promise.resolve([]),
  ]);

  const current = terms.at(-1);
  const eyebrow = [politician.chamber, current?.district, politician.party_name, politician.country_name].filter(Boolean).join(" · ");
  const summary = [
    stats.votes_total > 0 &&
      (stats.first_vote
        ? t("profile.votesCast", { n: stats.votes_total, year: stats.first_vote.slice(0, 4) })
        : t("profile.votesCastNoYear", { n: stats.votes_total })),
    stats.party_line_pct !== null &&
      politician.party_name &&
      t("profile.votesWith", { party: politician.party_name, pct: Math.round(stats.party_line_pct) }),
    stats.bills_sponsored > 0 && t("profile.wrote", { n: stats.bills_sponsored, m: stats.bills_enacted }),
  ]
    .filter(Boolean)
    .join(" ");

  const dated = terms.filter((t) => t.start_date);
  const first = dated.length ? new Date(dated[0].start_date!).getTime() : 0;
  const span = Date.now() - first;
  const pct = (d: string | null) => (((d ? new Date(d).getTime() : Date.now()) - first) / span) * 100;
  const termColor = (t: Term) => PARTY_COLORS.find(([re]) => re.test(t.party_name ?? ""))?.[1] ?? "#0E6A5A";

  // schema.org Person, for search engines and AI assistants to read who this is and where they stand
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Person",
    name: politician.full_name,
    url: `${SITE_URL}/politicians/${politician.id}`,
    ...(politician.photo_url && { image: politician.photo_url }),
    ...(politician.birth_date && { birthDate: politician.birth_date }),
    ...(politician.chamber && { jobTitle: politician.chamber }),
    ...(politician.party_name && { memberOf: { "@type": "PoliticalParty", name: politician.party_name } }),
    ...(politician.country_name && { nationality: { "@type": "Country", name: politician.country_name } }),
    ...(politician.wikidata_qid && { sameAs: [`https://www.wikidata.org/wiki/${politician.wikidata_qid}`] }),
    description: [
      eyebrow,
      compass.x !== null && compass.y !== null && `Political compass: left–right ${signed(compass.x)}, libertarian–authoritarian ${signed(compass.y)} (−1 to +1).`,
      summary,
    ].filter(Boolean).join(" "),
  };

  return (
    <div className="bg-[#F6F3EE]">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, "\\u003c") /* no "</script>" in the data can close the tag early */ }} />
      <header className="mx-auto max-w-[1160px] px-6">
        <SiteNav />
        <div className="grid items-end gap-10 border-b-2 border-ink pb-10 pt-4 md:grid-cols-[auto_minmax(0,1fr)]">
          <Avatar
            src={politician.photo_url}
            alt={politician.full_name}
            className="aspect-[5/6] w-[260px] max-w-full !bg-[#DDD5C7]"
          />
          <div className="flex flex-col gap-4">
            <div className="font-mono text-[13px] uppercase tracking-[0.08em] text-[#6A6458]">{eyebrow}</div>
            <h1 className="font-display text-[clamp(56px,9vw,112px)] font-black leading-[0.88] tracking-[-0.02em] [font-stretch:78%]">
              {politician.full_name}
            </h1>
            {summary && <p className="max-w-[520px] text-lg leading-relaxed text-[#3B3830]">{summary}</p>}
            <div className="flex flex-wrap items-start gap-3">
              <ShareButton title={`${politician.full_name} — where they stand`} />
              <EmbedButton src={`${SITE_URL}/embed/${politician.id}`} title={`${politician.full_name} on Polimap`} />
            </div>
          </div>
        </div>
      </header>

      <main id="main" className="mx-auto flex max-w-[1160px] flex-col gap-16 px-6 py-12 pb-16 text-base">
        <div className="flex flex-wrap gap-14">
          <section aria-labelledby="stands" className="flex min-w-0 flex-[999_1_560px] flex-col gap-5">
            <h2 id="stands" className="font-display text-[30px] font-extrabold">{t("profile.stands")}</h2>
            <CompassTimeline data={compass} history={history} name={politician.full_name} />
          </section>

          <aside aria-labelledby="latest" className="flex flex-[1_1_320px] flex-col gap-4">
            <h2 id="latest" className="border-t-2 border-ink pt-3 font-mono text-xs uppercase tracking-[0.08em] text-[#6A6458]">
              {t(isPresident ? "profile.latestPositions" : "profile.latestVotes")}
            </h2>
            {votes.length ? (
              <>
                <ul className="flex flex-col">
                  {votes.slice(0, 8).map((v) => {
                    const badge = BADGE[v.option] ?? BADGE.absent;
                    return (
                      <li key={v.vote_event_id} className="flex gap-3 border-b border-[#D9D2C4] py-3">
                        <span className={`h-fit flex-none rounded px-2 py-0.5 font-display text-sm font-extrabold ${badge.className}`}>{t(badge.label)}</span>
                        <span className="flex min-w-0 flex-col gap-1">
                          <span title={v.description ?? undefined} className="line-clamp-2 font-semibold leading-snug">
                            {v.description ?? v.question ?? t("votes.untitled")}
                          </span>
                          <span className="text-[13px] text-[#6A6458]">{[v.date, v.result].filter(Boolean).join(" · ")}</span>
                        </span>
                      </li>
                    );
                  })}
                </ul>
                <a href="#votes" className="text-sm text-accent hover:underline">
                  {t("profile.everyVoteLink", { n: stats.votes_total })}
                </a>
              </>
            ) : (
              <p className="text-[17px]">{t("profile.noVotes")}</p>
            )}
          </aside>
        </div>

        {isPresident && (
          <section aria-labelledby="signed" className="flex flex-col gap-4">
            <h2 id="signed" className="font-display text-[28px] font-bold">{t("profile.lawsSigned")}</h2>
            {laws.length ? (
              <BillList personId={id} kind="laws" initial={laws} />
            ) : (
              <p className="text-muted">{t("profile.noLaws")}</p>
            )}
          </section>
        )}

        {enacted.length > 0 && (
          <section aria-labelledby="enacted" className="flex flex-col gap-4">
            <h2 id="enacted" className="font-display text-[28px] font-bold">{t("profile.enacted")}</h2>
            <BillList personId={id} kind="enacted" initial={enacted} />
          </section>
        )}

        {votes.length > 0 && (
          <section aria-labelledby="votes" className="flex flex-col gap-4">
            <h2 id="votes" className="font-display text-[28px] font-bold">{t(isPresident ? "profile.everyPosition" : "profile.everyVote")}</h2>
            <VoteLog personId={id} initial={votes} total={stats.votes_total} />
          </section>
        )}

        {sponsored.length > 0 && (
          <section aria-labelledby="sponsored" className="flex flex-col gap-4">
            <h2 id="sponsored" className="font-display text-[28px] font-bold">
              {t("profile.sponsored")} <span className="font-sans text-lg font-normal text-muted">{num(stats.bills_sponsored)}</span>
            </h2>
            <BillList personId={id} kind="sponsored" initial={sponsored} />
          </section>
        )}

        {dated.length > 0 && (
          <section aria-labelledby="career" className="flex flex-col gap-4">
            <h2 id="career" className="font-display text-[28px] font-bold">{t("profile.career")}</h2>
            <div role="img" aria-label={offices(terms, t("profile.today")).map((o) => `${o.office} ${o.from} to ${o.to}`).join("; ")} className="relative h-10 rounded-md bg-hairline">
              {dated.map((term, i) => (
                <span
                  key={i}
                  title={`${term.office}${term.party_name ? `, ${term.party_name}` : ""}: ${term.start_date} – ${term.end_date ?? "…"}`}
                  className="absolute inset-y-0 rounded-[3px] border-r-2 border-hairline"
                  style={{ left: `${pct(term.start_date)}%`, width: `${Math.max(pct(term.end_date) - pct(term.start_date), 0.6)}%`, background: termColor(term) }}
                />
              ))}
            </div>
            <div className="flex justify-between font-mono text-[13px] text-muted">
              <span>{dated[0].start_date!.slice(0, 4)}</span>
              <span>{t("profile.today")}</span>
            </div>
            <ul className="flex flex-col">
              {offices(terms, t("profile.today")).map((o, i) => (
                <li key={i} className="flex gap-5 border-b border-hairline py-2.5">
                  <span className="w-28 flex-none font-mono text-sm text-muted">
                    {o.from}–{o.to}
                  </span>
                  <span className="font-medium">{o.office}</span>
                </li>
              ))}
            </ul>
          </section>
        )}

        <div className="flex flex-col gap-3 text-sm">
          <Link href={`/compare?a=${id}`} className="w-fit font-semibold text-accent hover:underline">
            {t("profile.compare")}
          </Link>
          <Link href="/methodology" className="w-fit text-accent hover:underline">
            {t("profile.how")}
          </Link>
          <ReportForm personId={id} page={`/politicians/${id}`} />
        </div>
      </main>
    </div>
  );
}
