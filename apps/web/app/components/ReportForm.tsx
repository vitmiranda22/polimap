"use client";

import { useState } from "react";
import { API_BASE } from "@/lib/api";
import { useT } from "./I18n";

/** "Report an error": a short form whose reports land in the database for review. */
export default function ReportForm({ personId, page }: { personId?: string; page?: string }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error" | "limited">("idle");
  const [message, setMessage] = useState("");
  const [contact, setContact] = useState("");
  const [website, setWebsite] = useState(""); // honeypot

  if (state === "sent") return <p className="text-sm text-accent">{t("report.thanks")}</p>;
  if (!open)
    return (
      <button type="button" onClick={() => setOpen(true)} className="w-fit text-sm text-accent hover:underline">
        {t("report.link")}
      </button>
    );

  return (
    <form
      className="flex max-w-[560px] flex-col gap-3 border-t-2 border-ink pt-4"
      onSubmit={async (e) => {
        e.preventDefault();
        setState("sending");
        const res = await fetch(`${API_BASE}/v1/reports`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ person_id: personId ?? null, page: page ?? null, message, contact: contact || null, website }),
        }).catch(() => null);
        setState(res?.ok ? "sent" : res?.status === 429 ? "limited" : "error");
      }}
    >
      <label htmlFor="report-message" className="font-mono text-xs uppercase tracking-[0.08em] text-[#6A6458]">
        {t("report.what")}
      </label>
      <textarea
        id="report-message"
        required
        minLength={5}
        maxLength={2000}
        rows={4}
        value={message}
        onChange={(e) => setMessage(e.target.value)}
        placeholder={t("report.placeholder")}
        className="border border-[#B9B1A2] bg-white p-3"
      />
      <label htmlFor="report-contact" className="font-mono text-xs uppercase tracking-[0.08em] text-[#6A6458]">
        {t("report.email")}
      </label>
      <input
        id="report-contact"
        type="email"
        maxLength={200}
        value={contact}
        onChange={(e) => setContact(e.target.value)}
        className="h-11 border border-[#B9B1A2] bg-white px-3"
      />
      {/* hidden from people and screen readers; bots fill it */}
      <input type="text" name="website" tabIndex={-1} autoComplete="off" aria-hidden="true" value={website}
        onChange={(e) => setWebsite(e.target.value)} className="absolute left-[-9999px] h-px w-px opacity-0" />
      <div className="flex items-center gap-4">
        <button type="submit" disabled={state === "sending"} className="min-h-11 bg-ink px-5 font-semibold text-white disabled:opacity-60">
          {state === "sending" ? t("report.sending") : t("report.send")}
        </button>
        <button type="button" onClick={() => setOpen(false)} className="text-sm text-[#6A6458] hover:underline">
          {t("report.cancel")}
        </button>
        {state === "error" && <span className="text-sm text-[#A23434]">{t("report.error")}</span>}
        {state === "limited" && <span className="text-sm text-[#A23434]">{t("form.limited")}</span>}
      </div>
    </form>
  );
}
