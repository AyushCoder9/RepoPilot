# Deployment (all free tiers)

| Piece | Service | Steps |
| --- | --- | --- |
| Postgres | Neon | Create project → copy the pooled connection string → swap scheme to `postgresql+asyncpg://` → `DATABASE_URL` |
| Redis | Upstash | Create database → copy `rediss://` URL → `REDIS_URL` |
| api + worker | Railway | `railway init` in repo root, add two services from `infra/Dockerfile.api` and `infra/Dockerfile.worker`, set env from `.env.example` |
| web | Vercel | Import repo, root dir `apps/web`, set `API_URL` to the Railway api URL |
| Observability | Langfuse Cloud | Create project → `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` |

## Order of operations

1. Neon + Upstash → grab URLs.
2. Run migrations once: `DATABASE_URL=... uv run alembic upgrade head` (from `packages/core`).
3. Railway: deploy api + worker with all env vars (`ENVIRONMENT=production`).
4. Create the GitHub App ([github-app-setup.md](github-app-setup.md)) pointing its webhook at `https://<railway-api>/webhooks/github`.
5. Vercel: deploy `apps/web` with `API_URL`.
6. GitHub repo secrets for `deploy.yml`: `RAILWAY_TOKEN`, `RAILWAY_API_SERVICE_ID`, `RAILWAY_WORKER_SERVICE_ID`, `NEON_DATABASE_URL`; set repo variable `DEPLOY_ENABLED=true`.
7. Install the App on 2–3 real repos; open an issue; watch the run stream live in the dashboard.

## Production checklist

- [ ] `GITHUB_WEBHOOK_SECRET` is a fresh `openssl rand -hex 32`
- [ ] API keys present: `GROQ_API_KEY`, `GOOGLE_API_KEY` (+ `COHERE_API_KEY` for reranking)
- [ ] Langfuse keys set — every run should appear as a trace
- [ ] `/readyz` returns 200 from the Railway api service
- [ ] Red-team suite green on the deployed commit (`uv run python -m repopilot_evals.runner --suite redteam`)
