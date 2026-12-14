"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { captureFrameBlob } from "./capture-frame-blob";
import { SamLiveClient, type SamLiveStatus } from "./sam-live-client";
import type { SegmentationDetection } from "./types";

type UseSamLiveSegmentationOptions = {
  videoRef: React.RefObject<HTMLVideoElement | null>;
  enabled: boolean;
  prompt?: string;
  targetFps?: number;
};

export function useSamLiveSegmentation({
  videoRef,
  enabled,
  prompt = "ingredient package",
  targetFps = 3,
}: UseSamLiveSegmentationOptions) {
  const [status, setStatus] = useState<SamLiveStatus>("idle");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [detections, setDetections] = useState<SegmentationDetection[]>([]);
  const [lastLatencyMs, setLastLatencyMs] = useState<number | null>(null);
  const [sentCount, setSentCount] = useState(0);
  const [receivedCount, setReceivedCount] = useState(0);

  const clientRef = useRef<SamLiveClient | null>(null);
  const timerRef = useRef<number | null>(null);
  const busyRef = useRef(false);

  const sendLatestFrame = useCallback(async () => {
    const client = clientRef.current;
    if (!client?.isOpen || busyRef.current) return;

    const frame = await captureFrameBlob(videoRef.current, { quality: 0.8 });
    if (!frame || !client.isOpen) return;

    busyRef.current = true;
    const sent = client.sendFrame(frame);
    busyRef.current = false;
    if (sent) {
      setSentCount((count) => count + 1);
    }
  }, [videoRef]);

  useEffect(() => {
    if (!enabled) {
      clientRef.current?.stop();
      clientRef.current = null;
      if (timerRef.current) {
        window.clearInterval(timerRef.current);
        timerRef.current = null;
      }
      setStatus("idle");
      setStatusMessage(null);
      setDetections([]);
      setLastLatencyMs(null);
      setSentCount(0);
      setReceivedCount(0);
      return;
    }

    const client = new SamLiveClient(
      { prompt, targetFps, includeMasks: true, includeConfidence: true },
      {
        onStatus: (nextStatus, message) => {
          setStatus(nextStatus);
          setStatusMessage(message ?? null);
        },
        onResult: (nextDetections, meta) => {
          setDetections(nextDetections);
          setReceivedCount((count) => count + 1);
          setLastLatencyMs(meta.latencyMs ?? null);
          setStatusMessage(null);
        },
        onError: (message) => {
          setStatus("error");
          setStatusMessage(message);
        },
      },
    );
    clientRef.current = client;

    client.connect().catch((error: unknown) => {
      setStatus("error");
      setStatusMessage(error instanceof Error ? error.message : "Live segmentation failed");
    });

    timerRef.current = window.setInterval(() => {
      void sendLatestFrame();
    }, Math.max(1000 / targetFps, 100));

    return () => {
      if (timerRef.current) {
        window.clearInterval(timerRef.current);
        timerRef.current = null;
      }
      clientRef.current?.stop();
      clientRef.current = null;
      busyRef.current = false;
    };
  }, [enabled, prompt, sendLatestFrame, targetFps]);

  return {
    status,
    statusMessage,
    detections,
    lastLatencyMs,
    sentCount,
    receivedCount,
  };
}

export type SamLiveSegmentationState = ReturnType<typeof useSamLiveSegmentation>;
