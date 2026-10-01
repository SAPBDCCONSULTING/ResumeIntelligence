"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { MessageSquare, Plus, Send } from "lucide-react";
import { sendChat, type SearchResultItem } from "@/lib/api";
import { Spinner } from "@/components/ui/spinner";

type Msg = {
  role: "user" | "assistant";
  text?: string;
  candidates?: SearchResultItem[];
  action?: string | null;
  detail?: string | null;
};

const SUGGESTIONS = [
  "Which candidates know US Healthcare billing?",
  "Show React developers in Delhi NCR",
  "Who has less than 30 days notice?",
];

function CandidateMini({ c }: { c: SearchResultItem }) {
  return (
    <div className="mt-2 rounded-lg border border-slate-200 p-3">
      <div className="flex items-center justify-between">
        <Link href={`/candidates/${c.candidate_id}`} className="font-medium hover:underline">
          {c.name ?? "Unknown"}
        </Link>
        <span className="text-sm font-semibold text-slate-500">{Math.round(c.match_score)}%</span>
      </div>
      <div className="text-xs text-slate-500">
        {c.location ?? "—"} · {c.total_experience_years != null ? `${c.total_experience_years}y` : "?"}
        {c.notice_period_days != null ? ` · notice ${c.notice_period_days}d` : ""}
      </div>
      <ul className="mt-1 space-y-0.5 text-xs text-slate-600">
        {c.why.map((w, i) => (
          <li key={i}>• {w}</li>
        ))}
      </ul>
    </div>
  );
}

export default function ChatPage() {
  const sessionId = useRef(`sess-${Date.now()}`);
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
        { role: "assistant", text: res.reply, candidates: res.candidates, action: res.action, detail: res.detail },
      ]);
    } catch {
      setError("Chat failed");
    } finally {
      setBusy(false);
    }
  }

  function newChat() {
    sessionId.current = `sess-${Date.now()}`;
    setMessages([]);
    setError("");
  }

  return (
    <div className="flex h-[calc(100vh-8rem)] flex-col">
      <div className="mb-3 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold">Chat with resumes</h1>
          <p className="text-xs text-slate-500">Ask questions in plain English.</p>
        </div>
        <button onClick={newChat} className="flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-900">
          <Plus className="h-4 w-4" /> New chat
        </button>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto rounded-xl border border-slate-200 bg-white p-4">
        {messages.length === 0 && (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <MessageSquare className="h-8 w-8 text-slate-300" />
            <p className="mt-2 text-sm text-slate-500">Ask about your candidates:</p>
            <div className="mt-3 flex flex-col gap-2">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => send(s)}
                  className="rounded-full border border-slate-200 px-4 py-1.5 text-sm text-slate-600 hover:bg-slate-50"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m, i) =>
          m.role === "user" ? (
            <div key={i} className="ml-auto max-w-[70%] rounded-lg bg-slate-900 px-3 py-2 text-sm text-white">
              {m.text}
            </div>
          ) : (
            <div key={i} className="max-w-[85%]">
              {m.text && <div className="whitespace-pre-line text-sm text-slate-700">{m.text}</div>}
              {m.action === "shortlisted" && (
                <div className="mt-1 text-sm font-medium text-green-600">{m.detail}</div>
              )}
              {m.candidates?.map((c) => (
                <CandidateMini key={c.candidate_id} c={c} />
              ))}
            </div>
          )
        )}

        {busy && (
          <div className="flex items-center gap-2 text-sm text-slate-400">
            <Spinner className="h-4 w-4" /> Thinking…
          </div>
        )}
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      <div className="mt-3 flex gap-2">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
          placeholder="Ask about your candidates…"
          className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-slate-900"
        />
        <button
          onClick={() => send()}
          disabled={busy || !input.trim()}
          className="flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
        >
          <Send className="h-4 w-4" /> Send
        </button>
      </div>
    </div>
  );
}

