import type { Metadata } from "next";
import SiteNav from "../components/SiteNav";
import SuggestForm from "../components/SuggestForm";
import { getT } from "@/lib/i18n-server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("suggest.title") };
}

export default async function SuggestPage({ searchParams }: { searchParams: Promise<{ name?: string }> }) {
  const [{ name }, t] = await Promise.all([searchParams, getT()]);
  return (
    <div className="bg-[#F6F3EE]">
      <header className="mx-auto max-w-[1160px] px-6">
        <SiteNav />
      </header>
      <main id="main" className="mx-auto flex max-w-[760px] flex-col gap-6 px-6 py-10 pb-16 text-[#3B3830]">
        <h1 className="font-display text-[clamp(40px,6vw,64px)] font-black leading-[0.95] tracking-[-0.02em] text-ink [font-stretch:78%]">
          {t("suggest.title")}
        </h1>
        <p className="max-w-[600px] text-base leading-relaxed">{t("suggest.intro")}</p>
        <SuggestForm initialName={(name ?? "").slice(0, 150)} />
      </main>
    </div>
  );
}
