import { getInsights, listCountries } from "@/lib/api";
import CountryGrid from "./components/CountryGrid";
import InsightCard from "./components/InsightCard";
import PoliticianSearch from "./components/PoliticianSearch";
import SiteNav from "./components/SiteNav";
import { getNum, getT } from "@/lib/i18n-server";
import { SITE_URL } from "@/lib/site";

export default async function HomePage() {
  const [countries, insights, t, num] = await Promise.all([listCountries(), getInsights(), getT(), getNum()]);
  // full records first (they're the richest pages), then by size
  const sorted = [...countries].sort((a, b) => Number(!!b.votes_since) - Number(!!a.votes_since) || b.politicians - a.politicians);
  const total = countries.reduce((n, c) => n + c.politicians, 0);
  const oldest = countries.map((c) => c.votes_since).filter(Boolean).sort()[0]?.slice(0, 4);

  // schema.org WebSite + Dataset: what the site is, for search engines, Google Dataset Search and AI assistants
  const jsonLd = [
    { "@context": "https://schema.org", "@type": "WebSite", name: "Polimap", url: SITE_URL },
    {
      "@context": "https://schema.org",
      "@type": "Dataset",
      name: "Polimap: where the world's politicians stand",
      description: `${total.toLocaleString("en-US")} politicians from ${countries.length} countries on one political compass (economic left–right and libertarian–authoritarian, each −1 to +1), placed by their recorded votes, the laws they sign and their parties. Updated monthly.`,
      url: SITE_URL,
      creator: { "@type": "Organization", name: "Polimap", url: SITE_URL },
      isAccessibleForFree: true,
      temporalCoverage: `${oldest ?? "1789"}/..`,
      spatialCoverage: "Worldwide",
      keywords: ["political compass", "politicians", "roll-call votes", "ideology", "parliament"],
    },
  ];

  return (
    <div className="bg-[#F6F3EE]">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, "\\u003c") }} />
      <header className="mx-auto max-w-[1160px] px-6">
        <SiteNav />
        <div className="flex flex-wrap items-end gap-10 border-b-2 border-ink pb-10 pt-4">
          <div className="flex flex-[999_1_560px] flex-col gap-5">
            <h1 className="font-display text-[clamp(52px,8vw,96px)] font-black leading-[0.9] tracking-[-0.02em] [font-stretch:78%]">
              {t("home.title")}
            </h1>
            <p className="max-w-[620px] text-lg leading-relaxed text-[#3B3830]">
              {t("home.intro", { total, countries: countries.length })}
            </p>
            <dl className="flex flex-wrap gap-8">
              {[
                [num(total), t("home.politicians")],
                [num(countries.length), t("home.countries")],
                [oldest ?? "—", t("home.oldest")],
              ].map(([value, label]) => (
                <div key={label} className="flex flex-col">
                  <dd className="font-display text-4xl font-black">{value}</dd>
                  <dt className="order-last font-mono text-xs uppercase tracking-[0.08em] text-[#6A6458]">{label}</dt>
                </div>
              ))}
            </dl>
          </div>
          <div className="w-full flex-[1_1_340px] sm:max-w-[420px]">
            <PoliticianSearch label={t("search.label")} placeholder={t("search.placeholder")} />
          </div>
        </div>
      </header>

      <main id="main" className="mx-auto flex max-w-[1160px] flex-col gap-16 px-6 py-12 pb-16">
        <div className="grid gap-x-10 gap-y-14 md:grid-cols-2">
          {insights.countries.length > 0 && (
            <InsightCard
              kicker={t("card.countries.kicker")}
              title={t("card.countries.title")}
              note={t("card.countries.note")}
              points={insights.countries}
              pointYears={insights.countriesYears}
            />
          )}
          {insights.laws.length > 0 && (
            <InsightCard
              kicker={t("card.laws.kicker")}
              title={t("card.laws.title")}
              note={t("card.laws.note")}
              points={insights.laws}
              pointYears={insights.lawsYears}
            />
          )}
          {insights.government.length > 0 && (
            <InsightCard
              kicker={t("card.gov.kicker")}
              title={t("card.gov.title")}
              note={t("card.gov.note")}
              pairs={insights.government}
              pairYears={insights.governmentYears}
              pairNames={[t("card.gov.a"), t("card.gov.b")]}
            />
          )}
          {insights.gender.length > 0 && (
            <InsightCard
              kicker={t("card.gender.kicker")}
              title={t("card.gender.title")}
              note={t("card.gender.note")}
              pairs={insights.gender}
              pairYears={insights.genderYears}
              pairNames={[t("card.gender.a"), t("card.gender.b")]}
            />
          )}
        </div>

        <section aria-labelledby="countries" className="flex flex-col gap-5">
          <h2 id="countries" className="border-t-2 border-ink pt-4 font-display text-[30px] font-extrabold">{t("home.browse")}</h2>
          <CountryGrid countries={sorted} />
        </section>
      </main>
    </div>
  );
}
