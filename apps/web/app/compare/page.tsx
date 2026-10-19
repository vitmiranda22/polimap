import type { Metadata } from "next";
import Link from "next/link";
import { getPolitician, getPoliticianCompass, type Compass as CompassData, type PoliticianDetail } from "@/lib/api";
import Avatar from "../components/Avatar";
import PoliticianSearch from "../components/PoliticianSearch";
import SiteNav from "../components/SiteNav";
import Compass from "../politicians/[id]/Compass";
import { quadrantColor, signed } from "@/lib/format";
import { getT } from "@/lib/i18n-server";

type Side = { p: PoliticianDetail; c: CompassData } | null;

async function load(id?: string): Promise<Side> {
  if (!id) return null;
  const [p, c] = await Promise.all([getPolitician(id).catch(() => null), getPoliticianCompass(id).catch(() => null)]);
  return p && c ? { p, c } : null;
}

export async function generateMetadata({ searchParams }: { searchParams: Promise<{ a?: string; b?: string }> }): Promise<Metadata> {
  const { a, b } = await searchParams;
  const [A, B, t] = await Promise.all([load(a), load(b), getT()]);
  return { title: A && B ? t("compare.vs", { a: A.p.full_name, b: B.p.full_name }) : t("compare.title"), robots: { index: false } };
}

/** Two politicians on one compass, with their scores side by side. */
export default async function ComparePage({ searchParams }: { searchParams: Promise<{ a?: string; b?: string }> }) {
  const { a, b } = await searchParams;
  const [A, B, t] = await Promise.all([load(a), load(b), getT()]);
  const empty: CompassData = { x: null, y: null, x_basis: null, y_basis: null };
  const bOnCompass = B && B.c.x !== null && B.c.y !== null ? { name: B.p.full_name, x: B.c.x, y: B.c.y } : undefined;
  const title = A && B ? t("compare.vs", { a: A.p.full_name, b: B.p.full_name }) : t("compare.title");

  return (
    <div className="bg-[#F6F3EE]">
      <header className="mx-auto max-w-[1160px] px-6">
        <SiteNav />
        <div className="flex flex-col items-center gap-3 border-b-2 border-ink pb-8 pt-4 text-center">
          <h1
            className="whitespace-nowrap font-display font-black leading-[0.95] tracking-[-0.02em] [font-stretch:78%]"
            // one line whatever the names: a letter of this condensed bold face is up to ~0.56em wide, so size to the page width
            style={{ fontSize: `min(84px, calc((min(100vw, 1160px) - 48px) / ${(title.length * 0.56).toFixed(2)}))` }}
          >
            {title}
          </h1>
        </div>
      </header>

      <main id="main" className="mx-auto flex max-w-[1160px] flex-col gap-12 px-6 py-10 pb-16">
        <div className="grid gap-6 md:grid-cols-2">
          {[
            { side: A, key: "a", other: b },
            { side: B, key: "b", other: a },
          ].map(({ side, key, other }) => (
            <div
              key={key}
              className="flex flex-col gap-4 border-t-4 bg-white p-5"
              style={{ borderTopColor: quadrantColor(side?.c.x ?? null, side?.c.y ?? null) }} // the quarter they sit in
            >
              {side ? (
                <Link href={`/politicians/${side.p.id}`} className="flex items-center gap-4">
                  <Avatar src={side.p.photo_url} alt={side.p.full_name} className="h-20 w-16 flex-none !bg-[#DDD5C7]" />
                  <span className="flex flex-col">
                    <span className="font-display text-2xl font-extrabold leading-tight">{side.p.full_name}</span>
                    <span className="text-sm text-[#6A6458]">{[side.p.chamber, side.p.party_name, side.p.country_name].filter(Boolean).join(" · ")}</span>
                  </span>
                </Link>
              ) : (
                <span className="text-[#6A6458]">{t("compare.pick")}</span>
              )}
              <PoliticianSearch
                label={side ? t("compare.change") : t("compare.search")}
                placeholder={t("search.placeholder")}
                hrefTemplate={key === "a" ? `/compare?a={id}${other ? `&b=${other}` : ""}` : `/compare?${other ? `a=${other}&` : ""}b={id}`}
              />
            </div>
          ))}
        </div>

        {(A || B) && (
          <section aria-labelledby="both" className="flex flex-col gap-6">
            <h2 id="both" className="text-center font-display text-[30px] font-extrabold">{t("profile.stands")}</h2>
            <div className="flex flex-col items-center gap-10">
              <div className="flex w-full max-w-[620px] justify-center">
                <Compass data={A ? { ...A.c, label_x: null, label_y: null } : empty} name={A?.p.full_name ?? ""} other={bOnCompass} />
              </div>
              <table className="w-full max-w-[620px] border-collapse text-left">
                <thead>
                  <tr className="font-mono text-xs uppercase tracking-[0.08em] text-[#6A6458]">
                    <th className="border-b-2 border-ink py-2 font-medium" />
                    <th className="border-b-2 border-ink px-3 py-2 text-center font-medium text-accent">{A?.p.full_name ?? "—"}</th>
                    <th className="border-b-2 border-ink px-3 py-2 text-center font-medium text-[#9A4413]">{B?.p.full_name ?? "—"}</th>
                  </tr>
                </thead>
                <tbody>
                  {[
                    [t("profile.lr"), A?.c.x, B?.c.x],
                    [t("profile.la"), A?.c.y, B?.c.y],
                  ].map(([label, va, vb]) => (
                    <tr key={label as string}>
                      <th className="border-b border-[#D9D2C4] py-3 pr-4 text-sm font-semibold">{label}</th>
                      <td className="border-b border-[#D9D2C4] px-3 py-3 text-center font-display text-3xl font-black">{typeof va === "number" ? signed(va) : "—"}</td>
                      <td className="border-b border-[#D9D2C4] px-3 py-3 text-center font-display text-3xl font-black">{typeof vb === "number" ? signed(vb) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
