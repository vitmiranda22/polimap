import type { MetadataRoute } from "next";
import { SITE_URL } from "@/lib/site";
import { generateSitemaps } from "./sitemap";

export const revalidate = 86400;

// AI assistants' crawlers, named so it's explicit they're welcome: search indexes (OAI-SearchBot,
// Claude-SearchBot, PerplexityBot...), on-demand fetches when a user asks (ChatGPT-User, Claude-User)
// and training crawlers (GPTBot, ClaudeBot, Google-Extended, Applebot-Extended)
const AI_AGENTS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User", "anthropic-ai",
  "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot-Extended", "CCBot", "Bingbot", "DuckAssistBot", "MistralAI-User"];

/** Everyone may crawl everything except the embed copies of profiles; every sitemap piece is listed
 *  (Next serves them as /sitemap/0.xml, /sitemap/1.xml… with no /sitemap.xml index). */
export default async function robots(): Promise<MetadataRoute.Robots> {
  const pieces = await generateSitemaps();
  return {
    rules: [{ userAgent: "*", allow: "/", disallow: "/embed/" }, { userAgent: AI_AGENTS, allow: "/", disallow: "/embed/" }],
    sitemap: pieces.map(({ id }) => `${SITE_URL}/sitemap/${id}.xml`),
  };
}
