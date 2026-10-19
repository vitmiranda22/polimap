"use client";

import { useState } from "react";
import { useT } from "./I18n";

/** Shows the iframe snippet for a politician's compass, with a copy button. */
export default function EmbedButton({ src, title }: { src: string; title: string }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState(false);
  const code = `<iframe src="${src}" title="${title.replace(/"/g, "&quot;")}" width="420" height="560" style="border:0;max-width:100%" loading="lazy"></iframe>`;
  return (
    <div className="flex flex-col gap-2">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="flex min-h-11 w-fit items-center gap-2 border-2 border-ink bg-white px-4 font-semibold hover:bg-[#FBFAF7]"
      >
        <svg aria-hidden width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8">
          <path d="M5 4L1 8l4 4M11 4l4 4-4 4" />
        </svg>
        {t("embed.button")}
      </button>
      {open && (
        <div className="flex max-w-[520px] flex-col gap-2">
          <label htmlFor="embed-code" className="text-sm text-[#6A6458]">{t("embed.help")}</label>
          <textarea id="embed-code" readOnly rows={3} value={code} onFocus={(e) => e.target.select()}
            className="border border-[#B9B1A2] bg-white p-2 font-mono text-xs" />
          <button
            type="button"
            onClick={async () => {
              await navigator.clipboard.writeText(code);
              setCopied(true);
              setTimeout(() => setCopied(false), 2000);
            }}
            className="w-fit text-sm font-semibold text-accent hover:underline"
          >
            {copied ? t("share.copied") : t("embed.copy")}
          </button>
        </div>
      )}
    </div>
  );
}
