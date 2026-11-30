"use client";
import { useEffect, useRef, useState } from "react";

export interface FeedEntry {
  channel: "stdout" | "reasoning" | "system";
  text: string;
}

export function useJobFeed(jobId: string | null, token: string | null) {
  const [entries, setEntries] = useState<FeedEntry[]>([]);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!jobId || !token) return;
    setEntries([]);

    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const backendHost =
      process.env.NEXT_PUBLIC_WS_HOST || `${window.location.hostname}:8000`;
    const ws = new WebSocket(`${proto}://${backendHost}/ws/jobs/${jobId}?token=${token}`);
    wsRef.current = ws;

    ws.onmessage = (ev) => {
      try {
        const entry = JSON.parse(ev.data) as FeedEntry;
        setEntries((prev) => [...prev.slice(-999), entry]);
      } catch {
        // ignore malformed frames
      }
    };

    const keepalive = setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) ws.send("ping");
    }, 20000);

    return () => {
      clearInterval(keepalive);
      ws.close();
    };
  }, [jobId, token]);

  return entries;
}
