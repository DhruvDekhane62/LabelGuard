import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { api } from "../api/client";
import { DataTable } from "../components/DataTable";
import { ImpactGraph } from "../components/ImpactGraph";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../hooks/useAuth";
import type { ImpactAnalysis } from "../types";

const CHANGED_FIELDS = [
  { value: "manufacturer_address", label: "Manufacturer Address" },
  { value: "udi_di", label: "UDI-DI" },
  { value: "shelf_life_months", label: "Shelf Life / Expiry" },
  { value: "sterile", label: "Sterile / Sterilization Method" },
  { value: "single_use", label: "Single-Use Warning" },
  { value: "rx_only", label: "Rx Only Statement (US)" },
  { value: "authorized_rep", label: "EU Authorised Rep" },
  { value: "ce_notified_body", label: "CE Notified Body (EU)" },
];

export function ImpactPage() {
  const navigate = useNavigate();
  const { canReviewOrAdmin, showToast } = useAuth();
  const { data: products = [] } = useQuery({ queryKey: ["products"], queryFn: api.listProducts });

  const [productId, setProductId] = useState("");
  const [changedField, setChangedField] = useState("manufacturer_address");
  const [impact, setImpact] = useState<ImpactAnalysis | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (products[0] && !productId) setProductId(products[0].id);
  }, [products, productId]);

  const handleAnalyze = async () => {
    if (!productId) return;
    setBusy(true);
    try {
      const res = await api.analyzeImpact(productId, changedField);
      setImpact(res);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Impact analysis failed");
    } finally {
      setBusy(false);
    }
  };

  const handleRecheckAll = async () => {
    if (!impact) return;
    setBusy(true);
    try {
      let count = 0;
      for (const item of impact.affected) {
        if (item.state !== "Released") {
          await api.validateVersion(item.label_version_id);
          count += 1;
        }
      }
      showToast(`Re-checked ${count} mutable label version(s) against deterministic rules`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Re-check failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="eyebrow">Dependency Graph</div>
          <h1 className="font-serif text-3xl font-semibold mt-1">Change Impact Analysis</h1>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            aria-label="Product"
            value={productId}
            onChange={(e) => setProductId(e.target.value)}
            className="rounded-lg bg-panel border border-border px-3 py-2 text-text-primary"
          >
            {products.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.model_no})
              </option>
            ))}
          </select>
          <select
            aria-label="Changed field"
            value={changedField}
            onChange={(e) => setChangedField(e.target.value)}
            className="rounded-lg bg-panel border border-border px-3 py-2 text-text-primary"
          >
            {CHANGED_FIELDS.map((f) => (
              <option key={f.value} value={f.value}>
                {f.label}
              </option>
            ))}
          </select>
          {canReviewOrAdmin && (
            <button
              type="button"
              disabled={busy || !productId}
              onClick={handleAnalyze}
              className="px-4 py-2 rounded-full bg-mint text-[#042027] font-bold uppercase tracking-wider disabled:opacity-40"
            >
              {busy ? "Analyzing..." : "Analyze Impact"}
            </button>
          )}
        </div>
      </div>

      <ImpactGraph
        nodes={impact?.graph?.nodes || []}
        edges={impact?.graph?.edges || []}
      />

      {impact && (
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-xl font-semibold">
              Affected Label Versions ({impact.affected.length})
            </h2>
            {canReviewOrAdmin && impact.affected.length > 0 && (
              <button
                type="button"
                disabled={busy}
                onClick={handleRecheckAll}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-mint/50 bg-mint/10 text-mint text-xs font-semibold hover:bg-mint/20"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${busy ? "animate-spin" : ""}`} />
                Re-check All Affected
              </button>
            )}
          </div>

          <DataTable
            rows={impact.affected}
            rowKey={(a) => a.label_version_id}
            onRowClick={(a) => navigate(`/review/${a.label_version_id}`)}
            columns={[
              {
                key: "ver",
                header: "Label / Version",
                render: (a) => (
                  <div>
                    <span className="font-medium text-text-primary">{a.label_type}</span>{" "}
                    <span className="font-mono text-xs text-mint">v{a.version_no}</span>
                  </div>
                ),
              },
              {
                key: "mkt",
                header: "Market / Language",
                render: (a) => (
                  <span className="text-xs">
                    {a.market_code} ({a.market_name}) · {a.language_code.toUpperCase()}
                  </span>
                ),
              },
              { key: "state", header: "State", render: (a) => <StatusBadge state={a.state} /> },
              { key: "reason", header: "Impact Reason", render: (a) => <span className="text-xs text-text-secondary">{a.reason}</span> },
            ]}
          />
        </div>
      )}
    </div>
  );
}
