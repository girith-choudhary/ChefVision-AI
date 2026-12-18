"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

import { apiRequest } from "@/lib/api";
import {
  readToken,
  readUser,
  UNAUTHORIZED_EVENT,
  writeToken,
  writeUser,
} from "@/lib/auth";

export type AuthUser = {
  id: number;
  username: string;
  display_name: string;
  restaurant_id: number;
  restaurant_name: string | null;
  role: string;
};

type AuthContextValue = {
  ready: boolean;
  token: string | null;
  user: AuthUser | null;
  login: (username: string, password: string) => Promise<void>;
  signup: (username: string, password: string, restaurantId: number) => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

async function submitCredentials(
  mode: "login" | "signup",
  username: string,
  password: string,
  restaurantId?: number,
): Promise<{ access_token: string; user: AuthUser }> {
  const response = await apiRequest(`/auth/${mode}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      username,
      password,
      ...(restaurantId === undefined ? {} : { restaurant_id: restaurantId }),
    }),
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const payload = (await response.json()) as { detail?: unknown };
      if (typeof payload.detail === "string") message = payload.detail;
    } catch {}
    throw new Error(message);
  }

  return (await response.json()) as { access_token: string; user: AuthUser };
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false);
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);

  useEffect(() => {
    setToken(readToken());
    setUser(readUser<AuthUser>());
    setReady(true);

    const onUnauthorized = () => {
      writeToken(null);
      writeUser(null);
      setToken(null);
      setUser(null);
    };
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, []);

  const authenticate = useCallback(
    async (mode: "login" | "signup", username: string, password: string, restaurantId?: number) => {
      const payload = await submitCredentials(mode, username, password, restaurantId);
      writeToken(payload.access_token);
      writeUser(payload.user);
      setToken(payload.access_token);
      setUser(payload.user);
    },
    [],
  );

  const login = useCallback(
    (username: string, password: string) => authenticate("login", username, password),
    [authenticate],
  );
  const signup = useCallback(
    (username: string, password: string, restaurantId: number) =>
      authenticate("signup", username, password, restaurantId),
    [authenticate],
  );
  const logout = useCallback(async () => {
    const response = await apiRequest("/auth/logout", { method: "POST" });
    if (!response.ok && response.status !== 401) {
      let message = `Log out failed (${response.status})`;
      try {
        const payload = (await response.json()) as { detail?: unknown };
        if (typeof payload.detail === "string") message = payload.detail;
      } catch {}
      throw new Error(message);
    }
    writeToken(null);
    writeUser(null);
    setToken(null);
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ ready, token, user, login, signup, logout }),
    [ready, token, user, login, signup, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used within AuthProvider");
  return value;
}
