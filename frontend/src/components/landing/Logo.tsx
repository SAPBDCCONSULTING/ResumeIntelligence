import { Sparkles } from "lucide-react";

export function Logo({ light = false }: { light?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <span
        className={`flex h-8 w-8 items-center justify-center rounded-lg ${
          light ? "bg-white/10 text-white" : "bg-slate-900 text-white"
        }`}
        aria-hidden
      >
        <Sparkles className="h-4 w-4" />
      </span>
      <span className={`text-[15px] font-semibold tracking-tight ${light ? "text-white" : "text-ink"}`}>
        Talent Intelligence
      </span>
    </div>
  );
}
