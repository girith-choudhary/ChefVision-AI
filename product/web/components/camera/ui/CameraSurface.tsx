"use client";

import { useEffect, useRef, useState } from "react";

import { apiPost } from "@/lib/api";
import type { CameraSession } from "../session/use-camera-session";
import { captureFrameBlob } from "../processing/capture-frame-blob";
import type {
  SegmentationDetection,
  SegmentationResponse,
} from "../processing/types";
import SegmentationOverlay from "./SegmentationOverlay";

export default function CameraSurface({
  session,
  scanning = false,
  statusLabel = "Looking for items",
  targetFps = 3,
}: {
  session: CameraSession;
  scanning?: boolean;
  statusLabel?: string;
  targetFps?: number;
}) {
  const [detections, setDetections] = useState<SegmentationDetection[]>([]);
  const [sentCount, setSentCount] = useState(0);
  const [receivedCount, setReceivedCount] = useState(0);
  const [lastLatencyMs, setLastLatencyMs] = useState<number | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const busyRef = useRef(false);

  useEffect(() => {
    const video = session.videoRef.current;
    if (!video || !session.stream) return;
    video.srcObject = session.stream;
    void video.play().catch(() => null);
  }, [session.stream, session.videoRef]);

  useEffect(() => {
    if (!session.stream) return;
    let active = true;

    const segmentFrame = async () => {
      if (busyRef.current) return;
      const frame = await captureFrameBlob(session.videoRef.current, { quality: 0.8 });
      if (!frame) return;

      busyRef.current = true;
      setSentCount((count) => count + 1);
      try {
        const image = await new Promise<string>((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(String(reader.result));
          reader.onerror = () => reject(new Error("Could not read camera frame"));
          reader.readAsDataURL(frame);
        });
        const response = await apiPost<SegmentationResponse>("/assistant/sam3/frame", {
          image,
          prompt: "ingredient package",
          include_confidence: true,
          include_masks: true,
        });
        if (!active) return;
        setDetections(response.detections ?? []);
        setReceivedCount((count) => count + 1);
        setLastLatencyMs(response.latency_ms ?? null);
        setStatusMessage(null);
      } catch (caught) {
        if (!active) return;
        setStatusMessage(caught instanceof Error ? caught.message : "SAM3 request failed");
      } finally {
        busyRef.current = false;
      }
    };

    const timer = window.setInterval(() => void segmentFrame(), 1000 / targetFps);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [session.stream, session.videoRef, targetFps]);

  return (
    <div className="relative h-full w-full overflow-hidden bg-black">
      {session.error ? (
        <div className="flex h-full min-h-96 items-center justify-center p-6 text-center text-sm text-zinc-300">
          {session.error}
        </div>
      ) : (
        <>
          <video
            autoPlay
            className="absolute inset-0 h-full w-full object-cover"
            muted
            playsInline
            ref={session.videoRef}
          />
          {scanning && detections.length === 0 ? (
            <div className="pointer-events-none absolute inset-0">
              <div className="absolute inset-0 ring-1 ring-emerald-300/30" />

              <div className="absolute left-6 top-8 size-10 rounded-tl-2xl border-l-2 border-t-2 border-emerald-300/90 shadow-[0_0_16px_rgba(16,185,129,0.35)]" />
              <div className="absolute right-6 top-8 size-10 rounded-tr-2xl border-r-2 border-t-2 border-emerald-300/90 shadow-[0_0_16px_rgba(16,185,129,0.35)]" />
              <div className="absolute bottom-8 left-6 size-10 rounded-bl-2xl border-b-2 border-l-2 border-emerald-300/90 shadow-[0_0_16px_rgba(16,185,129,0.35)]" />
              <div className="absolute bottom-8 right-6 size-10 rounded-br-2xl border-b-2 border-r-2 border-emerald-300/90 shadow-[0_0_16px_rgba(16,185,129,0.35)]" />

              <div className="camera-scan-line absolute inset-x-8 h-14">
                <div className="h-full w-full rounded-full bg-gradient-to-b from-transparent via-emerald-300/20 to-transparent blur-[3px]" />
                <div className="absolute inset-x-0 bottom-1/2 h-px bg-emerald-200/70 shadow-[0_0_18px_rgba(16,185,129,0.8)]" />
              </div>

              <div className="absolute inset-x-0 bottom-28 flex justify-center px-6">
                <div className="flex items-center gap-2 rounded-full bg-black/55 px-3 py-1.5 text-xs font-medium text-emerald-50 shadow-lg backdrop-blur">
                  <span className="relative flex size-2">
                    <span className="absolute inline-flex size-2 animate-ping rounded-full bg-emerald-400 opacity-75" />
                    <span className="relative inline-flex size-2 rounded-full bg-emerald-300" />
                  </span>
                  {statusLabel}
                  <span className="animate-pulse">…</span>
                </div>
              </div>
            </div>
          ) : null}
          {session.stream ? (
            <>
              <SegmentationOverlay detections={detections} />

              <div className="pointer-events-none absolute inset-x-4 top-4 flex items-start justify-between gap-3 text-[11px] font-medium">
                <div className="rounded-full bg-black/60 px-3 py-1.5 text-sky-50 shadow-lg backdrop-blur">
                  Send · {targetFps} FPS · {sentCount}
                </div>
                <div className="rounded-full bg-black/60 px-3 py-1.5 text-emerald-50 shadow-lg backdrop-blur">
                  Receive · {receivedCount} · {detections.length} items
                  {lastLatencyMs != null
                    ? ` · ${lastLatencyMs}ms`
                    : ""}
                </div>
              </div>

              {statusMessage ? (
                <div className="pointer-events-none absolute inset-x-0 top-20 flex justify-center px-6">
                  <div className="rounded-full bg-red-950/80 px-3 py-1.5 text-xs font-medium text-red-50 shadow-lg backdrop-blur">
                    {statusMessage}
                  </div>
                </div>
              ) : null}
            </>
          ) : null}
          {session.starting ? (
            <div className="absolute inset-0 flex items-center justify-center text-sm text-zinc-300">
              Starting camera…
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}
