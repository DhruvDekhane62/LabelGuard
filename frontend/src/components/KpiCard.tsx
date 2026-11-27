import { useEffect, useState } from "react";

interface KpiCardProps {
  label: string;
  value: number;
  suffix?: string;
  subtitle?: string;
  accent?: "mint" | "critical" | "major" | "default";
}

export function KpiCard({ label, value, suffix = "", subtitle, accent = "default" }: KpiCardProps) {
  const [display, setDisplay] = useState(0);

  useEffect(() => {
    let frame = 0;
    const steps = 16;
    const timer = setInterval(() => {
      frame += 1;
      setDisplay(Math.round((value * frame) / steps));
      if (frame >= steps) clearInterval(timer);
    }, 18);
    return () => clearInterval(timer);
  }, [value]);

  const valueColor =
    accent === "mint"
      ? "text-mint"
      : accent === "critical"
      ? "text-critical"
      : accent === "major"
      ? "text-major"
      : "text-text-primary";

  return (
    <div className="rounded-2xl bg-panel border border-border p-5 transition-all duration-200 hover:border-mint/30 hover:shadow-[0_0_24px_rgba(74,222,154,0.08)]">
      <div className="text-xs uppercase tracking-wider text-text-secondary font-medium">{label}</div>
      <div className={`font-serif text-4xl font-semibold mt-2 ${valueColor}`}>
        {display.toLocaleString()}
        {suffix}
      </div>
      {subtitle && <div className="text-xs text-text-muted mt-1.5">{subtitle}</div>}
    </div>
  );
}
