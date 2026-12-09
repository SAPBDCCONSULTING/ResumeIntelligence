import Link from "next/link";
import { ArrowRight, Target, TrendingUp, HeartHandshake, SlidersHorizontal } from "lucide-react";

const features = [
  {
    title: "Internal-first search",
    body: "Find bench, allocated, and rolling-off talent before opening external reqs.",
    icon: Target,
  },
  {
    title: "Utilization clarity",
    body: "See who is free, over-allocated, or freeing up in the next 30 days.",
    icon: TrendingUp,
  },
  {
    title: "Role skills coverage",
    body: "Measure how much of each open role can be covered by people you already have.",
    icon: HeartHandshake,
  },
  {
    title: "Hiring fallback",
    body: "Fall through to alumni and external candidates with the same search experience.",
    icon: SlidersHorizontal,
  },
];

export function WhyChooseUs() {
  return (
    <section id="about" className="bg-surface-muted py-20">
      <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 sm:px-8 lg:grid-cols-[0.9fr_1.1fr]">
        <div className="relative mx-auto w-full max-w-md">
          <div className="absolute -inset-4 rounded-[2rem] bg-gradient-to-br from-brand-100 to-cyan-50" />
          <div className="relative overflow-hidden rounded-[1.75rem] bg-white p-6 shadow-card">
            <div className="mb-4 flex items-end justify-between">
              <div className="h-28 w-20 rounded-2xl bg-gradient-to-b from-brand-200 to-brand-500/40" />
              <div className="space-y-2">
                <div className="h-16 w-28 rounded-xl bg-slate-100" />
                <div className="flex gap-1.5">
                  {[30, 55, 40, 70].map((h, i) => (
                    <div key={i} className="w-5 rounded-t bg-brand-500/70" style={{ height: h }} />
                  ))}
                </div>
              </div>
            </div>
            <div className="rounded-2xl bg-slate-50 p-4">
              <div className="mb-3 flex items-center gap-3">
                <div className="flex h-12 w-12 items-center justify-center rounded-full bg-brand-600 text-lg font-bold text-white">
                  R
                </div>
                <div>
                  <p className="text-sm font-bold">Resume Desk</p>
                  <p className="text-xs text-ink-muted">Writing · Review · Iterate</p>
                </div>
              </div>
              <div className="space-y-2">
                <div className="h-2 rounded bg-slate-200" />
                <div className="h-2 w-5/6 rounded bg-slate-200" />
                <div className="h-2 w-2/3 rounded bg-slate-200" />
              </div>
            </div>
          </div>
        </div>

        <div>
          <h2 className="text-3xl font-extrabold tracking-tight text-ink sm:text-4xl">Why Choose Us?</h2>
          <p className="mt-3 max-w-lg text-[15px] leading-relaxed text-ink-muted">
            Start with your internal bench and skills coverage, then fall through to alumni and external
            candidates only when needed.
          </p>

          <div className="mt-8 grid gap-4 sm:grid-cols-2">
            {features.map(({ title, body, icon: Icon }) => (
              <article key={title} className="rounded-2xl bg-white p-5 shadow-card">
                <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="text-sm font-bold text-ink">{title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-ink-muted">{body}</p>
                <button type="button" className="mt-3 text-xs font-semibold text-brand-600 hover:text-brand-700">
                  Read more
                </button>
              </article>
            ))}
          </div>

          <Link
            href="/login"
            className="mt-8 inline-flex items-center gap-2 rounded-md bg-brand-600 px-5 py-3 text-sm font-semibold text-white shadow-cta transition hover:bg-brand-700"
          >
            Get Started
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </div>
    </section>
  );
}
