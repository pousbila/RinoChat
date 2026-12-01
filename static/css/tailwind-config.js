/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "../templates/**/*.html",
    "../templates/**/*.dj"
  ],
  theme: {
    extend: {
      colors: {
        // RinoChat custom colors from CHARTE.md
        bg: {
          DEFAULT: 'var(--color-bg)',
          light: '#F1EFE8',
          dark: '#0F1115',
        },
        surface: {
          DEFAULT: 'var(--color-surface)',
          alt: 'var(--color-surface-alt)',
        },
        primary: {
          DEFAULT: 'var(--color-primary)',
          dark: 'var(--color-primary-dark)',
          light: 'var(--color-primary-light)',
        },
        bubble: {
          out: 'var(--color-bubble-out)',
          'out-text': 'var(--color-bubble-out-text)',
          in: 'var(--color-bubble-in)',
          'in-text': 'var(--color-bubble-in-text)',
        },
        text: {
          DEFAULT: 'var(--color-text)',
          secondary: 'var(--color-text-secondary)',
        },
        border: 'var(--color-border)',
        danger: 'var(--color-danger)',
        warning: 'var(--color-warning)',
        info: 'var(--color-info)',
        success: 'var(--color-success)',
        overlay: 'var(--color-overlay)',
      },
      fontFamily: {
        sans: ['var(--font-family)', 'sans-serif'],
      },
      borderRadius: {
        sm: 'var(--radius-sm)',
        md: 'var(--radius-md)',
        lg: 'var(--radius-lg)',
        full: 'var(--radius-full)',
      },
      spacing: {
        xs: 'var(--spacing-xs)',
        sm: 'var(--spacing-sm)',
        md: 'var(--spacing-md)',
        lg: 'var(--spacing-lg)',
        xl: 'var(--spacing-xl)',
      },
    },
  },
  plugins: [require("daisyui")],
  daisyui: {
    themes: [
      {
        light: {
          ...require("daisyui/src/theming/themes")["light"],
          "primary": "#00A8C6",
          "secondary": "#52606D",
          "accent": "#22D3EE",
          "neutral": "#1A1A1A",
          "base-100": "#FFFFFF",
          "info": "#2563EB",
          "success": "#16A34A",
          "warning": "#D97706",
          "error": "#DC2626",
        },
        dark: {
          ...require("daisyui/src/theming/themes")["dark"],
          "primary": "#22D3EE",
          "secondary": "#94A3A8",
          "accent": "#67E8F9",
          "neutral": "#E5E7EB",
          "base-100": "#1A1D23",
          "info": "#3B82F6",
          "success": "#22C55E",
          "warning": "#F59E0B",
          "error": "#EF4444",
        },
      },
    ],
  },
}
