# Neon PostgreSQL setup for worldwide learning

This project uses a dedicated Neon PostgreSQL project, isolated from production forecasting data.

## Architecture and migrations

- Apply migrations in order: `migrations/001_global_learning.sql`, then `migrations/002_experience_feedback.sql`.
- Cloudflare Workers use Neon through a Hyperdrive binding named `HYPERDRIVE`.
- `CONTRIBUTION_RATE_SECRET` is a separate Cloudflare Worker secret (at least 32 random bytes) used for short-lived keyed abuse throttling.
- GitHub Actions uses `GLOBAL_LEARNING_DATABASE_URL` for instrument sync, retention, outcome verification and aggregate reporting.
- Do not put credentials, connection strings, API keys or passwords in Git, browser JavaScript, issue comments or PR descriptions.

## Provisioning (owner action required)

1. Create a dedicated Neon project and database. Enable pooled connections and TLS.
2. Create a migration-owner role and a least-privilege application/maintenance role. Do not use the owner role in runtime services.
3. Apply both SQL migrations in order using the migration-owner role.
4. Create a Cloudflare Hyperdrive configuration for Neon and bind it as `HYPERDRIVE` to the staging Worker. Add `CONTRIBUTION_RATE_SECRET` as a Worker secret on the staging Worker.
5. Add `GLOBAL_LEARNING_DATABASE_URL` as a GitHub Actions repository secret, scoped to the dedicated staging database.
6. Run preview-only integration tests: contribution insert/validation/withdrawal, experience insert/withdrawal, rate limits, retention, instrument sync, and outcome verification. Do not use production credentials for tests.

## Privacy and learning boundaries

- No names, emails, account IDs, free text, exact position sizes, broker credentials or personal trade ledgers are accepted.
- Experience feedback is voluntary and anonymous. Its usefulness, follow rate, execution-quality bands and self-reported outcome are descriptive UX signals only.
- Self-reported trade results are never market ground truth and are excluded from verified forecast performance.
- User-submitted forecasts are never ground truth. Independent outcome sources are required.
- Contribution records expire after 365 days; experience feedback after 180 days. Receipt UUIDs are bearer tokens for withdrawal.
- Hosting infrastructure may still process standard connection metadata.
- A previously released aggregate model cannot necessarily be untrained after withdrawal.
- Automatic model promotion must run only in a trusted training runner against identical sealed chronological test sets, with global and regional regression gates. The report generator does not train or promote models.

## Data-source limitation

The current community outcome verifier uses Yahoo Finance via yfinance, a free, unofficial convenience source. It is explicitly labelled and excluded from publishable verified-performance reports. It must not be treated as authoritative market ground truth for model promotion. A licensed or exchange-authoritative feed and a point-in-time data policy are required for that stage.

## Current readiness

No Neon database or secrets have been provisioned by repository changes. The public endpoints must remain disabled until migrations, permissions and preview integration tests are complete. No production deploy or merge is authorised by this setup guide.
