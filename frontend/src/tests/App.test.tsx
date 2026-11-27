import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuditChain } from "../components/AuditChain";
import { FindingCard } from "../components/FindingCard";
import { StatusBadge } from "../components/StatusBadge";
import { Stepper } from "../components/Stepper";
import { SuggestionBox } from "../components/SuggestionBox";
import type { AISuggestion, AuditLog, Finding } from "../types";

const sampleSuggestion: AISuggestion = {
  id: "s1",
  finding_id: "f1",
  label_version_id: "lv1",
  suggestion_type: "finding_fix",
  label: "Suggestion (template, AI unavailable)",
  suggestion_text: "Replace check digit 4 with 6.",
  rationale: "Derived from rule UDI-GS1-CHK-01.",
  model: "deterministic-template-v1",
  confidence_note: "Suggestion (template, AI unavailable)",
  status: "Pending",
  source: "template_fallback",
  similar_findings: [],
  created_at: new Date().toISOString(),
};

const sampleFinding: Finding = {
  id: "f1",
  label_version_id: "lv1",
  rule_id: "UDI-GS1-CHK-01",
  severity: "Critical",
  status: "Open",
  message: "UDI-DI check digit mismatch.",
  evidence: { extracted: "4", expected: "6" },
  detected_by: "rules_engine",
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
  rule_title: "UDI-DI mod-10 check digit must be valid",
  regulation: "UDI (GS1)",
  clause: "GS1 General Specifications, mod-10 check digit",
};

describe("LabelGuard Frontend Components", () => {
  it("renders Login screen headline when unauthenticated", () => {
    render(<App />);
    expect(screen.getByText(/Every label/i)).toBeInTheDocument();
    expect(screen.getByText(/traced/i)).toBeInTheDocument();
  });

  it("renders SuggestionBox labeled Suggestion and disables approve for Viewer", () => {
    render(
      <SuggestionBox
        suggestion={sampleSuggestion}
        canDecide={false}
        onDecide={vi.fn()}
      />
    );
    expect(screen.getByText(/Suggestion \(template, AI unavailable\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Suggestion: nothing changes until a person approves/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Approve/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: /Reject/i })).toBeDisabled();
  });

  it("renders FindingCard with monospace Rule ID and deterministic explanation", () => {
    render(
      <FindingCard
        finding={sampleFinding}
        suggestion={sampleSuggestion}
        canDecide={true}
        onSelect={vi.fn()}
        onRequestSuggest={vi.fn()}
        onDecideSuggestion={vi.fn()}
        onUpdateFindingStatus={vi.fn()}
      />
    );
    expect(screen.getByText("UDI-GS1-CHK-01")).toBeInTheDocument();
    expect(screen.getByText(/Why am I seeing this\?/i)).toBeInTheDocument();
    expect(screen.getByText(/rules_engine/i)).toBeInTheDocument();
  });

  it("renders StatusBadge, Stepper, and AuditChain tamper status", () => {
    const logs: AuditLog[] = [
      {
        id: "a1",
        seq: 1,
        actor_type: "system",
        action: "validate_label_version",
        entity_type: "label_version",
        payload: {},
        prev_hash: "0".repeat(64),
        hash: "a".repeat(64),
        created_at: new Date().toISOString(),
      },
    ];
    render(
      <div>
        <StatusBadge state="Released" />
        <Stepper current="Approved" />
        <AuditChain
          records={logs}
          verifyResult={{ valid: false, total_records: 1, broken_at_seq: 1, details: "tampered" }}
        />
      </div>
    );
    expect(screen.getAllByText("Released")).toHaveLength(2);
    expect(screen.getByText(/Chain Broken at seq #1/i)).toBeInTheDocument();
  });
});
