/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
      },
      colors: {
        brand: {
          950: "#0B162C",
          900: "#0F172A",
          800: "#1E3A8A",
          700: "#1D4ED8",
          100: "#DBEAFE",
        },
      },
    },
  },
  plugins: [],
};
