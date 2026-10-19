import type { MetadataRoute } from "next";
import { SITE_URL } from "@/lib/site";
import { generateSitemaps } from "./sitemap";

export const revalidate = 86400;

/** Lists every sitemap piece: Next serves them as /sitemap/0.xml, /sitemap/1.xml… with no /sitemap.xml index. */
export default async function robots(): Promise<MetadataRoute.Robots> {
  const pieces = await generateSitemaps();
  return { rules: [{ userAgent: "*", allow: "/" }], sitemap: pieces.map(({ id }) => `${SITE_URL}/sitemap/${id}.xml`) };
}
