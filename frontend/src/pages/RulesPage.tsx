import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, Upload } from "lucide-react";
import { api } from "../api/client";
import { DataTable } from "../components/DataTable";
import { RuleIdTag } from "../components/RuleIdTag";
import { SeverityChip } from "../components/SeverityChip";
import { useAuth } from "../hooks/useAuth";
import type { RegulationRule } from "../types";

export function RulesPage() {
  const qc = useQueryClient();
  const { isAdmin, showToast } = useAuth();
  const { data } = useQuery({ queryKey: ["rules"], queryFn: api.listRules });
  const [selectedRule, setSelectedRule] = useState<RegulationRule | null>(null);

  const handleToggle = async (rule: RegulationRule) => {
    try {
      await api.patchRule(rule.id, { active: !rule.active });
      showToast(`${rule.rule_id} ${!rule.active ? "enabled" : "disabled"}`);
      qc.invalidateQueries({ queryKey: ["rules"] });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Update failed");
    }
  };

  const handleUploadYaml = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await api.uploadRulesYaml(file);
      showToast(`Uploaded ${res.upserted} rule(s): ${res.rule_ids.join(", ")}`);
      qc.invalidateQueries({ queryKey: ["rules"] });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "YAML upload failed");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="eyebrow">Deterministic Source of Truth</div>
          <h1 className="font-serif text-3xl font-semibold mt-1">
            Regulation Rule Library ({data?.total || 0})
          </h1>
        </div>

        {isAdmin && (
          <label className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-mint text-[#042027] text-xs font-bold uppercase tracking-wider cursor-pointer">
            <Upload className="w-3.5 h-3.5" />
            Upload YAML Rules
            <input type="file" accept=".yaml,.yml" onChange={handleUploadYaml} className="hidden" />
          </label>
        )}
      </div>

      <div className="rounded-xl border border-major/50 bg-major/10 px-4 py-3 text-xs text-text-primary flex items-center gap-2.5">
        <AlertCircle className="w-4 h-4 text-major shrink-0" />
        <span>
          <strong>Accuracy Disclaimer:</strong>{" "}
          {data?.disclaimer || "Verify against the official regulation text before real-world use."}
        </span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-8">
          <DataTable
            rows={data?.rules || []}
            rowKey={(r) => r.id}
            selectedKey={selectedRule?.id}
            onRowClick={(r) => setSelectedRule(r)}
            columns={[
              { key: "id", header: "Rule ID", render: (r) => <RuleIdTag ruleId={r.rule_id} /> },
              {
                key: "title",
                header: "Title & Regulation",
                render: (r) => (
                  <div>
                    <div className="font-medium text-text-primary">{r.title}</div>
                    <div className="text-xs text-text-muted">
                      {r.regulation} · {r.clause}
                    </div>
                  </div>
                ),
              },
              { key: "sev", header: "Severity", render: (r) => <SeverityChip severity={r.severity} /> },
              {
                key: "active",
                header: "Status",
                render: (r) => (
                  <button
                    type="button"
                    disabled={!isAdmin}
                    onClick={(e) => {
                      e.stopPropagation();
                      handleToggle(r);
                    }}
                    className={`px-2.5 py-1 rounded-full text-xs font-semibold border ${
                      r.active
                        ? "text-mint border-mint/50 bg-mint/10"
                        : "text-text-muted border-border bg-raised"
                    } disabled:cursor-not-allowed`}
                  >
                    {r.active ? "Active" : "Disabled"}
                  </button>
                ),
              },
            ]}
          />
        </div>

        <div className="lg:col-span-4 rounded-2xl bg-panel border border-border p-4">
          <h3 className="font-serif text-lg font-semibold mb-2">Rule YAML Definition</h3>
          {selectedRule ? (
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs">
                <RuleIdTag ruleId={selectedRule.rule_id} />
                <span className="font-mono text-text-muted">v{selectedRule.version}</span>
              </div>
              <pre className="rounded-xl bg-bg border border-border p-3 font-mono text-xs text-text-secondary overflow-x-auto whitespace-pre-wrap">
                {selectedRule.yaml_body}
              </pre>
            </div>
          ) : (
            <p className="text-xs text-text-muted">Click any rule row to inspect its versioned YAML.</p>
          )}
        </div>
      </div>
    </div>
  );
}
