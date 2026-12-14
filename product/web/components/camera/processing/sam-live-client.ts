import { apiWebsocketUrl, API_URL } from "@/lib/api";

import type { SegmentationDetection, SegmentationResponse } from "./types";

export type SamLiveStatus =
  | "idle"
  | "connecting"
  | "ready"
  | "streaming"
  | "closed"
  | "error";

export type SamLiveClientHandlers = {
  onStatus?: (status: SamLiveStatus, message?: string) => void;
  onResult?: (
    detections: SegmentationDetection[],
    meta: { frame?: number; latencyMs?: number },
  ) => void;
  onError?: (message: string) => void;
};

export type SamLiveOptions = {
  prompt: string;
  targetFps?: number;
  includeMasks?: boolean;
  includeConfidence?: boolean;
};

export class SamLiveClient {
  private socket: WebSocket | null = null;
  private readonly options: SamLiveOptions;
  private readonly handlers: SamLiveClientHandlers;
  private stopping = false;

  constructor(options: SamLiveOptions, handlers: SamLiveClientHandlers = {}) {
    this.options = options;
    this.handlers = handlers;
  }

  get isOpen(): boolean {
    return this.socket?.readyState === WebSocket.OPEN;
  }

  async connect(): Promise<void> {
    if (this.socket) return;

    this.handlers.onStatus?.("connecting");
    const socket = new WebSocket(apiWebsocketUrl("/assistant/sam3/live"));
    socket.binaryType = "arraybuffer";
    this.socket = socket;

    await new Promise<void>((resolve, reject) => {
      const timeout = setTimeout(() => {
        reject(new Error("Live segmentation connection timed out"));
      }, 10_000);

      socket.addEventListener("open", () => {
        clearTimeout(timeout);
        socket.send(
          JSON.stringify({
            type: "start",
            prompt: this.options.prompt,
            target_fps: this.options.targetFps ?? 3,
            include_masks: this.options.includeMasks ?? true,
            include_confidence: this.options.includeConfidence ?? true,
          }),
        );
        resolve();
      }, { once: true });
      socket.addEventListener("error", () => {
        clearTimeout(timeout);
        reject(new Error("Unable to connect to live segmentation"));
      }, { once: true });
    });

    socket.addEventListener("message", (event) => {
      try {
        const payload = JSON.parse(String(event.data)) as SegmentationResponse;
        if (payload.type === "ready") {
          this.handlers.onStatus?.("ready");
          return;
        }
        if (payload.type === "configured") {
          this.handlers.onStatus?.("streaming");
          return;
        }
        if (payload.type === "segmentation") {
          this.handlers.onResult?.(payload.detections ?? [], {
            frame: payload.frame,
            latencyMs: payload.latency_ms,
          });
          return;
        }
        if (payload.type === "error") {
          this.handlers.onError?.(payload.error ?? "Live segmentation failed");
        }
      } catch {
        this.handlers.onError?.("Live segmentation returned an invalid response");
      }
    });
    socket.addEventListener("close", () => {
      this.socket = null;
      this.handlers.onStatus?.(this.stopping ? "closed" : "error", "Live segmentation disconnected");
    });
    socket.addEventListener("error", () => {
      this.handlers.onStatus?.("error", "Live segmentation connection failed");
    });
  }

  sendFrame(frame: Blob): boolean {
    if (!this.isOpen) return false;
    this.socket?.send(frame);
    return true;
  }

  stop(): void {
    this.stopping = true;
    this.socket?.close();
    this.socket = null;
  }
}
