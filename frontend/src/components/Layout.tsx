import React, { useEffect, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  CheckSquare,
  FileDiff,
  FileSpreadsheet,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Moon,
  Package,
  Scale,
  ShieldCheck,
  Sun,
  Upload,
  X,
} from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../hooks/useAuth";
import type { Label, Language, Market, Product, RoleName } from "../types";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/products", label: "Products & Labels", icon: Package },
  { to: "/review", label: "Label Review", icon: CheckSquare },
  { to: "/diff", label: "Artwork Redline", icon: FileDiff },
  { to: "/impact", label: "Change Impact", icon: GitBranch },
  { to: "/workflow", label: "Approval Workflow", icon: ShieldCheck },
  { to: "/reports", label: "Reports", icon: FileSpreadsheet },
  { to: "/rules", label: "Rules Library", icon: Scale },
  { to: "/audit", label: "Audit Log", icon: Activity },
  { to: "/evaluation", label: "Evaluation", icon: BarChart3 },
];

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, theme, toggleTheme, switchDemoRole, logout, canReviewOrAdmin, showToast } = useAuth();
  const navigate = useNavigate();
  const [uploadOpen, setUploadOpen] = useState(false);

  return (
    <div className="min-h-screen flex bg-bg text-text-primary">
      <aside className="w-60 shrink-0 bg-panel border-r border-border flex flex-col p-4">
        <div className="px-2 pb-4 border-b border-border">
          <div className="font-serif text-2xl font-bold tracking-tight text-text-primary">
            Label<span className="text-mint">Guard</span>
          </div>
          <p className="text-[11px] text-text-muted mt-1 leading-snug">
            Rules decide. AI suggests. Humans approve.
          </p>
        </div>

        <nav className="mt-4 space-y-1 flex-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium tracking-wide transition-all duration-150 ${
                  isActive
                    ? "bg-mint text-[#042027] font-semibold shadow-sm"
                    : "text-text-secondary hover:bg-raised hover:text-text-primary"
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="pt-3 border-t border-border text-xs text-text-muted space-y-2">
          <div className="px-2">
            <div className="text-text-primary font-medium truncate">{user?.name}</div>
            <div className="truncate">{user?.email}</div>
          </div>
          <button
            type="button"
            onClick={() => {
              logout();
              navigate("/login");
            }}
            className="w-full flex items-center gap-2 px-3 py-2 rounded-xl border border-border text-text-secondary hover:text-critical hover:border-critical/40 transition"
          >
            <LogOut className="w-3.5 h-3.5" />
            Sign out
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 px-6 bg-panel/80 backdrop-blur border-b border-border flex items-center justify-between gap-4 sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <span className="font-serif text-lg font-semibold text-text-primary hidden sm:inline">
              LabelGuard
            </span>
            <span className="text-xs px-2.5 py-0.5 rounded-full bg-raised border border-border text-text-secondary">
              Role: <strong className="text-mint">{user?.role}</strong>
            </span>
          </div>

          <div className="flex items-center gap-3">
            <label className="flex items-center gap-2 text-xs text-text-secondary">
              <span className="hidden md:inline">Demo Role:</span>
              <select
                aria-label="Demo role switcher"
                value={user?.role || "Viewer"}
                onChange={(e) => {
                  switchDemoRole(e.target.value as RoleName).catch((err) =>
                    showToast(err instanceof Error ? err.message : "Role switch failed")
                  );
                }}
                className="rounded-lg bg-raised border border-border px-2.5 py-1.5 text-xs text-text-primary focus:outline-none focus:border-mint"
              >
                <option value="Admin">Admin</option>
                <option value="Reviewer">Reviewer</option>
                <option value="Viewer">Viewer</option>
              </select>
            </label>

            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle Light/Dark theme"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-border bg-raised text-xs font-medium text-text-primary hover:border-mint/50 transition"
            >
              {theme === "dark" ? <Sun className="w-3.5 h-3.5 text-minor" /> : <Moon className="w-3.5 h-3.5" />}
              <span>{theme === "dark" ? "Light" : "Dark"}</span>
            </button>

            <button
              type="button"
              disabled={!canReviewOrAdmin}
              onClick={() => setUploadOpen(true)}
              title={canReviewOrAdmin ? "Upload label artwork" : "Reviewer or Admin required to upload"}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-mint text-[#042027] text-xs font-bold uppercase tracking-wider hover:opacity-90 disabled:opacity-40 disabled:cursor-not-allowed transition"
            >
              <Upload className="w-3.5 h-3.5" />
              UPLOAD LABEL
            </button>
          </div>
        </header>

        <main className="flex-1 p-6 overflow-y-auto">{children}</main>
      </div>

      {uploadOpen && (
        <UploadLabelModal
          onClose={() => setUploadOpen(false)}
          onUploaded={(versionId) => {
            setUploadOpen(false);
            navigate(`/review/${versionId}`);
          }}
        />
      )}
    </div>
  );
}

