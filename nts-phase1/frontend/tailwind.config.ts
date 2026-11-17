import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#0E1116",
        panel: "#151A21",
        "panel-2": "#1A2029",
        line: "#262E38",
        fg: "#E6E9EE",
        muted: "#8B96A3",
        accent: "#4FD8C4",
        warn: "#F5A623",
        danger: "#F0555C",
        ok: "#3ECF8E",
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      borderRadius: { DEFAULT: "6px", md: "6px", lg: "8px" },
    },
  },
  plugins: [],
};
export default config;
