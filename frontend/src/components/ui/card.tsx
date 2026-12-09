import { ReactNode } from "react";

export function Card({
  className = "",
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      className={`rounded-2xl border border-slate-100 bg-white shadow-card ${className}`}
    >
      {children}
    </div>
  );
}
