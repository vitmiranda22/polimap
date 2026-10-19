import { notFound } from "next/navigation";
import { coverageLabel, listCountries, listPoliticians } from "@/lib/api";
import PoliticianSearch from "../../components/PoliticianSearch";
import SiteNav from "../../components/SiteNav";
import PoliticianList from "./PoliticianList";
import { getT } from "@/lib/i18n-server";

export async function generateMetadata({ params }: { params: Promise<{ iso: string }> }) {
  const { iso } = await params;
  const country = (await listCountries()).find((c) => c.iso2 === iso.toUpperCase());
  if (!country) return {};
  return {
    title: `Politicians of ${country.name}`,
    description: `Where ${country.politicians.toLocaleString()} politicians of ${country.name} stand on the political compass, with their votes, parties and offices.`,
    alternates: { canonical: `/countries/${country.iso2}` },
  };
}

export default async function CountryPage({ params }: { params: Promise<{ iso: string }> }) {
  const { iso } = await params;
  const country = (await listCountries()).find((c) => c.iso2 === iso.toUpperCase());
  if (!country) notFound();
  const first = await listPoliticians(country.iso2);
  const coverage = coverageLabel(country);
  const t = await getT();

  return (
    <>
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex max-w-[1200px] flex-col gap-6 px-6 pb-8">
          <SiteNav />
          <div className="flex flex-wrap items-end justify-between gap-8">
            <div className="flex flex-[1_1_420px] flex-col gap-2">
              <div className="font-mono text-[13px] uppercase tracking-[0.06em] text-muted">
                {country.iso2} · {t("country.count", { n: country.politicians })}
              </div>
              <h1 className="font-display text-[clamp(34px,5vw,48px)] font-extrabold leading-[1.03] tracking-[-0.02em]">{country.name}</h1>
              {coverage && (
                <p className="flex items-center gap-2 text-accent-dark">
                  <span aria-hidden className="h-2.5 w-2.5 rounded-sm bg-accent" />
                  {t("coverage.since", { year: coverage })}
                </p>
              )}
            </div>
            <div className="w-full flex-[1_1_360px] sm:max-w-[460px]">
              <PoliticianSearch country={country.iso2} label={t("country.search", { country: country.name })} placeholder={t("country.typing")} />
            </div>
          </div>
        </div>
      </header>
      <main id="main" className="mx-auto flex max-w-[1200px] flex-col gap-4 px-6 py-8 pb-14">
        <h2 className="font-display text-[22px] font-bold">{t("country.az")}</h2>
        <PoliticianList country={country.iso2} initial={first} />
      </main>
    </>
  );
}
