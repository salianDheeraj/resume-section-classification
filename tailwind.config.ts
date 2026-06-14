import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{js,ts,jsx,tsx,mdx}", "./frontend/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          50: "#f6f7fb",
          100: "#e8ebf3",
          200: "#c5cce0",
          300: "#9ca8c8",
          400: "#7484ad",
          500: "#4d5c8a",
          600: "#36446d",
          700: "#24304b",
          800: "#151d31",
          900: "#0c111d",
        },
        accent: {
          50: "#f3faf8",
          100: "#d7f2eb",
          200: "#a9e3d4",
          300: "#73cfb5",
          400: "#47b690",
          500: "#258a6f",
          600: "#1e6e58",
          700: "#175544",
          800: "#113c31",
          900: "#0a241d",
        },
      },
      boxShadow: {
        halo: "0 0 0 1px rgba(255,255,255,0.08), 0 24px 80px rgba(0,0,0,0.35)",
      },
      keyframes: {
        fadeUp: {
          "0%": { opacity: "0", transform: "translateY(10px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        fadeUp: "fadeUp 220ms ease-out",
      },
    },
  },
  plugins: [],
};

export default config;
