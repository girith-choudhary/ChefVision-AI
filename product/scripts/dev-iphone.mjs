#!/usr/bin/env node

import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";

const rootDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const apiDir = path.join(rootDir, "api");
const webDir = path.join(rootDir, "web");
const managedChildScript = path.join(rootDir, "scripts/managed-child.mjs");
const localApiUrl = "http://127.0.0.1:8000";
const localProxyUrl = "http://127.0.0.1:7100";

const children = new Map();
let shuttingDown = false;

function signalChildren(signal) {
  for (const child of children.values()) {
    if (!child.pid || child.exitCode !== null) continue;
    try {
      process.kill(-child.pid, signal);
    } catch {
      child.kill(signal);
    }
  }
}

function stopAll(signal = "SIGINT") {
  if (shuttingDown) return;
  shuttingDown = true;

  signalChildren(signal);

  const forceExit = setTimeout(() => {
    signalChildren("SIGKILL");
    process.exit(process.exitCode ?? 130);
  }, 3_000);
  forceExit.unref();
}

function spawnManaged(command, args, options = {}) {
  const child = spawn(process.execPath, [managedChildScript, "--", command, ...args], {
    ...options,
    env: {
      ...process.env,
      ...options.env,
      DEV_IPHONE_SUPERVISOR_PID: String(process.pid),
    },
    detached: true,
    stdio: ["ignore", "pipe", "pipe"],
  });
  children.set(child.pid, child);
  child.once("exit", () => children.delete(child.pid));
  return child;
}

function monitorOutput(child, onLine) {
  let buffer = "";

  for (const stream of [child.stdout, child.stderr]) {
    stream.setEncoding("utf8");
    stream.on("data", chunk => {
      process.stdout.write(chunk);
      buffer += chunk;
      const lines = buffer.split(/\r?\n/);
      buffer = lines.pop();
      for (const line of lines) onLine(line);
    });
  }
}

function monitorCriticalChild(child, label) {
  child.once("exit", (code, signal) => {
    if (shuttingDown) return;
    console.error(`${label} exited unexpectedly (${signal ?? `code ${code}`}); stopping.`);
    process.exitCode = 1;
    stopAll();
  });
}

async function waitForTunnel(child, label, timeoutMs = 30_000) {
  return new Promise((resolve, reject) => {
    const timeout = setTimeout(() => {
      reject(new Error(`Timed out waiting for the ${label} tunnel URL`));
    }, timeoutMs);

    monitorOutput(child, line => {
      const url = line.match(/https:\/\/[a-z0-9-]+\.trycloudflare\.com/i)?.[0];
      if (!url) return;
      clearTimeout(timeout);
      resolve(url);
    });

    child.once("exit", () => {
      clearTimeout(timeout);
      reject(new Error(`The ${label} tunnel exited before it was ready`));
    });
  });
}

async function waitForNgrokUrl(timeoutMs = 30_000) {
  const deadline = Date.now() + timeoutMs;
  let lastError = new Error("ngrok did not report a public URL");

  while (Date.now() < deadline) {
    if (shuttingDown) throw new Error("Shutting down");
    try {
      const response = await fetch("http://127.0.0.1:4040/api/tunnels");
      if (!response.ok) {
        throw new Error(`ngrok local API responded ${response.status}`);
      }
      const payload = await response.json();
      const url = payload.tunnels?.find(tunnel => tunnel.public_url?.startsWith("https://"))?.public_url;
      if (url) return url;
      lastError = new Error("ngrok has no HTTPS tunnel yet");
    } catch (caught) {
      lastError = caught instanceof Error ? caught : new Error("Unable to reach ngrok local API");
    }
    await new Promise(resolve => setTimeout(resolve, 500));
  }

  throw lastError;
}

process.on("SIGINT", () => {
  if (shuttingDown) {
    signalChildren("SIGKILL");
    process.exit(130);
  }
  stopAll("SIGINT");
});
process.on("SIGTERM", () => stopAll("SIGTERM"));
process.on("SIGHUP", () => stopAll("SIGHUP"));
process.on("exit", () => stopAll("SIGTERM"));

const uvicorn = existsSync(path.join(apiDir, ".venv/bin/uvicorn"))
  ? path.join(apiDir, ".venv/bin/uvicorn")
  : "uvicorn";

const api = spawnManaged(
  uvicorn,
  ["app.main:app", "--port", "8000", "--reload"],
  { cwd: apiDir },
);
monitorCriticalChild(api, "API");
monitorOutput(api, () => {});

const proxy = spawnManaged("node", [path.join(rootDir, "scripts/local-proxy.mjs")]);
monitorCriticalChild(proxy, "Local proxy");
monitorOutput(proxy, () => {});

const web = spawnManaged("npm", ["run", "dev", "--", "--port", "3000"], {
  cwd: webDir,
  env: { ...process.env, NEXT_PUBLIC_API_URL: "/api" },
});
monitorCriticalChild(web, "Web app");
monitorOutput(web, () => {});

const tunnel = spawnManaged("ngrok", ["http", localProxyUrl.replace(/^http:\/\//, ""), "--log=stdout"]);
monitorCriticalChild(tunnel, "ngrok tunnel");
try {
  const webUrl = await waitForNgrokUrl();
  console.log(`\niPhone URL: ${webUrl}\n`);
} catch (error) {
  console.error(error.message);
  stopAll();
  process.exitCode = 1;
}

await Promise.race([
  Promise.allSettled([...children.values()].map(child => new Promise(resolve => child.once("exit", resolve)))),
  new Promise(resolve => {
    const interval = setInterval(() => {
      if (shuttingDown) {
        clearInterval(interval);
        resolve();
      }
    }, 500);
  }),
]);
