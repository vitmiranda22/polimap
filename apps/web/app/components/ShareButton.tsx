"use client";

import { useState } from "react";
import { useT } from "./I18n";

/** Opens the device's share sheet (phones), else copies the page link. */
export default function ShareButton({ title }: { title: string }) {
  const t = useT();
  const [copied, setCopied] = useState(false);
  return (
    <button
      type="button"
      onClick={async () => {
        const url = window.location.href;
        if (navigator.share) {
          await navigator.share({ title, url }).catch(() => undefined);
          return;
        }
        await navigator.clipboard.writeText(url);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      }}
      className="flex min-h-11 w-fit items-center gap-2 border-2 border-ink bg-white px-4 font-semibold hover:bg-[#FBFAF7]"
    >
      <svg aria-hidden width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8">
        <path d="M8 10V2M5 5l3-3 3 3M3 9v5h10V9" />
      </svg>
      {copied ? t("share.copied") : t("share.button")}
    </button>
  );
}
