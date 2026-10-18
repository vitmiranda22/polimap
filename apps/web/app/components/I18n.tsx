"use client";

import { createContext, useContext } from "react";
import { DEFAULT_LANG, formatNumber, translate, type Lang, type T } from "@/lib/i18n";

const LangContext = createContext<Lang>(DEFAULT_LANG);

/** Gives client components the reader's language (chosen on the server). */
export function I18nProvider({ lang, children }: { lang: Lang; children: React.ReactNode }) {
  return <LangContext.Provider value={lang}>{children}</LangContext.Provider>;
}

export function useLang(): Lang {
  return useContext(LangContext);
}

export function useNum(): (n: number) => string {
  const lang = useContext(LangContext);
  return (n) => formatNumber(lang, n);
}

export function useT(): T {
  const lang = useContext(LangContext);
  return (key, vars) => translate(lang, key, vars);
}
