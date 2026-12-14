"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { captureFrame } from "../processing/capture-frame";

export type CameraFacing = "user" | "environment";

export function useCameraSession() {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const stoppedRef = useRef(false);
  const activeStreamRef = useRef<MediaStream | null>(null);
  const [stream, setStream] = useState<MediaStream | null>(null);
  const [facing, setFacing] = useState<CameraFacing>("environment");
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const stop = useCallback(() => {
    stoppedRef.current = true;
    activeStreamRef.current?.getTracks().forEach((track) => track.stop());
    activeStreamRef.current = null;
    setStream(null);
  }, []);

  const start = useCallback(async (nextFacing: CameraFacing) => {
    activeStreamRef.current?.getTracks().forEach((track) => track.stop());
    activeStreamRef.current = null;
    stoppedRef.current = false;
    setStream(null);
    setError(null);
    setStarting(true);

    try {
      const mediaStream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: nextFacing },
          width: { ideal: 1920 },
          height: { ideal: 1080 },
        },
        audio: false,
      });

      if (stoppedRef.current) {
        mediaStream.getTracks().forEach((track) => track.stop());
        return;
      }

      activeStreamRef.current = mediaStream;
      setStream(mediaStream);
      setFacing(nextFacing);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Camera access failed."
      );
    } finally {
      setStarting(false);
    }
  }, []);

  useEffect(() => () => {
    stoppedRef.current = true;
    activeStreamRef.current?.getTracks().forEach((track) => track.stop());
    activeStreamRef.current = null;
  }, []);

  const switchCamera = useCallback(() => {
    void start(facing === "user" ? "environment" : "user");
  }, [facing, start]);

  const capture = useCallback(() => captureFrame(videoRef.current), []);

  useEffect(() => {
    const video = videoRef.current;
    if (!video || !stream) return;
    video.srcObject = stream;
    void video.play().catch(() => null);
  }, [stream]);

  return {
    capture,
    error,
    facing,
    start,
    starting,
    stop,
    stream,
    switchCamera,
    videoRef,
  };
}

export type CameraSession = ReturnType<typeof useCameraSession>;
