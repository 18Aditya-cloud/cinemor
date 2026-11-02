import { createContext, useCallback, useContext, useLayoutEffect, useMemo, useRef, useState } from 'react';
import usePrefersReducedMotion from '../hooks/usePrefersReducedMotion.js';

/**
 * Light or dark for the dashboard.
 *
 * The choice is remembered in the browser (localStorage key "cm-theme"); dark is the default. The theme is applied by
 * putting data-theme="light" on the <html> element while the dashboard is open, which switches the colours defined in
 * theme.css. It is removed when you leave the dashboard, so the landing page and the log in / sign up pages always stay dark.
 */
const KEY = 'cm-theme';
const read = () => {
  try {
    return window.localStorage.getItem(KEY) === 'light' ? 'light' : 'dark';
  } catch {
    return 'dark';
  }
};

// The accent palette (the colour button at the bottom-right): remembered in "cm-accent"; violet is the default.
export const ACCENTS = [
  { id: 'violet', label: 'Violet', swatch: '#8b5cf6' },
  { id: 'ocean', label: 'Ocean blue', swatch: '#3b82f6' },
  { id: 'emerald', label: 'Emerald', swatch: '#10b981' },
  { id: 'rose', label: 'Rose', swatch: '#ec4899' },
  { id: 'sunset', label: 'Sunset', swatch: '#f97316' },
];
const ACCENT_KEY = 'cm-accent';
const readAccent = () => {
  try {
    const saved = window.localStorage.getItem(ACCENT_KEY);
    return ACCENTS.some((a) => a.id === saved) ? saved : 'violet';
  } catch {
    return 'violet';
  }
};

const ThemeContext = createContext({ theme: 'dark', toggle: () => {}, accent: 'violet', setAccent: () => {} });

export function ThemeProvider({ children }) {
  const [theme, setTheme] = useState(read);
  const [accent, setAccentState] = useState(readAccent);
  const reduced = usePrefersReducedMotion();
  const fadeTimer = useRef(0);

  // before the browser paints, so there is never a flash of the wrong theme
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);
  useLayoutEffect(() => {
    const root = document.documentElement;
    if (accent === 'violet') delete root.dataset.accent;
    else root.dataset.accent = accent;
  }, [accent]);
  useLayoutEffect(
    () => () => {
      clearTimeout(fadeTimer.current);
      document.documentElement.classList.remove('cm-theme-fade', 'cm-accent-fade');
      delete document.documentElement.dataset.theme;
      delete document.documentElement.dataset.accent;
    },
    [],
  );

  const toggle = useCallback(() => {
    if (!reduced) {
      // let the colours fade for a moment instead of jumping
      const root = document.documentElement;
      root.classList.add('cm-theme-fade');
      clearTimeout(fadeTimer.current);
      fadeTimer.current = setTimeout(() => root.classList.remove('cm-theme-fade'), 450);
    }
    setTheme((current) => {
      const next = current === 'dark' ? 'light' : 'dark';
      try {
        window.localStorage.setItem(KEY, next);
      } catch {
        /* the choice lasts until the page is closed */
      }
      return next;
    });
  }, [reduced]);

  const setAccent = useCallback(
    (next) => {
      if (!reduced) {
        const root = document.documentElement;
        root.classList.add('cm-accent-fade');
        clearTimeout(fadeTimer.current);
        fadeTimer.current = setTimeout(() => root.classList.remove('cm-accent-fade'), 650);
      }
      setAccentState(next);
      try {
        window.localStorage.setItem(ACCENT_KEY, next);
      } catch {
        /* the choice lasts until the page is closed */
      }
    },
    [reduced],
  );

  const value = useMemo(() => ({ theme, toggle, accent, setAccent }), [theme, toggle, accent, setAccent]);
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export const useTheme = () => useContext(ThemeContext);
