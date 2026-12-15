#!/usr/bin/env node

import { spawn } from "node:child_process";
import process from "node:process";

const separatorIndex = process.argv.indexOf("--");
const command = process.argv[separatorIndex + 1];
const args = process.argv.slice(separatorIndex + 2);
const supervisorPid = Number(process.env.DEV_IPHONE_SUPERVISOR_PID);

if (separatorIndex < 0 || !command || !Number.isInteger(supervisorPid) || supervisorPid <= 0) {
  console.error("Usage: managed-child.mjs -- <command> [args...]");
  process.exit(1);
}

let shuttingDown = false;

function stop(signal = "SIGTERM") {
  if (shuttingDown) return;
  shuttingDown = true;

  try {
    process.kill(-process.pid, signal);
  } catch {
    process.exit();
  }

  setTimeout(() => {
    try {
      process.kill(-process.pid, "SIGKILL");
    } catch {
      process.exit();
    }
  }, 2_000).unref();
}

function checkSupervisor() {
  if (process.ppid !== supervisorPid) {
    stop();
    return;
  }

  try {
    process.kill(supervisorPid, 0);
  } catch {
    stop();
  }
}

process.on("SIGINT", () => stop("SIGINT"));
process.on("SIGTERM", () => stop("SIGTERM"));
process.on("SIGHUP", () => stop("SIGHUP"));
setInterval(checkSupervisor, 250).unref();

spawn(command, args, { stdio: "inherit" }).once("exit", (code, signal) => {
  process.exitCode = signal ? 1 : code ?? 1;
  process.exit();
});
