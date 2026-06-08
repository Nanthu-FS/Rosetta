import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // "Translation instrument" palette — deep OLED slate + single verified-green accent
        ink: {
          900: "#06080D", // near-black canvas
          850: "#0A0E16",
          800: "#0E141F", // panel
          750: "#131A27",
          700: "#1A2333", // raised
          600: "#243044",
        },
        line: "#1E2A3D",
        fog: { 1: "#5A6B85", 2: "#8A9CB8", 3: "#C2D0E6" },
        verify: { DEFAULT: "#34E5A0", dim: "#1F8F66", glow: "#34E5A033" },
        fail: { DEFAULT: "#FF5C72", dim: "#B23347" },
        warn: { DEFAULT: "#FFC15A", dim: "#B2862F" },
        signal: "#5B8CFF", // info / source side
      },
      fontFamily: {
        sans: ["var(--font-geist-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-geist-mono)", "ui-monospace", "monospace"],
      },
      boxShadow: {
        panel: "0 1px 0 0 rgba(255,255,255,0.03) inset, 0 8px 30px -12px rgba(0,0,0,0.8)",
        glow: "0 0 0 1px #34E5A033, 0 0 24px -6px #34E5A055",
      },
      keyframes: {
        "fade-up": {
          "0%": { opacity: "0", transform: "translateY(6px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        "pulse-soft": {
          "0%,100%": { opacity: "1" },
          "50%": { opacity: "0.45" },
        },
        sweep: {
          "0%": { transform: "translateX(-100%)" },
          "100%": { transform: "translateX(100%)" },
        },
      },
      animation: {
        "fade-up": "fade-up 0.35s cubic-bezier(0.16,1,0.3,1) both",
        "pulse-soft": "pulse-soft 1.4s ease-in-out infinite",
        sweep: "sweep 1.6s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};

export default config;
