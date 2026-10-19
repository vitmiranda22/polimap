import Link from "next/link";
import { getT } from "@/lib/i18n-server";
import LanguageSwitch from "./LanguageSwitch";

/** Logo + links. `dark` for the pages that open on a dark band (home, politician). */
export default async function SiteNav({ dark = false }: { dark?: boolean }) {
  const t = await getT();
  const text = dark ? "text-white" : "text-ink";
  return (
    <nav className="flex flex-wrap items-center justify-between gap-4 py-4">
      <Link href="/" className={`flex items-center gap-2.5 ${text}`}>
        <span aria-hidden className="flex h-2.5 w-7 overflow-hidden rounded-full">
          <span className={`flex-1 ${dark ? "bg-[#3987E5]" : "bg-dem"}`} />
          <span className={`flex-1 ${dark ? "bg-[#E66767]" : "bg-rep"}`} />
        </span>
        <span className="font-display text-[22px] font-extrabold">Polimap</span>
      </Link>
      <div className={`flex flex-wrap items-center gap-6 font-medium ${dark ? "text-[#C3C8D2]" : "text-body"}`}>
        <Link href="/" className="flex min-h-11 items-center hover:underline">
          {t("nav.countries")}
        </Link>
        <Link href="/changes" className="flex min-h-11 items-center hover:underline">
          {t("nav.changes")}
        </Link>
        <Link href="/compare" className="flex min-h-11 items-center hover:underline">
          {t("nav.compare")}
        </Link>
        <Link href="/methodology" className="flex min-h-11 items-center hover:underline">
          {t("nav.how")}
        </Link>
        <LanguageSwitch />
      </div>
    </nav>
  );
}
