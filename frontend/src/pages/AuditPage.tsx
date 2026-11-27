import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import { api } from "../api/client";
import { AuditChain } from "../components/AuditChain";
import { DataTable } from "../components/DataTable";
import { useAuth } from "../hooks/useAuth";
import type { AuditVerify } from "../types";

export function AuditPage() {
  const qc = useQueryClient();
  const { isAdmin, showToast } = useAuth();
  const [search, setSearch] = useState("");
  const [verifyResult, setVerifyResult] = useState<AuditVerify | null>(null);

  const { data } = useQuery({
    queryKey: ["audit", search],
    queryFn: () => api.listAudit({ q: search || undefined, limit: 50 }),
  });

  const handleVerify = async () => {
    try {
      const res = await api.verifyAudit();
      setVerifyResult(res);
      showToast(res.valid ? "Hash chain verified intact" : `Broken at seq #${res.broken_at_seq}`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Verify failed");
    }
  };

  const handleTamper = async () => {
    try {
      const res = await api.simulateTamper();
      showToast(res.message);
      qc.invalidateQueries({ queryKey: ["audit"] });
      const verified = await api.verifyAudit();
      setVerifyResult(verified);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Simulate tamper failed");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="eyebrow">Cryptographic Traceability</div>
          <h1 className="font-serif text-3xl font-semibold mt-1">Audit Log</h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search action, entity, or hash..."
            className="rounded-xl bg-panel border border-border px-3 py-2 text-xs text-text-primary w-60"
          />
          <button
            type="button"
            onClick={handleVerify}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-mint text-[#042027] text-xs font-bold uppercase tracking-wider"
          >
            <ShieldCheck className="w-3.5 h-3.5" />
            Verify Chain
          </button>
          {isAdmin && (
            <button
              type="button"
              onClick={handleTamper}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-critical/50 text-critical bg-panel text-xs font-semibold hover:bg-critical/10"
            >
              <ShieldAlert className="w-3.5 h-3.5" />
              Simulate Tamper (Demo)
            </button>
          )}
        </div>
      </div>

      {verifyResult && (
        <div
          className={`rounded-2xl border p-4 text-sm flex items-center justify-between ${
            verifyResult.valid
              ? "border-mint/50 bg-mint/10 text-mint"
              : "border-critical/60 bg-critical/15 text-critical"
          }`}
        >
          <div className="flex items-center gap-2.5 font-semibold">
            {verifyResult.valid ? <ShieldCheck className="w-5 h-5" /> : <ShieldAlert className="w-5 h-5" />}
            <span>
              {verifyResult.valid
                ? `Audit Chain Verified: all ${verifyResult.total_records} records match SHA-256 chain.`
                : `TAMPER DETECTED at seq #${verifyResult.broken_at_seq}: ${verifyResult.details}`}
            </span>
          </div>
        </div>
      )}

      <AuditChain records={data?.items || []} verifyResult={verifyResult} />

      <DataTable
        rows={data?.items || []}
        rowKey={(r) => r.id}
        columns={[
          { key: "seq", header: "Seq", render: (r) => <span className="font-mono text-mint">#{r.seq}</span> },
          {
            key: "actor",
            header: "Actor",
            render: (r) => <span className="text-xs uppercase font-semibold">{r.actor_type}</span>,
          },
          { key: "action", header: "Action", render: (r) => <span className="text-xs font-medium">{r.action}</span> },
          {
            key: "entity",
            header: "Entity",
            render: (r) => (
              <span className="text-xs text-text-secondary">
                {r.entity_type} {r.entity_id ? `(${r.entity_id.slice(0, 8)}…)` : ""}
              </span>
            ),
          },
          {
            key: "hash",
            header: "SHA-256 Hash",
            render: (r) => <code className="font-mono text-xs text-text-muted">{r.hash.slice(0, 16)}…</code>,
          },
          {
            key: "time",
            header: "Timestamp",
            render: (r) => <span className="text-xs text-text-muted">{new Date(r.created_at).toLocaleString()}</span>,
          },
        ]}
      />
    </div>
  );
}
