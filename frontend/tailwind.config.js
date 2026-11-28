/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: '#FFFFFF',
        surface: '#F8FAFC',
        border: '#E5E7EB',
        ink: '#111111',
        muted: '#4B5563',
        primary: {
          DEFAULT: '#1D4ED8',
          hover: '#1E40AF',
        },
        // Orange #EA580C is the accent (borders, icons). Orange TEXT on white or
        // on #FFF7ED fails WCAG AA at body size, so text uses the darker shade.
        attention: {
          DEFAULT: '#EA580C',
          text: '#9A3412',
          bg: '#FFF7ED',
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
        card: '12px',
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
