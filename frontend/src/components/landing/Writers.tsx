import { Briefcase, Users } from "lucide-react";

const personas = [
  {
    name: "Recruiters",
    title: "Hiring pipeline",
    experience: "External + alumni",
    resumes: "Unified search",
    gradient: "from-rose-300 via-orange-200 to-amber-100",
  },
  {
    name: "Delivery leads",
    title: "Utilization board",
    experience: "Bench & roll-offs",
    resumes: "30-day foresight",
    gradient: "from-sky-300 via-brand-200 to-indigo-100",
  },
  {
    name: "Talent ops",
    title: "Role coverage",
    experience: "Skills gaps",
    resumes: "Internal first",
    gradient: "from-emerald-300 via-teal-200 to-cyan-100",
  },
];

export function Writers() {
  return (
    <section id="features" className="bg-white py-20">
      <div className="mx-auto max-w-6xl px-5 sm:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <h2 className="text-3xl font-extrabold tracking-tight text-ink sm:text-4xl">
            Built for staffing teams
          </h2>
          <p className="mt-3 text-[15px] text-ink-muted">
            Designed for recruiters, delivery leads, and talent ops who move people between projects.
          </p>
        </div>

        <div className="mt-12 grid gap-6 md:grid-cols-3">
          {personas.map((persona) => (
            <article
              key={persona.name}
              className="overflow-hidden rounded-2xl border border-slate-100 bg-white shadow-card transition hover:-translate-y-1 hover:shadow-float"
            >
              <div className={`h-44 bg-gradient-to-br ${persona.gradient}`} />
              <div className="p-5">
                <h3 className="text-base font-bold text-ink">
                  {persona.name}{" "}
                  <span className="font-medium text-ink-muted">({persona.title})</span>
                </h3>
                <div className="mt-4 grid grid-cols-2 gap-3">
                  <div className="rounded-xl bg-slate-50 p-3">
                    <div className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-ink-muted">
                      <Users className="h-3.5 w-3.5 text-brand-600" />
                      Focus
                    </div>
                    <p className="text-sm font-bold text-ink">{persona.experience}</p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-3">
                    <div className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-ink-muted">
                      <Briefcase className="h-3.5 w-3.5 text-brand-600" />
                      Outcome
                    </div>
                    <p className="text-sm font-bold text-ink">{persona.resumes}</p>
                  </div>
                </div>
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
