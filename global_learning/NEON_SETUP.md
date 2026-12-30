# Neon PostgreSQL setup for worldwide learning

Neon is the PostgreSQL provider. Cloudflare Workers use Hyperdrive for pooled runtime connections; GitHub Actions uses a direct staging connection for scheduled maintenance.

## Staging database status

The dedicated Neon project has a `staging` branch. Both repository migrations have been applied and the expected seven tables verified.

Two least-privilege roles have been created on staging:
- `nifty_worker`: used by Cloudflare Worker API routes.
- `nifty_maintenance`: used by GitHub Actions instrument sync, retention, outcome verification and aggregate reporting.

Neither service should use the database owner role. Production branch remains separate and unchanged.

## Connection guidance

- **Cloudflare Hyperdrive:** use the Neon direct/unpooled staging endpoint. Hyperdrive provides its own connection pooling; do not add Neon's `-pooler` suffix.
- **GitHub scheduled maintenance:** use the direct/unpooled connection string for role `nifty_maintenance` as `GLOBAL_LEARNING_DATABASE_URL`.
- TLS must be required.
- Never commit or paste passwords or connection strings into source code, PR comments or chat.

## Migrations

The staging branch has these migrations applied in order:
1. `migrations/001_global_learning.sql`
2. `migrations/002_experience_feedback.sql`

Any future schema changes must be reviewed, tested on staging, and committed as migrations before production application.

## Remaining setup

1. Create the Cloudflare Hyperdrive configuration using the `nifty_worker` staging role and bind it as `HYPERDRIVE`.
2. Add the Worker secret `CONTRIBUTION_RATE_SECRET`.
3. Add GitHub Actions secrets `CLOUDFLARE_API_TOKEN` and `GLOBAL_LEARNING_DATABASE_URL`, plus variable `CLOUDFLARE_ACCOUNT_ID`.
4. Run staging deployment and DB-backed tests for all four Worker API routes and scheduled maintenance commands.

See [CLOUDFLARE_SETUP.md](CLOUDFLARE_SETUP.md) for the exact dashboard steps.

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
