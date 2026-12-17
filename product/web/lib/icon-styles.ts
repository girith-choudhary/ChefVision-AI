import { cn } from "@/lib/utils";

/** Shared icon size for controls in the app chrome and chat bar. */
export const iconSize = "size-5";

/** Round icon button base: 32px target with a centered 20px icon. */
export const iconButton = cn(
  "flex size-8 shrink-0 items-center justify-center rounded-full",
  "transition-colors duration-150 ease-[cubic-bezier(0.23,1,0.32,1)]",
  "focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-blue-500/60",
);

/** Icon button with no resting background, used for chrome actions. */
export const iconButtonGhost = cn(
  iconButton,
  "text-black hover:bg-black/5 dark:text-white dark:hover:bg-white/10",
);

/** Icon button with a subtle resting background, used for prompt actions. */
export const iconButtonSubtle = cn(
  iconButton,
  "bg-black/5 text-black/60 hover:bg-black/10 hover:text-black",
  "dark:bg-white/10 dark:text-white/60 dark:hover:bg-white/15 dark:hover:text-white",
);
