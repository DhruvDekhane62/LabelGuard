import { ArrowRight, CheckCircle2, ShieldAlert } from "lucide-react";
import type { AuditLog, AuditVerify } from "../types";

interface AuditChainProps {
  records: AuditLog[];
  verifyResult?: AuditVerify | null;
}

export function AuditChain({ records, verifyResult }: AuditChainProps) {
  const ordered = [...records].sort((a, b) => a.seq - b.seq).slice(-6);

  return (
    <div className="rounded-2xl bg-panel border border-border p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div>
          <div className="eyebrow">Tamper-Evident Chain</div>
          <h3 className="font-serif text-lg font-semibold mt-1">Hash-Chained Audit Trail</h3>
        </div>
        {verifyResult && (
          <div
            className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-semibold border ${
              verifyResult.valid
                ? "text-mint border-mint/50 bg-mint/10"
                : "text-critical border-critical/50 bg-critical/10"
            }`}
          >
            {verifyResult.valid ? (
              <CheckCircle2 className="w-4 h-4" />
            ) : (
              <ShieldAlert className="w-4 h-4" />
            )}
            {verifyResult.valid
              ? `Verified (${verifyResult.total_records} records intact)`
              : `Chain Broken at seq #${verifyResult.broken_at_seq}`}
          </div>
        )}
      </div>

      <div className="flex items-stretch gap-2 overflow-x-auto pb-2">
        {ordered.map((rec, idx) => {
          const isBroken = verifyResult && !verifyResult.valid && verifyResult.broken_at_seq === rec.seq;
          return (
            <div key={rec.id} className="flex items-center gap-2 shrink-0">
              <div
                className={`w-48 rounded-xl p-3 border ${
                  isBroken
                    ? "border-critical bg-critical/10"
                    : "border-border bg-raised"
                }`}
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-mono font-semibold text-mint">#{rec.seq}</span>
                  <span className="text-text-muted uppercase">{rec.actor_type}</span>
                </div>
                <div className="text-xs font-semibold text-text-primary mt-1 truncate">
                  {rec.action}
                </div>
                <div className="font-mono text-[10px] text-text-muted mt-1.5 truncate">
                  prev: {rec.prev_hash.slice(0, 10)}…
                </div>
                <div className="font-mono text-[10px] text-text-secondary truncate">
                  hash: {rec.hash.slice(0, 10)}…
                </div>
              </div>
              {idx < ordered.length - 1 && (
                <ArrowRight className="w-4 h-4 text-mint shrink-0" />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
