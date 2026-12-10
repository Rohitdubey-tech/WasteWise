import { useCallback, useState } from "react";
import { applyTheme } from "../charts/palette";

const KEY = "wastewise.theme";

function initial() {
  const saved = localStorage.getItem(KEY);
  if (saved === "light" || saved === "dark") return saved;
  return window.matchMedia?.("(prefers-color-scheme: light)").matches ? "light" : "dark";
}

/** Theme state; applies the chart palette and the html data-theme attribute. */
export function useTheme() {
  const [theme, setTheme] = useState(() => {
    const t = initial();
    applyTheme(t);
    document.documentElement.dataset.theme = t;
    return t;
  });
  const toggle = useCallback(() => {
    setTheme((t) => {
      const next = t === "dark" ? "light" : "dark";
      applyTheme(next);
      document.documentElement.dataset.theme = next;
      localStorage.setItem(KEY, next);
      return next;
    });
  }, []);
  return { theme, toggle };
}
