import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { FaangOrbit } from "./FaangOrbit";

export function Hero() {
  return (
    <section id="home" className="relative overflow-hidden bg-hero-glow">
      <div className="pointer-events-none absolute -left-24 top-10 h-72 w-72 rounded-full bg-brand-400/20 blur-3xl" />
      <div className="pointer-events-none absolute -right-16 bottom-0 h-80 w-80 rounded-full bg-cyan-300/25 blur-3xl" />

      <div className="relative mx-auto grid max-w-6xl items-center gap-10 px-5 py-14 sm:px-8 lg:grid-cols-2 lg:gap-10 lg:py-20">
        <div className="animate-fade-up z-10">
          <p className="mb-4 text-xs font-bold uppercase tracking-[0.18em] text-brand-600">
            Talent Platform
          </p>
          <h1 className="max-w-xl text-4xl font-extrabold leading-[1.12] tracking-tight text-ink sm:text-5xl">
            Mastering the <span className="text-brand-600">Talent</span> Hunt: Your Ultimate Guide
          </h1>
          <p className="mt-5 max-w-md text-[15px] leading-relaxed text-ink-muted">
            Search employees, utilization, open roles, and external candidates in one place — fill gaps
            internally before you hire.
          </p>
          <Link
            href="/login"
            className="mt-8 inline-flex items-center gap-2 rounded-md bg-brand-600 px-5 py-3 text-sm font-semibold text-white shadow-cta transition hover:bg-brand-700"
          >
            Open talent overview
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        <div
          className="relative mx-auto h-[360px] w-full max-w-md animate-fade-up sm:h-[400px] lg:max-w-none"
          style={{ animationDelay: "120ms" }}
        >
          <FaangOrbit className="absolute -right-1 -top-2 z-20 scale-90 sm:right-2 sm:top-0 sm:scale-100" />

          <div className="absolute left-[6%] top-[12%] z-10 w-[58%] max-w-[240px] animate-float rounded-2xl bg-white p-4 shadow-float">
            <div className="mb-3 flex items-center gap-3">
              <div className="h-11 w-11 shrink-0 rounded-full bg-gradient-to-br from-brand-400 to-brand-700" />
              <div className="min-w-0">
                <p className="truncate text-sm font-bold text-ink">John Doe</p>
                <p className="truncate text-[11px] text-ink-muted">Frontend Developer at Twitter</p>
              </div>
            </div>
            <div className="space-y-2">
              <div className="h-2 w-full rounded bg-slate-100" />
              <div className="h-2 w-5/6 rounded bg-slate-100" />
              <div className="h-2 w-4/6 rounded bg-slate-100" />
            </div>
            <div className="mt-4 grid grid-cols-2 gap-2">
              <div className="rounded-lg bg-slate-50 p-2">
                <p className="text-[10px] text-ink-muted">Education</p>
                <p className="text-xs font-semibold">B.S. CS</p>
              </div>
              <div className="rounded-lg bg-slate-50 p-2">
                <p className="text-[10px] text-ink-muted">Experience</p>
                <p className="text-xs font-semibold">5+ Years</p>
              </div>
            </div>
          </div>

          <div className="absolute bottom-[34%] right-[4%] z-20 w-[38%] max-w-[150px] animate-float-slow rounded-2xl bg-white p-3.5 shadow-card">
            <p className="text-[10px] font-medium uppercase tracking-wide text-ink-muted">Dream Job</p>
            <p className="mt-1 text-2xl font-extrabold text-brand-600">$8,000</p>
            <p className="text-[11px] text-ink-muted">avg. monthly offer</p>
          </div>

          <div className="absolute bottom-[4%] left-[10%] z-10 w-[48%] max-w-[180px] rounded-2xl bg-white p-3.5 shadow-card">
            <p className="mb-2 text-[11px] font-semibold text-ink">800K+ People get hired</p>
            <div className="flex h-14 items-end gap-1.5">
              {[40, 55, 35, 70, 50, 85, 62].map((h, i) => (
                <div
                  key={i}
                  className="flex-1 rounded-t bg-gradient-to-t from-brand-600 to-cyan-400"
                  style={{ height: `${h}%` }}
                />
              ))}
            </div>
          </div>

          <div className="absolute right-[2%] top-[42%] z-30 flex max-w-[56%] items-center gap-2 rounded-full bg-white/95 px-3 py-2 shadow-card backdrop-blur">
            <div className="flex shrink-0 -space-x-2">
              {["from-rose-400 to-orange-400", "from-violet-400 to-brand-500", "from-emerald-400 to-teal-500", "from-amber-400 to-yellow-500"].map(
                (g, i) => (
                  <div key={i} className={`h-7 w-7 rounded-full border-2 border-white bg-gradient-to-br ${g}`} />
                )
              )}
            </div>
            <p className="text-[11px] font-semibold leading-tight text-ink">4M+ Satisfied Users</p>
          </div>
        </div>
      </div>
    </section>
  );
}
