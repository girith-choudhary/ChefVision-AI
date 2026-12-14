export type CaptureFrameOptions = {
  quality?: number;
};

export async function captureFrame(
  video: HTMLVideoElement | null,
  { quality = 0.92 }: CaptureFrameOptions = {},
): Promise<File | null> {
  if (!video?.videoWidth || !video.videoHeight) {
    return null;
  }

  const canvas = document.createElement("canvas");
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  const context = canvas.getContext("2d");
  if (!context) {
    return null;
  }

  context.drawImage(video, 0, 0, canvas.width, canvas.height);
  return new Promise<File | null>((resolve) => {
    canvas.toBlob((blob) => {
      if (!blob) {
        resolve(null);
        return;
      }

      resolve(
        new File([blob], `camera-${Date.now()}.jpg`, {
          type: "image/jpeg",
        }),
      );
    }, "image/jpeg", quality);
  });
}
