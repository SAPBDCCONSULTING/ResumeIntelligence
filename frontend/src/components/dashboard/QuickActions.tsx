import Link from "next/link";
import { Briefcase, FileSearch, Search, Users } from "lucide-react";

const actions = [
  { href: "/search", label: "Unified search", icon: Search, primary: true },
  { href: "/people", label: "People & utilization", icon: Users },
  { href: "/roles", label: "Open roles", icon: FileSearch },
  { href: "/hiring", label: "Hiring pipeline", icon: Briefcase },
];

export function QuickActions() {
  return (
    <div className="flex flex-wrap gap-2">
      {actions.map(({ href, label, icon: Icon, primary }) => (
        <Link
          key={href}
          href={href}
          className={
            primary
              ? "inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-sm font-medium text-white hover:bg-slate-800"
              : "inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          }
        >
          <Icon className="h-4 w-4" /> {label}
        </Link>
      ))}
    </div>
  );
}
