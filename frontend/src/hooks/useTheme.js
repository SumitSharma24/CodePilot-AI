import { useCallback, useEffect, useState } from "react";

const STORAGE_KEY = "color-scheme";

function getSystemScheme() {
  if (typeof window === "undefined" || !window.matchMedia) return "dark";
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function getInitialTheme() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored === "light" || stored === "dark" || stored === "light dark") {
      return stored;
    }
  } catch {
    // Ignore storage errors
  }
  return "dark";
}

export function useTheme() {
  const [theme, setThemeState] = useState(getInitialTheme);
  const [systemScheme, setSystemScheme] = useState(getSystemScheme);

  useEffect(() => {
    const meta = document.querySelector('meta[name="color-scheme"]');
    if (meta) {
      meta.setAttribute("content", theme);
    }
    try {
      localStorage.setItem(STORAGE_KEY, theme);
    } catch {
      // Ignore storage errors
    }
  }, [theme]);

  useEffect(() => {
    if (!window.matchMedia) return undefined;
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = (e) => setSystemScheme(e.matches ? "dark" : "light");
    mq.addEventListener("change", onChange);

    const onStorage = (e) => {
      if (e.key === STORAGE_KEY && e.newValue) {
        setThemeState(e.newValue);
      }
    };
    window.addEventListener("storage", onStorage);

    return () => {
      mq.removeEventListener("change", onChange);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  const resolvedTheme = theme === "light dark" ? systemScheme : theme;

  const setTheme = useCallback((next) => {
    setThemeState(next);
  }, []);

  const cycleTheme = useCallback(() => {
    setThemeState((prev) => {
      if (prev === "dark") return "light";
      if (prev === "light") return "light dark";
      return "dark";
    });
  }, []);

  return { theme, resolvedTheme, systemScheme, setTheme, cycleTheme };
}
