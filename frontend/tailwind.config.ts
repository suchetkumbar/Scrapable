import type { Config } from "tailwindcss";
import animate from "tailwindcss-animate";

const token = (name: string) => `hsl(var(--${name}) / <alpha-value>)`;

export default {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["'Schibsted Grotesk Variable'", "system-ui", "sans-serif"],
        mono: ["'JetBrains Mono Variable'", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      // A 1.25 modular scale from a 16px body size.
      fontSize: {
        xs: ["0.8rem", { lineHeight: "1.45" }],
        sm: ["0.875rem", { lineHeight: "1.5" }],
        base: ["1rem", { lineHeight: "1.55" }],
        lg: ["1.25rem", { lineHeight: "1.4" }],
        xl: ["1.5625rem", { lineHeight: "1.25" }],
        "2xl": ["1.953rem", { lineHeight: "1.15" }],
        "3xl": ["2.441rem", { lineHeight: "1.08" }],
        "4xl": ["3.052rem", { lineHeight: "1.02" }],
      },
      colors: {
        border: token("border"),
        input: token("input"),
        ring: token("ring"),
        background: token("background"),
        surface: token("surface"),
        card: token("card"),
        foreground: token("foreground"),
        muted: { foreground: token("muted-foreground") },
        primary: { DEFAULT: token("primary"), foreground: token("primary-foreground") },
        mark: { DEFAULT: token("mark"), foreground: token("mark-foreground") },
        destructive: { DEFAULT: token("destructive"), foreground: token("destructive-foreground") },
        success: token("success"),
        // Aliases used by the shared UI primitives.
        popover: { DEFAULT: token("card"), foreground: token("foreground") },
      },
      borderRadius: {
        lg: "var(--radius)",
        md: "calc(var(--radius) - 2px)",
        sm: "calc(var(--radius) - 4px)",
      },
      maxWidth: {
        prose: "68ch",
      },
    },
  },
  plugins: [animate],
} satisfies Config;
