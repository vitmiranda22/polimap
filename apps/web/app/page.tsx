import { getInsights, listCountries } from "@/lib/api";
import CountryGrid from "./components/CountryGrid";
import InsightCard from "./components/InsightCard";
import PoliticianSearch from "./components/PoliticianSearch";
import SiteNav from "./components/SiteNav";

export default async function HomePage() {
  const [countries, insights] = await Promise.all([listCountries(), getInsights()]);
  // full records first (they're the richest pages), then by size
  const sorted = [...countries].sort((a, b) => Number(!!b.votes_since) - Number(!!a.votes_since) || b.politicians - a.politicians);
  const total = countries.reduce((n, c) => n + c.politicians, 0);
  const oldest = countries.map((c) => c.votes_since).filter(Boolean).sort()[0]?.slice(0, 4);

  return (
    <div className="bg-[#F6F3EE]">
      <header className="mx-auto max-w-[1160px] px-6">
        <SiteNav />
        <div className="flex flex-wrap items-end gap-10 border-b-2 border-ink pb-10 pt-4">
          <div className="flex flex-[999_1_560px] flex-col gap-5">
            <h1 className="font-display text-[clamp(52px,8vw,96px)] font-black leading-[0.9] tracking-[-0.02em] [font-stretch:78%]">
              Where the world&apos;s politicians stand.
            </h1>
            <p className="max-w-[620px] text-lg leading-relaxed text-[#3B3830]">
              {total.toLocaleString()} politicians in {countries.length} countries on one compass: left to right on the economy,
              libertarian to authoritarian on personal freedom. Placed by how they vote, what they sign and the parties they
              belong to.
            </p>
            <dl className="flex flex-wrap gap-8">
              {[
                [total.toLocaleString(), "Politicians"],
                [String(countries.length), "Countries"],
                [oldest ?? "—", "Oldest record"],
              ].map(([value, label]) => (
                <div key={label} className="flex flex-col">
                  <dd className="font-display text-4xl font-black">{value}</dd>
                  <dt className="order-last font-mono text-xs uppercase tracking-[0.08em] text-[#6A6458]">{label}</dt>
                </div>
              ))}
            </dl>
          </div>
          <div className="w-full flex-[1_1_340px] sm:max-w-[420px]">
            <PoliticianSearch label="Search all politicians" placeholder="Search by name" />
          </div>
        </div>
      </header>

      <main className="mx-auto flex max-w-[1160px] flex-col gap-16 px-6 py-12 pb-16">
        <div className="grid gap-x-10 gap-y-14 md:grid-cols-2">
          {insights.countries.length > 0 && (
            <InsightCard
              kicker="Countries"
              title="Where each country stands, averaging all its politicians"
              note="Now: every politician on record. Past years: members of the parliaments we have records for."
              points={insights.countries}
              pointYears={insights.countriesYears}
            />
          )}
          {insights.laws.length > 0 && (
            <InsightCard
              kicker="Laws passed"
              title="Which way the laws each parliament passed lean"
              note="Each year: the laws passed that year (Now: the last 4 years). Left–right: the average position of the members who voted yes. Up–down: what the laws do to personal freedom."
              points={insights.laws}
              pointYears={insights.lawsYears}
            />
          )}
          {insights.government.length > 0 && (
            <InsightCard
              kicker="Government vs. opposition"
              title="The governing party against everyone else in parliament"
              note="Each year: the governing party's members and everyone else seated. Governing party: the president's (US, Brazil) or the largest group (parliamentary systems)."
              pairs={insights.government}
              pairYears={insights.governmentYears}
              pairNames={["Government", "Opposition"]}
            />
          )}
          {insights.gender.length > 0 && (
            <InsightCard
              kicker="Women vs. men"
              title="Do women in politics lean differently from men?"
              note="The average woman and the average man in politics, per country."
              pairs={insights.gender}
              pairYears={insights.genderYears}
              pairNames={["Women", "Men"]}
            />
          )}
        </div>

        <section aria-labelledby="countries" className="flex flex-col gap-5">
          <h2 id="countries" className="border-t-2 border-ink pt-4 font-display text-[30px] font-extrabold">Browse by country</h2>
          <CountryGrid countries={sorted} />
        </section>
      </main>
    </div>
  );
}
