import type { Transition } from "motion/react";

/** Session menu drawer: main content slides down as it opens, up as it closes. */
export const MENU_PANEL_TRANSITION: Transition = {
  duration: 0.22,
  ease: [0.4, 0, 0.2, 1],
};
