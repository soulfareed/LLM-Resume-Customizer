import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: "#f5f1e8",
        cream: "#fbf9f3",
        ink: {
          DEFAULT: "#1c1915",
          soft: "#45403a",
          muted: "#7a7267",
          faint: "#a49a8d",
        },
        line: "#e4ddd0",
        accent: {
          DEFAULT: "#b45309",
          soft: "#f6e7d4",
          dark: "#8f4106",
        },
        sage: {
          DEFAULT: "#486044",
          soft: "#e9efe3",
        },
      },
      fontFamily: {
        sans: ["var(--font-sans)", "ui-sans-serif", "system-ui", "sans-serif"],
        serif: ["var(--font-serif)", "Georgia", "serif"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(28,25,21,0.04), 0 12px 32px -18px rgba(28,25,21,0.22)",
        paper: "0 1px 2px rgba(28,25,21,0.05), 0 24px 60px -30px rgba(28,25,21,0.28)",
        lift: "0 18px 40px -18px rgba(28,25,21,0.35)",
      },
      keyframes: {
        "fade-up": {
          from: { opacity: "0", transform: "translateY(14px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        "fade-in": {
          from: { opacity: "0" },
          to: { opacity: "1" },
        },
        "soft-pulse": {
          "0%, 100%": { opacity: "0.55" },
          "50%": { opacity: "1" },
        },
        shimmer: {
          "0%": { backgroundPosition: "200% 0" },
          "100%": { backgroundPosition: "-200% 0" },
        },
      },
      animation: {
        "fade-up": "fade-up 0.55s cubic-bezier(0.22, 1, 0.36, 1) both",
        "fade-in": "fade-in 0.4s ease-out both",
        "soft-pulse": "soft-pulse 1.8s ease-in-out infinite",
        shimmer: "shimmer 1.8s linear infinite",
      },
    },
  },
  plugins: [],
};

export default config;
