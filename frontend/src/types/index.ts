export type RoleName = "Admin" | "Reviewer" | "Viewer";
export type Severity = "Critical" | "Major" | "Minor" | "Info";
export type WorkflowState = "Draft" | "Review" | "Approved" | "Released";
export type FindingStatus = "Open" | "Accepted" | "Rejected" | "Escalated" | "Resolved";

export interface User {
  id: string;
  name: string;
  email: string;
  role: RoleName;
  is_active: boolean;
}

export interface Product {
  id: string;
  name: string;
  model_no: string;
  manufacturer: string;
  device_class: string;
  udi_di: string;
  gudid_ref?: string | null;
  sterile: boolean;
  single_use: boolean;
  shelf_life_months?: number | null;
  master_data: Record<string, unknown>;
  is_synthetic: boolean;
  created_at: string;
}

export interface Market {
  id: string;
  code: string;
  name: string;
  regulation_set: string;
  required_languages: string[];
}

export interface Language {
  id: string;
  code: string;
  name: string;
}

export interface LabelVersionSummary {
  id: string;
  version_no: string;
  state: WorkflowState;
  file_hash: string;
  escalated: boolean;
  created_at: string;
}

export interface Label {
  id: string;
  product_id: string;
  market_id: string;
  language_id: string;
  label_type: "unit_carton" | "pouch" | "IFU" | "implant_card";
  product_name?: string | null;
  market_code?: string | null;
  language_code?: string | null;
  versions: LabelVersionSummary[];
  created_at: string;
}

export interface LabelElement {
  id: string;
  element_type: string;
  field_name?: string | null;
  value: string;
  bbox: { x?: number; y?: number; w?: number; h?: number };
  confidence?: number | null;
  source_field_ref?: string | null;
  rule_id_ref?: string | null;
}

export interface LabelVersion {
  id: string;
  label_id: string;
  version_no: string;
  file_path: string;
  rendered_image_path?: string | null;
  image_url?: string | null;
  file_hash: string;
  extracted_text: string;
  extracted_fields: Record<string, unknown>;
  state: WorkflowState;
  escalated: boolean;
  created_by?: string | null;
  created_at: string;
  elements: LabelElement[];
}

export interface Finding {
  id: string;
  label_version_id: string;
  rule_id: string;
  severity: Severity;
  status: FindingStatus;
  element_id?: string | null;
  message: string;
  evidence: Record<string, unknown>;
  detected_by: "rules_engine";
  created_at: string;
  updated_at: string;
  rule_title?: string | null;
  regulation?: string | null;
  clause?: string | null;
  fix_hint?: string | null;
}

export interface SimilarFinding {
  finding_id: string;
  rule_id: string;
  status: string;
  message: string;
  similarity_mode: string;
}

export interface AISuggestion {
  id: string;
  finding_id?: string | null;
  label_version_id: string;
  suggestion_type: string;
  label: string;
  suggestion_text: string;
  rationale: string;
  model: string;
  confidence_note: string;
  status: "Pending" | "Accepted" | "Rejected";
  decided_by?: string | null;
  source: "openai" | "template_fallback";
  similar_findings: SimilarFinding[];
  created_at: string;
}

export interface Approval {
  id: string;
  label_version_id: string;
  from_state: string;
  to_state: string;
  actor_id: string;
  actor_name?: string | null;
  comment?: string | null;
  created_at: string;
}

export interface DiffResult {
  id: string;
  old_version_id: string;
  new_version_id: string;
  text_changes: Array<{ type: string; old: string; new: string }>;
  barcode_changes: Array<{ field: string; old?: string; new?: string; change: string; delta?: Record<string, number> }>;
  layout_changes: Array<{ element_type: string; field_name: string; change: string; delta?: Record<string, number> }>;
  redline_image_path?: string | null;
  redline_image_url?: string | null;
  ssim_score: number;
  created_at: string;
}

export interface ImpactGraphNode {
  id: string;
  kind: "product" | "label" | "market" | "language";
  label: string;
  subtitle?: string;
}

export interface ImpactGraphEdge {
  source: string;
  target: string;
  relation: string;
}

export interface ImpactAnalysis {
  id: string;
  product_id: string;
  trigger_change: { changed_field: string; old_value?: unknown; new_value?: unknown };
  affected: Array<{
    label_id: string;
    label_version_id: string;
    version_no: string;
    state: WorkflowState;
    label_type: string;
    market_code: string;
    market_name: string;
    language_code: string;
    language_name: string;
    reason: string;
  }>;
  graph: { nodes: ImpactGraphNode[]; edges: ImpactGraphEdge[] };
  created_at: string;
}

export interface RegulationRule {
  id: string;
  rule_id: string;
  version: string;
  regulation: string;
  clause: string;
  severity: Severity;
  title: string;
  description: string;
  yaml_body: string;
  active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AuditLog {
  id: string;
  seq: number;
  actor_type: "user" | "system" | "ai";
  actor_id?: string | null;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  payload: Record<string, unknown>;
  prev_hash: string;
  hash: string;
  created_at: string;
}

export interface AuditVerify {
  valid: boolean;
  total_records: number;
  broken_at_seq?: number | null;
  details?: string | null;
}

export interface DashboardSummary {
  kpis: {
    labels_checked: number;
    open_issues: number;
    critical_findings: number;
    avg_review_time_saved_pct: number;
    manual_baseline_minutes: number;
    automated_minutes: number;
    pass_rate_pct: number;
  };
  issues_by_severity: Array<{ name: string; count: number }>;
  issues_by_category: Array<{ name: string; count: number }>;
  labels_by_state: Array<{ name: string; count: number }>;
  compliance_trend: Array<{ period: string; pass_rate: number }>;
  needs_my_action: Array<{
    label_version_id: string;
    label_name: string;
    market_code: string;
    state: WorkflowState;
    escalated: boolean;
    open_findings: number;
  }>;
  recent_audit_events: Array<{
    seq: number;
    actor_type: string;
    action: string;
    entity_type: string;
    hash_short: string;
    created_at: string;
  }>;
}
