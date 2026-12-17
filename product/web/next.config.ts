import path from "node:path";
import { fileURLToPath } from "node:url";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  devIndicators: false,
  allowedDevOrigins: ["undaunted-gush-knee.ngrok-free.dev", "playhouse-bulk-grading.ngrok-free.dev"],
  outputFileTracingRoot: path.resolve(path.dirname(fileURLToPath(import.meta.url))),
  // When the web app is configured with a relative API URL (dev-iphone.mjs),
  // the tunnel reaches the API through scripts/local-proxy.mjs. Opening the
  // Next server directly on :3000 needs the same /api -> API mapping.
  async rewrites() {
    if (process.env.NEXT_PUBLIC_API_URL !== "/api") return [];
    return [{ source: "/api/:path*", destination: "http://127.0.0.1:8000/:path*" }];
  },
};

export default nextConfig;
