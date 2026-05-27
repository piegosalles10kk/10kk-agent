import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#172026",
        panel: "#f5f7f8",
        line: "#d9e0e3",
        signal: "#0f8b8d",
        warning: "#d9911a",
        danger: "#c94c4c"
      }
    }
  },
  plugins: []
} satisfies Config;

