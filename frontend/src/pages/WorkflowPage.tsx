import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Lock, Send, XCircle } from "lucide-react";
import { api } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import { Stepper } from "../components/Stepper";
import { useAuth } from "../hooks/useAuth";

export function WorkflowPage() {
  const [searchParams] = useSearchParams();
  const qc = useQueryClient();
  const { canReviewOrAdmin, showToast } = useAuth();
  const { data: labels = [] } = useQuery({ queryKey: ["labels"], queryFn: api.listLabels });

  const allVersions = useMemo(
    () =>
      labels.flatMap((l) =>
        l.versions.map((v) => ({
          ...v,
          title: `${l.product_name || "Label"} (${l.market_code}/${l.language_code?.toUpperCase()}) v${v.version_no}`,
        }))
      ),
    [labels]
  );

  const [versionId, setVersionId] = useState(searchParams.get("versionId") || "");
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!versionId && allVersions[0]) setVersionId(allVersions[0].id);
  }, [allVersions, versionId]);

  const { data: version } = useQuery({
    queryKey: ["label-version", versionId],
    queryFn: () => api.getLabelVersion(versionId),
    enabled: Boolean(versionId),
  });

  const { data: approvals = [] } = useQuery({
    queryKey: ["approvals", versionId],
    queryFn: () => api.listApprovals(versionId),
    enabled: Boolean(versionId),
  });

  const handleTransition = async (action: string) => {
    if (!versionId) return;
    setBusy(true);
    try {
      await api.transitionVersion(versionId, action, comment || undefined);
      setComment("");
      showToast(`Transition '${action}' recorded in audit log`);
      qc.invalidateQueries({ queryKey: ["label-version", versionId] });
      qc.invalidateQueries({ queryKey: ["approvals", versionId] });
      qc.invalidateQueries({ queryKey: ["labels"] });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Transition failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="eyebrow">Human Sign-Off</div>
          <h1 className="font-serif text-3xl font-semibold mt-1">Approval Workflow</h1>
          <p className="text-xs text-text-secondary mt-1">
            AI can never auto-approve. Only Reviewer or Admin may approve, reject, escalate, or release.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <select
            aria-label="Select label version"
            value={versionId}
            onChange={(e) => setVersionId(e.target.value)}
            className="rounded-xl bg-panel border border-border px-3 py-2 text-sm text-text-primary"
          >
            {allVersions.map((v) => (
              <option key={v.id} value={v.id}>
                {v.title}
              </option>
            ))}
          </select>
          {version && <StatusBadge state={version.state} escalated={version.escalated} />}
        </div>
      </div>

      {version && <Stepper current={version.state} />}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-2xl bg-panel border border-border p-5 space-y-4">
          <h3 className="font-serif text-lg font-semibold">Decision Controls</h3>

          {!canReviewOrAdmin ? (
            <div className="rounded-xl bg-raised border border-border p-4 text-xs text-text-secondary">
              You are signed in as <strong>Viewer</strong>. Approval, rejection, and escalation controls are restricted to Reviewer and Admin roles.
            </div>
          ) : version?.state === "Released" ? (
            <div className="rounded-xl bg-raised border border-[#2DD4BF]/40 p-4 text-xs text-[#2DD4BF] flex items-center gap-2">
              <Lock className="w-4 h-4 shrink-0" />
              This label version is Released and locked (immutable).
            </div>
          ) : (
            <>
              <textarea
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                rows={3}
                placeholder="Add regulatory review comment or rationale..."
                className="w-full rounded-xl bg-raised border border-border p-3 text-sm text-text-primary focus:outline-none focus:border-mint"
              />
              <div className="flex flex-wrap gap-2">
                {version?.state === "Draft" && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleTransition("submit_review")}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-ai text-white text-xs font-bold"
                  >
                    <Send className="w-3.5 h-3.5" />
                    Submit for Review
                  </button>
                )}
                {version?.state === "Review" && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleTransition("approve")}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-mint text-[#042027] text-xs font-bold"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Approve
                  </button>
                )}
                {version?.state === "Approved" && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleTransition("release")}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-mint text-[#042027] text-xs font-bold"
                  >
                    <Lock className="w-3.5 h-3.5" />
                    Release &amp; Lock
                  </button>
                )}
                {(version?.state === "Review" || version?.state === "Approved") && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleTransition("reject")}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-critical/50 text-critical text-xs font-semibold hover:bg-critical/10"
                  >
                    <XCircle className="w-3.5 h-3.5" />
                    Reject to Draft
                  </button>
                )}
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleTransition("escalate")}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-major/50 text-major text-xs font-semibold hover:bg-major/10"
                >
                  <AlertTriangle className="w-3.5 h-3.5" />
                  Escalate to Admin
                </button>
              </div>
            </>
          )}
        </div>

        <div className="rounded-2xl bg-panel border border-border p-5">
          <h3 className="font-serif text-lg font-semibold mb-3">Approval History ({approvals.length})</h3>
          <div className="space-y-3 max-h-[340px] overflow-y-auto">
            {approvals.length === 0 ? (
              <p className="text-xs text-text-muted">No workflow transitions recorded yet.</p>
            ) : (
              approvals.map((a) => (
                <div key={a.id} className="rounded-xl bg-raised border border-border p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-mint">
                      {a.from_state} → {a.to_state}
                    </span>
                    <span className="text-text-muted">{new Date(a.created_at).toLocaleString()}</span>
                  </div>
                  <div className="text-text-secondary mt-1">Actor: {a.actor_name || a.actor_id}</div>
                  {a.comment && <div className="text-text-primary mt-1 italic">“{a.comment}”</div>}
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
