import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { downloadReport } from "../api/client";
import { useAuth } from "../hooks/useAuth";

const REPORTS = [
  {
    title: "Compliance Findings Report (PDF)",
    desc: "Formatted regulatory findings table with Rule IDs, severity, status, and accuracy disclaimer.",
    path: "/reports/findings.pdf",
    filename: "labelguard-findings.pdf",
    icon: FileText,
  },
  {
    title: "Compliance Findings Export (CSV)",
    desc: "Machine-readable CSV of all deterministic rule findings across products and markets.",
    path: "/reports/findings.csv",
    filename: "labelguard-findings.csv",
    icon: FileSpreadsheet,
  },
  {
    title: "Executive Compliance Summary (PDF)",
    desc: "KPIs, workflow state distribution, severity breakdown, and audit chain integrity status.",
    path: "/reports/compliance-summary.pdf",
    filename: "labelguard-compliance-summary.pdf",
    icon: FileText,
  },
  {
    title: "Tamper-Evident Audit Log (CSV)",
    desc: "Full hash-chained audit sequence including prev_hash and SHA-256 record hashes.",
    path: "/reports/audit.csv",
    filename: "labelguard-audit.csv",
    icon: FileSpreadsheet,
  },
];

export function ReportsPage() {
  const { showToast } = useAuth();

  const handleDownload = async (path: string, filename: string) => {
    try {
      await downloadReport(path, filename);
      showToast(`Downloaded ${filename}`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Download failed");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <div className="eyebrow">Regulatory Exports</div>
        <h1 className="font-serif text-3xl font-semibold mt-1">Compliance &amp; Audit Reports</h1>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {REPORTS.map(({ title, desc, path, filename, icon: Icon }) => (
          <div
            key={path}
            className="rounded-2xl bg-panel border border-border p-5 flex flex-col justify-between gap-4 hover:border-mint/40 transition"
          >
            <div className="flex items-start gap-3">
              <div className="p-2.5 rounded-xl bg-raised border border-border text-mint">
                <Icon className="w-5 h-5" />
              </div>
              <div>
                <h3 className="font-serif text-lg font-semibold text-text-primary">{title}</h3>
                <p className="text-xs text-text-secondary mt-1">{desc}</p>
              </div>
            </div>
            <div>
              <button
                type="button"
                onClick={() => handleDownload(path, filename)}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-mint text-[#042027] text-xs font-bold uppercase tracking-wider hover:opacity-90"
              >
                <Download className="w-3.5 h-3.5" />
                Download
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
