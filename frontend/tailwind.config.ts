import type { Config } from "tailwindcss";

export default {
  darkMode: "class",
  content: ["./src/**/*.{ts,tsx,js,jsx,mdx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          "Inter",
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "Helvetica Neue",
          "Arial",
          "sans-serif",
        ],
        display: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
      },
      colors: {
        brand: {
          50: "#e7f9f6",
          100: "#c8f1e9",
          200: "#90e3d4",
          300: "#5cd5be",
          400: "#2dc8a9",
          500: "#09bb9c",
          600: "#078d76",
          700: "#055e4f",
          800: "#033a31",
          900: "#011f1a",
        },
        accent: {
          50: "#eff6ff",
          100: "#dbeafe",
          200: "#bfdbfe",
          300: "#93c5fd",
          400: "#60a5fa",
          500: "#3b82f6",
          600: "#2563eb",
          700: "#1d4ed8",
          800: "#1e40af",
          900: "#1e3a8a",
        },
        surface: {
          DEFAULT: "#f8f9fb",
          dark: "#0f1115",
        },
      },
      boxShadow: {
        soft: "0 1px 2px rgba(15, 17, 21, 0.04), 0 1px 1px rgba(15, 17, 21, 0.03)",
        card: "0 2px 6px rgba(15, 17, 21, 0.05), 0 1px 2px rgba(15, 17, 21, 0.04)",
        lift: "0 12px 32px -8px rgba(15, 17, 21, 0.18), 0 4px 12px rgba(15, 17, 21, 0.08)",
        glow: "0 0 0 4px rgba(9, 187, 156, 0.18)",
        "glow-rose": "0 0 0 4px rgba(244, 63, 94, 0.18)",
      },
      backgroundImage: {
        "gradient-brand": "linear-gradient(135deg, #09bb9c 0%, #2dc8a9 60%, #5cd5be 100%)",
        "gradient-accent": "linear-gradient(135deg, #3b82f6 0%, #6366f1 100%)",
        "gradient-mesh":
          "radial-gradient(at 0% 0%, rgba(9,187,156,0.18) 0px, transparent 50%), radial-gradient(at 100% 0%, rgba(99,102,241,0.12) 0px, transparent 50%), radial-gradient(at 50% 100%, rgba(34,197,94,0.10) 0px, transparent 50%)",
      },
      borderRadius: {
        xl: "0.875rem",
        "2xl": "1.125rem",
      },
      keyframes: {
        "fade-in": { "0%": { opacity: "0" }, "100%": { opacity: "1" } },
        "fade-in-up": {
          "0%": { opacity: "0", transform: "translateY(8px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        "fade-in-down": {
          "0%": { opacity: "0", transform: "translateY(-8px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        "slide-in-right": {
          "0%": { transform: "translateX(100%)", opacity: "0" },
          "100%": { transform: "translateX(0)", opacity: "1" },
        },
        "slide-in-left": {
          "0%": { transform: "translateX(-12px)", opacity: "0" },
          "100%": { transform: "translateX(0)", opacity: "1" },
        },
        "scale-in": {
          "0%": { opacity: "0", transform: "scale(0.96)" },
          "100%": { opacity: "1", transform: "scale(1)" },
        },
        shimmer: {
          "0%": { backgroundPosition: "-400px 0" },
          "100%": { backgroundPosition: "400px 0" },
        },
        "pulse-soft": { "0%, 100%": { opacity: "1" }, "50%": { opacity: "0.55" } },
        "bounce-soft": {
          "0%, 100%": { transform: "translateY(0)" },
          "50%": { transform: "translateY(-3px)" },
        },
      },
      animation: {
        "fade-in": "fade-in 0.18s ease-out",
        "fade-in-up": "fade-in-up 0.24s cubic-bezier(0.16, 1, 0.3, 1)",
        "fade-in-down": "fade-in-down 0.24s cubic-bezier(0.16, 1, 0.3, 1)",
        "slide-in-right": "slide-in-right 0.28s cubic-bezier(0.16, 1, 0.3, 1)",
        "slide-in-left": "slide-in-left 0.22s cubic-bezier(0.16, 1, 0.3, 1)",
        "scale-in": "scale-in 0.18s cubic-bezier(0.16, 1, 0.3, 1)",
        shimmer: "shimmer 1.6s linear infinite",
        "pulse-soft": "pulse-soft 1.8s ease-in-out infinite",
        "bounce-soft": "bounce-soft 1.2s ease-in-out infinite",
      },
      transitionTimingFunction: { spring: "cubic-bezier(0.16, 1, 0.3, 1)" },
    },
  },
  plugins: [],
} satisfies Config;
