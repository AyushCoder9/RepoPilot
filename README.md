<div align="center">

<img src="./logo.svg" width="120" height="120" alt="RepoPilot" />

# RepoPilot

**The autonomous triage engineer that never sleeps.**

Every new GitHub issue — classified, deduplicated, owner-routed, and queued for your approval. In seconds. For fractions of a cent.

[![CI](https://github.com/AyushCoder9/RepoPilot/actions/workflows/ci.yml/badge.svg)](https://github.com/AyushCoder9/RepoPilot/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/AyushCoder9/RepoPilot/branch/main/graph/badge.svg)](https://codecov.io/gh/AyushCoder9/RepoPilot)
[![Python 3.12](https://img.shields.io/badge/python-3.12-b6ff3c?style=flat&logo=python&logoColor=black&labelColor=0a0b0a)](https://python.org)
[![Next.js 15](https://img.shields.io/badge/next.js-15-b6ff3c?style=flat&logo=nextdotjs&logoColor=black&labelColor=0a0b0a)](https://nextjs.org)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2-b6ff3c?style=flat&labelColor=0a0b0a)](https://langchain-ai.github.io/langgraph/)
[![OpenTelemetry](https://img.shields.io/badge/OpenTelemetry-enabled-b6ff3c?style=flat&logo=opentelemetry&logoColor=black&labelColor=0a0b0a)](docs/OBSERVABILITY.md)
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
| **API** | FastAPI · slowapi · arq (async job queue) · PostgreSQL 16 · Redis 7 |
| **Frontend** | Next.js 15 · Auth.js v5 · Framer Motion · React Three Fiber · GSAP |
| **Observability** | structlog JSON · OpenTelemetry OTLP · Grafana Cloud · Langfuse LLM tracing · in-app `/dashboard/observability` |
| **Reliability** | LLM fallback (groq↔gemini) · Redis circuit breaker · deep `/readyz` · DLQ alerting |
| **Infra** | Docker Compose · GitHub Actions CI · Fly.io (API + worker) · Vercel · Neon · Upstash |

---

## Numbers from a real run

| Metric | Value |
|---|---|
| Pipeline stages | 8 |
| Mean triage latency | 3.7 s |
| Mean cost per run | $0.0008 |
| Test suite (total / adversarial) | 129 / 26 |
| Embedding dimension | 1 024 |
| Max cost per run (guardrail) | $0.02 |
| Per-installation daily cap | 500 runs |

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

uv sync --all-extras   # Python workspace
pnpm install           # Node workspace
```

### 2 · Configure environment

```bash
cp .env.example .env
# fill in: GitHub App credentials, LLM API keys, INTERNAL_API_KEY

cp apps/web/.env.example apps/web/.env.local
# fill in: AUTH_GITHUB_ID, AUTH_GITHUB_SECRET, AUTH_SECRET
# INTERNAL_API_KEY must match the value in .env
```

Generate secrets:
```bash
openssl rand -hex 32   # → INTERNAL_API_KEY  (paste in both .env files)
openssl rand -hex 32   # → AUTH_SECRET        (paste in apps/web/.env.local)
```

### 3 · Run

```bash
bash scripts/dev-up.sh
```

That's it. The script starts Postgres + Redis (Docker), runs database migrations, then launches the API, worker, and web app in the background.

Open [http://localhost:3000](http://localhost:3000) after ~10 seconds.

```bash
bash scripts/dev-up.sh     # start everything
bash scripts/dev-down.sh   # stop everything
```

Logs while running:
```bash
tail -f /tmp/repopilot-api.log
tail -f /tmp/repopilot-worker.log
tail -f /tmp/repopilot-web.log
```

Full step-by-step breakdown (individual service commands, kill commands, port table) → [run.md](run.md)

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
| Webhook authenticity | HMAC SHA-256 (`X-Hub-Signature-256`), `hmac.compare_digest` constant-time compare, idempotent delivery ledger |
| Prompt injection | sanitize node strips control chars, hidden channels, and clamps field lengths; guardrail node checks output against allowlist; 26-case adversarial eval suite |
| Internal API | `X-Internal-Key` required on all data endpoints; secret never reaches the browser (server-side BFF proxy) |
| Auth | GitHub OAuth · JWT sessions · middleware guards all `/dashboard` routes |
| Tenant isolation | `scoped_repo_ids()` scopes every dashboard query to the signed-in user's installations; out-of-scope IDs return 404 |
| Rate limiting | slowapi sliding-window per route tier (300 / 120 / 30 / 10 rpm); 429 + `Retry-After`; Redis-backed in prod |
| Request hardening | Body-size cap (2 MB webhooks / 256 KB dashboard) → 413; HSTS, CSP, `X-Frame-Options`, nosniff, Referrer-Policy on every response |
| Abuse budget | Redis `INCR` per installation per day; over-cap webhooks ledgered `THROTTLED`, never enqueued; GitHub always gets 202 |
| Cost runaway | `MAX_COST_PER_RUN_USD` hard cap enforced in the compose node; `MAX_RUNS_PER_INSTALL_PER_DAY` daily budget |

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

## Observability & Operations

RepoPilot ships production observability out of the box:

- **`/dashboard/observability`** — live p50/p95/p99 latency charts, run volume, cost trend, DLQ depth, component health tiles. Built from Neon Postgres; always works.
- **`/status`** — public status page showing component health and last-checked timestamps.
- **Structured JSON logs** with `request_id` correlation across API + worker (structlog, every production request tagged).
- **OpenTelemetry OTLP push** to Grafana Cloud — traces, metrics, logs in one managed dashboard. No agent, no container.
- **Langfuse** — LLM-specific tracing: per-node model, tokens, cost, latency for every triage run.
- **LLM fallback + circuit breaker** — groq↔gemini failover; Redis-backed circuit opens after 5 failures, cools down in 60 s.
- **Dead-letter alerting** — GitHub Actions cron checks DLQ every 30 min; fails job if depth > 5.

Setup → [docs/OBSERVABILITY.md](docs/OBSERVABILITY.md) · Grafana dashboard → [infra/grafana/repopilot-dashboard.json](infra/grafana/repopilot-dashboard.json)

---

## Deploy

Fly.io (API + worker, 256 MB shared-CPU machines, `sin` region) + Vercel (web) + Neon (Postgres + pgvector) + Upstash (Redis). All managed cloud; nothing runs on your laptop.

Full click-by-click guide → [docs/deploy.md](docs/deploy.md)

---

## License

MIT
