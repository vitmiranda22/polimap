"use client";

import { useState } from "react";
import { API_BASE } from "@/lib/api";

/** "Report an error": a short form whose reports land in the database for review. */
export default function ReportForm({ personId, page }: { personId?: string; page?: string }) {
  const [open, setOpen] = useState(false);
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [message, setMessage] = useState("");
  const [contact, setContact] = useState("");

  if (state === "sent") return <p className="text-sm text-accent">Thanks — we&apos;ll check it.</p>;
  if (!open)
    return (
      <button type="button" onClick={() => setOpen(true)} className="w-fit text-sm text-accent hover:underline">
        Report an error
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
          body: JSON.stringify({ person_id: personId ?? null, page: page ?? null, message, contact: contact || null }),
        }).catch(() => null);
        setState(res?.ok ? "sent" : "error");
      }}
    >
      <label htmlFor="report-message" className="font-mono text-xs uppercase tracking-[0.08em] text-[#6A6458]">
        What&apos;s wrong?
      </label>
      <textarea
        id="report-message"
        required
        minLength={5}
        maxLength={2000}
        rows={4}
        value={message}
        onChange={(e) => setMessage(e.target.value)}
        placeholder="E.g. wrong party, wrong office, a vote that isn't theirs"
        className="border border-[#B9B1A2] bg-white p-3"
      />
      <label htmlFor="report-contact" className="font-mono text-xs uppercase tracking-[0.08em] text-[#6A6458]">
        Email (optional, if you want a reply)
      </label>
      <input
        id="report-contact"
        type="email"
        maxLength={200}
        value={contact}
        onChange={(e) => setContact(e.target.value)}
        className="h-11 border border-[#B9B1A2] bg-white px-3"
      />
      <div className="flex items-center gap-4">
        <button type="submit" disabled={state === "sending"} className="min-h-11 bg-ink px-5 font-semibold text-white disabled:opacity-60">
          {state === "sending" ? "Sending…" : "Send report"}
        </button>
        <button type="button" onClick={() => setOpen(false)} className="text-sm text-[#6A6458] hover:underline">
          Cancel
        </button>
        {state === "error" && <span className="text-sm text-[#A23434]">Couldn&apos;t send. Try again.</span>}
      </div>
    </form>
  );
}
