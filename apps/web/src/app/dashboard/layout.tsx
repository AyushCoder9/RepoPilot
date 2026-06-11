import Link from "next/link";
import type { ReactNode } from "react";

const NAV = [
  ["Overview", "/dashboard"],
  ["Inbox", "/dashboard/inbox"],
  ["Runs", "/dashboard/runs"],
  ["Repos", "/dashboard/repos"],
  ["Analytics", "/dashboard/analytics"],
] as const;

export default function DashboardLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen">
      <aside className="fixed inset-y-0 hidden w-52 flex-col border-r border-hairline bg-surface px-4 py-6 md:flex">
        <Link href="/" className="px-2 font-mono text-sm text-ink">
          repo<span className="text-accent">pilot</span>
        </Link>
        <nav className="mt-8 flex flex-col gap-1">
          {NAV.map(([label, href]) => (
            <Link
              key={href}
              href={href}
              className="rounded-md px-2 py-1.5 text-sm text-ink-dim transition-colors hover:bg-surface-2 hover:text-ink"
            >
              {label}
            </Link>
          ))}
        </nav>
        <p className="mt-auto px-2 font-mono text-[11px] text-ink-faint">
          v0.1 · local
        </p>
      </aside>
      <main className="min-w-0 flex-1 px-6 py-8 md:ml-52 md:px-10">
        {children}
      </main>
    </div>
  );
}
