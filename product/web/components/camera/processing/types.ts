export type SegmentationBox = {
  x: number;
  y: number;
  width: number;
  height: number;
  source_width: number;
  source_height: number;
};

export type SegmentationMask = {
  origin_x: number;
  origin_y: number;
  width: number;
  height: number;
  encoding: "lossless" | "one_bit";
  svg_path: string;
  confidence?: number | null;
};

export type SegmentationDetection = {
  frame: number;
  track_id: number;
  object_id: number;
  box: SegmentationBox;
  confidence?: number | null;
  latency_ms: number;
  mask?: SegmentationMask;
};

export type SegmentationResponse = {
  type: "segmentation" | "error" | "ready" | "configured" | "pong";
  frame?: number;
  prompt?: string;
  detections?: SegmentationDetection[];
  latency_ms?: number;
  usage?: Record<string, unknown>;
  error?: string;
  error_type?: string;
  target_fps?: number;
  include_masks?: boolean;
  include_confidence?: boolean;
  max_frame_bytes?: number;
  supported_image_types?: string[];
};
