import { Check, Lock } from "lucide-react";
import type { WorkflowState } from "../types";

const STEPS: WorkflowState[] = ["Draft", "Review", "Approved", "Released"];

export function Stepper({ current }: { current: WorkflowState | string }) {
  const curIdx = Math.max(0, STEPS.indexOf(current as WorkflowState));

  return (
    <div className="flex items-center justify-between gap-2 rounded-2xl bg-panel border border-border p-4">
      {STEPS.map((step, idx) => {
        const done = idx < curIdx;
        const active = idx === curIdx;
        return (
          <div key={step} className="flex items-center flex-1 last:flex-none">
            <div className="flex items-center gap-2.5">
              <div
                className={`w-8 h-8 rounded-full flex items-center justify-center text-xs font-semibold border transition ${
                  active
                    ? "bg-mint text-[#042027] border-mint shadow-[0_0_14px_rgba(74,222,154,0.4)]"
                    : done
                    ? "bg-mint/20 text-mint border-mint/60"
                    : "bg-raised text-text-muted border-border"
                }`}
              >
                {step === "Released" && active ? (
                  <Lock className="w-3.5 h-3.5" />
                ) : done ? (
                  <Check className="w-4 h-4" />
                ) : (
                  idx + 1
                )}
              </div>
              <span
                className={`text-sm font-medium ${
                  active ? "text-text-primary font-semibold" : done ? "text-mint" : "text-text-muted"
                }`}
              >
                {step}
              </span>
            </div>
            {idx < STEPS.length - 1 && (
              <div className={`h-0.5 flex-1 mx-3 rounded ${done ? "bg-mint/60" : "bg-border"}`} />
            )}
          </div>
        );
      })}
    </div>
  );
}
