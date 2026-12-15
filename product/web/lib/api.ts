"use client";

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
  return fetch(apiUrl(path), init);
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

