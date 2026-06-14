# Deployment guide — Fly.io + Neon + Upstash + Vercel

Everything runs on free tiers. You need a **credit card for Fly.io** (never charged if you stay under $5/month — two 512 MB machines cost ~$3.88/month, covered by their $5 monthly credit).

---

## What goes where

| Service | URL | Cost |
|---|---|---|
| **Neon** | neon.tech | Free (0.5 GB Postgres + pgvector) |
| **Upstash** | upstash.com | Free (10 k Redis commands/day) |
| **Fly.io** | fly.io | Free ($5 credit/month covers 2 VMs) |
| **Vercel** | vercel.com | Free (Next.js hobby plan) |
| **Langfuse** | cloud.langfuse.com | Free (observability) |

Total time: ~45 minutes.

---

## Step 1 — Neon (Postgres + pgvector)

1. Go to **https://neon.tech** → **Sign Up** (GitHub login works).
2. Click **New Project**.
   - Name: `repopilot`
   - Region: pick the one closest to your Fly region (Singapore → `ap-southeast-1`)
   - Postgres version: **16**
3. Click **Create Project**. Neon creates a default `main` branch and database.
4. On the project dashboard, click **Connection Details** (top right).
5. In the dropdown change **Connection string** format to **`Connection string`**.
6. Copy the string — it looks like:
   ```
   postgresql://alex:AbC123dEf@ep-cool-darkness-123456.ap-southeast-1.aws.neon.tech/neondb?sslmode=require
   ```
7. Convert the scheme for asyncpg — replace `postgresql://` with `postgresql+asyncpg://`:
   ```
   postgresql+asyncpg://alex:AbC123dEf@ep-cool-darkness-123456.ap-southeast-1.aws.neon.tech/neondb?ssl=require
   ```
   Save this as **`DATABASE_URL`**. You will use it in Steps 5 and 6.

8. In the Neon SQL editor (left sidebar → **SQL Editor**), run:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
   Click **Run**. You should see `CREATE EXTENSION`.

---

## Step 2 — Upstash (Redis)

1. Go to **https://upstash.com** → **Sign Up** (GitHub login works).
2. Click **Create Database**.
   - Name: `repopilot`
   - Type: **Regional**
   - Region: match your Fly region (Singapore → `ap-southeast-1`)
   - Enable **TLS** ✓
3. Click **Create**.
4. On the database page, scroll to **REST API** section → click **`.env`** tab.
5. Copy the `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN` — but for arq you need the **Redis URL**, not REST.
6. Click the **Details** tab instead → copy **Redis URL** (the `rediss://default:...@...upstash.io:6379` one).

   Save this as **`REDIS_URL`**.

---

## Step 3 — Langfuse (observability, optional but recommended)

1. Go to **https://cloud.langfuse.com** → **Sign Up**.
2. Click **New Project** → name it `repopilot` → **Create**.
3. Go to **Settings → API Keys** → **Create new API key**.
4. Copy **Public Key** → `LANGFUSE_PUBLIC_KEY`
5. Copy **Secret Key** → `LANGFUSE_SECRET_KEY`
6. Host stays: `https://cloud.langfuse.com` → `LANGFUSE_HOST`

---

## Step 4 — Install Fly CLI and log in

```bash
# macOS
brew install flyctl

# Or universal installer
curl -L https://fly.io/install.sh | sh
```

```bash
fly auth signup   # opens browser, add credit card when prompted
# — or —
fly auth login    # if you already have an account
```

---

## Step 5 — Deploy the API to Fly.io

All `fly` commands run from the **repo root**.

### 5a. Create the app

```bash
fly apps create repopilot-api
```

> If `repopilot-api` is taken, pick `repopilot-api-yourname`. Update `app =` in `infra/fly.api.toml` to match.

### 5b. Set secrets (env vars)

Generate the two shared secrets first:

```bash
openssl rand -hex 32   # copy → INTERNAL_API_KEY
openssl rand -hex 32   # copy → GITHUB_WEBHOOK_SECRET (use this when creating the GitHub App)
```

Now set all secrets in one shot — fill in your values:

```bash
fly secrets set \
  --app repopilot-api \
  DATABASE_URL="postgresql+asyncpg://user:pass@host/db?ssl=require" \
  REDIS_URL="rediss://default:token@host.upstash.io:6379" \
  INTERNAL_API_KEY="<your-32-byte-hex>" \
  GITHUB_APP_ID="" \
  GITHUB_APP_PRIVATE_KEY="" \
  GITHUB_WEBHOOK_SECRET="<your-32-byte-hex>" \
  GROQ_API_KEY="" \
  GOOGLE_API_KEY="" \
  COHERE_API_KEY="" \
  LANGFUSE_PUBLIC_KEY="" \
  LANGFUSE_SECRET_KEY="" \
  LANGFUSE_HOST="https://cloud.langfuse.com" \
  MAX_COST_PER_RUN_USD="0.02"
```

