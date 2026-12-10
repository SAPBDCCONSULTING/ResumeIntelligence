const logos = [
  {
    name: "The Guardian",
    node: (
      <span className="font-serif text-[17px] font-bold tracking-tight sm:text-[19px]">
        The Guardian
      </span>
    ),
  },
  {
    name: "Lifehacker",
    node: (
      <span className="flex items-center gap-1.5 text-[16px] font-black lowercase tracking-tighter sm:text-[18px]">
        <span className="flex h-5 w-5 items-center justify-center rounded-sm bg-current text-[10px] font-black text-white">
          L
        </span>
        lifehacker
      </span>
    ),
  },
  {
    name: "business.com",
    node: (
      <span className="text-[15px] font-semibold tracking-tight sm:text-[17px]">
        business<span className="font-normal opacity-70">.com</span>
      </span>
    ),
  },
  {
    name: "Forbes",
    node: (
      <span className="font-serif text-[18px] font-bold uppercase tracking-[0.14em] sm:text-[20px]">
        Forbes
      </span>
    ),
  },
  {
    name: "HuffPost",
    node: (
      <span className="font-serif text-[17px] font-bold italic tracking-tight sm:text-[19px]">
        HuffPost
      </span>
    ),
  },
];

export function TrustBar() {
  return (
    <section className="border-y border-slate-100 bg-white py-12">
      <div className="mx-auto max-w-6xl px-5 text-center sm:px-8">
        <p className="mb-8 text-sm font-medium text-ink-muted">Trusted by great companies</p>
        <div className="flex flex-wrap items-center justify-center gap-x-10 gap-y-6 sm:gap-x-14">
          {logos.map(({ name, node }) => (
            <div
              key={name}
              title={name}
              className="text-slate-400 transition hover:text-slate-600"
              aria-label={name}
            >
              {node}
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
