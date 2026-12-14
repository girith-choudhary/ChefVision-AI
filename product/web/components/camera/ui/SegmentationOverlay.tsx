import type { SegmentationDetection } from "../processing/types";

type SegmentationOverlayProps = {
  detections: SegmentationDetection[];
};

export default function SegmentationOverlay({ detections }: SegmentationOverlayProps) {
  if (detections.length === 0) return null;

  const source = detections[0]?.box;
  const sourceWidth = source?.source_width || 0;
  const sourceHeight = source?.source_height || 0;
  if (!sourceWidth || !sourceHeight) return null;

  return (
    <svg
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 h-full w-full"
      preserveAspectRatio="xMidYMid slice"
      viewBox={`0 0 ${sourceWidth} ${sourceHeight}`}
    >
      {detections.map((detection) => {
        const mask = detection.mask;
        return (
          <g key={`${detection.track_id}-${detection.frame}`}>
            {mask ? (
              <g transform={`translate(${mask.origin_x}, ${mask.origin_y})`}>
                <path
                  d={mask.svg_path}
                  fill="rgba(16, 185, 129, 0.2)"
                  stroke="rgba(110, 231, 183, 0.95)"
                  strokeWidth={2}
                />
              </g>
            ) : null}
            <rect
              fill="transparent"
              height={detection.box.height}
              rx={8}
              stroke="rgba(167, 243, 208, 0.95)"
              strokeWidth={2}
              width={detection.box.width}
              x={detection.box.x}
              y={detection.box.y}
            />
            <g transform={`translate(${detection.box.x}, ${detection.box.y - 12})`}>
              <rect
                fill="rgba(6, 78, 59, 0.9)"
                height={24}
                rx={12}
                width={Math.max(64, `${detection.track_id}`.length * 14 + 48)}
                x={0}
                y={-24}
              />
              <text
                dominantBaseline="middle"
                fill="#ecfdf5"
                fontSize={14}
                fontWeight={600}
                textAnchor="middle"
                x={Math.max(32, `${detection.track_id}`.length * 7 + 24)}
                y={-12}
              >
                Item {detection.track_id}
                {detection.confidence != null
                  ? ` · ${(detection.confidence * 100).toFixed(0)}%`
                  : ""}
              </text>
            </g>
          </g>
        );
      })}
    </svg>
  );
}
