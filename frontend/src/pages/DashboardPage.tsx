import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import { KpiCard } from "../components/KpiCard";
import { StatusBadge } from "../components/StatusBadge";

const SEV_COLORS: Record<string, string> = {
  Critical: "#FF6B5A",
  Major: "#FFA94D",
  Minor: "#F5D547",
  Info: "#4ADE9A",
};

export function DashboardPage() {
  const navigate = useNavigate();
  const [productId, setProductId] = useState("");
  const [marketCode, setMarketCode] = useState("");
  const [regulation, setRegulation] = useState("");

  const { data: products = [] } = useQuery({ queryKey: ["products"], queryFn: api.listProducts });
  const { data: markets = [] } = useQuery({ queryKey: ["markets"], queryFn: api.listMarkets });

  const { data: summary, isLoading } = useQuery({
    queryKey: ["dashboard", productId, marketCode, regulation],
    queryFn: () =>
      api.dashboardSummary({
        product_id: productId || undefined,
        market_code: marketCode || undefined,
        regulation: regulation || undefined,
      }),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="eyebrow">Compliance Overview</div>
          <h1 className="font-serif text-3xl md:text-4xl font-semibold mt-1">
            Every label, <span className="text-mint">traced</span> to a rule
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            aria-label="Filter by product"
            value={productId}
            onChange={(e) => setProductId(e.target.value)}
            className="rounded-lg bg-panel border border-border px-3 py-2 text-text-primary"
          >
            <option value="">All Products</option>
            {products.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter by market"
            value={marketCode}
            onChange={(e) => setMarketCode(e.target.value)}
            className="rounded-lg bg-panel border border-border px-3 py-2 text-text-primary"
          >
            <option value="">All Markets</option>
            {markets.map((m) => (
              <option key={m.id} value={m.code}>
                {m.code} — {m.name}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter by regulation"
            value={regulation}
            onChange={(e) => setRegulation(e.target.value)}
            className="rounded-lg bg-panel border border-border px-3 py-2 text-text-primary"
          >
            <option value="">All Regulations</option>
            <option value="FDA 21 CFR Part 801">FDA 21 CFR Part 801</option>
            <option value="EU MDR 2017/745">EU MDR 2017/745</option>
            <option value="ISO 15223-1">ISO 15223-1</option>
            <option value="UDI (GS1)">UDI (GS1)</option>
          </select>
        </div>
      </div>

      {isLoading || !summary ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-28 rounded-2xl bg-panel border border-border animate-pulse" />
          ))}
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <KpiCard
              label="Labels Checked"
              value={summary.kpis.labels_checked}
              subtitle={`${summary.kpis.pass_rate_pct}% currently passing`}
              accent="mint"
            />
            <KpiCard
              label="Open Issues"
              value={summary.kpis.open_issues}
              subtitle="Deterministic rule findings"
              accent="major"
            />
            <KpiCard
              label="Critical Findings"
              value={summary.kpis.critical_findings}
              subtitle="Must resolve before release"
              accent="critical"
            />
            <KpiCard
              label="Avg Review Time Saved"
              value={summary.kpis.avg_review_time_saved_pct}
              suffix="%"
              subtitle={`${summary.kpis.manual_baseline_minutes}m manual → ${summary.kpis.automated_minutes}m`}
              accent="mint"
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="rounded-2xl bg-panel border border-border p-5">
              <h3 className="font-serif text-lg font-semibold mb-3">Issues by Severity</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={summary.issues_by_severity} layout="vertical" margin={{ left: 10, right: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                    <XAxis type="number" stroke="#8FB5B8" fontSize={12} />
                    <YAxis type="category" dataKey="name" stroke="#8FB5B8" fontSize={12} width={70} />
                    <Tooltip contentStyle={{ backgroundColor: "#0B3540", borderColor: "rgba(255,255,255,0.12)" }} />
                    <Bar dataKey="count" radius={[0, 6, 6, 0]}>
                      {summary.issues_by_severity.map((entry) => (
                        <Cell key={entry.name} fill={SEV_COLORS[entry.name] || "#4ADE9A"} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-2xl bg-panel border border-border p-5">
              <h3 className="font-serif text-lg font-semibold mb-3">Issues by Rule Category</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={summary.issues_by_category} margin={{ left: 0, right: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                    <XAxis dataKey="name" stroke="#8FB5B8" fontSize={11} />
                    <YAxis stroke="#8FB5B8" fontSize={12} />
                    <Tooltip contentStyle={{ backgroundColor: "#0B3540", borderColor: "rgba(255,255,255,0.12)" }} />
                    <Bar dataKey="count" fill="#4ADE9A" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-2xl bg-panel border border-border p-5">
              <h3 className="font-serif text-lg font-semibold mb-3">Compliance Trend (% Passing)</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={summary.compliance_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                    <XAxis dataKey="period" stroke="#8FB5B8" fontSize={12} />
                    <YAxis domain={[0, 100]} stroke="#8FB5B8" fontSize={12} />
                    <Tooltip contentStyle={{ backgroundColor: "#0B3540", borderColor: "rgba(255,255,255,0.12)" }} />
                    <Line type="monotone" dataKey="pass_rate" stroke="#4ADE9A" strokeWidth={3} dot={{ r: 4 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-2xl bg-panel border border-border p-5">
              <h3 className="font-serif text-lg font-semibold mb-3">Labels by Workflow State</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={summary.labels_by_state}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                    <XAxis dataKey="name" stroke="#8FB5B8" fontSize={12} />
                    <YAxis stroke="#8FB5B8" fontSize={12} />
                    <Tooltip contentStyle={{ backgroundColor: "#0B3540", borderColor: "rgba(255,255,255,0.12)" }} />
                    <Bar dataKey="count" fill="#60A5FA" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="rounded-2xl bg-panel border border-border p-5">
              <h3 className="font-serif text-lg font-semibold mb-3">Needs My Action</h3>
              <div className="space-y-2.5">
                {summary.needs_my_action.length === 0 ? (
                  <p className="text-sm text-text-muted">All label versions are released.</p>
                ) : (
                  summary.needs_my_action.map((item) => (
                    <div
                      key={item.label_version_id}
                      className="flex items-center justify-between gap-3 rounded-xl bg-raised/60 border border-border px-3.5 py-2.5"
                    >
                      <div className="min-w-0">
                        <div className="text-sm font-medium text-text-primary truncate">
                          {item.label_name}
                        </div>
                        <div className="text-xs text-text-muted">
                          {item.market_code} · {item.open_findings} open finding(s)
                        </div>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <StatusBadge state={item.state} escalated={item.escalated} />
                        <button
                          type="button"
                          onClick={() => navigate(`/review/${item.label_version_id}`)}
                          className="px-3 py-1 rounded-lg border border-border bg-panel text-xs font-medium hover:border-mint/50"
                        >
                          Open
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="rounded-2xl bg-panel border border-border p-5">
              <h3 className="font-serif text-lg font-semibold mb-3">Recent Audit Events</h3>
              <div className="space-y-2">
                {summary.recent_audit_events.length === 0 ? (
                  <p className="text-sm text-text-muted">No audit events recorded yet.</p>
                ) : (
                  summary.recent_audit_events.map((ev) => (
                    <div
                      key={ev.seq}
                      className="flex items-center justify-between gap-2 text-xs border-b border-border/60 pb-2 last:border-none"
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="font-mono text-mint">#{ev.seq}</span>
                        <span className="uppercase text-text-muted">{ev.actor_type}</span>
                        <span className="text-text-primary truncate">{ev.action}</span>
                      </div>
                      <code className="font-mono text-text-muted shrink-0">{ev.hash_short}</code>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