function UploadLabelModal({
  onClose,
  onUploaded,
}: {
  onClose: () => void;
  onUploaded: (versionId: string) => void;
}) {
  const { showToast } = useAuth();
  const [products, setProducts] = useState<Product[]>([]);
  const [markets, setMarkets] = useState<Market[]>([]);
  const [languages, setLanguages] = useState<Language[]>([]);
  const [labels, setLabels] = useState<Label[]>([]);

  const [productId, setProductId] = useState("");
  const [marketId, setMarketId] = useState("");
  const [languageId, setLanguageId] = useState("");
  const [labelType, setLabelType] = useState<"unit_carton" | "pouch" | "IFU" | "implant_card">("unit_carton");
  const [versionNo, setVersionNo] = useState("1.0");
  const [file, setFile] = useState<File | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    Promise.all([api.listProducts(), api.listMarkets(), api.listLanguages(), api.listLabels()]).then(
      ([prods, mkts, langs, lbls]) => {
        setProducts(prods);
        setMarkets(mkts);
        setLanguages(langs);
        setLabels(lbls);
        if (prods[0]) setProductId(prods[0].id);
        if (mkts[0]) setMarketId(mkts[0].id);
        if (langs[0]) setLanguageId(langs[0].id);
      }
    );
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !productId || !marketId || !languageId) return;
    setBusy(true);
    try {
      setStatusMsg("Creating or matching label record...");
      let targetLabel = labels.find(
        (l) =>
          l.product_id === productId &&
          l.market_id === marketId &&
          l.language_id === languageId &&
          l.label_type === labelType
      );
      if (!targetLabel) {
        targetLabel = await api.createLabel({
          product_id: productId,
          market_id: marketId,
          language_id: languageId,
          label_type: labelType,
        });
      }

      setStatusMsg("Uploading label artwork...");
      const lv = await api.uploadLabelVersion(targetLabel.id, versionNo, file);

      setStatusMsg("Running OCR, barcode & symbol extraction...");
      const job = await api.triggerExtract(lv.id, false);
      if (job.job_id) {
        for (let i = 0; i < 30; i++) {
          await new Promise((r) => setTimeout(r, 400));
          const st = await api.getJob(job.job_id);
          if (st.status === "completed") break;
          if (st.status === "failed") throw new Error(st.error || "Extraction failed");
        }
      }

      setStatusMsg("Running deterministic compliance rules...");
      await api.validateVersion(lv.id);
      showToast(`Label v${lv.version_no} extracted and validated`);
      onUploaded(lv.id);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy(false);
      setStatusMsg(null);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="w-full max-w-lg rounded-2xl bg-panel border border-border p-6 shadow-2xl">
        <div className="flex items-center justify-between mb-4">
          <div>
            <div className="eyebrow">Pipeline Step 1–3</div>
            <h2 className="font-serif text-xl font-semibold mt-1">Upload Label Artwork</h2>
          </div>
          <button type="button" onClick={onClose} className="p-1 text-text-muted hover:text-text-primary">
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3 text-sm">
          <div>
            <label className="block text-xs text-text-secondary mb-1">Product</label>
            <select
              value={productId}
              onChange={(e) => setProductId(e.target.value)}
              className="w-full rounded-lg bg-raised border border-border px-3 py-2 text-text-primary"
            >
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.model_no})
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-text-secondary mb-1">Market</label>
              <select
                value={marketId}
                onChange={(e) => setMarketId(e.target.value)}
                className="w-full rounded-lg bg-raised border border-border px-3 py-2 text-text-primary"
              >
                {markets.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.code} — {m.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs text-text-secondary mb-1">Language</label>
              <select
                value={languageId}
                onChange={(e) => setLanguageId(e.target.value)}
                className="w-full rounded-lg bg-raised border border-border px-3 py-2 text-text-primary"
              >
                {languages.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.code.toUpperCase()} — {l.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-text-secondary mb-1">Label Type</label>
              <select
                value={labelType}
                onChange={(e) => setLabelType(e.target.value as typeof labelType)}
                className="w-full rounded-lg bg-raised border border-border px-3 py-2 text-text-primary"
              >
                <option value="unit_carton">unit_carton</option>
                <option value="pouch">pouch</option>
                <option value="IFU">IFU</option>
                <option value="implant_card">implant_card</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-text-secondary mb-1">Version No</label>
              <input
                value={versionNo}
                onChange={(e) => setVersionNo(e.target.value)}
                className="w-full rounded-lg bg-raised border border-border px-3 py-2 text-text-primary"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs text-text-secondary mb-1">Artwork File (PDF, PNG, JPG)</label>
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              required
              className="w-full rounded-lg bg-raised border border-border px-3 py-2 text-xs text-text-secondary"
            />
          </div>

          {statusMsg && <div className="text-xs text-mint font-medium">{statusMsg}</div>}

          <div className="pt-2 flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-lg border border-border text-xs font-medium text-text-secondary"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={busy || !file}
              className="px-5 py-2 rounded-full bg-mint text-[#042027] text-xs font-bold uppercase tracking-wider disabled:opacity-40"
            >
              {busy ? "Processing..." : "Upload & Validate"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
