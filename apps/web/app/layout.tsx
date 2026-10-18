import { Archivo, IBM_Plex_Mono, Public_Sans } from "next/font/google";
import "./globals.css";
import type { Metadata } from "next";
import SiteFooter from "./components/SiteFooter";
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

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${display.variable} ${body.variable} ${mono.variable}`}>
      <body className="bg-[#F6F3EE] font-sans text-[15px] leading-normal text-ink antialiased">
        {children}
        <SiteFooter />
      </body>
    </html>
  );
}
