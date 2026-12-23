"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

import { apiRequest, apiUrl } from "@/lib/api";
import {
  readToken,
  TOKEN_KEY,
  UNAUTHORIZED_EVENT,
  writeToken,
  writeUser,
} from "@/lib/auth";

export type AuthUser = {
  id: number;
  email: string;
  display_name: string;
  restaurant_id: number | null;
  restaurant_name: string | null;
  role: string | null;
  onboarding_completed: boolean;
  onboarding_next_step: string | null;
  is_admin: boolean;
};

type AuthContextValue = {
  ready: boolean;
  token: string | null;
  user: AuthUser | null;
  login: (email: string, password: string) => Promise<void>;
  signup: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  updateUser: (patch: Partial<AuthUser>) => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

async function submitCredentials(
  mode: "login" | "signup",
  email: string,
  password: string,
): Promise<{ access_token: string; user: AuthUser }> {
  const response = await apiRequest(`/auth/${mode}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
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

async function verifyStoredSession(candidate: string): Promise<AuthUser | null> {
  try {
    const response = await fetch(apiUrl("/auth/session"), {
      headers: { Authorization: `Bearer ${candidate}` },
    });
    if (!response.ok) return null;
    return (await response.json()) as AuthUser;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false);
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);

  const clearSession = useCallback(() => {
    writeToken(null);
    writeUser(null);
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    let active = true;

    const syncStoredSession = async (candidate: string) => {
      const verified = await verifyStoredSession(candidate);
      if (!active || readToken() !== candidate) return;
      if (!verified) {
        clearSession();
        return;
      }
      writeUser(verified);
      setToken(candidate);
      setUser(verified);
    };

    const onUnauthorized = () => clearSession();

    const onStorage = (event: StorageEvent) => {
      if (event.key !== null && event.key !== TOKEN_KEY) return;
      const stored = readToken();
      if (!stored) {
        clearSession();
        return;
      }
      void syncStoredSession(stored);
    };

    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    window.addEventListener("storage", onStorage);

    const storedToken = readToken();
    if (!storedToken) {
      clearSession();
      setReady(true);
    } else {
      setToken(storedToken);
      setUser(null);
      void syncStoredSession(storedToken).finally(() => {
        if (active) setReady(true);
      });
    }

    return () => {
      active = false;
      window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
      window.removeEventListener("storage", onStorage);
    };
  }, [clearSession]);

  const authenticate = useCallback(
    async (mode: "login" | "signup", email: string, password: string) => {
      const payload = await submitCredentials(mode, email, password);
      writeToken(payload.access_token);
      writeUser(payload.user);
      setToken(payload.access_token);
      setUser(payload.user);
    },
    [],
  );

  const login = useCallback(
    (email: string, password: string) => authenticate("login", email, password),
    [authenticate],
  );
  const signup = useCallback(
    (email: string, password: string) => authenticate("signup", email, password),
    [authenticate],
  );
  const logout = useCallback(async () => {
    try {
      await apiRequest("/auth/logout", { method: "POST" });
    } catch {
      // Clear the local session even if the server is unreachable.
    } finally {
      clearSession();
    }
  }, [clearSession]);
  const updateUser = useCallback((patch: Partial<AuthUser>) => {
    setUser((current) => {
      if (!current) return current;
      const next = { ...current, ...patch };
      writeUser(next);
      return next;
    });
  }, []);

  const value = useMemo(
    () => ({ ready, token, user, login, signup, logout, updateUser }),
    [ready, token, user, login, signup, logout, updateUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used within AuthProvider");
  return value;
}
