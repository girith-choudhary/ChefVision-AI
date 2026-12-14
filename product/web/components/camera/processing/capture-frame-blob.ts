export type CaptureFrameBlobOptions = {
  quality?: number;
};

export function captureFrameBlob(
  video: HTMLVideoElement | null,
  { quality = 0.8 }: CaptureFrameBlobOptions = {},
): Promise<Blob | null> {
  if (!video?.videoWidth || !video.videoHeight) {
    return Promise.resolve(null);
  }

  const canvas = document.createElement("canvas");
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  const context = canvas.getContext("2d");
  if (!context) {
    return Promise.resolve(null);
  }

  context.drawImage(video, 0, 0, canvas.width, canvas.height);
  return new Promise((resolve) => {
    canvas.toBlob((blob) => resolve(blob), "image/jpeg", quality);
  });
}
