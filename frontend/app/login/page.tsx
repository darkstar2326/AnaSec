"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";

export default function LoginPage() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const router = useRouter();

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const { token } = await api.login(username, password);
      localStorage.setItem("ana_token", token);
      router.push("/dashboard");
    } catch {
      setError("Invalid credentials.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-bg">
      <div className="w-full max-w-sm">
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-accent/10 border border-accent/30 mb-4">
            <span className="text-accent font-mono text-xl font-bold">A</span>
          </div>
          <h1 className="text-2xl font-semibold text-slate-100 tracking-tight">Ana</h1>
          <p className="text-muted text-sm mt-1">AI Hacking &amp; Audit Workspace</p>
        </div>

        <form
          onSubmit={onSubmit}
          className="bg-panel border border-border rounded-xl p-6 shadow-2xl shadow-black/40"
        >
          <label className="block text-xs text-muted mb-1.5">Username</label>
          <input
            className="w-full bg-panel2 border border-border rounded-md px-3 py-2 mb-4 text-sm text-slate-100 outline-none focus:border-accent/60 transition"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoFocus
          />
          <label className="block text-xs text-muted mb-1.5">Password</label>
          <input
            type="password"
            className="w-full bg-panel2 border border-border rounded-md px-3 py-2 mb-4 text-sm text-slate-100 outline-none focus:border-accent/60 transition"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {error && <p className="text-danger text-xs mb-3">{error}</p>}
          <button
            type="submit"
            disabled={loading}
            className="w-full bg-accent text-bg font-medium text-sm rounded-md py-2.5 hover:brightness-110 transition disabled:opacity-50"
          >
            {loading ? "Signing in..." : "Sign In"}
          </button>
        </form>
        <p className="text-center text-muted text-xs mt-6">
          Single-operator instance · session-based auth
        </p>
      </div>
    </div>
  );
}
