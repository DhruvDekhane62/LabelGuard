import { ChevronDown, Sparkles } from "lucide-react";
import type { AISuggestion, Finding, Severity } from "../types";
import { RuleIdTag } from "./RuleIdTag";
import { SeverityChip } from "./SeverityChip";
import { SuggestionBox } from "./SuggestionBox";

const BORDER_COLOR: Record<Severity, string> = {
  Critical: "border-l-critical",
  Major: "border-l-major",
  Minor: "border-l-minor",
  Info: "border-l-info",
};

interface FindingCardProps {
  finding: Finding;
  suggestion?: AISuggestion;
  selected?: boolean;
  canDecide: boolean;
  loadingSuggest?: boolean;
  onSelect: () => void;
  onRequestSuggest: (findingId: string) => void;
  onDecideSuggestion: (suggestionId: string, status: "Accepted" | "Rejected", editedText?: string) => Promise<void>;
  onUpdateFindingStatus: (findingId: string, status: "Accepted" | "Rejected" | "Resolved") => Promise<void>;
}

export function FindingCard({
  finding,
  suggestion,
  selected,
  canDecide,
  loadingSuggest,
  onSelect,
  onRequestSuggest,
  onDecideSuggestion,
  onUpdateFindingStatus,
}: FindingCardProps) {
  const leftBorder = BORDER_COLOR[finding.severity] || "border-l-mint";

  return (
    <div
      onClick={onSelect}
      className={`rounded-xl bg-panel border border-border border-l-4 ${leftBorder} p-4 cursor-pointer transition-all duration-150 ${
        selected ? "ring-2 ring-mint/70 shadow-lg" : "hover:border-mint/30"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <SeverityChip severity={finding.severity} />
          <span className="text-sm font-semibold text-text-primary">
            {finding.rule_title || finding.rule_id}
          </span>
        </div>
        <span className="text-xs font-medium text-text-muted">{finding.status}</span>
      </div>

      <p className="text-sm text-text-secondary mt-2">{finding.message}</p>

      <div className="flex flex-wrap items-center gap-2 mt-2.5">
        <RuleIdTag ruleId={finding.rule_id} />
        {finding.regulation && (
          <span className="text-xs text-text-muted">{finding.regulation}</span>
        )}
      </div>

      <details className="mt-2.5 text-xs text-text-secondary group">
        <summary className="cursor-pointer inline-flex items-center gap-1 text-mint hover:underline list-none">
          <ChevronDown className="w-3.5 h-3.5 group-open:rotate-180 transition-transform" />
          Why am I seeing this?
        </summary>
        <div className="mt-2 rounded-lg bg-bg border border-border p-2.5 space-y-1">
          <div>
            <span className="font-semibold text-text-primary">Clause:</span>{" "}
            {finding.clause || "Illustrative regulation rule"}
          </div>
          <div>
            <span className="font-semibold text-text-primary">Detected by:</span>{" "}
            <code className="font-mono">{finding.detected_by}</code> (deterministic check, never AI)
          </div>
          <div>
            <span className="font-semibold text-text-primary">Evidence:</span>{" "}
            <code className="font-mono break-all">{JSON.stringify(finding.evidence)}</code>
          </div>
        </div>
      </details>

      {canDecide && finding.status === "Open" && (
        <div className="mt-3 flex flex-wrap items-center gap-2" onClick={(e) => e.stopPropagation()}>
          <button
            type="button"
            onClick={() => onUpdateFindingStatus(finding.id, "Accepted")}
            className="px-2.5 py-1 rounded-lg text-xs font-medium bg-raised border border-border text-text-primary hover:border-mint/50"
          >
            Acknowledge Finding
          </button>
          <button
            type="button"
            onClick={() => onUpdateFindingStatus(finding.id, "Resolved")}
            className="px-2.5 py-1 rounded-lg text-xs font-medium bg-raised border border-border text-mint hover:border-mint/50"
          >
            Mark Resolved
          </button>
          <button
            type="button"
            onClick={() => onUpdateFindingStatus(finding.id, "Rejected")}
            className="px-2.5 py-1 rounded-lg text-xs font-medium bg-raised border border-border text-critical hover:border-critical/50"
          >
            Dismiss
          </button>
        </div>
      )}

      <div onClick={(e) => e.stopPropagation()}>
        {suggestion ? (
          <SuggestionBox
            suggestion={suggestion}
            canDecide={canDecide}
            onDecide={onDecideSuggestion}
          />
        ) : (
          <button
            type="button"
            disabled={loadingSuggest}
            onClick={() => onRequestSuggest(finding.id)}
            className="mt-3 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-ai/50 text-ai bg-ai/10 hover:bg-ai/20 transition"
          >
            <Sparkles className="w-3.5 h-3.5" />
            {loadingSuggest ? "Generating suggestion..." : "Get AI Suggestion"}
          </button>
        )}
      </div>
    </div>
  );
}
