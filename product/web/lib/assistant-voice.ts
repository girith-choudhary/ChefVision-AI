export type AssistantVoiceState =
  | "connecting"
  | "listening"
  | "thinking"
  | "speaking"
  | "closed";

export type AssistantVoiceTranscript = {
  text: string;
  isFinal: boolean;
};

export type AssistantVoiceHandlers = {
  onReady?: (config: {
    inputSampleRate: number;
    outputSampleRate: number;
    sttModel: string;
    ttsModel: string;
  }) => void;
  onStateChange?: (state: AssistantVoiceState) => void;
  onTranscript?: (transcript: AssistantVoiceTranscript) => void;
  onAssistantDelta?: (delta: string) => void;
  onAssistantStep?: (step: {
    id: string;
    label: string;
    status: "running" | "done" | "error";
    detail?: string[];
  }) => void;
  onToolCall?: (call: { id: string; tool: string; arguments?: unknown }) => void;
  onToolResult?: (result: {
    id: string;
    state: "output-available" | "output-error";
    result?: string;
    error?: string;
    sources?: unknown;
  }) => void;
  onAssistantDone?: (reply: string) => void;
  onTurnComplete?: (reply: string) => void;
  onError?: (message: string) => void;
  onClose?: () => void;
};

import { apiWebsocketUrl } from "@/lib/api";

export class AssistantVoiceClient {
  private handlers: AssistantVoiceHandlers;
  private apiUrl: string;
  private socket: WebSocket | null = null;
  private inputContext: AudioContext | null = null;
  private outputContext: AudioContext | null = null;
  private sourceNode: MediaStreamAudioSourceNode | null = null;
  private processorNode: ScriptProcessorNode | null = null;
  private mediaStream: MediaStream | null = null;
  private nextAudioTime = 0;
  private outputSampleRate = 24_000;
  // Expected mic rate for the server. The "ready" message updates this; until
  // then it matches the server default (settings.voice_input_sample_rate).
  private targetInputRate = 16_000;
  private state: AssistantVoiceState = "closed";
  private stopping = false;

  constructor(apiUrl: string, handlers: AssistantVoiceHandlers) {
    this.apiUrl = apiUrl;
    this.handlers = handlers;
  }

  get isActive(): boolean {
    return this.socket !== null;
  }

