import Link from "next/link";
import { getT } from "@/lib/i18n-server";

/** Every page: how the numbers are made, where the data comes from, and a way to report errors. */
export default async function SiteFooter() {
  const t = await getT();
  return (
    <footer className="border-t-2 border-ink bg-[#F6F3EE]">
      <div className="mx-auto flex max-w-[1160px] flex-wrap items-center justify-between gap-6 px-6 py-8 text-sm">
        <span className="font-display text-lg font-extrabold">Polimap</span>
        <nav aria-label="Footer" className="flex flex-wrap gap-6 text-[#3B3830]">
          <Link href="/methodology" className="hover:underline">{t("nav.how")}</Link>
          <Link href="/sources" className="hover:underline">{t("footer.sources")}</Link>
          <Link href="/sources#report" className="hover:underline">{t("footer.report")}</Link>
          <Link href="/suggest" className="hover:underline">{t("footer.suggest")}</Link>
          <Link href="/privacy" className="hover:underline">{t("footer.privacy")}</Link>
        </nav>
      </div>
    </footer>
  );
}
