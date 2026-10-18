/** How each vote option is labelled and colored. Shared by server and client
 *  components (a plain object exported from a "use client" file reaches server
 *  components only as a reference, not the object). */
export const VOTE_BADGE: Record<string, { label: string; className: string }> = {
  yes: { label: "Yes", className: "bg-[#E5F3EA] text-[#1D6B3A]" },
  no: { label: "No", className: "bg-[#FBE9E9] text-[#A23434]" },
  abstain: { label: "Abstained", className: "bg-[#FBF3DC] text-[#7A5A00]" },
  obstruction: { label: "Obstruction", className: "bg-[#FCEBDD] text-[#8A4512]" },
  absent: { label: "Didn't vote", className: "bg-hairline text-body" },
};
