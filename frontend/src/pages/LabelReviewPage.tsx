import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw, ShieldCheck } from "lucide-react";
import { api } from "../api/client";
import { ArtworkViewer } from "../components/ArtworkViewer";
import { FindingCard } from "../components/FindingCard";
import { SeverityChip } from "../components/SeverityChip";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../hooks/useAuth";

export function LabelReviewPage() {
  const { versionId } = useParams<{ versionId: string }>();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const { canReviewOrAdmin, showToast } = useAuth();

  const { data: labels = [] } = useQuery({ queryKey: ["labels"], queryFn: api.listLabels });
  const allVersions = useMemo(
    () =>
      labels.flatMap((l) =>
        l.versions.map((v) => ({
          ...v,
          title: `${l.product_name || "Label"} (${l.market_code}/${l.language_code?.toUpperCase()}) v${v.version_no}`,
          productId: l.product_id,
        }))
      ),
    [labels]
  );

  const activeVersionId = versionId || allVersions[0]?.id || "";
  const activeMeta = allVersions.find((v) => v.id === activeVersionId);

  const { data: version } = useQuery({
    queryKey: ["label-version", activeVersionId],
    queryFn: () => api.getLabelVersion(activeVersionId),
    enabled: Boolean(activeVersionId),
  });

  const { data: findings = [] } = useQuery({
    queryKey: ["findings", activeVersionId],
    queryFn: () => api.listFindings(activeVersionId),
    enabled: Boolean(activeVersionId),
  });

  const { data: suggestions = [] } = useQuery({
    queryKey: ["suggestions", activeVersionId],
    queryFn: () => api.listSuggestions(activeVersionId),
    enabled: Boolean(activeVersionId),
  });

  const { data: product } = useQuery({
    queryKey: ["product", activeMeta?.productId],
    queryFn: () => api.listProducts().then((ps) => ps.find((p) => p.id === activeMeta?.productId)),
    enabled: Boolean(activeMeta?.productId),
  });

  const [selectedFindingId, setSelectedFindingId] = useState<string | null>(null);
  const [selectedElementId, setSelectedElementId] = useState<string | null>(null);
  const [loadingSuggestId, setLoadingSuggestId] = useState<string | null>(null);
  const [rechecking, setRechecking] = useState(false);

  useEffect(() => {
    if (findings.length && !findings.some((f) => f.id === selectedFindingId)) {
      setSelectedFindingId(findings[0].id);
      setSelectedElementId(findings[0].element_id || null);
    }
  }, [findings, selectedFindingId]);

  const suggestionByFinding = useMemo(() => {
    const map: Record<string, (typeof suggestions)[0]> = {};
    for (const s of suggestions) {
      if (s.finding_id && !map[s.finding_id]) map[s.finding_id] = s;
    }
    return map;
  }, [suggestions]);

  const handleRequestSuggest = async (findingId: string) => {
    setLoadingSuggestId(findingId);
    try {
      await api.suggestForFinding(findingId);
      qc.invalidateQueries({ queryKey: ["suggestions", activeVersionId] });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Suggestion failed");
    } finally {
      setLoadingSuggestId(null);
    }
  };

  const handleDecideSuggestion = async (
    suggestionId: string,
    status: "Accepted" | "Rejected",
    editedText?: string
  ) => {
    try {
      await api.decideSuggestion(suggestionId, status, editedText);
      showToast(`Suggestion ${status.toLowerCase()} (recorded in audit log)`);
      qc.invalidateQueries({ queryKey: ["suggestions", activeVersionId] });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Action failed");
    }
  };

  const handleUpdateFindingStatus = async (
    findingId: string,
    status: "Accepted" | "Rejected" | "Resolved"
  ) => {
    try {
      await api.patchFinding(findingId, status);
      showToast(`Finding marked ${status}`);
      qc.invalidateQueries({ queryKey: ["findings", activeVersionId] });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Update failed");
    }
  };

  // Keyboard shortcuts: J/K move, A accept/approve, R reject
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName || "";
      if (/INPUT|TEXTAREA|SELECT/.test(tag) || !findings.length) return;
      const k = e.key.toLowerCase();
      const idx = Math.max(0, findings.findIndex((f) => f.id === selectedFindingId));
      if (k === "j") {
        const next = findings[(idx + 1) % findings.length];
        setSelectedFindingId(next.id);
        setSelectedElementId(next.element_id || null);
      } else if (k === "k") {
        const prev = findings[(idx - 1 + findings.length) % findings.length];
        setSelectedFindingId(prev.id);
        setSelectedElementId(prev.element_id || null);
      } else if ((k === "a" || k === "r") && canReviewOrAdmin) {
        const cur = findings[idx];
        if (!cur) return;
        const sug = suggestionByFinding[cur.id];
        if (sug && sug.status === "Pending") {
          handleDecideSuggestion(sug.id, k === "a" ? "Accepted" : "Rejected");
        } else {
          handleUpdateFindingStatus(cur.id, k === "a" ? "Accepted" : "Rejected");
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [findings, selectedFindingId, canReviewOrAdmin, suggestionByFinding]);

  const handleRevalidate = async () => {
    if (!activeVersionId) return;
    setRechecking(true);
    try {
      await api.validateVersion(activeVersionId);
      showToast("Deterministic validation completed");
      qc.invalidateQueries({ queryKey: ["findings", activeVersionId] });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Validation failed");
    } finally {
      setRechecking(false);
    }
  };

  const extractedFields = (version?.extracted_fields || {}) as Record<string, unknown>;
  const masterData = (product?.master_data || {}) as Record<string, unknown>;
  const fieldRows = [
    { key: "udi_di", label: "UDI-DI", expected: product?.udi_di },
    { key: "barcode_udi", label: "Barcode UDI", expected: product?.udi_di },
    { key: "manufacturer", label: "Manufacturer", expected: product?.manufacturer },
    { key: "manufacturer_address", label: "Manufacturer Address", expected: masterData.manufacturer_address },
    { key: "model_no", label: "REF / Model No", expected: product?.model_no },
    { key: "lot_number", label: "LOT / Batch", expected: "(required)" },
    { key: "manufacture_date", label: "Manufacture Date", expected: "YYYY-MM-DD" },
    { key: "expiry_date", label: "Expiry Date", expected: "YYYY-MM-DD" },
    { key: "ce_mark", label: "CE Mark", expected: masterData.ce_notified_body ? `CE ${masterData.ce_notified_body}` : "-" },
    { key: "symbol_edition", label: "Symbol Edition", expected: masterData.symbol_edition || "ISO 15223-1:2021" },
    { key: "detected_language", label: "Detected Language", expected: "Market language" },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="eyebrow">Label Review Workspace</div>
          <div className="flex flex-wrap items-center gap-3 mt-1">
            <select
              aria-label="Select label version"
              value={activeVersionId}
              onChange={(e) => navigate(`/review/${e.target.value}`)}
              className="rounded-xl bg-panel border border-border px-3 py-2 text-sm font-medium text-text-primary"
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

        <div className="flex items-center gap-2">
          {canReviewOrAdmin && version && version.state !== "Released" && (
            <button
              type="button"
              disabled={rechecking}
              onClick={handleRevalidate}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-border bg-panel text-xs font-medium hover:border-mint/50"
            >
              <RefreshCw className={`w-3.5 h-3.5 text-mint ${rechecking ? "animate-spin" : ""}`} />
              Re-run Rules Check
            </button>
          )}
          <button
            type="button"
            onClick={() => navigate(`/workflow?versionId=${activeVersionId}`)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-mint text-[#042027] text-xs font-bold uppercase tracking-wider"
          >
            <ShieldCheck className="w-3.5 h-3.5" />
            Approval Workflow
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
        {/* Left: Artwork Viewer */}
        <div className="xl:col-span-4">
          <ArtworkViewer
            imageUrl={version?.image_url}
            title={`Artwork v${version?.version_no || ""}`}
            elements={version?.elements || []}
            selectedElementId={selectedElementId}
            onSelectElement={(el) => {
              setSelectedElementId(el.id);
              const match = findings.find((f) => f.element_id === el.id);
              if (match) setSelectedFindingId(match.id);
            }}
          />
        </div>

        {/* Middle: Extracted Fields Table */}
        <div className="xl:col-span-4 rounded-2xl bg-panel border border-border p-4">
          <h3 className="font-serif text-lg font-semibold mb-1">Extracted Fields</h3>
          <p className="text-xs text-text-muted mb-3">
            Grey cells show deterministic rule-engine comparisons against product master data.
          </p>
          <div className="overflow-x-auto max-h-[540px]">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="border-b border-border text-text-secondary uppercase tracking-wider">
                  <th className="py-2 pr-2 text-left">Field</th>
                  <th className="py-2 pr-2 text-left">Extracted</th>
                  <th className="py-2 pr-2 text-left">Expected</th>
                  <th className="py-2 text-left">Status</th>
                </tr>
              </thead>
              <tbody>
                {fieldRows.map((row) => {
                  const val = extractedFields[row.key];
                  const relatedFinding = findings.find((f) =>
                    JSON.stringify(f.evidence).includes(row.key)
                  );
                  return (
                    <tr
                      key={row.key}
                      onClick={() => {
                        if (relatedFinding) {
                          setSelectedFindingId(relatedFinding.id);
                          setSelectedElementId(relatedFinding.element_id || null);
                        }
                      }}
                      className="border-b border-border/60 cursor-pointer hover:bg-raised/40"
                    >
                      <td className="py-2.5 pr-2 font-medium text-text-primary">{row.label}</td>
                      <td className="py-2.5 pr-2 font-mono text-text-secondary break-all">
                        {val !== undefined && val !== null && val !== "" ? String(val) : "(not found)"}
                      </td>
                      <td className="py-2.5 pr-2 bg-raised/50 text-text-secondary font-mono break-all">
                        {row.expected ? String(row.expected) : "-"}
                      </td>
                      <td className="py-2.5">
                        {relatedFinding ? (
                          <SeverityChip severity={relatedFinding.severity} />
                        ) : (
                          <span className="text-mint font-semibold">Pass</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        {/* Right: Findings + AI Suggestions */}
        <div className="xl:col-span-4 space-y-3">
          <div className="flex items-center justify-between px-1">
            <h3 className="font-serif text-lg font-semibold">Findings ({findings.length})</h3>
            <span className="text-[11px] font-mono text-text-muted">J/K move · A approve · R reject</span>
          </div>

          {findings.length === 0 ? (
            <div className="rounded-2xl bg-panel border border-border p-8 text-center text-sm text-mint">
              No compliance findings detected on this version.
            </div>
          ) : (
            <div className="space-y-3 max-h-[620px] overflow-y-auto pr-1">
              {findings.map((f) => (
                <FindingCard
                  key={f.id}
                  finding={f}
                  suggestion={suggestionByFinding[f.id]}
                  selected={selectedFindingId === f.id}
                  canDecide={canReviewOrAdmin && version?.state !== "Released"}
                  loadingSuggest={loadingSuggestId === f.id}
                  onSelect={() => {
                    setSelectedFindingId(f.id);
                    setSelectedElementId(f.element_id || null);
                  }}
                  onRequestSuggest={handleRequestSuggest}
                  onDecideSuggestion={handleDecideSuggestion}
                  onUpdateFindingStatus={handleUpdateFindingStatus}
                />
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
