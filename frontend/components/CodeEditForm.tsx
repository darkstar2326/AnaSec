"use client";
import { useState } from "react";
import { api } from "@/lib/api";

export default function CodeEditForm({ onLaunched }: { onLaunched: (jobId: string) => void }) {
  const [repoUrl, setRepoUrl] = useState("");
  const [baseBranch, setBaseBranch] = useState("main");
  const [task, setTask] = useState("");
  const [ownerConfirmed, setOwnerConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);

  async function launch() {
    setBusy(true);
    try {
      const { job_id } = await api.submitCodeEdit(repoUrl, baseBranch, task, ownerConfirmed);
      onLaunched(job_id);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-3 gap-3">
        <div className="col-span-2">
          <label className="text-xs text-muted">GitHub Repository URL</label>
          <input
            placeholder="https://github.com/you/your-project"
            className="w-full bg-panel2 border border-border rounded-md px-3 py-2 text-sm mt-1 font-mono-feed"
            value={repoUrl}
            onChange={(e) => setRepoUrl(e.target.value)}
          />
        </div>
        <div>
          <label className="text-xs text-muted">Base Branch</label>
          <input
            className="w-full bg-panel2 border border-border rounded-md px-3 py-2 text-sm mt-1 font-mono-feed"
            value={baseBranch}
            onChange={(e) => setBaseBranch(e.target.value)}
          />
        </div>
      </div>
      <div>
        <label className="text-xs text-muted">What should Ana change?</label>
        <textarea
          rows={4}
          placeholder="e.g. Fix the off-by-one in src/parser.py's tokenizer loop and add a regression test."
          className="w-full bg-panel2 border border-border rounded-md px-3 py-2 text-sm mt-1"
          value={task}
          onChange={(e) => setTask(e.target.value)}
        />
      </div>
      <div className="flex items-start gap-2">
        <input
          id="owner-edit"
          type="checkbox"
          checked={ownerConfirmed}
          onChange={(e) => setOwnerConfirmed(e.target.checked)}
          className="mt-0.5"
        />
        <label htmlFor="owner-edit" className="text-xs text-muted">
          I own this repository, or I am otherwise authorized to push branches/PRs to it.
        </label>
      </div>
      <p className="text-xs text-muted italic">
        Ana never pushes to {baseBranch || "the base branch"} directly — it opens a pull
        request on a new branch for you to review and merge.
      </p>
      <button
        onClick={launch}
        disabled={busy || !repoUrl || !task || !ownerConfirmed}
        className="w-full bg-warn text-bg font-medium text-sm rounded-md py-2.5 hover:brightness-110 transition disabled:opacity-40"
      >
        {busy ? "Starting..." : "Launch Code Edit Agent"}
      </button>
    </div>
  );
}
