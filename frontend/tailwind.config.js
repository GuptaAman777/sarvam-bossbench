/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        arcade: {
          bg: "#0B0D21",
          deep: "#0D0E26",
          card: "#151836",
          cardAlt: "#1B1F44",
          border: "#2A2F5E",
          orange: "#FF6B2B",
          cyan: "#38BDF8",
          pass: "#10B981",
          warn: "#F59E0B",
          fail: "#EF4444",
        },
      },
      fontFamily: {
        pixel: ['"Press Start 2P"', '"JetBrains Mono"', "monospace"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
        sans: ['"Inter"', "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
