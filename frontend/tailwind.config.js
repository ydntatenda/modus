/** @type {import('tailwindcss').Config} */
// Mirrors the CSS variables in src/styles/tokens.css one for one, so a
// Tailwind class and a hand-written rule always agree and both follow the
// theme. Add a token in both places or in neither.
const v = (name) => `var(--${name})`;

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: ["selector", '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        bg: v("bg"),
        card: v("card"),
        ink: { DEFAULT: v("ink"), 2: v("ink-2"), 3: v("ink-3") },
        "on-ink": v("on-ink"),
        line: { DEFAULT: v("line"), strong: v("line-strong") },
        fill: { DEFAULT: v("fill"), strong: v("fill-strong") },
        blue: { DEFAULT: v("blue"), text: v("blue-text"), soft: v("blue-soft") },
        amber: { DEFAULT: v("amber"), soft: v("amber-soft"), bar: v("amber-bar") },
        "grey-bar": v("grey-bar"),
        danger: { DEFAULT: v("danger"), soft: v("danger-soft") },
        focus: v("focus"),
      },
      fontFamily: {
        sans: v("font-sans"),
        mono: v("font-mono"),
      },
      letterSpacing: { tight: v("tracking-tight") },
      borderRadius: { sm: v("r-sm"), md: v("r-md"), lg: v("r-lg"), pill: v("r-pill") },
      boxShadow: { ring: v("ring"), "ring-strong": v("ring-strong"), lift: v("lift") },
      transitionTimingFunction: { modus: v("ease") },
    },
  },
  plugins: [],
};
