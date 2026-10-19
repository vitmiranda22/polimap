/** The same API the website uses. Set EXPO_PUBLIC_API_URL to the deployed address;
 *  the default reaches a dev server on this computer from the Android emulator. */
export const API_BASE = process.env.EXPO_PUBLIC_API_URL ?? "http://10.0.2.2:8123";
/** The website, for pages the app opens in the browser (suggesting a politician). */
export const SITE_URL = process.env.EXPO_PUBLIC_SITE_URL ?? "http://10.0.2.2:3000";

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) throw new Error(`API ${res.status}: ${path}`);
  return res.json() as Promise<T>;
}

export type PoliticianSummary = {
  id: string;
  full_name: string;
  photo_url: string | null;
  chamber: string | null;
  party_name: string | null;
  country_name: string | null;
};
export type Country = { iso2: string; name: string; politicians: number; votes_since: string | null; continent?: string | null };
export type Compass = { x: number | null; y: number | null; x_basis: string | null; y_basis: string | null };
export type Vote = {
  vote_event_id: string;
  date: string;
  question: string | null;
  description: string | null;
  result: string | null;
  option: string;
};

export const searchPoliticians = (q: string) =>
  get<{ items: PoliticianSummary[] }>(`/v1/politicians?q=${encodeURIComponent(q)}&page_size=15`).then((r) => r.items);
export const listCountries = () => get<Country[]>("/v1/countries");
export const listPoliticians = (country: string, cursor?: string | null) =>
  get<{ items: PoliticianSummary[]; next_cursor: string | null }>(
    `/v1/politicians?country=${country}&page_size=50${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ""}`,
  );
export const getPolitician = (id: string) => get<PoliticianSummary>(`/v1/politicians/${id}`);
export const getCompass = (id: string) => get<Compass>(`/v1/politicians/${id}/compass`);
export const getVotes = (id: string) => get<Vote[]>(`/v1/politicians/${id}/votes?page_size=20`);

export const signed = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)}`;
