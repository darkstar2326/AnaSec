"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import WorkspaceTrack from "@/components/WorkspaceTrack";
import TokenBar from "@/components/TokenBar";

type Tab = "ctf" | "repo" | "code-edit";

const TABS: { key: Tab; label: string; dotClass: string }[] = [
  { key: "ctf", label: "CTF Automation", dotClass: "bg-accent" },
  { key: "repo", label: "CVE / Repo Audit", dotClass: "bg-accent2" },
  { key: "code-edit", label: "Code Edit Agent", dotClass: "bg-warn" },
];

export default function DashboardPage() {
  const router = useRouter();
  const [tab, setTab] = useState<Tab>("ctf");

  useEffect(() => {
    if (!localStorage.getItem("ana_token")) router.replace("/login");
  }, [router]);

  async function logout() {
    await api.logout();
    localStorage.removeItem("ana_token");
    router.replace("/login");
  }

  return (
    <div className="min-h-screen bg-bg">
      <header className="border-b border-border px-6 py-3 flex items-center gap-6">
        <div className="flex items-center gap-2 shrink-0">
          <div className="w-7 h-7 rounded-lg bg-accent/10 border border-accent/30 flex items-center justify-center">
            <span className="text-accent font-mono text-sm font-bold">A</span>
          </div>
          <span className="font-semibold text-slate-100">Ana</span>
        </div>

        {/* Tab switcher — all three tracks stay mounted and running
            underneath regardless of which tab is selected; see
            WorkspaceTrack's doc comment for why. */}
        <nav className="flex items-center gap-1 bg-panel2 border border-border rounded-lg p-1">
          {TABS.map((t) => (
            <button
              key={t.key}
              onClick={() => setTab(t.key)}
              className={`flex items-center gap-2 px-3 py-1.5 rounded-md text-sm font-medium transition ${
                tab === t.key
                  ? "bg-panel text-slate-100 shadow-sm"
                  : "text-muted hover:text-slate-200"
              }`}
            >
              <span className={`w-1.5 h-1.5 rounded-full ${t.dotClass}`} />
              {t.label}
            </button>
          ))}
        </nav>

        <TokenBar />

        <button
          onClick={logout}
          className="ml-auto text-xs text-muted hover:text-slate-200 border border-border rounded-md px-3 py-1.5 shrink-0"
        >
          Sign out
        </button>
      </header>

      <main className="px-6 py-6">
        <WorkspaceTrack kind="ctf" title="CTF Automation" accentClass="text-accent" active={tab === "ctf"} />
        <WorkspaceTrack kind="repo" title="CVE / Repo Audit" accentClass="text-accent2" active={tab === "repo"} />
        <WorkspaceTrack kind="code-edit" title="Code Edit Agent" accentClass="text-warn" active={tab === "code-edit"} />
      </main>
    </div>
  );
}
