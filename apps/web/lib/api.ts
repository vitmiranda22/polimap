export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8123";

export type PoliticianSummary = {
  id: string;
  full_name: string;
  photo_url: string | null;
  chamber: string | null;
  party_name: string | null;
  country_name: string | null;
};

export type PoliticianDetail = PoliticianSummary & {
  birth_date: string | null;
  wikidata_qid: string | null;
  start_date: string | null;
};

export type VoteCastOut = {
  vote_event_id: string;
  date: string | null;
  question: string | null;
  description: string | null;
  bill_number: string | null;
  result: string | null;
  option: string;
};

export type ScoreOut = {
  axis: string;
  label: string;
  negative_pole: string;
  positive_pole: string;
  value: number;
  n_evidence: number | null;
  model_version: string;
};

export type BillOut = {
  id: string;
  bill_number: string;
  title: string;
  introduced_date: string | null;
  enacted_date: string | null;
  law_number: string | null;
  status: string | null;
  policy_area: string | null;
  url: string | null;
};

export const BILL_PAGE_SIZE = 50;
/** sponsored: every bill they wrote · enacted: the ones that became law · laws: signed as president */
export type BillListKind = "sponsored" | "enacted" | "laws";

export function getPoliticianBills(id: string, kind: BillListKind, offset = 0): Promise<BillOut[]> {
  const path = { sponsored: "bills", enacted: "bills", laws: "laws-signed" }[kind];
  const extra = kind === "enacted" ? "&enacted=true" : "";
  return apiGet(`/v1/politicians/${id}/${path}?page_size=${BILL_PAGE_SIZE}&offset=${offset}${extra}`);
}

export type Stats = {
  votes_total: number;
  yes: number;
  no: number;
  missed: number;
  first_vote: string | null;
  party_line_pct: number | null;
  party_line_votes: number;
  bills_sponsored: number;
  bills_enacted: number;
};

export function getPoliticianStats(id: string): Promise<Stats> {
  return apiGet(`/v1/politicians/${id}/stats`);
}

export type Term = {
  office: string;
  party_name: string | null;
  district: string | null;
  start_date: string | null;
  end_date: string | null;
};

export function getPoliticianTerms(id: string): Promise<Term[]> {
  return apiGet(`/v1/politicians/${id}/terms`);
}

export type MapPoint = {
  id: string;
  full_name: string;
  party_name: string | null;
  x: number;
  y: number;
};

export type Country = {
  iso2: string;
  name: string;
  continent?: string | null;
  politicians: number;
  votes_since: string | null;
  votes_in?: string | null; // e.g. "European Parliament" when the votes are cast beyond the country
  has_spectrum: boolean;
  has_bills: boolean;
};

export type PoliticianListPage = {
  items: PoliticianSummary[];
  next_cursor: string | null;
};

// Cache for an hour in production; in development data is still being imported,
// so a cached empty answer would hide rows that arrived since.
const CACHE: RequestInit =
  process.env.NODE_ENV === "development" ? { cache: "no-store" } : { next: { revalidate: 3600 } };

async function apiGet<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, CACHE);
  if (!res.ok) throw new Error(`API error ${res.status}: ${path}`);
  return res.json() as Promise<T>;
}

export function searchPoliticians(q: string, country?: string): Promise<PoliticianListPage> {
  const sp = new URLSearchParams({ q, page_size: "8" });
  if (country) sp.set("country", country);
  return apiGet(`/v1/politicians?${sp}`);
}

export function listCountries(): Promise<Country[]> {
  return apiGet("/v1/countries");
}

/** A country's politicians A–Z, 50 at a time; `cursor` comes from the previous page. */
export function listPoliticians(country: string, cursor?: string | null): Promise<PoliticianListPage> {
  const sp = new URLSearchParams({ country, page_size: "50" });
  if (cursor) sp.set("cursor", cursor);
  return apiGet(`/v1/politicians?${sp}`);
}

/** The year our voting records start ("1789"), or null for profile-only countries. */
export function coverageLabel(c: Country): string | null {
  return c.votes_since ? c.votes_since.slice(0, 4) : null;
}

