"use client";

import { Moon, Sun } from "lucide-react";

import { iconButtonGhost, iconSize } from "@/lib/icon-styles";
import { cn } from "@/lib/utils";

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
      className={iconButtonGhost}
      onClick={toggleTheme}
      title="Toggle dark mode"
      type="button"
    >
      <Moon aria-hidden="true" className={cn(iconSize, "dark:hidden")} />
      <Sun aria-hidden="true" className={cn(iconSize, "hidden dark:block")} />
    </button>
  );
}
