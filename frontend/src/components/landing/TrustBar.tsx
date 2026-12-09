const brands = ["The Guardian", "Lifehacker", "business.com", "Forbes", "HuffPost"];

export function TrustBar() {
  return (
    <section className="border-y border-slate-100 bg-white py-10">
      <div className="mx-auto max-w-6xl px-5 text-center sm:px-8">
        <p className="mb-6 text-sm font-medium text-ink-muted">Trusted by great companies</p>
        <div className="flex flex-wrap items-center justify-center gap-x-10 gap-y-4">
          {brands.map((name) => (
            <span
              key={name}
              className="text-lg font-bold tracking-tight text-slate-300 transition hover:text-slate-400 sm:text-xl"
              style={{ fontFamily: name === "Forbes" ? "Georgia, serif" : undefined }}
            >
              {name}
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}
