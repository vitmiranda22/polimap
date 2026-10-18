/** The website's editorial palette, so the app and the site look like one product. */
export const C = {
  ground: "#F6F3EE",
  ink: "#14161B",
  body: "#3B3830",
  muted: "#6A6458",
  rule: "#D9D2C4",
  white: "#FFFFFF",
  accent: "#0E6A5A",
  orange: "#C2571A",
  quadrants: ["#F3E6E3", "#E4E9F3", "#E3F0E9", "#F4EFDD"],
};

export const VOTE = {
  yes: { label: "Yes", bg: "#E5F3EA", fg: "#1D6B3A" },
  no: { label: "No", bg: "#FBE9E9", fg: "#A23434" },
  abstain: { label: "Abstained", bg: "#FBF3DC", fg: "#7A5A00" },
  obstruction: { label: "Obstruction", bg: "#FCEBDD", fg: "#8A4512" },
  absent: { label: "Didn't vote", bg: "#EDEFF2", fg: "#3B3830" },
} as const;
