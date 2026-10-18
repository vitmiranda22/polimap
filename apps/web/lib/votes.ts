/** How each vote option is labelled and colored. Shared by server and client
 *  components (a plain object exported from a "use client" file reaches server
 *  components only as a reference, not the object). */
import type { Key } from "./i18n";

export const VOTE_BADGE: Record<string, { label: Key; className: string }> = {
  yes: { label: "vote.yes", className: "bg-[#E5F3EA] text-[#1D6B3A]" },
  no: { label: "vote.no", className: "bg-[#FBE9E9] text-[#A23434]" },
  abstain: { label: "vote.abstain", className: "bg-[#FBF3DC] text-[#7A5A00]" },
  obstruction: { label: "vote.obstruction", className: "bg-[#FCEBDD] text-[#8A4512]" },
  absent: { label: "vote.absent", className: "bg-hairline text-body" },
};
