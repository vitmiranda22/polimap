import { cookies, headers } from "next/headers";
import { DEFAULT_LANG, formatNumber, isLang, translate, type Lang, type T } from "./i18n";

/** The reader's language: their choice (cookie), else their browser's, else English. */
export async function getLang(): Promise<Lang> {
  const chosen = (await cookies()).get("lang")?.value;
  if (isLang(chosen)) return chosen;
  const accept = (await headers()).get("accept-language") ?? "";
  const browser = accept.split(",").map((part) => part.trim().slice(0, 2).toLowerCase()).find(isLang);
  return browser ?? DEFAULT_LANG;
}

export async function getNum(): Promise<(n: number) => string> {
  const lang = await getLang();
  return (n) => formatNumber(lang, n);
}

export async function getT(): Promise<T> {
  const lang = await getLang();
  return (key, vars) => translate(lang, key, vars);
}
