"use client";

import { useRouter } from "next/navigation";
import { LANGS, type Lang } from "@/lib/i18n";
import { useLang, useT } from "./I18n";

/** Language picker: remembers the choice for a year and re-renders the page in it. */
export default function LanguageSwitch() {
  const router = useRouter();
  const lang = useLang();
  const t = useT();
  return (
    <label className="flex items-center gap-2">
      <span className="sr-only">{t("nav.language")}</span>
      <select
        value={lang}
        onChange={(e) => {
          document.cookie = `lang=${e.target.value as Lang}; path=/; max-age=31536000; samesite=lax`;
          router.refresh();
        }}
        className="min-h-11 border border-[#B9B1A2] bg-white px-2 text-sm"
      >
        {Object.entries(LANGS).map(([code, name]) => (
          <option key={code} value={code}>
            {name}
          </option>
        ))}
      </select>
    </label>
  );
}
