"use client";
import { useEffect, useRef, useState } from "react";
import type { FeedEntry } from "@/lib/ws";

const CHANNEL_STYLE: Record<string, string> = {
  stdout: "text-slate-300",
  system: "text-accent2",
  reasoning: "text-warn",
};

export default function LiveFeed({ entries }: { entries: FeedEntry[] }) {
  const [showReasoning, setShowReasoning] = useState(true);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [entries, showReasoning]);

  const visible = entries.filter((e) => showReasoning || e.channel !== "reasoning");

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between mb-2">
        <h3 className="text-sm font-medium text-slate-200">Live Execution &amp; Token Feed</h3>
        <button
          onClick={() => setShowReasoning((v) => !v)}
          className={`text-xs px-2 py-1 rounded-md border ${
            showReasoning
              ? "border-warn/40 text-warn bg-warn/10"
              : "border-border text-muted"
          }`}
        >
          {showReasoning ? "Hide" : "Show"} Think-Tank Reasoning
        </button>
      </div>
      <div className="flex-1 overflow-y-auto bg-black/40 border border-border rounded-lg p-3 font-mono-feed">
        {visible.length === 0 && (
          <p className="text-muted italic">Waiting for a job to launch...</p>
        )}
        {visible.map((e, i) => (
          <div key={i} className={`whitespace-pre-wrap ${CHANNEL_STYLE[e.channel] ?? ""}`}>
            {e.channel === "reasoning" ? "[think-tank] " : ""}
            {e.text}
          </div>
        ))}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
