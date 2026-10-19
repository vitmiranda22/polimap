"use client";

import { useState } from "react";
import { API_BASE } from "@/lib/api";
import { useT } from "./I18n";

const label = "font-mono text-xs uppercase tracking-[0.08em] text-[#6A6458]";
const box = "h-11 border border-[#B9B1A2] bg-white px-3";

/** "Suggest a politician": goes to a review list; the monthly update looks each name up. */
export default function SuggestForm({ initialName = "" }: { initialName?: string }) {
  const t = useT();
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error" | "limited">("idle");
  const [f, setF] = useState({ name: initialName, country: "", link: "", note: "", contact: "", website: "" });
  const field = (k: keyof typeof f) => ({ value: f[k], onChange: (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value }) });

  if (state === "sent") return <p className="text-accent">{t("suggest.thanks")}</p>;

  return (
    <form
      className="relative flex max-w-[560px] flex-col gap-3"
      onSubmit={async (e) => {
        e.preventDefault();
        setState("sending");
        const res = await fetch(`${API_BASE}/v1/suggestions`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(Object.fromEntries(Object.entries(f).map(([k, v]) => [k, v.trim() || null]))),
        }).catch(() => null);
        setState(res?.ok ? "sent" : res?.status === 429 ? "limited" : "error");
      }}
    >
      <label htmlFor="suggest-name" className={label}>{t("suggest.name")}</label>
      <input id="suggest-name" required minLength={3} maxLength={150} className={box} {...field("name")} />
      <label htmlFor="suggest-country" className={label}>{t("suggest.country")}</label>
      <input id="suggest-country" maxLength={80} className={box} {...field("country")} />
      <label htmlFor="suggest-link" className={label}>{t("suggest.link")}</label>
      <input id="suggest-link" type="url" maxLength={300} placeholder="https://" className={box} {...field("link")} />
      <label htmlFor="suggest-note" className={label}>{t("suggest.note")}</label>
      <textarea id="suggest-note" rows={3} maxLength={1000} className="border border-[#B9B1A2] bg-white p-3" {...field("note")} />
      <label htmlFor="suggest-contact" className={label}>{t("report.email")}</label>
      <input id="suggest-contact" type="email" maxLength={200} className={box} {...field("contact")} />
      {/* hidden from people and screen readers; bots fill it */}
      <input type="text" name="website" tabIndex={-1} autoComplete="off" aria-hidden="true" className="absolute left-[-9999px] h-px w-px opacity-0" {...field("website")} />
      <div className="flex items-center gap-4">
        <button type="submit" disabled={state === "sending"} className="min-h-11 bg-ink px-5 font-semibold text-white disabled:opacity-60">
          {state === "sending" ? t("report.sending") : t("suggest.send")}
        </button>
        {state === "error" && <span className="text-sm text-[#A23434]">{t("report.error")}</span>}
        {state === "limited" && <span className="text-sm text-[#A23434]">{t("form.limited")}</span>}
      </div>
    </form>
  );
}
