"use client";
import { useState } from "react";
import { api } from "@/lib/api";

const CATEGORIES = ["pwn", "crypto", "web", "forensics", "hardware", "osint"];

export default function CTFForm({ onLaunched }: { onLaunched: (jobId: string) => void }) {
  const [name, setName] = useState("");
  const [category, setCategory] = useState("web");
  const [points, setPoints] = useState(0);
  const [type, setType] = useState("jeopardy");
  const [remoteTarget, setRemoteTarget] = useState("");
  const [fileUrls, setFileUrls] = useState("");
  const [description, setDescription] = useState("");
  const [retired, setRetired] = useState(true);
  const [busy, setBusy] = useState(false);

  async function launch() {
    setBusy(true);
    try {
      const { job_id } = await api.submitCTF({
        name,
        category,
        points,
        type,
        remote_target: remoteTarget || null,
        file_urls: fileUrls.split(",").map((s) => s.trim()).filter(Boolean),
        description_md: description,
        retired,
      });
      onLaunched(job_id);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="text-xs text-muted">Challenge Name</label>
          <input
            className="w-full bg-panel2 border border-border rounded-md px-3 py-2 text-sm mt-1"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </div>
        <div>
          <label className="text-xs text-muted">Category</label>
          <select
            className="w-full bg-panel2 border border-border rounded-md px-3 py-2 text-sm mt-1"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
          >
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-3">
        <div>
          <label className="text-xs text-muted">Points</label>
          <input
            type="number"
            className="w-full bg-panel2 border border-border rounded-md px-3 py-2 text-sm mt-1"
            value={points}
            onChange={(e) => setPoints(Number(e.target.value))}
          />
        </div>
        <div>
          <label className="text-xs text-muted">Type</label>
          <select
            className="w-full bg-panel2 border border-border rounded-md px-3 py-2 text-sm mt-1"
            value={type}
            onChange={(e) => setType(e.target.value)}
          >
            <option value="jeopardy">Jeopardy</option>
            <option value="attack-defense">Attack-Defense</option>
          </select>
        </div>
        <div className="flex items-center gap-2 pt-6">
          <input
            id="retired"
            type="checkbox"
            checked={retired}
            onChange={(e) => setRetired(e.target.checked)}
          />
          <label htmlFor="retired" className="text-xs text-muted">
            Retired / practice target
          </label>
        </div>
      </div>

      <div>
        <label className="text-xs text-muted">Remote Target String</label>
        <input
          placeholder="nc chall.example.org 1337"
          className="w-full bg-panel2 border border-border rounded-md px-3 py-2 text-sm mt-1 font-mono-feed"
          value={remoteTarget}
          onChange={(e) => setRemoteTarget(e.target.value)}
        />
      </div>

      <div>
        <label className="text-xs text-muted">File URLs (comma-separated)</label>
        <input
          className="w-full bg-panel2 border border-border rounded-md px-3 py-2 text-sm mt-1"
          value={fileUrls}
          onChange={(e) => setFileUrls(e.target.value)}
        />
      </div>

      <div>
        <label className="text-xs text-muted">Challenge Description (Markdown)</label>
        <textarea
          rows={5}
          className="w-full bg-panel2 border border-border rounded-md px-3 py-2 text-sm mt-1 font-mono-feed"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
      </div>

      <button
        onClick={launch}
        disabled={busy || !name}
        className="w-full bg-accent text-bg font-medium text-sm rounded-md py-2.5 hover:brightness-110 transition disabled:opacity-40"
      >
        {busy ? "Launching..." : "Launch Agent Solve"}
      </button>
    </div>
  );
}
