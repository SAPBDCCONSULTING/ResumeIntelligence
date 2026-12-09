"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, usePathname } from "next/navigation";
import {
  Briefcase,
  FileSearch,
  LayoutDashboard,
  LogOut,
  Menu,
  Search,
  Sparkles,
  Users,
} from "lucide-react";
import { getToken, clearToken } from "@/lib/auth";
import { getMe, type Me } from "@/lib/api";
import { ToastProvider } from "@/components/ui/toast";
import { Spinner } from "@/components/ui/spinner";
import AskCopilot from "@/components/AskCopilot";

const NAV = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard, match: ["/dashboard"] },
  { href: "/search", label: "Search", icon: Search, match: ["/search"] },
  { href: "/people", label: "People", icon: Users, match: ["/people"] },
  {
    href: "/hiring",
    label: "Hiring",
    icon: Briefcase,
    match: ["/hiring", "/candidates", "/ingest", "/dedup", "/enrichment", "/shortlists"],
  },
  { href: "/roles", label: "Roles", icon: FileSearch, match: ["/roles", "/jd"] },
];

function initials(name?: string) {
  if (!name) return "?";
  return name
    .split(" ")
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [globalQuery, setGlobalQuery] = useState("");
  const searchInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    getMe(token)
      .then(setUser)
      .catch(() => {
        clearToken();
        router.replace("/login");
      })
      .finally(() => setLoading(false));
  }, [router]);

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface-muted">
        <Spinner className="h-6 w-6 text-brand-500" />
      </div>
    );
  }

  function logout() {
    clearToken();
    router.replace("/login");
  }

  function submitGlobalSearch(e: React.FormEvent) {
    e.preventDefault();
    const q = globalQuery.trim();
    router.push(q ? `/search?q=${encodeURIComponent(q)}` : "/search");
  }

  const sidebar = (
    <div className="flex h-full flex-col p-4">
      <div className="mb-7 flex items-center gap-2.5 px-2">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white shadow-cta">
          <Sparkles className="h-4 w-4" />
        </div>
        <span className="text-[15px] font-bold tracking-tight text-ink">Talent Intelligence</span>
      </div>
      <nav className="flex-1 space-y-1">
        {NAV.map((item) => {
          const Icon = item.icon;
          const active = item.match.some(
            (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
          );
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              className={`flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                active
                  ? "bg-brand-600 text-white shadow-cta"
                  : "text-ink-muted hover:bg-brand-50 hover:text-brand-700"
              }`}
            >
              <Icon className="h-4 w-4" />
              {item.label}
            </Link>
          );
        })}
      </nav>
      <div className="border-t border-slate-100 pt-3 text-xs font-medium text-ink-soft">
        v0.2 · Talent Platform
      </div>
    </div>
  );

  return (
    <ToastProvider>
      <div className="flex min-h-screen bg-surface-muted">
        <aside className="sticky top-0 hidden h-screen w-60 shrink-0 border-r border-slate-100 bg-white lg:block">
          {sidebar}
        </aside>

        {mobileOpen && (
          <div className="fixed inset-0 z-40 lg:hidden">
            <div className="absolute inset-0 bg-brand-900/30" onClick={() => setMobileOpen(false)} />
            <aside className="absolute left-0 top-0 h-full w-60 border-r border-slate-100 bg-white shadow-float">
              {sidebar}
            </aside>
          </div>
        )}

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="sticky top-0 z-10 flex items-center justify-between gap-4 border-b border-slate-100 bg-white/90 px-4 py-3 backdrop-blur-md lg:px-6">
            <div className="flex flex-1 items-center gap-3">
              <button
                className="rounded-lg p-1.5 text-ink-muted hover:bg-brand-50 hover:text-brand-700 lg:hidden"
                onClick={() => setMobileOpen(true)}
                aria-label="Open menu"
              >
                <Menu className="h-5 w-5" />
              </button>

              <form onSubmit={submitGlobalSearch} className="relative w-full max-w-xl">
                <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-soft" />
                <input
                  ref={searchInputRef}
                  value={globalQuery}
                  onChange={(e) => setGlobalQuery(e.target.value)}
                  placeholder="Search employees, candidates, alumni… (⌘K)"
                  className="h-10 w-full rounded-xl border border-slate-200 bg-surface-muted pl-10 pr-3 text-sm text-ink placeholder:text-ink-soft focus:border-brand-300 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-500/20"
                />
              </form>
            </div>

            <div className="flex items-center gap-3">
              <div className="hidden text-right text-xs text-ink-muted sm:block">
                <div className="font-semibold capitalize text-ink">
                  {user?.name}
                  {user?.role ? ` / ${user.role}` : ""}
                </div>
              </div>
              <div className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-brand-400 to-brand-700 text-xs font-bold text-white shadow-card">
                {initials(user?.name)}
              </div>
              <button
                onClick={logout}
                className="flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-sm font-medium text-ink-muted transition hover:bg-brand-50 hover:text-brand-700"
              >
                <LogOut className="h-4 w-4" />
                <span className="hidden sm:inline">Log out</span>
              </button>
            </div>
          </header>
          <main className="relative mx-auto w-full max-w-6xl flex-1 p-4 lg:p-6">
            <div className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-64 bg-hero-glow opacity-70" />
            {children}
          </main>
        </div>
      </div>
      <AskCopilot />
    </ToastProvider>
  );
}
