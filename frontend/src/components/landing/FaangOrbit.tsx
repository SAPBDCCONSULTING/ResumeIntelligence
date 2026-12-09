function BrandMark({
  label,
  bg,
  children,
  className = "",
}: {
  label: string;
  bg: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`flex h-10 w-10 items-center justify-center rounded-full text-white shadow-card ${bg} ${className}`}
      aria-label={label}
      title={label}
    >
      {children}
    </div>
  );
}

export function FaangOrbit({ className = "" }: { className?: string }) {
  return (
    <div className={`relative h-44 w-44 ${className}`} aria-hidden>
      <div className="absolute inset-6 rounded-full border border-dashed border-brand-200/80" />
      <div className="absolute inset-0 animate-[spin_28s_linear_infinite]">
        <BrandMark label="Meta" bg="bg-[#1877F2]" className="absolute left-1/2 top-0 -translate-x-1/2">
          <span className="text-sm font-bold">f</span>
        </BrandMark>
        <BrandMark label="Apple" bg="bg-slate-900" className="absolute right-2 top-1/2 -translate-y-1/2">
          <svg viewBox="0 0 24 24" className="h-4 w-4 fill-current">
            <path d="M16.4 12.7c0-2.1 1.7-3.1 1.8-3.2-1-1.4-2.5-1.6-3-1.6-1.3-.1-2.5.8-3.1.8-.7 0-1.7-.7-2.8-.7-1.4 0-2.8.9-3.5 2.2-1.5 2.6-.4 6.4 1.1 8.5.7 1 1.6 2.2 2.7 2.1 1.1 0 1.5-.7 2.8-.7 1.3 0 1.6.7 2.8.7 1.2 0 1.9-1 2.6-2 .8-1.2 1.1-2.3 1.1-2.4-.1 0-2.2-.8-2.2-3.7zM14.3 6.3c.6-.7 1-1.7.9-2.7-0.9.0-1.9.6-2.5 1.3-.6.6-1.1 1.6-1 2.6 1 .1 1.9-.5 2.6-1.2z" />
          </svg>
        </BrandMark>
        <BrandMark label="Amazon" bg="bg-[#FF9900]" className="absolute bottom-0 left-1/2 -translate-x-1/2">
          <span className="text-xs font-black">a</span>
        </BrandMark>
        <BrandMark label="Netflix" bg="bg-[#E50914]" className="absolute left-2 top-1/2 -translate-y-1/2">
          <span className="text-sm font-black">N</span>
        </BrandMark>
        <BrandMark
          label="Google"
          bg="border border-slate-200 bg-white"
          className="absolute left-[18%] top-[18%]"
        >
          <span className="text-sm font-bold text-[#4285F4]">G</span>
        </BrandMark>
      </div>
    </div>
  );
}
