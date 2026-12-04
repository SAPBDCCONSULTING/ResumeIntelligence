import { Badge } from "@/components/ui/badge";
import type { UtilizationState } from "@/lib/api";

const STATE_CONFIG: Record<
  UtilizationState,
  { label: string; variant: "success" | "info" | "warning" | "danger"; color: string }
> = {
  bench: { label: "Bench", variant: "success", color: "#16a34a" },
  allocated: { label: "Allocated", variant: "info", color: "#2563eb" },
  rolling_off: { label: "Rolling off", variant: "warning", color: "#d97706" },
  over_allocated: { label: "Over-allocated", variant: "danger", color: "#dc2626" },
};

export function UtilizationBadge({
  state,
  pct,
}: {
  state?: UtilizationState | null;
  pct?: number | null;
}) {
  if (!state) return <Badge variant="default">Not set</Badge>;
  const cfg = STATE_CONFIG[state] ?? STATE_CONFIG.bench;
  return (
    <Badge variant={cfg.variant}>
      {cfg.label}
      {pct != null ? ` · ${Math.round(pct)}%` : ""}
    </Badge>
  );
}

export function UtilizationRing({
  pct,
  state,
}: {
  pct: number;
  state?: UtilizationState | null;
}) {
  const r = 20;
  const c = 2 * Math.PI * r;
  const clamped = Math.max(0, Math.min(100, pct)) / 100;
  const color = state ? STATE_CONFIG[state]?.color ?? "#2563eb" : "#64748b";
  return (
    <div className="relative h-14 w-14 shrink-0">
      <svg viewBox="0 0 48 48" className="h-14 w-14 -rotate-90">
        <circle cx="24" cy="24" r={r} fill="none" stroke="#e2e8f0" strokeWidth="5" />
        <circle
          cx="24"
          cy="24"
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="5"
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - clamped)}
        />
      </svg>
      <div
        className="absolute inset-0 flex items-center justify-center text-xs font-bold"
        style={{ color }}
      >
        {Math.round(pct)}%
      </div>
    </div>
  );
}

export function PersonTypeBadge({ personType }: { personType?: string | null }) {
  if (personType === "employee") return <Badge variant="info">Employee</Badge>;
  if (personType === "alumni") return <Badge variant="warning">Alumni</Badge>;
  return <Badge variant="default">Candidate</Badge>;
}
