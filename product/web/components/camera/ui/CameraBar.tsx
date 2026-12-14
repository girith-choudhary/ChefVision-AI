"use client";

import { Camera, Mic, X } from "lucide-react";

type CameraBarProps = {
  starting: boolean;
  listening?: boolean;
  onCapture: () => void;
  onClose: () => void;
  onListeningStop?: () => void;
  onMicClick?: () => void;
};

export default function CameraBar({
  starting,
  listening = false,
  onCapture,
  onClose,
  onListeningStop,
  onMicClick,
}: CameraBarProps) {
  return (
    <div className="pointer-events-auto absolute inset-x-0 bottom-0 px-4 pb-1">
      <div className="mx-auto flex w-full max-w-3xl justify-center">
        <div className="w-full max-w-lg rounded-[22px] bg-white p-1 dark:bg-white/[0.04]">
          <div className="flex h-[98px] items-center justify-between rounded-[18px] bg-white px-6 ring-2 ring-black/10 dark:bg-zinc-900 dark:ring-white/15 sm:h-[102px]">
            <button
              aria-label="Close camera"
              className="flex size-10 items-center justify-center rounded-full text-black/60 transition-colors hover:bg-black/5 hover:text-black dark:text-white/60 dark:hover:bg-white/10 dark:hover:text-white"
              onClick={onClose}
              type="button"
            >
              <X aria-hidden="true" className="size-5" />
            </button>
            <button
              aria-label="Take photo"
              className="flex size-12 items-center justify-center rounded-full bg-black/5 text-black/60 transition-colors hover:bg-black/10 hover:text-black disabled:opacity-60 dark:bg-white/10 dark:text-white/60 dark:hover:bg-white/15 dark:hover:text-white"
              disabled={starting}
              onClick={onCapture}
              type="button"
            >
              <Camera aria-hidden="true" className="size-5" />
            </button>
            <button
              aria-label={listening ? "Stop listening" : "Start listening"}
              className="flex size-10 items-center justify-center rounded-full text-black/60 transition-colors hover:bg-black/5 hover:text-black dark:text-white/60 dark:hover:bg-white/10 dark:hover:text-white"
              onClick={listening ? onListeningStop : onMicClick}
              type="button"
            >
              <Mic
                aria-hidden="true"
                className={`size-5 ${listening ? "text-red-600 dark:text-red-400" : ""}`}
              />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
