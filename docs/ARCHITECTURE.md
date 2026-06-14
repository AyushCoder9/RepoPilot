# Architecture

```mermaid
flowchart LR
    GH[GitHub] -->|webhook: issues, installation| API

    subgraph Backend
        API[FastAPI api\nrate limit → HMAC verify → body cap\nledger → budget gate → 202]
        Q[(Upstash Redis\narq queue)]
        W[worker\nLangGraph triage graph]
        DB[(Neon Postgres\npgvector + tsvector\nrelational + corpus)]
        API -->|enqueue| Q
        Q --> W
        W <--> DB
        API <--> DB
    end

    subgraph Agent graph
        S[ingest_sanitize] --> R[retrieve_context]
        R --> C[classify]
        C --> D[duplicate_check]
        C --> I[info_gap_check]
        C --> L[code_locator]
        D & I & L --> A[assignee_suggester]
        A --> CO[compose_actions]
        CO --> G[guardrail_review]
    end

    W -.runs.-> S
    W -->|spans, cost| LF[Langfuse]
    W -->|approved + gated| GH

    WEB[Next.js dashboard\nVercel] -->|REST + SSE| API
    MCP[MCP server\nClaude Desktop] -->|REST| API
```

## Data flow for one issue

1. GitHub delivers `issues.opened` → `SecurityMiddleware` checks body size → slowapi rate-limiter checks client IP → HMAC signature verified (constant-time) → delivery written to the idempotency ledger → per-installation daily budget checked (Redis INCR) → enqueued → 202 in milliseconds. Over-budget deliveries are ledgered `THROTTLED` and never enqueued; GitHub still gets 202.
2. Worker picks up the job, persists the issue, creates a `triage_runs` row, and executes the LangGraph graph (typed Pydantic state, bounded topology, per-node timeout, one optional strong-model escalation under the $0.02/run ceiling).
3. `retrieve_context` runs hybrid search twice (raw text + LLM-condensed query): pgvector cosine top-40 ∪ tsvector top-40 → RRF (k=60) → cross-encoder rerank. Per-stage scores survive to the dashboard waterfall.
4. Guardrail-approved actions land in `proposed_actions`; `decide_gate(autonomy, risk)` auto-executes what the repo's autonomy level allows (high risk: never). The rest waits in the approval inbox.
5. Every reviewer decision (dashboard or MCP) becomes a `feedback_events` row — labeled data for the eval set.

## Processes

| Process | Role | Host |
| --- | --- | --- |
| `api` | webhooks, REST, SSE | Railway/Render |
| `worker` | arq consumer, agent graph | Railway/Render |
| `web` | dashboard (RSC + SSE relay) | Vercel |
| `mcp` | MCP stdio/HTTP → REST | user machine / anywhere |

## HTTP security layer

All API responses pass through a chain of middleware in this order:

```
Request
  ↓ SecurityMiddleware   — body-size cap (413) + security headers on response
  ↓ SlowAPIMiddleware    — sliding-window rate limits (429 + Retry-After)
  ↓ CORSMiddleware       — locked to WEB_ORIGIN
  ↓ TrustedHostMiddleware (production only)
  ↓ Router
      ↓ require_internal — hmac.compare_digest key check (401)
      ↓ scoped_repo_ids  — caller's visible repo IDs (IDOR guard, 404 on miss)
      ↓ handler
Response
  ↓ SecurityMiddleware   — injects HSTS, nosniff, X-Frame-Options, Referrer-Policy,
                           Permissions-Policy, strips Server header
```

Full HTTP security reference: [SECURITY.md §6–9](SECURITY.md).

Key decisions and tradeoffs: [ADRs](ADRs/). Security boundaries: [SECURITY.md](SECURITY.md). Eval gates: [EVALS.md](EVALS.md).
