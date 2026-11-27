import type { Severity } from "../types";

const STYLES: Record<Severity, string> = {
  Critical: "text-critical border-critical/50 bg-critical/10",
  Major: "text-major border-major/50 bg-major/10",
  Minor: "text-minor border-minor/50 bg-minor/10",
  Info: "text-info border-info/50 bg-info/10",
};

export function SeverityChip({ severity }: { severity: Severity | string }) {
  const cls = STYLES[severity as Severity] || "text-text-secondary border-border bg-raised";
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${cls}`}>
      {severity}
    </span>
  );
}
