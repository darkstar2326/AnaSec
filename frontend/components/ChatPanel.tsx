"use client";
import { useState } from "react";
import { api } from "@/lib/api";

interface Msg {
  role: "user" | "assistant";
  content: string;
}

export default function ChatPanel({ jobId }: { jobId: string | null }) {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);

  async function send() {
    if (!jobId || !input.trim()) return;
    const text = input;
    setInput("");
    setMessages((m) => [...m, { role: "user", content: text }]);
    setBusy(true);
    try {
      const { reply } = await api.chat(jobId, text);
      setMessages((m) => [...m, { role: "assistant", content: reply }]);
    } catch {
      setMessages((m) => [...m, { role: "assistant", content: "[error contacting Ana]" }]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col h-full">
      <h3 className="text-sm font-medium text-slate-200 mb-2">Agent Consultation</h3>
      <div className="flex-1 overflow-y-auto space-y-2 mb-2">
        {messages.length === 0 && (
          <p className="text-muted text-xs italic">
            Ask about the active process, drop a hint, or redirect focus.
          </p>
        )}
        {messages.map((m, i) => (
          <div
            key={i}
            className={`text-xs rounded-md px-3 py-2 ${
              m.role === "user"
                ? "bg-panel2 text-slate-200 ml-6"
                : "bg-accent/10 text-accent border border-accent/20 mr-6"
            }`}
          >
            {m.content}
          </div>
        ))}
      </div>
      <div className="flex gap-2">
        <input
          className="flex-1 bg-panel2 border border-border rounded-md px-3 py-2 text-xs"
          placeholder={jobId ? "Talk to the agents..." : "Launch a job first"}
          value={input}
          disabled={!jobId}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
        />
        <button
          onClick={send}
          disabled={!jobId || busy}
          className="bg-accent2 text-bg text-xs font-medium rounded-md px-4 disabled:opacity-40"
        >
          Send
        </button>
      </div>
    </div>
  );
}
