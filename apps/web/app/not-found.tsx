import Link from "next/link";
import SiteNav from "./components/SiteNav";
import { getT } from "@/lib/i18n-server";

export default async function NotFound() {
  const t = await getT();
  return (
    <div className="bg-[#F6F3EE]">
      <header className="mx-auto max-w-[1160px] px-6">
        <SiteNav />
      </header>
      <main id="main" className="mx-auto flex max-w-[760px] flex-col gap-5 px-6 py-16 text-[#3B3830]">
        <h1 className="font-display text-[clamp(40px,6vw,64px)] font-black leading-[0.95] tracking-[-0.02em] text-ink [font-stretch:78%]">
          {t("notFound.title")}
        </h1>
        <p className="text-base leading-relaxed">{t("notFound.body")}</p>
        <div className="flex flex-wrap gap-5">
          <Link href="/" className="font-semibold text-accent hover:underline">{t("notFound.home")}</Link>
          <Link href="/suggest" className="font-semibold text-accent hover:underline">{t("footer.suggest")}</Link>
        </div>
      </main>
    </div>
  );
}
