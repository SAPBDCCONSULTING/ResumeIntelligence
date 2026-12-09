import { Laptop, FileSearch, Building2 } from "lucide-react";

const steps = [
  {
    title: "Search",
    body: "Query employees, alumni, and candidates from one unified search bar.",
    icon: Laptop,
  },
  {
    title: "Match",
    body: "Compare utilization, skills, and open-role gaps before you staff or hire.",
    icon: FileSearch,
  },
  {
    title: "Act",
    body: "Allocate internally, free capacity, or open a hiring pipeline when needed.",
    icon: Building2,
  },
];

export function HowItWorks() {
  return (
    <section id="pricing" className="bg-surface-muted py-20">
      <div className="mx-auto max-w-6xl px-5 sm:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <h2 className="text-3xl font-extrabold tracking-tight text-ink sm:text-4xl">
            How it <span className="text-brand-600">Works</span>
          </h2>
          <p className="mt-3 text-[15px] text-ink-muted">Our process is simple yet effective.</p>
        </div>

        <div className="relative mt-14 grid gap-8 md:grid-cols-3">
          <div className="pointer-events-none absolute left-[16%] right-[16%] top-10 hidden h-px bg-gradient-to-r from-transparent via-brand-200 to-transparent md:block" />
          {steps.map((step, i) => {
            const Icon = step.icon;
            return (
              <article key={step.title} className="relative text-center">
                <div className="mx-auto mb-5 flex h-20 w-20 items-center justify-center rounded-2xl bg-white shadow-card">
                  <div className="flex h-14 w-14 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
                    <Icon className="h-7 w-7" />
                  </div>
                </div>
                <p className="mb-2 text-xs font-bold uppercase tracking-[0.16em] text-brand-600">
                  Step {i + 1}
                </p>
                <h3 className="text-lg font-bold text-ink">{step.title}</h3>
                <p className="mx-auto mt-2 max-w-xs text-sm leading-relaxed text-ink-muted">{step.body}</p>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
