"use client";
import { useEffect, useState } from "react";
import { api, TERMINAL_STATUSES, type Job } from "@/lib/api";
import { useJobFeed } from "@/lib/ws";
import CTFForm from "./CTFForm";
import RepoAuditForm from "./RepoAuditForm";
import CodeEditForm from "./CodeEditForm";
import JobList from "./JobList";
import LiveFeed from "./LiveFeed";
import ChatPanel from "./ChatPanel";
import ValidatorVault from "./ValidatorVault";

const KIND_MAP = { ctf: "ctf", repo: "repo_audit", "code-edit": "code_edit" } as const;

/**
 * One full, self-contained workspace (form -> job list -> feed -> chat ->
 * vault) for a single job kind, laid out as its own full-width dashboard
 * page. You can launch any number of jobs of this kind — each keeps
 * running independently in the backend (its own asyncio task, its own
 * job id), and the job list here lets you switch which one's live feed /
 * chat / vault you're looking at without affecting the others.
 *
 * IMPORTANT: the parent (dashboard/page.tsx) keeps all three
 * WorkspaceTracks mounted at all times and only toggles visibility with
 * CSS (`hidden`), never conditional rendering. That's deliberate —
 * unmounting on a tab switch would tear down this component's job-list
 * polling, silently pausing that track until you tabbed back. Hidden-but-
 * mounted means all three (and every job within each) keep running, in
 * real time, no matter which tab is active.
 */
export default function WorkspaceTrack({
  kind,
  title,
  accentClass,
  active,
}: {
  kind: "ctf" | "repo" | "code-edit";
  title: string;
  accentClass: string;
  active: boolean;
}) {
  const [token, setToken] = useState<string | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);

  useEffect(() => {
    setToken(localStorage.getItem("ana_token"));
  }, []);

  // Polls the full job list and filters to this track's kind, so every
  // job you've launched here — not just the selected one — keeps its
  // status fresh in the list, even ones running in the background.
  useEffect(() => {
    let stop = false;
    async function poll() {
      try {
        const all = await api.listJobs();
        if (stop) return;
        const mine = all
          .filter((j) => j.kind === KIND_MAP[kind])
          .sort((a, b) => (a.created_at < b.created_at ? 1 : -1));
        setJobs(mine);
      } catch {
        // transient fetch failure — next tick retries
      }
      if (!stop) setTimeout(poll, 2500);
    }
    poll();
    return () => {
      stop = true;
    };
  }, [kind]);

  function handleLaunched(jobId: string) {
    setSelectedJobId(jobId);
  }

  const selectedJob = jobs.find((j) => j.id === selectedJobId) ?? null;
  const feed = useJobFeed(selectedJobId, token);

  return (
    <div className={`${active ? "block" : "hidden"} max-w-[1600px] mx-auto`}>
      <div className={`flex items-center gap-2 pb-3 mb-4 border-b border-border ${accentClass}`}>
        <h2 className="text-lg font-semibold tracking-tight">{title}</h2>
        <span className="text-xs font-mono text-muted ml-auto">
          {jobs.length} job{jobs.length === 1 ? "" : "s"}
          {jobs.filter((j) => !TERMINAL_STATUSES.includes(j.status)).length > 0 &&
            ` · ${jobs.filter((j) => !TERMINAL_STATUSES.includes(j.status)).length} running`}
        </span>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="flex flex-col gap-4">
          <div className="bg-panel border border-border rounded-xl p-4">
            {kind === "ctf" && <CTFForm onLaunched={handleLaunched} />}
            {kind === "repo" && <RepoAuditForm onLaunched={handleLaunched} />}
            {kind === "code-edit" && <CodeEditForm onLaunched={handleLaunched} />}
          </div>

          <div className="bg-panel border border-border rounded-xl p-4">
            <h3 className="text-sm font-medium text-slate-200 mb-2">
              Jobs ({jobs.length})
            </h3>
            <JobList jobs={jobs} selectedJobId={selectedJobId} onSelect={setSelectedJobId} />
          </div>

          <div className="bg-panel border border-border rounded-xl p-4 h-64">
            <ChatPanel jobId={selectedJobId} />
          </div>
        </div>

        <div className="flex flex-col gap-4">
          <div className="bg-panel border border-border rounded-xl p-4 h-80">
            <LiveFeed entries={feed} />
          </div>
          <div className="bg-panel border border-border rounded-xl p-4 min-h-[20rem]">
            <ValidatorVault job={selectedJob} />
          </div>
        </div>
      </div>
    </div>
  );
}
