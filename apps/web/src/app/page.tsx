import Link from "next/link";

const PIPELINE = [
  ["webhook", "issue opened"],
  ["sanitize", "injection screen"],
  ["retrieve", "hybrid RAG"],
  ["classify", "type + severity"],
  ["duplicates", "evidence-cited"],
  ["actions", "approval queue"],
] as const;

export default function Landing() {
  return (
    <main className="mx-auto max-w-5xl px-6">
      <header className="flex items-center justify-between py-8">
        <span className="font-mono text-sm tracking-tight text-ink">
          repo<span className="text-accent">pilot</span>
        </span>
        <nav className="flex items-center gap-6 text-sm text-ink-dim">
          <a
            href="https://github.com/AyushCoder9"
            className="transition-colors hover:text-ink"
          >
            GitHub
          </a>
          <Link
            href="/dashboard"
            className="rounded-md border border-hairline bg-surface px-3 py-1.5 text-ink transition-colors hover:border-accent/50"
          >
            Dashboard
          </Link>
        </nav>
      </header>

      <section className="py-24">
        <p className="font-mono text-xs uppercase tracking-[0.25em] text-accent">
          autonomous triage engineer
        </p>
        <h1 className="mt-4 max-w-2xl text-5xl font-semibold leading-[1.05] tracking-tight">
          Your issue tracker, triaged before you open it.
        </h1>
        <p className="mt-6 max-w-xl text-lg leading-relaxed text-ink-dim">
          RepoPilot classifies every new issue, scores severity, finds
          duplicates with cited evidence, asks for missing repro info, and
          suggests owners — then waits for your approval. You stay in control;
          it does the reading.
        </p>
        <div className="mt-10 flex items-center gap-4">
          <Link
            href="/dashboard"
            className="rounded-md bg-accent px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-accent-dim"
          >
            Install the GitHub App
          </Link>
          <a
            href="#how"
            className="text-sm text-ink-dim transition-colors hover:text-ink"
          >
            How it works →
          </a>
        </div>
      </section>

      <section id="how" className="border-t border-hairline py-20">
        <h2 className="text-sm font-medium uppercase tracking-widest text-ink-faint">
          The pipeline
        </h2>
        <div className="mt-8 grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-hairline bg-hairline md:grid-cols-6">
          {PIPELINE.map(([name, detail], i) => (
            <div key={name} className="bg-surface p-4">
              <p className="font-mono text-[11px] text-ink-faint">
                {String(i + 1).padStart(2, "0")}
              </p>
              <p className="mt-2 text-sm font-medium text-ink">{name}</p>
              <p className="mt-0.5 text-xs text-ink-dim">{detail}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="grid gap-px overflow-hidden rounded-lg border border-hairline bg-hairline md:grid-cols-3">
        {[
          [
            "Hybrid retrieval, properly",
            "Dense pgvector + full-text, fused with reciprocal rank fusion, reranked by a cross-encoder. The dashboard shows every stage's score.",
          ],
          [
            "Injection-hardened",
            "Issue bodies are attacker-controlled input. Layered sanitization and output allowlisting pass a 26-case red-team suite at 100% — gated in CI.",
          ],
          [
            "Evals as merge gates",
            "Prompts are code. Classification F1 and duplicate precision regressions block the PR. Every run traced in Langfuse with exact cost.",
          ],
        ].map(([title, body]) => (
          <div key={title} className="bg-surface p-6">
            <h3 className="text-sm font-medium text-ink">{title}</h3>
            <p className="mt-2 text-sm leading-relaxed text-ink-dim">{body}</p>
          </div>
        ))}
      </section>

      <footer className="flex items-center justify-between py-12 text-xs text-ink-faint">
        <span>RepoPilot — built by Ayush Kumar Singh</span>
        <span className="font-mono">
          FastAPI · LangGraph · pgvector · Next.js
        </span>
      </footer>
    </main>
  );
}
