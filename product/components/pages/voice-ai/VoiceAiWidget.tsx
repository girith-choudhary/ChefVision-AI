"use client";

import { useEffect, useRef, useState } from "react";
import { Mic, X } from "lucide-react";
import SiriWave from "siriwave";

type VoiceAiWidgetProps = {
  open: boolean;
  onClose: () => void;
};

type AudioState = { ctx: AudioContext; stream: MediaStream; analyser: AnalyserNode };

/** Voice AI widget — SiriWave canvas driven by the live mic. Click outside to dismiss. */
export default function VoiceAiWidget({ open, onClose }: VoiceAiWidgetProps) {
  const [listening, setListening] = useState(false);
  const [live, setLive] = useState(false); // true when real mic loudness drives the wave
  const waveRef = useRef<SiriWave | null>(null);
  const waveContainerRef = useRef<HTMLDivElement | null>(null);
  const rafRef = useRef<number | null>(null);
  const audioRef = useRef<AudioState | null>(null);

  // Auto-start listening whenever the widget opens; reset when it closes.
  useEffect(() => {
    setListening(open);
  }, [open]);

  // Create the SiriWave with the widget; dispose on close.
  useEffect(() => {
    if (!open) return;
    const el = waveContainerRef.current;
    if (!el) return;
    const wave = new SiriWave({
      container: el,
      style: "ios",
      width: el.clientWidth || 240,
      height: el.clientHeight || 48,
      color: "#0f172a",
      curveDefinition: [
        // black/blue layered curves — per-curve colors override the global color
        { attenuation: -2, lineWidth: 1, opacity: 0.15, color: "37, 99, 235" }, // blue-600
        { attenuation: -6, lineWidth: 1, opacity: 0.25, color: "15, 23, 42" }, // black
        { attenuation: 4, lineWidth: 1, opacity: 0.4, color: "59, 130, 246" }, // blue-500
        { attenuation: 2, lineWidth: 1, opacity: 0.6, color: "30, 58, 138" }, // blue-800
        { attenuation: 1, lineWidth: 1.5, opacity: 1, color: "15, 23, 42" }, // black main line
      ],
      speed: 0.06,
      amplitude: 0.08, // idle: a quiet, breathing line
      cover: true,
      autostart: true,
      lerpSpeed: 0.06,
    });
    waveRef.current = wave;
    return () => {
      wave.dispose();
      waveRef.current = null;
    };
  }, [open]);

  function stopMic() {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    const audio = audioRef.current;
    if (audio) {
      audio.stream.getTracks().forEach((track) => track.stop());
      void audio.ctx.close().catch(() => {});
      audioRef.current = null;
    }
    setLive(false);
  }

  // Drive the wave from the mic while listening; settle to idle otherwise.
  useEffect(() => {
    const wave = waveRef.current;
    if (!listening || !wave) {
      stopMic();
      wave?.setAmplitude(0.08);
      wave?.setSpeed(0.06);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        if (cancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        const ctx = new AudioContext();
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 512;
        ctx.createMediaStreamSource(stream).connect(analyser);
        audioRef.current = { ctx, stream, analyser };
        setLive(true);
        wave.setSpeed(0.12);
        const data = new Uint8Array(analyser.fftSize);
        const tick = () => {
          analyser.getByteTimeDomainData(data);
          let sum = 0;
          for (let index = 0; index < data.length; index += 1) {
            const value = (data[index] - 128) / 128;
            sum += value * value;
          }
          const rms = Math.sqrt(sum / data.length);
          const level = Math.min(1, rms * 3);
          wave.setAmplitude(0.1 + level * 1.6); // loudness → wave height (siriwave lerps internally)
          wave.setSpeed(0.08 + level * 0.12);
          rafRef.current = requestAnimationFrame(tick);
        };
        rafRef.current = requestAnimationFrame(tick);
      } catch {
        setLive(false); // mic denied/unavailable — gentle synthetic wave
        wave.setAmplitude(0.5);
        wave.setSpeed(0.12);
      }
    })();
    return () => {
      cancelled = true;
      stopMic();
    };
  }, [listening]);

  // Release the mic if the widget closes.
  useEffect(() => {
    if (!open) return;
    return () => stopMic();
  }, [open]);

  // Close on outside click.
  useEffect(() => {
    if (!open) return;
    function handlePointerDown(event: PointerEvent) {
      const target = event.target as HTMLElement | null;
      if (!target?.closest("[data-voice-ai-widget]")) onClose();
    }
    document.addEventListener("pointerdown", handlePointerDown);
    return () => document.removeEventListener("pointerdown", handlePointerDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      data-voice-ai-widget
      className={`fixed bottom-5 right-5 z-50 flex items-center gap-2.5 rounded-full border bg-white p-2 transition-shadow duration-300 ${
        listening
          ? "border-emerald-300 shadow-[0_0_22px_rgba(16,185,129,0.35)]"
          : "border-slate-200/80 shadow-2xl"
      }`}
    >
      <button
        type="button"
        onClick={() => (listening ? onClose() : setListening(true))}
        aria-label={listening ? "Close voice AI" : "Start listening"}
        className="relative flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-transparent text-emerald-500 transition-transform hover:scale-105"
      >
        <Mic className="h-4 w-4" />
      </button>

      {/* Siri wave, transparent background */}
      <div
        ref={waveContainerRef}
        className="h-11 w-44 overflow-hidden rounded-full sm:w-56"
        role="img"
        aria-label="Siri waveform"
      />

      <button
        type="button"
        onClick={onClose}
        aria-label="Close voice AI"
        className="shrink-0 rounded-full p-1.5 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-600"
      >
        <X className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
