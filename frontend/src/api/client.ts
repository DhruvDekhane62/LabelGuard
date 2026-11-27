import type {
  AISuggestion,
  Approval,
  AuditLog,
  AuditVerify,
  DashboardSummary,
  DiffResult,
  Finding,
  ImpactAnalysis,
  Label,
  LabelVersion,
  Language,
  Market,
  Product,
  RegulationRule,
  User,
} from "../types";

const API_BASE = import.meta.env.VITE_API_URL || "/api/v1";

const TOKEN_KEY = "lg_access_token";
const REFRESH_KEY = "lg_refresh_token";

export function getStoredTokens() {
  return {
    access: localStorage.getItem(TOKEN_KEY),
    refresh: localStorage.getItem(REFRESH_KEY),
  };
}

export function setStoredTokens(access: string, refresh: string) {
  localStorage.setItem(TOKEN_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearStoredTokens() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

async function refreshAccessToken(): Promise<string | null> {
  const { refresh } = getStoredTokens();
  if (!refresh) return null;
  const resp = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
  });
  if (!resp.ok) {
    clearStoredTokens();
    return null;
  }
  const data = await resp.json();
  setStoredTokens(data.access_token, data.refresh_token);
  return data.access_token;
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const { access } = getStoredTokens();
  const headers = new Headers(init.headers);
  if (access) headers.set("Authorization", `Bearer ${access}`);
  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let resp = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (resp.status === 401 && access) {
    const nextToken = await refreshAccessToken();
    if (nextToken) {
      headers.set("Authorization", `Bearer ${nextToken}`);
      resp = await fetch(`${API_BASE}${path}`, { ...init, headers });
    }
  }
  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`;
    try {
      const err = await resp.json();
      msg = err.detail || msg;
    } catch {
      /* ignore */
    }
    throw new Error(msg);
  }
  return resp.json() as Promise<T>;
}

export async function downloadReport(path: string, filename: string): Promise<void> {
  const { access } = getStoredTokens();
  const resp = await fetch(`${API_BASE}${path}`, {
    headers: access ? { Authorization: `Bearer ${access}` } : {},
  });
  if (!resp.ok) throw new Error(`Download failed (${resp.status})`);
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export const api = {
  login: (email: string, password: string) =>
    apiFetch<{ access_token: string; refresh_token: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => apiFetch<User>("/auth/me"),

  dashboardSummary: (params?: { product_id?: string; market_code?: string; regulation?: string }) => {
    const sp = new URLSearchParams();
    if (params?.product_id) sp.set("product_id", params.product_id);
    if (params?.market_code) sp.set("market_code", params.market_code);
    if (params?.regulation) sp.set("regulation", params.regulation);
    const qs = sp.toString();
    return apiFetch<DashboardSummary>(`/dashboard/summary${qs ? `?${qs}` : ""}`);
  },

  listProducts: () => apiFetch<Product[]>("/products"),
  createProduct: (payload: Partial<Product>) =>
    apiFetch<Product>("/products", { method: "POST", body: JSON.stringify(payload) }),
  importProductsCsv: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiFetch<{ created: number; updated: number }>("/products/import-csv", { method: "POST", body: fd });
  },

  listMarkets: () => apiFetch<Market[]>("/markets"),
  listLanguages: () => apiFetch<Language[]>("/languages"),
  listLabels: () => apiFetch<Label[]>("/labels"),
  createLabel: (payload: { product_id: string; market_id: string; language_id: string; label_type: string }) =>
    apiFetch<Label>("/labels", { method: "POST", body: JSON.stringify(payload) }),
  uploadLabelVersion: (labelId: string, versionNo: string, file: File) => {
    const fd = new FormData();
    fd.append("version_no", versionNo);
    fd.append("file", file);
    return apiFetch<LabelVersion>(`/labels/${labelId}/versions`, { method: "POST", body: fd });
  },
  getLabelVersion: (versionId: string) => apiFetch<LabelVersion>(`/label-versions/${versionId}`),

  triggerExtract: (versionId: string, sync = false) =>
    apiFetch<{ job_id?: string; status: string }>(`/label-versions/${versionId}/extract?sync=${sync}`, {
      method: "POST",
    }),
  getJob: (jobId: string) => apiFetch<{ job_id: string; status: string; error?: string }>(`/jobs/${jobId}`),

  validateVersion: (versionId: string) =>
    apiFetch<Finding[]>(`/label-versions/${versionId}/validate`, { method: "POST" }),
  listFindings: (versionId: string) => apiFetch<Finding[]>(`/label-versions/${versionId}/findings`),
  patchFinding: (findingId: string, status: string, comment?: string) =>
    apiFetch<Finding>(`/findings/${findingId}`, {
      method: "PATCH",
      body: JSON.stringify({ status, comment }),
    }),

  listSuggestions: (versionId: string) => apiFetch<AISuggestion[]>(`/label-versions/${versionId}/suggestions`),
  suggestForFinding: (findingId: string) =>
    apiFetch<AISuggestion>("/ai/suggest", { method: "POST", body: JSON.stringify({ finding_id: findingId }) }),
  checkTranslation: (payload: {
    label_version_id?: string;
    source_text: string;
    target_text: string;
    source_lang: string;
    target_lang: string;
  }) => apiFetch<AISuggestion>("/ai/translation-check", { method: "POST", body: JSON.stringify(payload) }),
  decideSuggestion: (suggestionId: string, status: "Accepted" | "Rejected", suggestionText?: string) =>
    apiFetch<AISuggestion>(`/ai/suggestions/${suggestionId}`, {
      method: "PATCH",
      body: JSON.stringify({ status, suggestion_text: suggestionText }),
    }),
  summarizeDiff: (diffId: string) =>
    apiFetch<AISuggestion>("/ai/diff-summary", { method: "POST", body: JSON.stringify({ diff_id: diffId }) }),

  listDiffs: () => apiFetch<DiffResult[]>("/diff"),
  createDiff: (oldVersionId: string, newVersionId: string) =>
    apiFetch<DiffResult>("/diff", {
      method: "POST",
      body: JSON.stringify({ old_version_id: oldVersionId, new_version_id: newVersionId }),
    }),

  analyzeImpact: (productId: string, changedField: string, newValue?: string) =>
    apiFetch<ImpactAnalysis>("/impact", {
      method: "POST",
      body: JSON.stringify({ product_id: productId, changed_field: changedField, new_value: newValue }),
    }),

  transitionVersion: (versionId: string, action: string, comment?: string) =>
    apiFetch<LabelVersion>(`/label-versions/${versionId}/transition`, {
      method: "POST",
      body: JSON.stringify({ action, comment }),
    }),
  listApprovals: (versionId: string) => apiFetch<Approval[]>(`/label-versions/${versionId}/approvals`),

  listRules: () => apiFetch<{ disclaimer: string; total: number; rules: RegulationRule[] }>("/rules"),
  patchRule: (rulePk: string, payload: { active?: boolean; severity?: string; yaml_body?: string }) =>
    apiFetch<RegulationRule>(`/rules/${rulePk}`, { method: "PATCH", body: JSON.stringify(payload) }),
  uploadRulesYaml: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiFetch<{ upserted: number; rule_ids: string[] }>("/rules/upload", { method: "POST", body: fd });
  },

  listAudit: (params?: { q?: string; action?: string; actor_type?: string; limit?: number; offset?: number }) => {
    const sp = new URLSearchParams();
    if (params?.q) sp.set("q", params.q);
    if (params?.action) sp.set("action", params.action);
    if (params?.actor_type) sp.set("actor_type", params.actor_type);
    if (params?.limit) sp.set("limit", String(params.limit));
    if (params?.offset) sp.set("offset", String(params.offset));
    return apiFetch<{ total: number; items: AuditLog[] }>(`/audit?${sp.toString()}`);
  },
  verifyAudit: () => apiFetch<AuditVerify>("/audit/verify"),
  simulateTamper: () => apiFetch<{ tampered_seq: number; message: string }>("/audit/simulate-tamper", { method: "POST" }),
  evaluation: () =>
    apiFetch<{
      total_labels_evaluated: number;
      overall: { tp: number; fp: number; fn: number; precision: number; recall: number; f1: number };
      by_category: Array<{ category: string; tp: number; fp: number; fn: number; precision: number; recall: number; f1: number }>;
      time_metrics: { manual_baseline_minutes: number; automated_minutes: number; time_saved_pct: number; assumption: string };
      per_label: Array<{
        slug: string;
        market_code: string;
        defect_summary: string;
        expected_rule_ids: string[];
        predicted_rule_ids: string[];
        tp: number;
        fp: number;
        fn: number;
      }>;
    }>("/evaluation"),
};
