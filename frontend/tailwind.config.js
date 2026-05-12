/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx}",
    "./components/**/*.{js,ts,jsx,tsx}",
    "./lib/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: {
          DEFAULT: "#0a0a0a",
          subtle: "#0f0f0f",
          card: "#161616",
        },
        text: {
          DEFAULT: "#fafafa",
          muted: "#9ca3af",
          dim: "#6b7280",
        },
        accent: {
          green: "#4ade80",
          red: "#f87171",
          amber: "#facc15",
          blue: "#60a5fa",
        },
      },
      fontFamily: {
        mono: ["JetBrains Mono", "monospace"],
      },
    },
  },
  plugins: [],
};
