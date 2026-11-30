import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        bg: "#0a0e14",
        panel: "#111722",
        panel2: "#161d2b",
        border: "#232c3d",
        accent: "#3ddc97",
        accent2: "#5eb3ff",
        warn: "#ffb454",
        danger: "#ff5c5c",
        muted: "#6b7686",
      },
      fontFamily: {
        mono: ["JetBrains Mono", "Fira Code", "monospace"],
      },
    },
  },
  plugins: [],
};
export default config;
