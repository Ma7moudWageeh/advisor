import type { Config } from "tailwindcss";
import forms from "@tailwindcss/forms";
import advisorPreset from "./src/theme/tailwind.preset";

const config: Config = {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: "class",
  presets: [advisorPreset as Config],
  plugins: [forms],
};

export default config;
