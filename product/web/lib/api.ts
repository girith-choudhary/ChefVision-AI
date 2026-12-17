"use client";

import { readToken, UNAUTHORIZED_EVENT } from "@/lib/auth";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type ApiConnection = "http" | "websocket";
export type ApiUrlOptions = {
  connection?: ApiConnection;
};

export function apiUrl(path: string, options: ApiUrlOptions = {}): string {
  const suffix = path.startsWith("/") ? path : `/${path}`;
  const base = new URL(API_URL, window.location.origin);
  const basePath = base.pathname === "/" ? "" : base.pathname.replace(/\/$/, "");
  const url = new URL(`${basePath}${suffix}`, base);

  if (options.connection === "websocket") {
    url.protocol = base.protocol === "https:" ? "wss:" : "ws:";
  }

  return url.toString();
}

export async function apiRequest(path: string, init?: RequestInit): Promise<Response> {
  const token = readToken();
  const headers = new Headers(init?.headers);
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(apiUrl(path), { ...init, headers });
  if (response.status === 401 && token && typeof window !== "undefined") {
    window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
  }
  return response;
}

export async function apiJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiRequest(path, init);
  if (!response.ok) throw new Error(`API responded ${response.status}`);
  return response.json() as Promise<T>;
}

export async function apiGet<T>(path: string): Promise<T> {
  return apiJson<T>(path);
}

export async function apiPost<T>(path: string, body?: unknown): Promise<T> {
  return apiJson<T>(path, {
    method: "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

export async function apiPut<T>(path: string, body?: unknown): Promise<T> {
  return apiJson<T>(path, {
    method: "PUT",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

