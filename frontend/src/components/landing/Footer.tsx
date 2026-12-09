import Link from "next/link";
import { Logo } from "./Logo";

const getStarted = [
  { label: "Talent overview", href: "/login" },
  { label: "How it works", href: "#pricing" },
  { label: "Features", href: "#features" },
  { label: "Login", href: "/login" },
];

const about = [
  { label: "Company", href: "#about" },
  { label: "Careers", href: "#about" },
  { label: "Blog", href: "#about" },
  { label: "Contact", href: "#about" },
];

export function Footer() {
  return (
    <footer className="bg-surface-dark text-white">
      <div className="mx-auto grid max-w-6xl gap-10 px-5 py-14 sm:px-8 md:grid-cols-[1.4fr_1fr_1fr]">
        <div>
          <Logo light />
          <p className="mt-4 max-w-sm text-sm leading-relaxed text-slate-400">
            Workforce utilization, open-role coverage, and hiring pipeline — one talent platform for
            recruiters and staffing leads.
          </p>
          <div className="mt-6 flex gap-3">
            {["X", "YT", "f", "in"].map((label) => (
              <span
                key={label}
                className="flex h-9 w-9 items-center justify-center rounded-full border border-white/15 text-xs font-semibold text-slate-300"
                aria-hidden
              >
                {label}
              </span>
            ))}
          </div>
        </div>

        <div>
          <h4 className="text-sm font-bold">Get started</h4>
          <ul className="mt-4 space-y-2.5">
            {getStarted.map((item) => (
              <li key={item.label}>
                <Link href={item.href} className="text-sm text-slate-400 transition hover:text-white">
                  {item.label}
                </Link>
              </li>
            ))}
          </ul>
        </div>

        <div>
          <h4 className="text-sm font-bold">About us</h4>
          <ul className="mt-4 space-y-2.5">
            {about.map((item) => (
              <li key={item.label}>
                <a href={item.href} className="text-sm text-slate-400 transition hover:text-white">
                  {item.label}
                </a>
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="border-t border-white/10">
        <p className="mx-auto max-w-6xl px-5 py-5 text-xs text-slate-500 sm:px-8">
          © {new Date().getFullYear()} Copyright Talent Intelligence. All rights reserved.
        </p>
      </div>
    </footer>
  );
}
