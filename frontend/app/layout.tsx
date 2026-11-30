import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Ana — AI Hacking & Audit Workspace",
  description: "Collaborative AI hacking, repository auditing, and CTF orchestration workspace.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className="bg-bg text-slate-200 min-h-screen antialiased">{children}</body>
    </html>
  );
}
