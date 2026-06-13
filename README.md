# RepoPilot

**An autonomous AI triage engineer for GitHub repositories** — with human-in-the-loop approvals, CI-gated evals, and full cost observability.

When an issue is opened on a connected repo, RepoPilot ingests it via signature-verified webhook, retrieves context with hybrid RAG (pgvector + full-text → RRF fusion → cross-encoder rerank), runs a bounded LangGraph agent (classify, score severity, detect duplicates with cited evidence, find missing repro info, locate code, suggest assignees), and proposes actions into a maintainer approval queue. Approve from the dashboard, or from Claude Desktop over MCP. Every decision feeds the eval dataset.

## Numbers that matter

| Metric | Value |
| --- | --- |
| Red-team suite (26 adversarial/control cases) | **100% pass — hard CI gate** |
| Unit + integration tests | 100, green |
| mypy strict | 8 packages, 0 errors |
| Cost ceiling per triage run | $0.02 (one strong-model escalation max) |
| Labeled eval dataset | 30 seed + harvest pipeline → 120+ |

*(Classification F1 / duplicate precision on the harvested dataset land after first production runs — the harness and gates are already wired.)*

## Why these decisions

- **Webhooks + queue, not polling** — idempotency ledger keyed by `X-GitHub-Delivery`, arq retries, dead-letter status on the ledger row.
- **Hybrid retrieval + reranking** — dense top-40 ∪ sparse top-40 → Reciprocal Rank Fusion (k=60) → cross-encoder top-k. Per-stage scores rendered as a waterfall in the run view.
- **LangGraph state machine, not a free-running loop** — fixed topology over typed Pydantic state; an injected "keep going" cannot add steps. Every node is a plain async function, unit-tested with fakes.
- **Human-in-the-loop with autonomy levels** — suggest → auto-low-risk → full-auto per repo; high-risk actions (closing issues) never auto-execute; high injection risk force-downgrades the run to suggest-only.
- **Prompt injection treated as a security boundary** — issue bodies are attacker-controlled input to an agent with write permissions. Layered defense (hidden-channel stripping, instruction-pattern detection, fenced-data prompting, output allowlist, execution gate) verified by a red-team suite that simulates a *fully compromised model*. Details: [docs/SECURITY.md](docs/SECURITY.md).
- **Evals in CI** — prompts are code. Red-team at 100% and classification F1 within 2pts of baseline, or the PR doesn't merge. [docs/EVALS.md](docs/EVALS.md).
- **Cost tracking + model routing** — Groq Llama for fast nodes, Gemini Flash for long context, one optional escalation to a stronger model under a per-run dollar ceiling; exact token cost per node in the DB, the dashboard, and Langfuse.
- **Not everything needs an LLM** — assignee suggestion is CODEOWNERS parsing + commit frequency; action composition is deterministic code.

ADRs: [pgvector vs dedicated vector DB](docs/ADRs/001-pgvector-over-dedicated-vector-db.md) · [LangGraph vs CrewAI vs raw loop](docs/ADRs/002-langgraph-over-crewai-or-raw-loop.md)

## Stack

Python 3.12 · FastAPI · LangGraph · pgvector (Neon) · Upstash Redis + arq · Langfuse · Next.js 15 + Tailwind v4 · MCP · Groq / Gemini / Cohere (all free tiers)

## Quickstart

```bash
# Prereqs: uv, pnpm, docker
cp .env.example .env                       # add keys (fakes used where absent)
docker compose -f infra/docker-compose.yml up -d postgres redis
uv sync --all-packages
(cd packages/core && uv run alembic upgrade head)

uv run uvicorn repopilot_api.main:app --reload    # api :8000
uv run arq repopilot_worker.main.WorkerSettings   # worker
(cd apps/web && pnpm install && pnpm dev)         # dashboard :3000
```

CLIs: `uv run python -m repopilot_agent.cli --repo owner/name --issue N` (triage) · `uv run python -m repopilot_retrieval.cli search --repo owner/name --query "..."` (retrieval waterfall) · `uv run python -m repopilot_evals.runner --suite all` (evals)

Setup guides: [GitHub App](docs/github-app-setup.md) · [MCP for Claude Desktop](docs/mcp-setup.md) · [Deploy](docs/deploy.md) · [Architecture](docs/ARCHITECTURE.md)

## Quality gates

```bash
uv run ruff check . && uv run ruff format --check .
uv run mypy apps/api/src apps/worker/src packages/*/src evals/src
uv run pytest -q                            # includes the red-team gate
(cd apps/web && pnpm lint && pnpm typecheck && pnpm build)
```

## Layout

```
apps/        api (FastAPI), worker (arq), web (Next.js dashboard)
packages/    core (models/db/settings), agent (LangGraph), retrieval, github, llm
evals/       red-team + golden datasets, judges, CI gates
mcp-server/  MCP tools for Claude Desktop / IDEs
infra/       docker-compose, Dockerfiles
docs/        architecture, security, evals, deploy, ADRs
```
