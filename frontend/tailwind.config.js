/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        headline: ['Plus Jakarta Sans', 'Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      colors: {
        canvas: '#FAF9F6',
        surface: '#FFFFFF',
        subtle: '#F4F4F0',
        pill: '#EDEEEA',
        ink: '#1C1B18',
        muted: '#5C605C',
        hairline: '#E6E4DD',
        cobalt: '#0053DC',
        emeraldAccent: '#006D4B',
      },
    },
  },
  plugins: [],
}
