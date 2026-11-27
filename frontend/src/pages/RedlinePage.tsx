import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { api } from "../api/client";
import { SuggestionBox } from "../components/SuggestionBox";
import { useAuth } from "../hooks/useAuth";
import type { AISuggestion, DiffResult } from "../types";

export function RedlinePage() {
  const { canReviewOrAdmin, showToast } = useAuth();
  const { data: labels = [] } = useQuery({ queryKey: ["labels"], queryFn: api.listLabels });
  const { data: savedDiffs = [] } = useQuery({ queryKey: ["diffs"], queryFn: api.listDiffs });

  const allVersions = useMemo(
    () =>
      labels.flatMap((l) =>
        l.versions.map((v) => ({
          id: v.id,
          labelId: l.id,
          title: `${l.product_name || "Label"} (${l.market_code}/${l.language_code?.toUpperCase()}) v${v.version_no}`,
        }))
      ),
    [labels]
  );

  const [oldId, setOldId] = useState("");
  const [newId, setNewId] = useState("");
  const [diff, setDiff] = useState<DiffResult | null>(null);
  const [mode, setMode] = useState<"side" | "slider">("side");
  const [sliderPos, setSliderPos] = useState(50);
  const [showText, setShowText] = useState(true);
  const [showBarcode, setShowBarcode] = useState(true);
  const [showLayout, setShowLayout] = useState(true);
  const [aiSummary, setAiSummary] = useState<AISuggestion | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (savedDiffs[0] && !diff) {
      setDiff(savedDiffs[0]);
      setOldId(savedDiffs[0].old_version_id);
      setNewId(savedDiffs[0].new_version_id);
      return;
    }
    const multi = labels.find((l) => l.versions.length >= 2);
    if (multi && !oldId) {
      setOldId(multi.versions[0].id);
      setNewId(multi.versions[1].id);
    } else if (allVersions.length >= 2 && !oldId) {
      setOldId(allVersions[0].id);
      setNewId(allVersions[1].id);
    }
  }, [savedDiffs, labels, allVersions, diff, oldId]);

  const { data: oldVer } = useQuery({
    queryKey: ["label-version", oldId],
    queryFn: () => api.getLabelVersion(oldId),
    enabled: Boolean(oldId),
  });
  const { data: newVer } = useQuery({
    queryKey: ["label-version", newId],
    queryFn: () => api.getLabelVersion(newId),
    enabled: Boolean(newId),
  });

  const handleRunDiff = async () => {
    if (!oldId || !newId) return;
    setBusy(true);
    setAiSummary(null);
    try {
      const res = await api.createDiff(oldId, newId);
      setDiff(res);
      showToast(`Diff computed (SSIM ${(res.ssim_score * 100).toFixed(1)}%)`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Diff failed");
    } finally {
      setBusy(false);
    }
  };

  const handleSummarize = async () => {
    if (!diff) return;
    try {
      const s = await api.summarizeDiff(diff.id);
      setAiSummary(s);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Summary failed");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="eyebrow">Artwork Comparison</div>
          <h1 className="font-serif text-3xl font-semibold mt-1">Artwork Redline View</h1>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            aria-label="Old version"
            value={oldId}
            onChange={(e) => setOldId(e.target.value)}
            className="rounded-lg bg-panel border border-border px-3 py-2 text-text-primary"
          >
            {allVersions.map((v) => (
              <option key={v.id} value={v.id}>
                Old: {v.title}
              </option>
            ))}
          </select>
          <span className="text-text-muted">vs</span>
          <select
            aria-label="New version"
            value={newId}
            onChange={(e) => setNewId(e.target.value)}
            className="rounded-lg bg-panel border border-border px-3 py-2 text-text-primary"
          >
            {allVersions.map((v) => (
              <option key={v.id} value={v.id}>
                New: {v.title}
              </option>
            ))}
          </select>
          {canReviewOrAdmin && (
            <button
              type="button"
              disabled={busy || !oldId || !newId}
              onClick={handleRunDiff}
              className="px-4 py-2 rounded-full bg-mint text-[#042027] font-bold uppercase tracking-wider disabled:opacity-40"
            >
              {busy ? "Comparing..." : "Compare"}
            </button>
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-panel border border-border px-4 py-3 text-xs">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setMode("side")}
            className={`px-3 py-1.5 rounded-lg border ${mode === "side" ? "bg-mint text-[#042027] border-mint font-semibold" : "border-border bg-raised text-text-secondary"}`}
          >
            Side by side
          </button>
          <button
            type="button"
            onClick={() => setMode("slider")}
            className={`px-3 py-1.5 rounded-lg border ${mode === "slider" ? "bg-mint text-[#042027] border-mint font-semibold" : "border-border bg-raised text-text-secondary"}`}
          >
            Overlay slider
          </button>
          {diff && (
            <span className="ml-2 font-mono text-mint">
              SSIM: {(diff.ssim_score * 100).toFixed(2)}%
            </span>
          )}
        </div>

        <div className="flex items-center gap-4">
          <label className="inline-flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showText} onChange={(e) => setShowText(e.target.checked)} />
            <span>Text ({diff?.text_changes.length || 0})</span>
          </label>
          <label className="inline-flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showBarcode} onChange={(e) => setShowBarcode(e.target.checked)} />
            <span>Barcode ({diff?.barcode_changes.length || 0})</span>
          </label>
          <label className="inline-flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showLayout} onChange={(e) => setShowLayout(e.target.checked)} />
            <span>Layout ({diff?.layout_changes.length || 0})</span>
          </label>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-7 rounded-2xl bg-panel border border-border p-4">
          {mode === "side" ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <div className="text-xs font-semibold text-text-secondary mb-2">
                  Base: v{oldVer?.version_no || "-"}
                </div>
                {oldVer?.image_url ? (
                  <img src={oldVer.image_url} alt="Old artwork" className="w-full rounded-lg border border-border" />
                ) : (
                  <div className="py-16 text-center text-xs text-text-muted bg-bg rounded-lg">No image</div>
                )}
              </div>
              <div>
                <div className="text-xs font-semibold text-mint mb-2">
                  New / Redline Overlay: v{newVer?.version_no || "-"}
                </div>
                {diff?.redline_image_url || newVer?.image_url ? (
                  <img
                    src={diff?.redline_image_url || newVer?.image_url || ""}
                    alt="Redline overlay"
                    className="w-full rounded-lg border border-critical/40"
                  />
                ) : (
                  <div className="py-16 text-center text-xs text-text-muted bg-bg rounded-lg">No image</div>
                )}
              </div>
            </div>
          ) : (
            <div className="space-y-3">
              <div className="relative max-w-md mx-auto overflow-hidden rounded-lg border border-border bg-bg">
                {oldVer?.image_url && (
                  <img src={oldVer.image_url} alt="Old base" className="w-full block" />
                )}
                {(diff?.redline_image_url || newVer?.image_url) && (
                  <div
                    className="absolute inset-0"
                    style={{ clipPath: `inset(0 ${100 - sliderPos}% 0 0)` }}
                  >
                    <img
                      src={diff?.redline_image_url || newVer?.image_url || ""}
                      alt="New overlay"
                      className="w-full h-full object-cover"
                    />
                  </div>
                )}
              </div>
              <div className="max-w-md mx-auto">
                <input
                  type="range"
                  min={0}
                  max={100}
                  value={sliderPos}
                  onChange={(e) => setSliderPos(Number(e.target.value))}
                  aria-label="Overlay slider"
                  className="w-full"
                />
                <div className="text-xs text-text-muted text-center">
                  Left of slider: v{newVer?.version_no || "new"} redline · Right: v{oldVer?.version_no || "old"}
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="lg:col-span-5 rounded-2xl bg-panel border border-border p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-serif text-lg font-semibold">Detected Changes</h3>
            {diff && (
              <button
                type="button"
                onClick={handleSummarize}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-ai/50 text-ai bg-ai/10 text-xs font-medium"
              >
                <Sparkles className="w-3.5 h-3.5" />
                Plain-English Summary
              </button>
            )}
          </div>

          {aiSummary && (
            <SuggestionBox
              suggestion={aiSummary}
              canDecide={canReviewOrAdmin}
              onDecide={async (id, status, txt) => {
                const updated = await api.decideSuggestion(id, status, txt);
                setAiSummary(updated);
              }}
            />
          )}

          <div className="space-y-2 max-h-[460px] overflow-y-auto text-xs">
            {showText &&
              diff?.text_changes.map((c, idx) => (
                <div key={`t-${idx}`} className="rounded-xl bg-raised border border-border p-3">
                  <span className="font-semibold text-mint uppercase">Text ({c.type})</span>
                  {c.old && <div className="text-critical line-through mt-1">- {c.old}</div>}
                  {c.new && <div className="text-mint mt-0.5">+ {c.new}</div>}
                </div>
              ))}
            {showBarcode &&
              diff?.barcode_changes.map((c, idx) => (
                <div key={`b-${idx}`} className="rounded-xl bg-raised border border-critical/40 p-3">
                  <span className="font-semibold text-critical uppercase">Barcode ({c.field})</span>
                  <div className="font-mono mt-1 text-text-secondary">
                    {c.old ? `${c.old} → ${c.new}` : JSON.stringify(c.delta)}
                  </div>
                </div>
              ))}
            {showLayout &&
              diff?.layout_changes.map((c, idx) => (
                <div key={`l-${idx}`} className="rounded-xl bg-raised border border-major/40 p-3">
                  <span className="font-semibold text-major uppercase">
                    Layout ({c.element_type} / {c.field_name})
                  </span>
                  <div className="font-mono mt-1 text-text-secondary">
                    {c.change} {c.delta ? JSON.stringify(c.delta) : ""}
                  </div>
                </div>
              ))}
            {diff &&
              !diff.text_changes.length &&
              !diff.barcode_changes.length &&
              !diff.layout_changes.length && (
                <div className="text-text-muted py-6 text-center">No structured changes recorded.</div>
              )}
          </div>
        </div>
      </div>
    </div>
  );
}