  async start(): Promise<void> {
    if (this.socket) return;

    this.setState("connecting");

    // iOS Safari misbehaves when an AudioContext forces a sample rate the
    // hardware does not use: the mic source node captures silence and
    // resume() can stay pending forever. Keep the device rate here and
    // resample in JS instead (see startCapture).
    this.inputContext ??= new AudioContext({ latencyHint: "interactive" });
    void this.inputContext.resume().catch(() => undefined);

    this.mediaStream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    });
    if (this.stopping) throw abortedError();

    const socket = new WebSocket(apiWebsocketUrl("/assistant/voice"));
    socket.binaryType = "arraybuffer";
    this.socket = socket;

    try {
      await new Promise<void>((resolve, reject) => {
        const settle = (complete: () => void) => {
          clearTimeout(timeout);
          socket.removeEventListener("open", handleOpen);
          socket.removeEventListener("error", handleError);
          complete();
        };
        const handleOpen = () => settle(resolve);
        const handleError = () =>
          settle(() => reject(new Error("Unable to connect to voice assistant")));
        // Without this a socket that never opens nor errors would hang the
        // whole session with no feedback.
        const timeout = setTimeout(
          () => settle(() => reject(new Error("Voice assistant connection timed out"))),
          10_000,
        );
        socket.addEventListener("open", handleOpen, { once: true });
        socket.addEventListener("error", handleError, { once: true });
      });
    } catch (error) {
      if (this.stopping) throw abortedError();
      throw error;
    }

    socket.onmessage = (event) => this.handleMessage(event);
    socket.onclose = () => {
      this.socket = null;
      this.stopping = false;
      this.cleanupAudio();
      this.setState("closed");
      this.handlers.onClose?.();
    };
    socket.onerror = () => {
      this.handlers.onError?.("Voice connection failed.");
    };

    await this.startCapture();
  }

  stop(): void {
    if (this.stopping) return;
    this.stopping = true;
    const socket = this.socket;
    if (socket?.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ type: "stop" }));
      this.cleanupAudio();
      return;
    } else {
      this.socket = null;
      socket?.close(1000, "voice-stopped");
      this.cleanupAudio();
      this.setState("closed");
    }
  }

  private closeAfterStop(): void {
    const socket = this.socket;
    this.socket = null;
    this.stopping = false;
    socket?.close(1000, "voice-stopped");
    this.cleanupAudio();
    this.setState("closed");
  }

  private setState(state: AssistantVoiceState): void {
    if (this.state === state) return;
    this.state = state;
    this.handlers.onStateChange?.(state);
  }

  private handleMessage(event: MessageEvent): void {
    if (this.stopping && event.data instanceof ArrayBuffer) return;
    if (event.data instanceof ArrayBuffer) {
      this.scheduleAudio(event.data);
      return;
    }
    if (typeof event.data !== "string") return;

    let payload: unknown;
    try {
      payload = JSON.parse(event.data);
    } catch {
      return;
    }
    if (typeof payload !== "object" || payload === null) return;
    const value = payload as Record<string, unknown>;

    switch (value.type) {
      case "ready": {
        const inputSampleRate = numberOr(value.input_sample_rate, 16_000);
        this.targetInputRate = inputSampleRate;
        this.outputSampleRate = numberOr(value.output_sample_rate, 24_000);
        this.handlers.onReady?.({
          inputSampleRate,
          outputSampleRate: this.outputSampleRate,
          sttModel: stringOr(value.stt_model, ""),
          ttsModel: stringOr(value.tts_model, ""),
        });
        return;
      }
      case "state":
        this.setState(stringOr(value.state, "listening") as AssistantVoiceState);
        return;
      case "transcript":
        this.handlers.onTranscript?.({
          text: stringOr(value.text, ""),
          isFinal: value.is_final === true,
        });
        return;
      case "assistant_delta":
        this.handlers.onAssistantDelta?.(stringOr(value.delta, ""));
        return;
      case "assistant_step":
        if (typeof value.step === "object" && value.step !== null) {
          this.handlers.onAssistantStep?.(value.step as Parameters<NonNullable<AssistantVoiceHandlers["onAssistantStep"]>>[0]);
        }
        return;
      case "tool_call":
        if (typeof value.tool_call === "object" && value.tool_call !== null) {
          this.handlers.onToolCall?.(value.tool_call as Parameters<NonNullable<AssistantVoiceHandlers["onToolCall"]>>[0]);
        }
        return;
      case "tool_result":
        if (typeof value.tool_result === "object" && value.tool_result !== null) {
          this.handlers.onToolResult?.(value.tool_result as Parameters<NonNullable<AssistantVoiceHandlers["onToolResult"]>>[0]);
        }
        return;
      case "assistant_done":
        this.handlers.onAssistantDone?.(stringOr(value.reply, ""));
        return;
      case "turn_complete":
        this.handlers.onTurnComplete?.(stringOr(value.reply, ""));
        if (this.stopping) this.closeAfterStop();
        return;
      case "error":
        this.handlers.onError?.(stringOr(value.message, "Voice assistant failed."));
        if (this.stopping) this.closeAfterStop();
        return;
    }
  }

  private async startCapture(): Promise<void> {
    if (!this.mediaStream) throw new Error("Microphone stream is unavailable");

    this.inputContext ||= new AudioContext({ latencyHint: "interactive" });
    // Bounded: on iOS a suspended/interrupted context can leave resume()
    // pending forever, which used to hang start() before the listening UI
    // ever appeared.
    await this.waitForRunning(this.inputContext);
    if (this.stopping) throw abortedError();
    this.sourceNode = this.inputContext.createMediaStreamSource(this.mediaStream);
    this.processorNode = this.inputContext.createScriptProcessor(4096, 1, 1);
    const inputRate = this.inputContext.sampleRate;
    this.processorNode.onaudioprocess = event => {
      if (this.socket?.readyState !== WebSocket.OPEN) return;
      const captured = event.inputBuffer.getChannelData(0);
      const samples = this.resample(captured, inputRate, this.targetInputRate);
      const pcm = new Int16Array(samples.length);
      for (let index = 0; index < samples.length; index += 1) {
        const sample = samples[index];
        pcm[index] = sample < -1 ? -32768 : sample > 1 ? 32767 : Math.round(sample * 32767);
      }
      this.socket.send(pcm.buffer);
    };
    this.sourceNode.connect(this.processorNode);
    const silentOutput = this.inputContext.createGain();
    silentOutput.gain.value = 0;
    this.processorNode.connect(silentOutput);
    silentOutput.connect(this.inputContext.destination);
    if (this.stopping) throw abortedError();
    this.setState("listening");
  }

  /** Resolves when the context runs, or after a timeout so start() can't hang. */
  private async waitForRunning(context: AudioContext, timeoutMs = 2_000): Promise<void> {
    if (context.state === "running") return;
    void context.resume().catch(() => undefined);
    await new Promise<void>((resolve) => {
      const startedAt = Date.now();
      const poll = () => {
        if (context.state === "running" || Date.now() - startedAt >= timeoutMs) {
          resolve();
          return;
        }
        setTimeout(poll, 50);
      };
      poll();
    });
  }

  /** Linear-interpolation downsample; the device rate is 44.1/48 kHz on iOS. */
  private resample(samples: Float32Array, inputRate: number, targetRate: number): Float32Array {
    if (inputRate === targetRate) return samples;
    const ratio = inputRate / targetRate;
    const length = Math.max(1, Math.floor(samples.length / ratio));
    const resampled = new Float32Array(length);
    for (let index = 0; index < length; index += 1) {
      const position = index * ratio;
      const low = Math.floor(position);
      const high = Math.min(low + 1, samples.length - 1);
      const weight = position - low;
      resampled[index] = samples[low] * (1 - weight) + samples[high] * weight;
    }
    return resampled;
  }

  private scheduleAudio(data: ArrayBuffer): void {
    if (!this.outputContext) {
      try {
        this.outputContext = new AudioContext({
          sampleRate: this.outputSampleRate,
          latencyHint: "interactive",
        });
      } catch {
        // Older iOS Safari rejects non-hardware rates; AudioBufferSourceNode
        // resamples the 24 kHz buffers to the context rate either way.
        this.outputContext = new AudioContext({ latencyHint: "interactive" });
      }
    }
    const context = this.outputContext;
    void context.resume();

    const pcm = new Int16Array(data);
    if (pcm.length === 0) return;
    const samples = new Float32Array(pcm.length);
    for (let index = 0; index < pcm.length; index += 1) {
      samples[index] = pcm[index] / 0x8000;
    }

    const buffer = context.createBuffer(1, samples.length, this.outputSampleRate);
    buffer.copyToChannel(samples, 0);
    const source = context.createBufferSource();
    source.buffer = buffer;
    source.connect(context.destination);

    const now = context.currentTime;
    if (this.nextAudioTime < now + 0.04) {
      this.nextAudioTime = now + 0.04;
    }
    source.start(this.nextAudioTime);
    this.nextAudioTime += buffer.duration;
    this.setState("speaking");
  }

  private cleanupAudio(): void {
    this.processorNode?.disconnect();
    this.sourceNode?.disconnect();
    this.mediaStream?.getTracks().forEach((track) => track.stop());

    const inputContext = this.inputContext;
    const outputContext = this.outputContext;
    this.processorNode = null;
    this.sourceNode = null;
    this.mediaStream = null;
    this.inputContext = null;
    this.outputContext = null;
    this.nextAudioTime = 0;

    void inputContext?.close();
    void outputContext?.close();
  }
}

function numberOr(value: unknown, fallback: number): number {
  return typeof value === "number" && Number.isFinite(value) ? value : fallback;
}

function stringOr(value: unknown, fallback: string): string {
  return typeof value === "string" ? value : fallback;
}

/** Marks a start() that ended because the user pressed stop mid-connect. */
function abortedError(): Error {
  const error = new Error("Voice session stopped");
  error.name = "AbortError";
  return error;
}
