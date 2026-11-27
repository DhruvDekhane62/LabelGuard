import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { useAuth } from "../hooks/useAuth";

export function LoginPage() {
  const { login, switchDemoRole } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("reviewer@labelguard.dev");
  const [password, setPassword] = useState("LabelGuard2026!");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await login(email, password);
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed");
    } finally {
      setBusy(false);
    }
  };

  const quickLogin = async (role: "Admin" | "Reviewer" | "Viewer") => {
    setError(null);
    setBusy(true);
    try {
      await switchDemoRole(role);
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo login failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-bg text-text-primary flex items-center justify-center p-6">
      <div className="max-w-md w-full rounded-2xl bg-panel border border-border p-8 shadow-2xl">
        <div className="flex items-center gap-2.5 mb-4">
          <ShieldCheck className="w-7 h-7 text-mint" />
          <span className="font-serif text-2xl font-bold">
            Label<span className="text-mint">Guard</span>
          </span>
        </div>
        <div className="eyebrow mb-2">Medical Device Compliance</div>
        <h1 className="font-serif text-3xl font-semibold mb-2">
          Every label, <span className="text-mint">traced</span> to a rule
        </h1>
        <p className="text-xs text-text-secondary mb-6">
          Deterministic rules decide. AI only suggests. Humans approve.
        </p>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs text-text-secondary mb-1">Email</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              className="w-full rounded-xl bg-raised border border-border px-3.5 py-2.5 text-sm text-text-primary focus:outline-none focus:border-mint"
            />
          </div>
          <div>
            <label className="block text-xs text-text-secondary mb-1">Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              className="w-full rounded-xl bg-raised border border-border px-3.5 py-2.5 text-sm text-text-primary focus:outline-none focus:border-mint"
            />
          </div>
          {error && (
            <div className="rounded-lg bg-critical/15 border border-critical/40 px-3 py-2 text-xs text-critical">
              {error}
            </div>
          )}
          <button
            type="submit"
            disabled={busy}
            className="w-full py-2.5 rounded-full bg-mint text-[#042027] text-xs font-bold uppercase tracking-wider hover:opacity-90 disabled:opacity-50"
          >
            {busy ? "Signing in..." : "Sign In"}
          </button>
        </form>

        <div className="mt-6 pt-5 border-t border-border">
          <div className="text-xs text-text-muted mb-2.5">Quick Dev Sign-In (Seeded Accounts)</div>
          <div className="grid grid-cols-3 gap-2">
            {(["Admin", "Reviewer", "Viewer"] as const).map((r) => (
              <button
                key={r}
                type="button"
                disabled={busy}
                onClick={() => quickLogin(r)}
                className="px-2 py-2 rounded-xl border border-border bg-raised text-xs font-medium text-text-primary hover:border-mint/50 transition"
              >
                {r}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
