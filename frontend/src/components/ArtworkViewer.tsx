import { useState } from "react";
import { ZoomIn, ZoomOut } from "lucide-react";
import type { LabelElement } from "../types";

interface ArtworkViewerProps {
  imageUrl?: string | null;
  title?: string;
  elements: LabelElement[];
  selectedElementId?: string | null;
  onSelectElement?: (el: LabelElement) => void;
}

export function ArtworkViewer({
  imageUrl,
  title = "Label Artwork",
  elements,
  selectedElementId,
  onSelectElement,
}: ArtworkViewerProps) {
  const [zoom, setZoom] = useState(1);
  const [naturalSize, setNaturalSize] = useState<{ w: number; h: number }>({ w: 800, h: 1000 });

  return (
    <div className="rounded-2xl bg-panel border border-border p-4 flex flex-col">
      <div className="flex items-center justify-between gap-2 mb-3">
        <h3 className="font-serif text-lg font-semibold text-text-primary">{title}</h3>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            aria-label="Zoom out"
            onClick={() => setZoom((z) => Math.max(0.5, +(z - 0.25).toFixed(2)))}
            className="p-1.5 rounded-lg border border-border bg-raised text-text-primary hover:border-mint/50"
          >
            <ZoomOut className="w-4 h-4" />
          </button>
          <span className="text-xs font-mono text-text-secondary w-12 text-center">
            {Math.round(zoom * 100)}%
          </span>
          <button
            type="button"
            aria-label="Zoom in"
            onClick={() => setZoom((z) => Math.min(2.5, +(z + 0.25).toFixed(2)))}
            className="p-1.5 rounded-lg border border-border bg-raised text-text-primary hover:border-mint/50"
          >
            <ZoomIn className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div className="overflow-auto max-h-[580px] rounded-xl bg-bg border border-border p-2">
        {imageUrl ? (
          <div className="relative inline-block" style={{ width: `${zoom * 100}%` }}>
            <img
              src={imageUrl}
              alt={title}
              className="w-full h-auto block rounded"
              onLoad={(e) => {
                const img = e.currentTarget;
                if (img.naturalWidth && img.naturalHeight) {
                  setNaturalSize({ w: img.naturalWidth, h: img.naturalHeight });
                }
              }}
            />
            {elements.map((el) => {
              const b = el.bbox || {};
              if (!b.w || !b.h) return null;
              const isSel = selectedElementId === el.id;
              const leftPct = ((b.x || 0) / naturalSize.w) * 100;
              const topPct = ((b.y || 0) / naturalSize.h) * 100;
              const widthPct = (b.w / naturalSize.w) * 100;
              const heightPct = (b.h / naturalSize.h) * 100;
              return (
                <button
                  key={el.id}
                  type="button"
                  title={`${el.element_type}: ${el.value}`}
                  onClick={() => onSelectElement?.(el)}
                  style={{
                    left: `${leftPct}%`,
                    top: `${topPct}%`,
                    width: `${widthPct}%`,
                    height: `${heightPct}%`,
                  }}
                  className={`absolute border-2 rounded-sm transition-all cursor-pointer ${
                    isSel
                      ? "border-mint bg-mint/20 shadow-[0_0_0_2px_rgba(74,222,154,0.35)]"
                      : "border-ai/70 bg-ai/10 hover:bg-ai/20"
                  }`}
                />
              );
            })}
          </div>
        ) : (
          <div className="py-20 text-center text-sm text-text-muted">
            No rendered artwork image available for this version.
          </div>
        )}
      </div>
      <p className="text-xs text-text-muted mt-2">
        Click a bounding box to highlight its extracted field &amp; linked findings. Scroll to pan when zoomed.
      </p>
    </div>
  );
}
