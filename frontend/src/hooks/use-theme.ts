import { useSyncExternalStore } from "react";

type Theme = "light" | "dark";

const storageKey = "theme";
const listeners = new Set<() => void>();

function initialTheme(): Theme {
  try {
    const saved = localStorage.getItem(storageKey);
    if (saved === "light" || saved === "dark") return saved;
  } catch {
    // The theme still works when storage is unavailable.
  }
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

let theme = initialTheme();
document.documentElement.classList.toggle("dark", theme === "dark");

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useTheme() {
  const current = useSyncExternalStore(subscribe, () => theme);
  return {
    theme: current,
    toggleTheme() {
      theme = theme === "light" ? "dark" : "light";
      document.documentElement.classList.toggle("dark", theme === "dark");
      try {
        localStorage.setItem(storageKey, theme);
      } catch {
        // Keep the selection for the current tab.
      }
      listeners.forEach((listener) => listener());
    },
  };
}
