/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // Earthy greens: dark green for action, light green for soft fills, cream behind.
        bg: '#F6F1E5',
        surface: '#FFFFFF',
        soft: '#DCE8DC',
        border: '#E2DCCB',
        ink: '#14241B',
        muted: '#4C5B51',
        primary: {
          DEFAULT: '#174B35',
          hover: '#0F3827',
        },
        // Terracotta, only for what needs attention. Text uses the dark shade (WCAG AA).
        attention: {
          DEFAULT: '#C2661F',
          text: '#8A3B0C',
          bg: '#FDEEDD',
        },
      },
      fontFamily: {
        sans: ['system-ui', '"Noto Sans"', '"Noto Sans Devanagari"', 'sans-serif'],
      },
      fontSize: {
        // Sizes come from index.css, where Hindi gets larger text.
        // Line height 1.6 leaves room for Devanagari vowel signs above and below.
        base: ['var(--text-base)', { lineHeight: '1.6' }],
        small: ['var(--text-small)', { lineHeight: '1.6' }],
        'heading-lg': ['28px', { lineHeight: '1.5' }],
        'heading-md': ['24px', { lineHeight: '1.5' }],
      },
      borderRadius: {
        card: '16px',
      },
      boxShadow: {
        card: '0 1px 2px rgba(23, 75, 53, 0.05), 0 4px 16px rgba(23, 75, 53, 0.07)',
        bar: '0 -4px 20px rgba(23, 75, 53, 0.08)',
      },
      maxWidth: {
        content: '480px',
      },
      minHeight: {
        tap: '48px',
      },
      transitionDuration: {
        DEFAULT: '150ms',
      },
    },
  },
  plugins: [],
};
