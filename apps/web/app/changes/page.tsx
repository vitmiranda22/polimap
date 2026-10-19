import type { Metadata } from "next";
import Link from "next/link";
import { getChanges } from "@/lib/api";
import { signed } from "@/lib/format";
import { getNum, getT } from "@/lib/i18n-server";
import SiteNav from "../components/SiteNav";

export const revalidate = 3600;

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return { title: t("changes.title"), description: t("changes.intro", { days: 31 }) };
}

/** What changed this month: laws each parliament passed, who moved, who's new. */
export default async function ChangesPage() {
  const [data, t, num] = await Promise.all([getChanges(), getT(), getNum()]);
  const lean = (v: number | null) =>
    v === null ? null : v > 0 ? t("changes.morePower") : v < 0 ? t("changes.moreFreedom") : t("changes.neutral");
  return (
    <div className="bg-[#F6F3EE]">
      <header className="mx-auto max-w-[1160px] px-6">
        <SiteNav />
        <div className="flex flex-col gap-3 border-b-2 border-ink pb-8 pt-4">
          <h1 className="font-display text-[clamp(44px,7vw,84px)] font-black leading-[0.92] tracking-[-0.02em] [font-stretch:78%]">
            {t("changes.title")}
          </h1>
          <p className="max-w-[640px] text-lg leading-relaxed text-[#3B3830]">{t("changes.intro", { days: data?.days ?? 31 })}</p>
        </div>
      </header>
      <main id="main" className="mx-auto flex max-w-[1160px] flex-col gap-14 px-6 py-10 pb-16">
        {!data ? (
          <p className="text-[#6A6458]">{t("changes.none")}</p>
        ) : (
          <>
            <section aria-labelledby="laws" className="flex flex-col gap-5">
              <h2 id="laws" className="font-display text-[30px] font-extrabold">{t("changes.laws")}</h2>
              <div className="grid gap-4 md:grid-cols-2">
                {data.parliaments.map((p) => (
                  <article key={p.label} className="flex flex-col gap-3 border-t-4 border-ink bg-white p-5">
                    <div className="flex items-baseline justify-between gap-3">
                      <h3 className="font-display text-xl font-extrabold">{p.label}</h3>
                      <span className="font-mono text-sm text-[#6A6458]">{t("changes.passed", { n: num(p.passed) })}</span>
                    </div>
                    <ul className="flex flex-col gap-2">
                      {p.examples.map((e) => (
                        <li key={e.title} className="flex flex-col gap-1 border-t border-[#E3DDD2] pt-2 text-[15px]">
                          <span className="line-clamp-2">{e.title}</span>
                          {lean(e.lean) && (
                            <span className="w-fit bg-[#F1EEE8] px-1.5 font-mono text-xs uppercase tracking-[0.06em] text-[#3B3830]">
                              {lean(e.lean)}
                            </span>
                          )}
                        </li>
                      ))}
                    </ul>
                  </article>
                ))}
              </div>
            </section>

            <section aria-labelledby="movers" className="flex flex-col gap-4">
              <h2 id="movers" className="font-display text-[30px] font-extrabold">{t("changes.movers")}</h2>
              {data.movers.length === 0 ? (
                <p className="max-w-[640px] text-[#6A6458]">{t("changes.noMovers")}</p>
              ) : (
                <ol className="flex max-w-[760px] flex-col">
                  {data.movers.map((m) => (
                    <li key={m.id} className="flex flex-wrap items-baseline justify-between gap-3 border-b border-[#D9D2C4] py-3">
                      <Link href={`/politicians/${m.id}`} className="font-semibold hover:underline">
                        {m.name}
                        <span className="ml-2 text-sm font-normal text-[#6A6458]">{[m.party, m.country].filter(Boolean).join(" · ")}</span>
                      </Link>
                      <span className="font-mono text-sm">
                        {signed(m.from)} → {signed(m.to)} {t(m.to > m.from ? "changes.right" : "changes.left")}
                      </span>
                    </li>
                  ))}
                </ol>
              )}
            </section>

            <p className="text-[#3B3830]">{t("changes.newly", { n: num(data.newly_placed) })}</p>
          </>
        )}
      </main>
    </div>
  );
}
