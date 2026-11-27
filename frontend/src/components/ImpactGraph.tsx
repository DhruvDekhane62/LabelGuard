import type { ImpactGraphEdge, ImpactGraphNode } from "../types";

interface ImpactGraphProps {
  nodes: ImpactGraphNode[];
  edges: ImpactGraphEdge[];
}

const COLUMNS: Array<ImpactGraphNode["kind"]> = ["product", "label", "market", "language"];
const COL_TITLES: Record<ImpactGraphNode["kind"], string> = {
  product: "Product",
  label: "Labels",
  market: "Markets",
  language: "Languages",
};

export function ImpactGraph({ nodes, edges }: ImpactGraphProps) {
  if (!nodes.length) {
    return (
      <div className="rounded-2xl bg-panel border border-border p-8 text-center text-sm text-text-muted">
        Select a product and changed field to compute the dependency impact graph.
      </div>
    );
  }

  return (
    <div className="rounded-2xl bg-panel border border-border p-5 overflow-x-auto">
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 min-w-[680px]">
        {COLUMNS.map((kind) => {
          const colNodes = nodes.filter((n) => n.kind === kind);
          return (
            <div key={kind} className="space-y-2.5">
              <div className="text-xs uppercase tracking-widest text-mint font-semibold border-b border-border pb-1.5">
                {COL_TITLES[kind]} ({colNodes.length})
              </div>
              {colNodes.map((node) => {
                const outCount = edges.filter((e) => e.source === node.id).length;
                return (
                  <div
                    key={node.id}
                    className="rounded-xl bg-raised border border-border p-3 transition hover:border-mint/50"
                  >
                    <div className="text-sm font-semibold text-text-primary">{node.label}</div>
                    {node.subtitle && (
                      <div className="text-xs text-text-secondary mt-0.5">{node.subtitle}</div>
                    )}
                    {outCount > 0 && (
                      <div className="text-[11px] font-mono text-mint mt-1">
                        {outCount} downstream link{outCount > 1 ? "s" : ""} →
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          );
        })}
      </div>
    </div>
  );
}
