import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, clearStoredTokens, getStoredTokens, setStoredTokens } from "../api/client";
import type { RoleName, User } from "../types";

const DEMO_ACCOUNTS: Record<RoleName, { email: string; password: string }> = {
  Admin: { email: "admin@labelguard.dev", password: "LabelGuard2026!" },
  Reviewer: { email: "reviewer@labelguard.dev", password: "LabelGuard2026!" },
  Viewer: { email: "viewer@labelguard.dev", password: "LabelGuard2026!" },
};

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  theme: "dark" | "light";
  toggleTheme: () => void;
  login: (email: string, password: string) => Promise<void>;
  switchDemoRole: (role: RoleName) => Promise<void>;
  logout: () => void;
  canReviewOrAdmin: boolean;
  isAdmin: boolean;
  toastMessage: string | null;
  showToast: (msg: string) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [theme, setTheme] = useState<"dark" | "light">(
    () => (localStorage.getItem("lg_theme") as "dark" | "light") || "dark"
  );
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("lg_theme", theme);
  }, [theme]);

  const showToast = useCallback((msg: string) => {
    setToastMessage(msg);
    setTimeout(() => {
      setToastMessage((cur) => (cur === msg ? null : cur));
    }, 3200);
  }, []);

  useEffect(() => {
    const { access } = getStoredTokens();
    if (!access) {
      setLoading(false);
      return;
    }
    api
      .me()
      .then((u) => setUser(u))
      .catch(() => clearStoredTokens())
      .finally(() => setLoading(false));
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const tokens = await api.login(email, password);
    setStoredTokens(tokens.access_token, tokens.refresh_token);
    const me = await api.me();
    setUser(me);
  }, []);

  const switchDemoRole = useCallback(
    async (role: RoleName) => {
      const creds = DEMO_ACCOUNTS[role];
      await login(creds.email, creds.password);
      showToast(`Authenticated as ${role} (${creds.email})`);
    },
    [login, showToast]
  );

  const logout = useCallback(() => {
    clearStoredTokens();
    setUser(null);
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  }, []);

  const canReviewOrAdmin = user?.role === "Admin" || user?.role === "Reviewer";
  const isAdmin = user?.role === "Admin";

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        theme,
        toggleTheme,
        login,
        switchDemoRole,
        logout,
        canReviewOrAdmin,
        isAdmin,
        toastMessage,
        showToast,
      }}
    >
      {children}
      {toastMessage && (
        <div
          role="status"
          className="fixed bottom-5 right-5 z-50 rounded-xl bg-raised border border-mint/40 px-4 py-2.5 text-sm text-text-primary shadow-xl transition-all duration-200"
        >
          {toastMessage}
        </div>
      )}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
