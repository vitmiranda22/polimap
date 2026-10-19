import type { MetadataRoute } from "next";
import { API_BASE } from "@/lib/api";
import { SITE_URL } from "@/lib/site";

export const revalidate = 86400; // rebuilt daily

type Index = { politician_pages: number; countries: string[] };

async function index(): Promise<Index> {
  const res = await fetch(`${API_BASE}/v1/sitemap`, { next: { revalidate } });
  return res.ok ? res.json() : { politician_pages: 0, countries: [] };
}

/** Sitemap 0: the fixed pages and every country; 1..n: politicians, 50,000 per file. */
export async function generateSitemaps() {
  const { politician_pages } = await index();
  return Array.from({ length: politician_pages + 1 }, (_, id) => ({ id }));
}

export default async function sitemap(props: { id: number | Promise<number> }): Promise<MetadataRoute.Sitemap> {
  const id = Number(await props.id);
  if (id === 0) {
    const { countries } = await index();
    return [
      { url: SITE_URL, changeFrequency: "weekly", priority: 1 },
      { url: `${SITE_URL}/methodology`, changeFrequency: "monthly" },
      { url: `${SITE_URL}/sources`, changeFrequency: "monthly" },
      { url: `${SITE_URL}/privacy`, changeFrequency: "yearly" },
      { url: `${SITE_URL}/changes`, changeFrequency: "monthly" },
      ...countries.map((iso) => ({ url: `${SITE_URL}/countries/${iso}`, changeFrequency: "weekly" as const })),
    ];
  }
  // ~4.6 MB per page, over the fetch cache's 2 MB limit; the generated sitemap itself is cached for `revalidate`
  const res = await fetch(`${API_BASE}/v1/sitemap/politicians?page=${id - 1}`, { cache: "no-store" });
  const rows: { id: string; updated: string | null }[] = res.ok ? await res.json() : [];
  return rows.map((r) => ({ url: `${SITE_URL}/politicians/${r.id}`, lastModified: r.updated ?? undefined, changeFrequency: "monthly" }));
}
