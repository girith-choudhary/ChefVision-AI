import path from "node:path";
import { fileURLToPath } from "node:url";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  devIndicators: false,
  allowedDevOrigins: ["undaunted-gush-knee.ngrok-free.dev", "playhouse-bulk-grading.ngrok-free.dev"],
  outputFileTracingRoot: path.resolve(path.dirname(fileURLToPath(import.meta.url))),
};

export default nextConfig;
