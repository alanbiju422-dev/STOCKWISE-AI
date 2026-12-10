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
          light: '#F7F8FA',
          dark: '#0B0D10',
        },
        surface: {
          light: '#FFFFFF',
          dark: '#14171C',
        },
        accent: {
          50: '#F0FDF4',
          500: '#16A34A',
          600: '#15803D',
          700: '#166534',
        },
        gain: {
          light: '#15803D',
          DEFAULT: '#16A34A',
          dark: '#4ADE80',
        },
        loss: {
          light: '#B91C1C',
          DEFAULT: '#DC2626',
          dark: '#F87171',
        },
      },
    },
  },
  plugins: [],
};
