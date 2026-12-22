"use client";

import { motion, useTransform, type MotionValue } from "motion/react";

const COLLAPSED = 0.32;
const LINES_PER_STATE = 4;

function RulerLine({
  index,
  count,
  progress,
}: {
  index: number;
  count: number;
  progress: MotionValue<number>;
}) {
  const grow = useTransform(progress, (value) => {
    const position = Math.min(count - 1, Math.max(0, value * count - 0.5));
    return Math.max(0, 1 - Math.abs(position - index));
  });
  const scaleX = useTransform(grow, (value) => COLLAPSED + (1 - COLLAPSED) * value);

  return (
    <motion.span
      className="relative block h-1 w-14 origin-right rounded-full bg-app-border"
      style={{ scaleX }}
    >
      <motion.span
        className="absolute inset-0 rounded-full bg-app-accent"
        style={{ opacity: grow }}
      />
    </motion.span>
  );
}

export default function StateRuler({
  states,
  progress,
}: {
  states: number;
  progress: MotionValue<number>;
}) {
  const count = states * LINES_PER_STATE;

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-y-0 right-6 z-10 hidden items-center sm:flex"
    >
      <div className="flex flex-col items-end gap-4">
        {Array.from({ length: states }, (_, state) => (
          <div key={state} className="flex flex-col items-end gap-1.5">
            {Array.from({ length: LINES_PER_STATE }, (_, line) => {
              const index = state * LINES_PER_STATE + line;
              return (
                <RulerLine key={line} count={count} index={index} progress={progress} />
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}
