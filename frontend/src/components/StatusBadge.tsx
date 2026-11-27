import { Lock } from "lucide-react";
import type { WorkflowState } from "../types";

const STATE_STYLES: Record<WorkflowState, string> = {
  Draft: "text-text-secondary border-border bg-raised/60",
  Review: "text-ai border-ai/50 bg-ai/10",
  Approved: "text-mint border-mint/50 bg-mint/10",
  Released: "text-[#2DD4BF] border-[#2DD4BF]/50 bg-[#2DD4BF]/15",
};

export function StatusBadge({ state, escalated }: { state: WorkflowState | string; escalated?: boolean }) {
  const cls = STATE_STYLES[state as WorkflowState] || STATE_STYLES.Draft;
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${cls}`}>
        {state === "Released" && <Lock className="w-3 h-3" />}
        {state}
      </span>
      {escalated && (
        <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold border border-critical/50 text-critical bg-critical/10">
          Escalated
        </span>
      )}
    </span>
  );
}
