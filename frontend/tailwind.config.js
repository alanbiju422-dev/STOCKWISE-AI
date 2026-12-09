/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      colors: {
        canvas: {
          light: '#F8FAFC',
          dark: '#0B0F17',
        },
        surface: {
          light: '#FFFFFF',
          dark: '#111827',
        },
        accent: {
          50: '#ECFDF5',
          500: '#0D9488',
          600: '#0F766E',
          700: '#115E59',
        },
      },
    },
  },
  plugins: [],
};