export function getPolitician(id: string): Promise<PoliticianDetail> {
  return apiGet(`/v1/politicians/${id}`);
}

export const VOTE_PAGE_SIZE = 100;

export function getPoliticianVotes(id: string, offset = 0): Promise<VoteCastOut[]> {
  return apiGet(`/v1/politicians/${id}/votes?page_size=${VOTE_PAGE_SIZE}&offset=${offset}`);
}

export function getPoliticianScores(id: string): Promise<ScoreOut[]> {
  return apiGet(`/v1/politicians/${id}/scores`);
}

/** x: -1 Liberal Left .. +1 Conservative Right; y: -1 More Libertarian .. +1 More Authoritarian. */
export type Compass = {
  x: number | null;
  y: number | null;
  x_basis: string | null;
  y_basis: string | null;
  label_x?: number | null; // where their party label puts them (when x is from their own votes)
  label_y?: number | null;
  label_party?: string | null;
};

export function getPoliticianCompass(id: string): Promise<Compass> {
  return apiGet(`/v1/politicians/${id}/compass`);
}

export type InsightPoint = { label: string; name?: string; x: number; y: number };
export type InsightPair = { label: string; a: { x: number; y: number }; b: { x: number; y: number } };
type XY = { x: number; y: number };
type RawPair = { label: string; party?: string; gov?: XY; opp?: XY; women?: XY; men?: XY; says?: XY; votes?: XY };
export type Insights = {
  countries: InsightPoint[]; laws: InsightPoint[]; government: InsightPair[]; gender: InsightPair[]; saysVotes: InsightPair[];
  // year -> the same chart for that year (the home page time sliders)
  countriesYears: Record<string, InsightPoint[]>; lawsYears: Record<string, InsightPoint[]>;
  governmentYears: Record<string, InsightPair[]>; genderYears: Record<string, InsightPair[]>;
};

/** The precomputed home page charts (empty lists before the first monthly run). */
export async function getInsights(): Promise<Insights> {
  const raw = await apiGet<Record<string, unknown>>("/v1/countries/insights").catch(() => ({}) as Record<string, unknown>);
  const years = <T,>(key: string, map: (rows: unknown[]) => T[]): Record<string, T[]> =>
    Object.fromEntries(Object.entries((raw[key] ?? {}) as Record<string, unknown[]>).map(([y, rows]) => [y, map(rows)]));
  const pairs = (rows: unknown, a: "gov" | "women" | "says", b: "opp" | "men" | "votes"): InsightPair[] =>
    ((rows ?? []) as RawPair[]).filter((r) => r[a] && r[b]).map((r) => ({ label: r.label, a: r[a]!, b: r[b]! }));
  return {
    countries: (raw.countries ?? []) as InsightPoint[],
    laws: (raw.laws ?? []) as InsightPoint[],
    government: pairs(raw.government, "gov", "opp"),
    gender: pairs(raw.gender, "women", "men"),
    saysVotes: pairs(raw.says_votes, "says", "votes"),
    countriesYears: years("countries_years", (r) => r as InsightPoint[]),
    lawsYears: years("laws_years", (r) => r as InsightPoint[]),
    governmentYears: years("government_years", (r) => pairs(r, "gov", "opp")),
    genderYears: years("gender_years", (r) => pairs(r, "women", "men")),
  };
}

export type HistoryPoint = { year: number; x: number; y: number };

/** Their compass position year by year (empty without a vote-based record). */
export function getPoliticianHistory(id: string): Promise<HistoryPoint[]> {
  return apiGet<HistoryPoint[]>(`/v1/politicians/${id}/history`).catch(() => []);
}

export type Changes = {
  days: number;
  movers: { id: string; name: string; country: string | null; party: string | null; from: number; to: number }[];
  parliaments: { label: string; passed: number; examples: { title: string; lean: number | null }[] }[];
  newly_placed: number;
};

/** The monthly "what changed" summary (computed with the home charts). */
export async function getChanges(): Promise<Changes | null> {
  const raw = await apiGet<Record<string, unknown>>("/v1/countries/insights").catch(() => null);
  return (raw?.changes as Changes | undefined) ?? null;
}
