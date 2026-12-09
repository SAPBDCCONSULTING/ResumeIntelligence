"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { MessageSquare, Plus, Send, Sparkles, X } from "lucide-react";
import { sendChat, type SearchResultItem } from "@/lib/api";
import { PersonTypeBadge, UtilizationBadge } from "@/components/UtilizationBadge";
import { Spinner } from "@/components/ui/spinner";

type Msg = {
  role: "user" | "assistant";
  text?: string;
  candidates?: SearchResultItem[];
  action?: string | null;
  detail?: string | null;
};

const SUGGESTIONS = [
  "Who is on bench and knows Python?",
  "Who is rolling off within 30 days?",
  "Show open roles and internal skills gaps",
  "React developers in Delhi NCR with <30 days notice",
];

function CopilotCard({ c }: { c: SearchResultItem }) {
  const isEmp = c.person_type === "employee";
  const href = isEmp ? `/people/${c.candidate_id}` : `/candidates/${c.candidate_id}`;
  return (
    <div className="mt-2 rounded-lg border border-slate-200 bg-slate-50/70 p-2.5">
      <div className="flex flex-wrap items-center justify-between gap-1.5">
        <div className="flex flex-wrap items-center gap-1.5">
          <Link href={href} className="text-sm font-medium text-slate-900 hover:underline">
            {c.name ?? "Unknown"}
          </Link>
          <PersonTypeBadge personType={c.person_type} />
          {isEmp && <UtilizationBadge state={c.utilization_state} pct={c.utilization_pct} />}
        </div>
        <span className="text-xs font-semibold text-slate-500">{Math.round(c.match_score)}%</span>
      </div>
      <div className="mt-0.5 text-xs text-slate-500">
        {c.location ?? "—"} · {c.total_experience_years != null ? `${c.total_experience_years}y` : "?"}
        {isEmp
          ? c.available_from
            ? ` · free ${c.available_from}`
            : " · availability not set"
          : c.notice_period_days != null
          ? ` · notice ${c.notice_period_days}d`
          : ""}
      </div>
    </div>
  );
}

export default function AskCopilot() {
  const [open, setOpen] = useState(false);
  const sessionId = useRef(`copilot-${Date.now()}`);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function send(text?: string) {
    const t = (text ?? input).trim();
    if (!t) return;
    setInput("");
    setBusy(true);
    setError("");
    setMessages((prev) => [...prev, { role: "user", text: t }]);
    try {
      const res = await sendChat(sessionId.current, t);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.reply,
          candidates: res.candidates,
          action: res.action,
          detail: res.detail,
        },
      ]);
    } catch {
      setError("Copilot request failed");
    } finally {
      setBusy(false);
    }
  }

  function resetChat() {
    sessionId.current = `copilot-${Date.now()}`;
    setMessages([]);
    setError("");
  }

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        aria-label="Ask HR Copilot"
        className="fixed bottom-5 right-5 z-30 flex items-center gap-2 rounded-full bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-cta transition hover:bg-brand-700"
      >
        <Sparkles className="h-4 w-4" />
        Ask
      </button>

      {open && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div className="absolute inset-0 bg-brand-900/25" onClick={() => setOpen(false)} />
          <aside className="relative z-10 flex h-full w-full max-w-md flex-col border-l border-slate-100 bg-white shadow-float">
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <div className="flex items-center gap-2">
                <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-600 text-white">
                  <Sparkles className="h-3.5 w-3.5" />
                </div>
                <div>
                  <div className="text-sm font-semibold">Talent Copilot</div>
                  <div className="text-[11px] text-slate-400">
                    Grounded answers over employees, utilization &amp; candidates
                  </div>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={resetChat}
                  title="New chat"
                  className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                >
                  <Plus className="h-4 w-4" />
                </button>
                <button
                  onClick={() => setOpen(false)}
                  aria-label="Close Copilot"
                  className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>

            <div className="flex-1 space-y-3 overflow-y-auto p-4">
              {messages.length === 0 && (
                <div className="flex h-full flex-col items-center justify-center text-center">
                  <MessageSquare className="h-7 w-7 text-slate-300" />
                  <p className="mt-2 text-sm text-slate-500">Ask about bench, skills, roles, or hiring:</p>
                  <div className="mt-3 flex flex-col gap-2">
                    {SUGGESTIONS.map((s) => (
                      <button
                        key={s}
                        onClick={() => send(s)}
                        className="rounded-full border border-slate-200 px-3 py-1.5 text-xs text-slate-600 hover:bg-slate-50"
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {messages.map((m, i) =>
                m.role === "user" ? (
                  <div
                    key={i}
                    className="ml-auto max-w-[80%] rounded-xl bg-brand-600 px-3 py-2 text-sm text-white"
                  >
                    {m.text}
                  </div>
                ) : (
                  <div key={i} className="max-w-[95%]">
                    {m.text && (
                      <div className="whitespace-pre-line text-sm text-slate-700">{m.text}</div>
                    )}
                    {m.action === "shortlisted" && (
                      <div className="mt-1 text-xs font-medium text-green-600">{m.detail}</div>
                    )}
                    {m.candidates?.slice(0, 5).map((c) => (
                      <CopilotCard key={c.candidate_id} c={c} />
                    ))}
                  </div>
                )
              )}

              {busy && (
                <div className="flex items-center gap-2 text-xs text-slate-400">
                  <Spinner className="h-3.5 w-3.5" /> Checking talent records…
                </div>
              )}
            </div>

            {error && <p className="px-4 pb-1 text-xs text-red-600">{error}</p>}

            <div className="flex gap-2 border-t border-slate-200 p-3">
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && send()}
                placeholder="Ask about bench, skills, roles…"
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-brand-300 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
              />
              <button
                onClick={() => send()}
                disabled={busy || !input.trim()}
                className="flex items-center gap-1 rounded-xl bg-brand-600 px-3 py-2 text-sm font-semibold text-white shadow-cta hover:bg-brand-700 disabled:opacity-50"
              >
                <Send className="h-4 w-4" />
              </button>
            </div>
          </aside>
        </div>
      )}
    </>
  );
}
