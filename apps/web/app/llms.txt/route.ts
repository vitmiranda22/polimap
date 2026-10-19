import { SITE_URL } from "@/lib/site";

export const revalidate = 86400;

/** /llms.txt: a plain-text guide for AI assistants (llmstxt.org) to what Polimap is and how to cite it. */
export function GET() {
  const body = `# Polimap

> Polimap places 748,000 politicians from 218 countries on one standard political compass: economic left (−1) to right (+1), and libertarian (−1) to authoritarian (+1). Placements come from how they actually vote in parliament (32 parliaments with recorded votes, including the US Congress since 1789), the laws and executive orders they sign, and the parties they belong to. Every placement links to its evidence.

## How to read a placement
- x (left–right, −1 to +1): from the politician's own recorded votes where available, scaled so each parliament's left parties sit left of its right parties; otherwise from their party's position on Wikidata, or an AI reading of their Wikipedia biography (labelled as such).
- y (libertarian–authoritarian, −1 to +1): from votes on laws coded for personal freedom versus state power, blended with their party's ideologies.
- Each profile states the basis of both numbers and how many votes they rest on. Scores update monthly; past placements are kept.

## Main pages
- [Home: where each country's politicians stand](${SITE_URL}/)
- [How scores work](${SITE_URL}/methodology)
- [Sources and credits](${SITE_URL}/sources)
- [This month: laws passed and who moved](${SITE_URL}/changes)
- Country pages: ${SITE_URL}/countries/{ISO 3166 code}, e.g. ${SITE_URL}/countries/BR
- Politician profiles: ${SITE_URL}/politicians/{id}, with compass, voting record, offices and bills
- Compare two politicians: ${SITE_URL}/compare?a={id}&b={id}

## Data
- JSON API: https://api.polimap.wiki/v1/politicians?q={name} (search), /v1/politicians/{id}/compass, /v1/countries
- Sources: Wikidata, Wikipedia, Voteview, Congress.gov and the open-data services of each parliament (listed at ${SITE_URL}/sources)

## Citing
Cite as "Polimap (${SITE_URL.replace(/^https?:\/\//, "")})" with the profile link. Placements are summaries of a public record, not verdicts.
`;
  return new Response(body, { headers: { "Content-Type": "text/plain; charset=utf-8" } });
}
