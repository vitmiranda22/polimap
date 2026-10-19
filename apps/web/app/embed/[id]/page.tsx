import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getPolitician, getPoliticianCompass } from "@/lib/api";
import { getT } from "@/lib/i18n-server";
import { SITE_URL } from "@/lib/site";
import Avatar from "../../components/Avatar";
import Compass from "../../politicians/[id]/Compass";

export const revalidate = 3600;

export const metadata: Metadata = { robots: { index: false } };

/** The compass alone, for other sites to show in an iframe (snippet on each profile). */
export default async function EmbedPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const [p, compass, t] = await Promise.all([getPolitician(id).catch(() => null), getPoliticianCompass(id).catch(() => null), getT()]);
  if (!p || !compass) notFound();
  return (
    // embed-root hides the site footer (globals.css)
    <main id="main" className="embed-root flex flex-col gap-3 bg-[#F6F3EE] p-4">
      <div className="flex items-center gap-3">
        <Avatar src={p.photo_url} alt="" className="h-14 w-12 flex-none !bg-[#DDD5C7]" />
        <div className="flex min-w-0 flex-col">
          <span className="truncate font-display text-xl font-extrabold leading-tight">{p.full_name}</span>
          <span className="truncate text-[13px] text-[#6A6458]">{[p.party_name, p.country_name].filter(Boolean).join(" · ")}</span>
        </div>
      </div>
      <Compass data={{ ...compass, label_x: null, label_y: null }} name={p.full_name} />
      <a href={`${SITE_URL}/politicians/${p.id}`} target="_blank" rel="noopener" className="text-sm font-semibold text-accent hover:underline">
        {t("embed.view")} →
      </a>
    </main>
  );
}
