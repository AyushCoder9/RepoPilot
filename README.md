<div align="center">

<img src="https://raw.githubusercontent.com/AyushCoder9/RepoPilot/main/apps/web/public/repopilot-icon-512.png" width="120" height="120" alt="RepoPilot" style="border-radius:24px" />

# RepoPilot

**The autonomous triage engineer that never sleeps.**

Every new GitHub issue — classified, deduplicated, owner-routed, and queued for your approval. In seconds. For fractions of a cent.

[![CI](https://github.com/AyushCoder9/RepoPilot/actions/workflows/ci.yml/badge.svg)](https://github.com/AyushCoder9/RepoPilot/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-b6ff3c?style=flat&logo=python&logoColor=black&labelColor=0a0b0a)](https://python.org)
[![Next.js 15](https://img.shields.io/badge/next.js-15-b6ff3c?style=flat&logo=nextdotjs&logoColor=black&labelColor=0a0b0a)](https://nextjs.org)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2-b6ff3c?style=flat&labelColor=0a0b0a)](https://langchain-ai.github.io/langgraph/)
[![License: MIT](https://img.shields.io/badge/license-MIT-b6ff3c?style=flat&labelColor=0a0b0a)](LICENSE)

---

[**Live Demo →**](https://repopilot.dev/demo) &nbsp;·&nbsp; [**Install the GitHub App →**](https://github.com/apps/repopilot-gh/installations/new) &nbsp;·&nbsp; [**Architecture →**](docs/ARCHITECTURE.md)

</div>

---

## What it does

RepoPilot installs as a GitHub App and watches for new issues. The moment one opens, an eight-stage LangGraph pipeline fires — deterministic, timed, and injection-screened at every step:

```
issue.opened
     │
     ▼
 01  sanitize ────── injection screen, Unicode normalisation, field clamps
     │
     ▼
 02  retrieve ────── hybrid RAG: pgvector dense + BM25 sparse → RRF → Cohere rerank
     │
     ▼
 03  classify ────── type (bug / feature / question / docs) + severity 1–4, auditable rationale
     │
     ├──────────────────────┬──────────────────────┐
     ▼                      ▼                      ▼
 04  duplicates         05  info-gap          06  code locator
     cited evidence         detects missing        file path suggestions
     from issue history     repro steps            via retrieval + path terms
     │                      │                      │
     └──────────────────────┴──────────────────────┘
                            │
                            ▼
                       07  assignee ───── CODEOWNERS + commit-area history
                            │
                            ▼
                       08  compose ─────── proposed actions
                            │
                            ▼
                       guardrail ────────── output allowlist check
                            │
                            ▼
                       approval queue ───── human yes / no
```

Every proposed action — label, comment, assignment — lands in a **human-in-the-loop review queue**. Approve from the dashboard or raise the autonomy level and let low-risk actions apply automatically.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────────┐
│  GitHub                                                                  │
│  ┌─────────────────┐   issues.opened webhook (HMAC-verified, idempotent)│
│  │  GitHub App     │ ──────────────────────────────────────────────────┐ │
│  └─────────────────┘                                                   │ │
└───────────────────────────────────────────────────────────────────────-│-┘
                                                                         │
┌────────────────────────────────────────────────────────────────────────▼─┐
│  apps/api  ·  FastAPI                                                    │
│  ┌──────────────────┐   ┌───────────────────────────────────────────┐   │
│  │ /webhooks/github │   │ /api/v1/{repos,runs,actions,analytics}    │   │
│  │ HMAC verify      │   │ X-Internal-Key gate · scoped by login     │   │
│  │ delivery ledger  │   └───────────────────────────────────────────┘   │
│  └──────────┬───────┘                           ▲                       │
│             │ enqueue (arq)                     │ BFF proxy             │
└─────────────│─────────────────────────────────────│─────────────────────┘
              │                                     │ X-Internal-Key
┌─────────────▼────────────────┐    ┌───────────────┴───────────────────┐
│  apps/worker  ·  arq         │    │  apps/web  ·  Next.js 15          │
│  ┌──────────────────────────┐│    │  Auth.js v5 · GitHub OAuth        │
│  │   LangGraph pipeline     ││    │  JWT sessions · middleware guard   │
│  │   8 nodes · 60 s cap     ││    │  WebGL hero · Phosphor design     │
│  │   per-node token/cost    ││    │  Dashboard · Demo page · ⌘K       │
│  └──────────────────────────┘│    └───────────────────────────────────┘
└──────────────────────────────┘
              │
┌─────────────▼──────────────────────────────────────────────────────────┐
│  PostgreSQL 16 + pgvector (HNSW)  ·  Redis 7  ·  Langfuse             │
└────────────────────────────────────────────────────────────────────────┘
```

**Key design decisions:**
- [ADR-001](docs/ADRs/001-pgvector-over-dedicated-vector-db.md) — pgvector over a dedicated vector DB (one less dependency, 97 % of Pinecone recall on this workload)
- [ADR-002](docs/ADRs/002-langgraph-over-crewai-or-raw-loop.md) — LangGraph over CrewAI or a raw loop (deterministic graph, per-node timeouts, native SSE streaming)

---

## Stack

| Layer | Technology |
|---|---|
| **Agent** | LangGraph 0.2 · Groq (Llama 3.3 70B) · Gemini 1.5 Flash · Cohere reranker |
| **Retrieval** | pgvector HNSW · BM25 full-text · RRF fusion · cross-encoder rerank |
| **API** | FastAPI · arq (async job queue) · PostgreSQL 16 · Redis 7 |
| **Frontend** | Next.js 15 · Auth.js v5 · Framer Motion · React Three Fiber · GSAP |
| **Observability** | Langfuse · structlog · per-node token + latency + cost tracing |
| **Infra** | Docker Compose · GitHub Actions CI · Railway + Vercel + Neon (prod) |

---

## Numbers from a real run

| Metric | Value |
|---|---|
| Pipeline stages | 8 |
| Mean triage latency | 3.7 s |
| Mean cost per run | $0.0008 |
| Red-team eval cases | 26 |
| Embedding dimension | 1 024 |
| Max cost per run (guardrail) | $0.02 |

---

## Quickstart

### Prerequisites

- Python 3.12, [`uv`](https://docs.astral.sh/uv/)
- Node.js 20+, `pnpm`
- Docker Desktop (Postgres + Redis)
- A GitHub App — follow [docs/github-app-setup.md](docs/github-app-setup.md)

### 1 · Clone and install

```bash
git clone https://github.com/AyushCoder9/RepoPilot
cd RepoPilot

# Python workspace (all packages)
uv sync --all-extras

# Node workspace
pnpm install
```

### 2 · Configure environment

```bash
cp .env.example .env
# edit .env — fill in GitHub App credentials, LLM API keys, INTERNAL_API_KEY

cp apps/web/.env.example apps/web/.env.local
# edit .env.local — AUTH_GITHUB_ID, AUTH_GITHUB_SECRET, AUTH_SECRET, INTERNAL_API_KEY
```

Generate the shared secret:
```bash
openssl rand -hex 32   # → INTERNAL_API_KEY (use same value in both files)
openssl rand -hex 32   # → AUTH_SECRET
```

### 3 · Start infrastructure

```bash
docker compose -f infra/docker-compose.yml up -d postgres redis
```

### 4 · Run migrations

```bash
uv run alembic -c packages/core/alembic.ini upgrade head
```

### 5 · Start all services

```bash
# Terminal 1 — FastAPI
uv run uvicorn repopilot_api.main:app --reload --port 8000

# Terminal 2 — arq worker
uv run python -m repopilot_worker.main

# Terminal 3 — Next.js
cd apps/web && pnpm dev
```

Open [http://localhost:3000](http://localhost:3000).

---

## Testing

```bash
# Unit + integration (Python)
uv run pytest -q

# With live e2e tests (needs running stack + GitHub App)
RUN_E2E=1 uv run pytest -q -m e2e

# Playwright e2e (frontend)
cd apps/web && pnpm exec playwright test

# Red-team adversarial evals
uv run pytest evals/ -q
```

---

## Repository layout

```
RepoPilot/
├── apps/
│   ├── api/              FastAPI — webhooks, internal REST API
│   └── web/              Next.js 15 — landing, demo, dashboard
│       ├── src/app/      Routes and pages
│       ├── src/components/  UI components (WebGL, nav, micro, demo, dashboard)
│       ├── tests/e2e/    Playwright test suite
│       └── scripts/      Demo screen recording
├── packages/
│   ├── agent/            LangGraph 8-stage triage pipeline
│   ├── core/             DB models, settings, Alembic migrations
│   ├── github/           GitHub App client (JWT + installation tokens)
│   ├── llm/              LLM adapters (Groq, Gemini, Anthropic)
│   └── retrieval/        Hybrid search (pgvector + BM25 + Cohere reranker)
├── evals/                Red-team eval suite (26 adversarial cases)
├── mcp-server/           MCP server for Claude Desktop / IDE integration
├── infra/                Docker Compose, Dockerfiles (api, worker, web)
├── docs/                 Architecture, ADRs, security, deploy, setup guides
└── .github/workflows/    CI (ruff, mypy, pytest) + deploy
```

---

## Security

| Surface | Defence |
|---|---|
| Webhook authenticity | HMAC SHA-256 (`X-Hub-Signature-256`), constant-time compare, idempotent delivery ledger |
| Prompt injection | sanitize node strips control chars and clamps field lengths; guardrail node checks output against allowlist |
| Internal API | `X-Internal-Key` required on all data endpoints; secret never reaches the browser (server-only BFF proxy) |
| Auth | GitHub OAuth · JWT sessions · middleware guards all `/dashboard` routes |
| Cost runaway | `MAX_COST_PER_RUN_USD` hard cap enforced in the compose node |

Full threat model → [docs/SECURITY.md](docs/SECURITY.md)

---

## Evaluations

26 red-team cases — prompt injection (direct + indirect), Unicode bypasses, oversized payloads, malformed webhooks, duplicate signatures, pipeline timeout behaviour, cost guardrail enforcement, and output allowlist evasion.

```bash
uv run pytest evals/ -v
```

See [docs/EVALS.md](docs/EVALS.md) for the full matrix.

---

## MCP server

RepoPilot ships an MCP server so you can query triage data directly from Claude Desktop or any MCP-capable IDE.

```bash
uv run python -m mcp_repopilot.server
```

Setup → [docs/mcp-setup.md](docs/mcp-setup.md)

---

## Deploy

Railway (API + worker) + Vercel (web) + Neon (Postgres + pgvector). GitHub Actions runs migrations on every merge to `main`.

Full guide → [docs/deploy.md](docs/deploy.md)

---

## License

MIT