> Leave `GITHUB_APP_ID` and `GITHUB_APP_PRIVATE_KEY` blank for now — you fill them in Step 8 after creating the GitHub App.

### 5c. Deploy

```bash
fly deploy --config infra/fly.api.toml --app repopilot-api
```

This builds from the repo root using `infra/Dockerfile.api`. First build takes ~3 minutes.

### 5d. Note the API URL

```bash
fly status --app repopilot-api
```

Your API is live at `https://repopilot-api.fly.dev`. Test it:

```bash
curl https://repopilot-api.fly.dev/healthz
# → {"status":"ok"}
```

---

## Step 6 — Deploy the worker to Fly.io

### 6a. Create the app

```bash
fly apps create repopilot-worker
```

### 6b. Set secrets (same values, worker needs them too)

```bash
fly secrets set \
  --app repopilot-worker \
  DATABASE_URL="postgresql+asyncpg://user:pass@host/db?ssl=require" \
  REDIS_URL="rediss://default:token@host.upstash.io:6379" \
  GITHUB_APP_ID="" \
  GITHUB_APP_PRIVATE_KEY="" \
  GROQ_API_KEY="" \
  GOOGLE_API_KEY="" \
  COHERE_API_KEY="" \
  LANGFUSE_PUBLIC_KEY="" \
  LANGFUSE_SECRET_KEY="" \
  LANGFUSE_HOST="https://cloud.langfuse.com" \
  MAX_COST_PER_RUN_USD="0.02"
```

### 6c. Deploy

```bash
fly deploy --config infra/fly.worker.toml --app repopilot-worker
```

Worker has no HTTP port — Fly just keeps the arq process running.

---

## Step 7 — Run database migrations

Run Alembic once against Neon from your local machine:

```bash
cd packages/core

DATABASE_URL="postgresql+asyncpg://user:pass@host/db?ssl=require" \
  uv run alembic upgrade head
```

You should see four migration steps complete:
```
Running upgrade  -> 0001, phase1 tables
Running upgrade 0001 -> 0002, knowledge corpus
Running upgrade 0002 -> 0003, triage runs
Running upgrade 0003 -> 0004, proposed actions and feedback
```

Verify:
```bash
DATABASE_URL="postgresql+asyncpg://..." uv run alembic current
# → 0004 (head)
```

---

## Step 8 — Create the GitHub App (or update existing)

> If you already created the GitHub App during local dev, just update the webhook URL and grab the credentials. Skip to **8c**.

### 8a. Create the app

1. Go to **https://github.com/settings/apps/new**
2. Fill in:
   - **GitHub App name**: `repopilot-gh` (or your slug)
   - **Homepage URL**: `https://repopilot-api.fly.dev`
   - **Webhook URL**: `https://repopilot-api.fly.dev/webhooks/github`
   - **Webhook secret**: paste your `GITHUB_WEBHOOK_SECRET` from Step 5b
3. Permissions → **Repository permissions**:
   - Issues: **Read & Write**
   - Contents: **Read**
   - Metadata: **Read**
   - Pull requests: **Read**
4. **Subscribe to events**: check **Issues**
5. **Where can this GitHub App be installed?** → **Any account**
6. Click **Create GitHub App**

### 8b. Get credentials

On the app settings page:
- **App ID** (shown at top) → `GITHUB_APP_ID`
- Scroll down → **Private keys** → **Generate a private key** → downloads a `.pem` file
  - The downloaded `.pem` file contains the full key including header/footer lines
  - → `GITHUB_APP_PRIVATE_KEY`
- **Client ID** (OAuth section) → `AUTH_GITHUB_ID`
- **Generate a new client secret** → `AUTH_GITHUB_SECRET`

### 8c. Push credentials to Fly

```bash
# easiest: load from the downloaded .pem file
fly secrets set --app repopilot-api \
  GITHUB_APP_ID="123456" \
  GITHUB_APP_PRIVATE_KEY="$(cat ~/Downloads/repopilot-gh.YYYY-MM-DD.private-key.pem)"

fly secrets set --app repopilot-worker \
  GITHUB_APP_ID="123456" \
  GITHUB_APP_PRIVATE_KEY="$(cat ~/Downloads/repopilot-gh.YYYY-MM-DD.private-key.pem)"
```

