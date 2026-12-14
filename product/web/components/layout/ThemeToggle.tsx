"use client";

import { Moon, Sun } from "lucide-react";

export default function ThemeToggle() {
  const toggleTheme = () => {
    const root = document.documentElement;
    const isDark = root.classList.toggle("dark");
    root.classList.toggle("light", !isDark);
    root.style.colorScheme = isDark ? "dark" : "light";
    document.querySelectorAll('meta[name="theme-color"]').forEach((meta) => {
      meta.setAttribute("content", isDark ? "#000000" : "#ecfdf5");
      meta.removeAttribute("media");
    });
    try {
      window.localStorage.setItem("theme", isDark ? "dark" : "light");
    } catch {
      return;
    }
  };

  return (
    <button
      aria-label="Toggle dark mode"
      className="flex size-8 shrink-0 items-center justify-center rounded-full text-black transition-colors hover:bg-black/5 dark:text-white dark:hover:bg-white/10"
      onClick={toggleTheme}
      title="Toggle dark mode"
      type="button"
    >
      <Moon aria-hidden="true" className="size-5 dark:hidden" />
      <Sun aria-hidden="true" className="hidden size-5 dark:block" />
    </button>
  );
}
