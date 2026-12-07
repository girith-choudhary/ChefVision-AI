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

const WORKLET_SOURCE = `
class PCM16Processor extends AudioWorkletProcessor {
  process(inputs, outputs) {
    const channel = inputs[0]?.[0];
    const output = outputs[0]?.[0];
    if (output) output.fill(0);
    if (channel) {
      const pcm = new Int16Array(channel.length);
      for (let index = 0; index < channel.length; index += 1) {
        const sample = Math.max(-1, Math.min(1, channel[index]));
        pcm[index] = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
      }
      this.port.postMessage(pcm, [pcm.buffer]);
    }
    return true;
  }
}

registerProcessor("pcm16-processor", PCM16Processor);
`;

function websocketUrl(apiUrl: string): string {
  const url = new URL(apiUrl, window.location.origin);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  return `${url.toString().replace(/\/$/, "")}/assistant/voice`;
}

export class AssistantVoiceClient {
  private handlers: AssistantVoiceHandlers;
  private apiUrl: string;
  private socket: WebSocket | null = null;
  private inputContext: AudioContext | null = null;
  private outputContext: AudioContext | null = null;
  private sourceNode: MediaStreamAudioSourceNode | null = null;
  private workletNode: AudioWorkletNode | null = null;
  private workletUrl: string | null = null;
  private mediaStream: MediaStream | null = null;
  private nextAudioTime = 0;
  private outputSampleRate = 24_000;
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
    this.mediaStream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    });

    const socket = new WebSocket(websocketUrl(this.apiUrl));
    socket.binaryType = "arraybuffer";
    this.socket = socket;

    await new Promise<void>((resolve, reject) => {
      const settle = (complete: () => void) => {
        socket.removeEventListener("open", handleOpen);
        socket.removeEventListener("error", handleError);
        complete();
      };
      const handleOpen = () => settle(resolve);
      const handleError = () =>
        settle(() => reject(new Error("Unable to connect to voice assistant")));
      socket.addEventListener("open", handleOpen, { once: true });
      socket.addEventListener("error", handleError, { once: true });
    });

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

    this.inputContext = new AudioContext({
      sampleRate: 16_000,
      latencyHint: "interactive",
    });
    await this.inputContext.resume();
    const workletBlob = new Blob([WORKLET_SOURCE], { type: "application/javascript" });
    this.workletUrl = URL.createObjectURL(workletBlob);
    await this.inputContext.audioWorklet.addModule(this.workletUrl);

    this.sourceNode = this.inputContext.createMediaStreamSource(this.mediaStream);
    this.workletNode = new AudioWorkletNode(this.inputContext, "pcm16-processor", {
      numberOfInputs: 1,
      numberOfOutputs: 1,
      outputChannelCount: [1],
    });
    this.workletNode.port.onmessage = (event) => {
      if (!(event.data instanceof Int16Array)) return;
      this.socket?.send(event.data.buffer);
    };
    this.sourceNode.connect(this.workletNode);
    const silentOutput = this.inputContext.createGain();
    silentOutput.gain.value = 0;
    this.workletNode.connect(silentOutput);
    silentOutput.connect(this.inputContext.destination);
    this.setState("listening");
  }

  private scheduleAudio(data: ArrayBuffer): void {
    if (!this.outputContext) {
      this.outputContext = new AudioContext({
        sampleRate: this.outputSampleRate,
        latencyHint: "interactive",
      });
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
    this.workletNode?.port.close();
    this.workletNode?.disconnect();
    this.sourceNode?.disconnect();
    this.mediaStream?.getTracks().forEach((track) => track.stop());

    const inputContext = this.inputContext;
    const outputContext = this.outputContext;
    this.workletNode = null;
    this.sourceNode = null;
    this.mediaStream = null;
    this.inputContext = null;
    this.outputContext = null;
    this.nextAudioTime = 0;

    if (this.workletUrl) {
      URL.revokeObjectURL(this.workletUrl);
      this.workletUrl = null;
    }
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
