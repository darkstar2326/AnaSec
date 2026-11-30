"use client";
import { useState } from "react";
import { api, TERMINAL_STATUSES, type Job } from "@/lib/api";

const STATUS_STYLE: Record<string, string> = {
  queued: "text-muted",
  running_worker: "text-accent2",
  thinking: "text-warn",
  validating: "text-warn",
  applying: "text-warn",
  done: "text-accent",
  failed: "text-danger",
  stopped: "text-muted",
};

function jobLabel(job: Job): string {
  const input = job.input as Record<string, any>;
  if (job.kind === "ctf") return input?.meta?.name || "Untitled challenge";
  if (job.kind === "repo_audit" || job.kind === "code_edit") {
    const url: string = input?.repo_url || "";
    return url.replace(/^https?:\/\/(www\.)?github\.com\//, "");
  }
  return job.id.slice(0, 8);
}

export default function JobList({
  jobs,
  selectedJobId,
  onSelect,
}: {
  jobs: Job[];
  selectedJobId: string | null;
  onSelect: (jobId: string) => void;
}) {
  const [stopping, setStopping] = useState<Set<string>>(new Set());

  async function handleStop(e: React.MouseEvent, jobId: string) {
    e.stopPropagation();
    setStopping((prev) => new Set(prev).add(jobId));
    try {
      await api.stopJob(jobId);
      // The track's own 2.5s poll picks up the resulting "stopped" status;
      // `stopping` here is just local, optimistic feedback in the meantime.
    } catch {
      // swallow — if it already finished, there's nothing to stop
    } finally {
      setStopping((prev) => {
        const next = new Set(prev);
        next.delete(jobId);
        return next;
      });
    }
  }

  if (jobs.length === 0) {
    return (
      <p className="text-xs text-muted italic px-1">
        No jobs yet — submit the form above to launch one. You can launch more while
        this one is still running.
      </p>
    );
  }

  return (
    <div className="flex flex-col gap-1 max-h-48 overflow-y-auto">
      {jobs.map((job) => {
        const isRunning = !TERMINAL_STATUSES.includes(job.status);
        const isStopping = stopping.has(job.id);
        return (
          <button
            key={job.id}
            onClick={() => onSelect(job.id)}
            className={`flex items-center gap-2 text-left px-2.5 py-1.5 rounded-md text-xs border transition ${
              job.id === selectedJobId
                ? "bg-panel2 border-border text-slate-100"
                : "border-transparent text-muted hover:bg-panel2/60 hover:text-slate-200"
            }`}
          >
            <span className="truncate flex-1">{jobLabel(job)}</span>
            <span className={`font-mono shrink-0 ${STATUS_STYLE[job.status] ?? "text-muted"}`}>
              {isStopping ? "stopping..." : job.status}
            </span>
            {isRunning && (
              <span
                role="button"
                onClick={(e) => handleStop(e, job.id)}
                title="Stop this job"
                className={`shrink-0 text-danger/80 hover:text-danger font-mono px-1.5 py-0.5 rounded border border-danger/30 hover:border-danger/60 transition ${
                  isStopping ? "opacity-40 pointer-events-none" : ""
                }`}
              >
                ✕
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