Fly redeploys automatically when secrets change.

### 8d. Update callback URL

On the GitHub App settings page → **Callback URL**:
```
https://your-vercel-app.vercel.app/api/auth/callback/github
```

(Fill in your Vercel URL after Step 9. Come back and update this.)

---

## Step 9 — Deploy Next.js to Vercel

### 9a. Push your repo to GitHub (if not done)

```bash
git push origin main
```

### 9b. Import on Vercel

1. Go to **https://vercel.com** → **Add New → Project**
2. Click **Import Git Repository** → select `AyushCoder9/RepoPilot`
3. **Configure Project**:
   - **Root Directory**: click **Edit** → type `apps/web` → **Continue**
   - Framework Preset: auto-detected as **Next.js** ✓
4. **Environment Variables** — add all of these before clicking Deploy:

   | Key | Value |
   |---|---|
   | `AUTH_GITHUB_ID` | from Step 8b (Client ID) |
   | `AUTH_GITHUB_SECRET` | from Step 8b |
   | `AUTH_SECRET` | `openssl rand -hex 32` |
   | `INTERNAL_API_KEY` | same value as Step 5b |
   | `API_URL` | `https://repopilot-api.fly.dev` |

5. Click **Deploy**. Takes ~2 minutes.
6. Copy your deployment URL: `https://repopilot-gh.vercel.app` (or your custom domain).

### 9c. Update GitHub App callback URL

Go back to your GitHub App settings → **Callback URL**:
```
https://your-app.vercel.app/api/auth/callback/github
```

Save.

---

## Step 10 — GitHub Actions CI/CD secrets

So the CI pipeline can deploy on merge to `main`:

1. Go to your GitHub repo → **Settings → Secrets and variables → Actions**
2. Add **Repository secrets**:

   | Secret | Value |
   |---|---|
   | `FLY_API_TOKEN` | run `fly tokens create deploy` → copy |
   | `NEON_DATABASE_URL` | your `DATABASE_URL` value |

3. Add **Repository variable** (not secret):

   | Variable | Value |
   |---|---|
   | `DEPLOY_ENABLED` | `true` |

---

## Step 11 — Smoke test end to end

```bash
# 1. API health
curl https://repopilot-api.fly.dev/healthz
# → {"status":"ok"}

# 2. Readiness (DB + Redis)
curl https://repopilot-api.fly.dev/readyz
# → {"status":"ok"}

# 3. Sign in on the web app
open https://your-app.vercel.app
# Click "sign in" → GitHub OAuth → lands on /dashboard

# 4. Install the GitHub App on a test repo
open https://github.com/apps/repopilot-gh/installations/new

# 5. Open an issue on the installed repo
# Watch: dashboard → Runs → new run appears within ~5 seconds
# Worker logs: fly logs --app repopilot-worker
```

---

## Fly.io cost reality check

| Machine | RAM | Price/month |
|---|---|---|
| `repopilot-api` (1× shared-cpu-1x) | 256 MB | $1.94 |
| `repopilot-worker` (1× shared-cpu-1x) | 256 MB | $1.94 |
| **Total** | | **$3.88** |

Fly.io gives every account **$5/month credit permanently** (not a trial — renews every month forever). $3.88 < $5 → **$0/month, no card ever charged**.

If traffic grows and you need more RAM later:

```bash
fly scale memory 512 --app repopilot-api
fly scale memory 512 --app repopilot-worker
# → $3.13/machine → $6.26 total → still covered by $5 credit + ~$1.26/month
```

---

## Troubleshooting

**Worker not picking up jobs:**
```bash
fly logs --app repopilot-worker
# look for "Starting arq worker" — if absent, check REDIS_URL secret
```

**Webhook not firing:**
```bash
# GitHub App settings → Advanced → Recent Deliveries
# Check the delivery status and response body
fly logs --app repopilot-api | grep webhook
```

**Migration fails:**
- Make sure you ran `CREATE EXTENSION IF NOT EXISTS vector;` in Neon SQL editor (Step 1, point 8)
- Neon free tier uses pooled connections — use the **unpooled** connection string for migrations (Neon dashboard → Connection Details → toggle to "Direct connection")

**Vercel build fails:**
- Check `API_URL` does not have a trailing slash
- `AUTH_SECRET` must be set before deploying (not after)

**`GITHUB_APP_PRIVATE_KEY` multiline secret on Fly:**
```bash
fly secrets set --app repopilot-api \
  GITHUB_APP_PRIVATE_KEY="$(cat path/to/repopilot-gh.private-key.pem)"
```
