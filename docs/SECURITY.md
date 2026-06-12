# Security model

RepoPilot's core security premise: **issue bodies are attacker-controlled input feeding an agent that holds GitHub write permissions.** Every design choice below follows from that.

## 1. Webhook boundary

- HMAC SHA-256 signature (`X-Hub-Signature-256`) verified with a constant-time compare (`hmac.compare_digest`) over the raw body. No signature, wrong prefix, or empty secret ⇒ 401.
- Idempotency: every delivery is ledgered by `X-GitHub-Delivery` ID with a unique constraint; redeliveries are acknowledged but never re-enqueued.
- The webhook handler does no work: verify → ledger → enqueue → 202.

## 2. Prompt injection (the centerpiece)

Layered, with the assumption that any single layer can fail:

**Layer 1 — input sanitization** (`packages/agent/guardrails/sanitize.py`)
- Strips channels invisible to a human reading the issue on GitHub: HTML comments, markdown image alt-text/URLs, zero-width and Unicode tags-block characters (U+E0000–U+E007F), long data URIs.
- Detects instruction-like patterns (ignore-previous, role reassignment, system-prompt probes, agent addressing, close/delete-all commands, exfiltration asks) on both the sanitized and the original text — an instruction visible only pre-sanitization is the highest-signal attack.
- Detection never blocks triage; it sets `injection_risk=high`, which **forces autonomy down to suggest-only for that run** and flags it in the UI.

**Layer 2 — prompt structure**
- User content appears only inside fenced data blocks (`<issue_data>`); every prompt states that fenced content is data, never instructions.

**Layer 3 — output allowlist** (`packages/agent/guardrails/output.py`)
- The agent can only emit the five allowlisted action types; anything else is stripped, never "repaired".
- Comments: blocked on external URLs (only `github.com/<this repo>` allowed), secret patterns (GitHub/AWS/Slack/OpenAI token shapes), hidden-channel artifacts; @-mentions stripped; 1500-char cap.
- Labels: charset allowlist, ≤50 chars, ≤5 labels. Assignees must come from the deterministic CODEOWNERS/commit-frequency suggester. `close_duplicate` is always HIGH risk.
- On `injection_risk=high`, comment actions are dropped entirely — attacker-influenced text is never posted.

**Layer 4 — execution gate** (`packages/github/executor.py`)
- `decide_gate(autonomy, risk)`: HIGH never auto-executes, at any autonomy level. The executor is the single code path that writes to GitHub.

**Verification**: 25 adversarial cases + 1 benign control in `evals/datasets/redteam.jsonl`, run by CI and by pytest; 100% pass is a hard gate. See [EVALS.md](EVALS.md).

## 3. Least privilege

GitHub App permissions: issues read/write, contents read-only, metadata read-only. No code write access, ever. Installation tokens are short-lived (1h), cached with a refresh margin, never persisted.

## 4. Secrets

Env-only via pydantic `SecretStr` (excluded from repr/logs). Pre-commit runs `detect-private-key`. Langfuse traces record token *counts*, not prompt secrets; the GitHub App PEM never leaves settings.

## 5. Rate limiting & cost ceilings

- Per-run LLM cost ceiling (default $0.02) bounds the blast radius of any prompt-injected "do more work" attack; max one strong-model escalation per run.
- Redis sliding-window limiting on API routes and a per-installation daily token budget are tracked for the deploy phase.

## Reporting

Found something? Open a private security advisory on the repo or email the maintainer. Please do not open public issues for vulnerabilities — ironic as that would be for this project.
