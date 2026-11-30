"use client";
import ReactMarkdown from "react-markdown";
import type { Job } from "@/lib/api";

function downloadMd(content: string, name: string) {
  const blob = new Blob([content], { type: "text/markdown" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${name}.md`;
  a.click();
  URL.revokeObjectURL(url);
}

export default function ValidatorVault({ job }: { job: Job | null }) {
  if (!job) {
    return (
      <div className="h-full flex items-center justify-center text-muted text-sm italic">
        Validator output will appear here once a job completes.
      </div>
    );
  }

  const statusColor =
    job.status === "done"
      ? "text-accent"
      : job.status === "failed" || job.status === "stopped"
      ? "text-danger"
      : "text-warn";

  return (
    <div className="h-full overflow-y-auto space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium text-slate-200">Validator &amp; Payload Vault</h3>
        <span className={`text-xs font-mono ${statusColor}`}>{job.status}</span>
      </div>

      {job.pr_url && (
        <a
          href={job.pr_url}
          target="_blank"
          rel="noreferrer"
          className="inline-block text-xs bg-accent text-bg rounded-md px-3 py-1.5 font-medium hover:brightness-110"
        >
          Open Pull Request →
        </a>
      )}

      {job.error && (
        <div className="bg-danger/10 border border-danger/30 rounded-md p-3 text-xs text-danger">
          {job.error}
        </div>
      )}

      {job.writeup_md && (
        <div className="bg-panel2 border border-border rounded-lg p-4">
          <div className="flex justify-end mb-2">
            <button
              onClick={() => downloadMd(job.writeup_md || "", job.id)}
              className="text-xs bg-accent text-bg rounded-md px-3 py-1.5 font-medium hover:brightness-110"
            >
              Download Writeup (.md)
            </button>
          </div>
          <article className="prose prose-invert prose-sm max-w-none">
            <ReactMarkdown>{job.writeup_md}</ReactMarkdown>
          </article>
        </div>
      )}

      {job.payloads?.map((p, i) => (
        <div key={i} className="bg-black/50 border border-border rounded-lg overflow-hidden">
          <div className="flex items-center justify-between px-3 py-2 bg-panel2 border-b border-border">
            <span className="text-xs text-slate-300">
              {p.label} <span className="text-muted">({p.language})</span>
            </span>
            <button
              onClick={() => navigator.clipboard.writeText(p.code)}
              className="text-xs bg-accent2 text-bg rounded-md px-3 py-1 font-medium hover:brightness-110"
            >
              Click to Copy Payload
            </button>
          </div>
          <pre className="p-3 text-xs font-mono-feed overflow-x-auto text-slate-200">
            {p.code}
          </pre>
        </div>
      ))}
    </div>
  );
}
