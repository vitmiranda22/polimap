import { Archivo, IBM_Plex_Mono, Public_Sans } from "next/font/google";
import "./globals.css";
import type { Metadata } from "next";
import { Analytics } from "@vercel/analytics/next";
import SiteFooter from "./components/SiteFooter";
import { I18nProvider } from "./components/I18n";
import { getLang, getT } from "@/lib/i18n-server";
import { SITE_URL } from "@/lib/site";

const display = Archivo({ subsets: ["latin"], axes: ["wdth"], variable: "--font-display" });
const body = Public_Sans({ subsets: ["latin"], variable: "--font-body" });
const mono = IBM_Plex_Mono({ subsets: ["latin"], weight: ["400", "500"], variable: "--font-mono" });

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: { default: "Polimap — where the world's politicians stand", template: "%s · Polimap" },
  description:
    "745,000 politicians in 218 countries on one political compass, placed by how they vote, what they sign and the parties they belong to.",
  openGraph: { siteName: "Polimap", type: "website" },
  twitter: { card: "summary_large_image" },
};

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const [lang, t] = await Promise.all([getLang(), getT()]);
  return (
    <html lang={lang} className={`${display.variable} ${body.variable} ${mono.variable}`}>
      <body className="bg-[#F6F3EE] font-sans text-[15px] leading-normal text-ink antialiased">
        <a href="#main" className="sr-only z-50 bg-ink px-4 py-2 font-semibold text-white focus:not-sr-only focus:absolute focus:left-4 focus:top-4">
          {t("nav.skip")}
        </a>
        <I18nProvider lang={lang}>
          {children}
          <SiteFooter />
        </I18nProvider>
        <Analytics /* anonymous visit counts, no cookies (see the privacy page) */ />
      </body>
    </html>
  );
}
