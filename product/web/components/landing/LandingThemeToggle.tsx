"use client";

import { useEffect, useState } from "react";
import { Moon, Sun } from "lucide-react";

export default function LandingThemeToggle() {
  const [dark, setDark] = useState(false);

  useEffect(() => {
    setDark(document.documentElement.classList.contains("dark"));
  }, []);

  const toggleTheme = () => {
    const root = document.documentElement;
    const next = !root.classList.contains("dark");
    root.classList.toggle("dark", next);
    root.classList.toggle("light", !next);
    root.style.colorScheme = next ? "dark" : "light";
    document.querySelectorAll('meta[name="theme-color"]').forEach((meta) => {
      meta.setAttribute("content", next ? "#0a0a0a" : "#ffffff");
      meta.removeAttribute("media");
    });
    try {
      window.localStorage.setItem("theme", next ? "dark" : "light");
    } catch {
      return;
    }
    setDark(next);
  };

  return (
    <button
      aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
      className="flex size-10 shrink-0 items-center justify-center rounded-[8px] text-[color:var(--l-muted)] transition-colors duration-150 hover:bg-[color:var(--l-surface)] hover:text-[color:var(--l-fg)]"
      onClick={toggleTheme}
      title={dark ? "Switch to light mode" : "Switch to dark mode"}
      type="button"
    >
      {dark ? <Sun aria-hidden="true" className="size-4" /> : <Moon aria-hidden="true" className="size-4" />}
    </button>
  );
}
