import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api/client";
import { DataTable } from "../components/DataTable";
import { KpiCard } from "../components/KpiCard";
import { RuleIdTag } from "../components/RuleIdTag";

export function EvaluationPage() {
  const { data, isLoading } = useQuery({ queryKey: ["evaluation"], queryFn: api.evaluation });

  if (isLoading || !data) {
    return <div className="text-sm text-text-secondary">Computing rules engine evaluation...</div>;
  }

  const chartData = data.by_category.map((c) => ({
    category: c.category,
    Precision: Math.round(c.precision * 100),
    Recall: Math.round(c.recall * 100),
    F1: Math.round(c.f1 * 100),
  }));

  return (
    <div className="space-y-6">
      <div>
        <div className="eyebrow">Benchmark &amp; Ground Truth</div>
        <h1 className="font-serif text-3xl font-semibold mt-1">
          Rules Engine Evaluation ({data.total_labels_evaluated} Synthetic Labels)
        </h1>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard label="Precision" value={Math.round(data.overall.precision * 100)} suffix="%" subtitle={`TP ${data.overall.tp} · FP ${data.overall.fp}`} accent="mint" />
        <KpiCard label="Recall" value={Math.round(data.overall.recall * 100)} suffix="%" subtitle={`TP ${data.overall.tp} · FN ${data.overall.fn}`} accent="mint" />
        <KpiCard label="F1 Score" value={Math.round(data.overall.f1 * 100)} suffix="%" subtitle="Across all 5 rule categories" accent="mint" />
        <KpiCard
          label="Time Saved vs Manual"
          value={Math.round(data.time_metrics.time_saved_pct)}
          suffix="%"
          subtitle={`${data.time_metrics.manual_baseline_minutes}m → ${data.time_metrics.automated_minutes}m per label`}
          accent="mint"
        />
      </div>

      <div className="rounded-xl border border-border bg-panel p-4 text-xs text-text-secondary">
        <strong className="text-mint">Documented Baseline Assumption:</strong> {data.time_metrics.assumption}
      </div>

      <div className="rounded-2xl bg-panel border border-border p-5">
        <h3 className="font-serif text-lg font-semibold mb-3">Precision / Recall / F1 by Rule Category (%)</h3>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
              <XAxis dataKey="category" stroke="#8FB5B8" fontSize={11} />
              <YAxis domain={[0, 100]} stroke="#8FB5B8" fontSize={12} />
              <Tooltip contentStyle={{ backgroundColor: "#0B3540", borderColor: "rgba(255,255,255,0.12)" }} />
              <Bar dataKey="Precision" fill="#4ADE9A" radius={[4, 4, 0, 0]} />
              <Bar dataKey="Recall" fill="#60A5FA" radius={[4, 4, 0, 0]} />
              <Bar dataKey="F1" fill="#FFA94D" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div>
        <h2 className="font-serif text-xl font-semibold mb-3">Ground-Truth Fixture Breakdown</h2>
        <DataTable
          rows={data.per_label}
          rowKey={(r) => r.slug}
          columns={[
            {
              key: "slug",
              header: "Synthetic Label",
              render: (r) => (
                <div>
                  <div className="font-mono text-xs text-text-primary">{r.slug}</div>
                  <div className="text-xs text-text-muted">{r.defect_summary}</div>
                </div>
              ),
            },
            { key: "mkt", header: "Market", render: (r) => <span className="text-xs font-semibold">{r.market_code}</span> },
            {
              key: "expected",
              header: "Expected Seeded Errors",
              render: (r) =>
                r.expected_rule_ids.length ? (
                  <div className="flex flex-wrap gap-1">
                    {r.expected_rule_ids.map((id) => (
                      <RuleIdTag key={id} ruleId={id} />
                    ))}
                  </div>
                ) : (
                  <span className="text-xs text-mint">None (Clean)</span>
                ),
            },
            {
              key: "score",
              header: "TP / FP / FN",
              render: (r) => (
                <span className="font-mono text-xs">
                  {r.tp} / {r.fp} / {r.fn}
                </span>
              ),
            },
          ]}
        />
      </div>
    </div>
  );
}
