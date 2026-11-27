import { useState } from "react";
import { Sparkles } from "lucide-react";
import type { AISuggestion } from "../types";

interface SuggestionBoxProps {
  suggestion: AISuggestion;
  canDecide: boolean;
  onDecide: (id: string, status: "Accepted" | "Rejected", editedText?: string) => Promise<void> | void;
}

export function SuggestionBox({ suggestion, canDecide, onDecide }: SuggestionBoxProps) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(suggestion.suggestion_text);
  const [busy, setBusy] = useState(false);

  const badgeLabel =
    suggestion.source === "template_fallback"
      ? "Suggestion (template, AI unavailable)"
      : "Suggestion";

  const handleAction = async (status: "Accepted" | "Rejected") => {
    setBusy(true);
    try {
      await onDecide(suggestion.id, status, editing ? draft : undefined);
      setEditing(false);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className="mt-3 rounded-xl p-3 border border-ai/50 transition-all duration-150"
      style={{ backgroundColor: "var(--ai-bg)" }}
      data-testid="ai-suggestion-box"
    >
      <div className="flex flex-wrap items-center gap-2 mb-1.5">
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-ai text-white">
          <Sparkles className="w-3 h-3" />
          {badgeLabel}
        </span>
        <span className="text-xs text-text-secondary">
          Suggestion: nothing changes until a person approves.
        </span>
      </div>

      {editing ? (
        <textarea
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          rows={3}
          className="w-full mt-1 rounded-lg bg-bg border border-border p-2 text-sm text-text-primary focus:outline-none focus:border-ai"
        />
      ) : (
        <p className="text-sm text-text-primary leading-relaxed mt-1">{suggestion.suggestion_text}</p>
      )}

      {suggestion.rationale && (
        <p className="text-xs text-text-muted mt-1">{suggestion.rationale}</p>
      )}

      {suggestion.similar_findings && suggestion.similar_findings.length > 0 && (
        <div className="mt-2 pt-2 border-t border-ai/20 text-xs text-text-secondary">
          <span className="font-semibold">Similar past findings:</span>{" "}
          {suggestion.similar_findings.map((s) => `${s.rule_id} (${s.status})`).join(", ")}
        </div>
      )}

      <div className="mt-2.5 flex flex-wrap items-center gap-2">
        {suggestion.status !== "Pending" ? (
          <span
            className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
              suggestion.status === "Accepted"
                ? "text-mint border-mint/50 bg-mint/10"
                : "text-critical border-critical/50 bg-critical/10"
            }`}
          >
            {suggestion.status}
          </span>
        ) : (
          <>
            <button
              type="button"
              disabled={!canDecide || busy}
              onClick={() => handleAction("Accepted")}
              title={canDecide ? "Approve suggestion" : "Only Reviewer or Admin can approve"}
              className="px-3 py-1 rounded-full text-xs font-semibold bg-mint text-[#042027] disabled:opacity-40 disabled:cursor-not-allowed hover:opacity-90 transition"
            >
              Approve
            </button>
            <button
              type="button"
              disabled={!canDecide || busy}
              onClick={() => setEditing((v) => !v)}
              className="px-3 py-1 rounded-lg text-xs font-medium border border-border bg-panel text-text-primary disabled:opacity-40 hover:bg-raised transition"
            >
              {editing ? "Cancel edit" : "Edit"}
            </button>
            <button
              type="button"
              disabled={!canDecide || busy}
              onClick={() => handleAction("Rejected")}
              className="px-3 py-1 rounded-lg text-xs font-medium border border-critical/40 text-critical bg-panel disabled:opacity-40 hover:bg-critical/10 transition"
            >
              Reject
            </button>
          </>
        )}
      </div>
    </div>
  );
}
