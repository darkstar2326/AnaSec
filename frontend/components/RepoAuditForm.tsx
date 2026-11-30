"use client";
import { useState } from "react";
import { api } from "@/lib/api";

export default function RepoAuditForm({ onLaunched }: { onLaunched: (jobId: string) => void }) {
  const [repoUrl, setRepoUrl] = useState("");
  const [notes, setNotes] = useState("");
  const [discloseResponsibly, setDiscloseResponsibly] = useState(true);
  const [busy, setBusy] = useState(false);

  async function launch() {
    setBusy(true);
    try {
      const { job_id } = await api.submitRepo(repoUrl, notes, discloseResponsibly);
      onLaunched(job_id);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3">
      <div>
        <label className="text-xs text-muted">Public GitHub Repository URL</label>
        <input
          placeholder="https://github.com/some-small-project/their-repo"
          className="w-full bg-panel2 border border-border rounded-md px-3 py-2 text-sm mt-1 font-mono-feed"
          value={repoUrl}
          onChange={(e) => setRepoUrl(e.target.value)}
        />
      </div>
      <div>
        <label className="text-xs text-muted">Notes (optional)</label>
        <textarea
          rows={3}
          className="w-full bg-panel2 border border-border rounded-md px-3 py-2 text-sm mt-1"
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
        />
      </div>
      <p className="text-xs text-muted italic">
        This runs static analysis (Semgrep/Bandit) against the repo&apos;s published source —
        it never touches the maintainer&apos;s live infrastructure, so you don&apos;t need to
        own the repo. It does matter what you do with a real finding.
      </p>
      <div className="flex items-start gap-2">
        <input
          id="disclose"
          type="checkbox"
          checked={discloseResponsibly}
          onChange={(e) => setDiscloseResponsibly(e.target.checked)}
          className="mt-0.5"
        />
        <label htmlFor="disclose" className="text-xs text-muted">
          I&apos;ll report any real vulnerability to the maintainers (responsible disclosure),
          not publish or exploit it.
        </label>
      </div>
      <button
        onClick={launch}
        disabled={busy || !repoUrl || !discloseResponsibly}
        className="w-full bg-accent2 text-bg font-medium text-sm rounded-md py-2.5 hover:brightness-110 transition disabled:opacity-40"
      >
        {busy ? "Starting..." : "Audit Repository"}
      </button>
    </div>
  );
}
