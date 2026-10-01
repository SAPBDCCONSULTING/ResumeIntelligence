"use client";

import { useEffect, useRef, useState } from "react";
import {
  addCandidateToShortlist,
  createShortlist,
  getShortlists,
  type ShortlistSummary,
} from "@/lib/api";

export default function ShortlistMenu({
  candidateIds,
  label = "Add to shortlist",
  buttonClassName = "",
}: {
  candidateIds: string[];
  label?: string;
  buttonClassName?: string;
}) {
  const [open, setOpen] = useState(false);
  const [lists, setLists] = useState<ShortlistSummary[]>([]);
  const [newName, setNewName] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function onClick(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  useEffect(() => {
    if (open) getShortlists().then(setLists).catch(() => setLists([]));
  }, [open]);

  function flash() {
    setDone(true);
    setTimeout(() => setDone(false), 2000);
  }

  async function add(id: string) {
    setBusy(true);
    for (const cid of candidateIds) await addCandidateToShortlist(id, cid);
    setBusy(false);
    setOpen(false);
    flash();
  }

  async function createNew() {
    if (!newName.trim()) return;
    setBusy(true);
    await createShortlist(newName.trim(), candidateIds);
    setNewName("");
    setBusy(false);
    setOpen(false);
    flash();
  }

  return (
    <div className="relative" ref={ref}>
      <button
        onClick={() => setOpen((v) => !v)}
        className={`rounded-lg border px-3 py-1.5 text-sm ${
          done ? "border-green-300 bg-green-50 text-green-700" : "text-slate-600 hover:bg-slate-50"
        } ${buttonClassName}`}
      >
        {done ? "Added ✓" : label}
      </button>

      {open && (
        <div className="absolute right-0 z-20 mt-1 w-64 rounded-lg border bg-white p-2 shadow-lg">
          <p className="px-2 py-1 text-xs font-medium text-slate-400">Add to shortlist</p>
          {lists.length === 0 && (
            <p className="px-2 py-1 text-xs text-slate-400">No shortlists yet</p>
          )}
          {lists.map((l) => (
            <button
              key={l.id}
              onClick={() => add(l.id)}
              disabled={busy}
              className="block w-full rounded px-2 py-1.5 text-left text-sm text-slate-700 hover:bg-slate-100 disabled:opacity-50"
            >
              {l.name} <span className="text-xs text-slate-400">({l.count})</span>
            </button>
          ))}
          <div className="mt-2 border-t pt-2">
            <input
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="New shortlist name…"
              className="w-full rounded border px-2 py-1 text-sm"
            />
            <button
              onClick={createNew}
              disabled={busy || !newName.trim()}
              className="mt-1 w-full rounded bg-slate-900 px-2 py-1.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              Create & add
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
