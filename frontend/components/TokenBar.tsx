"use client";
import { useEffect, useState } from "react";
import { api, type Usage } from "@/lib/api";

function formatTokens(n: number): string {
  if (n >= 1_000_000_000) return `${(n / 1_000_000_000).toFixed(n >= 10_000_000_000 ? 0 : 2)}B`;
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
  return String(n);
}

export default function TokenBar() {
  const [usage, setUsage] = useState<Usage | null>(null);

  useEffect(() => {
    let stop = false;
    async function poll() {
      try {
        const u = await api.getUsage();
        if (!stop) setUsage(u);
      } catch {
        // transient — next tick retries
      }
      if (!stop) setTimeout(poll, 10000);
    }
    poll();
    return () => {
      stop = true;
    };
  }, []);

  if (!usage) {
    return <div className="text-xs text-muted font-mono">tokens: —</div>;
  }

  const pct = usage.budget > 0 ? Math.min(100, (usage.used / usage.budget) * 100) : 0;
  const tooltip = [
    usage.freellmapi
      ? `FreeLLMAPI: ${usage.freellmapi.tokens.toLocaleString()} tokens (${
          usage.freellmapi.source === "account_total" ? "account total, this month" : "tracked by Ana"
        })`
      : "FreeLLMAPI: not configured",
    `OmniRoute: ${usage.omniroute.tokens.toLocaleString()} tokens (tracked by Ana since startup)`,
    "Budget is your own target, not a limit either gateway enforces.",
  ].join("\n");

  return (
    <div className="flex items-center gap-2 group relative" title={tooltip}>
      <span className="text-xs font-mono text-muted whitespace-nowrap">
        {formatTokens(usage.used)} / {formatTokens(usage.budget)} tokens
      </span>
      <div className="w-32 h-1.5 bg-panel2 border border-border rounded-full overflow-hidden">
        <div
          className="h-full bg-accent transition-all duration-500"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}
