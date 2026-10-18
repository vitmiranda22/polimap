import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ground: "#F3F5F8",
        ink: "#12151C",
        body: "#39404E",
        muted: "#586072",
        line: "#DCE1E8",
        hairline: "#EDF0F4",
        accent: { DEFAULT: "#0E6A5A", dark: "#0A4F43", soft: "#E3F1EE" },
        dem: "#2A78D6",
        rep: "#E34948",
        other: "#8C8B86",
      },
      fontFamily: {
        display: ["var(--font-display)", "system-ui", "sans-serif"],
        sans: ["var(--font-body)", "Segoe UI", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
