import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        valorant: {
          red: "#FF4655",
          dark: "#0F1923",
          darker: "#0D1117",
          card: "#1A2332",
          border: "#2A3A4A",
          text: "#ECE8E1",
          muted: "#7A8C9E",
        },
      },
    },
  },
  plugins: [],
};

export default config;
