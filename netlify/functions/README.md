# Anonymous global-learning endpoints

## Forecast contributions

POST `/.netlify/functions/contribute`. Requires explicit consent and accepts only forecast fields. No names, emails, account IDs, free text or brokerage credentials. Receipt UUID supports withdrawal via POST `/.netlify/functions/withdraw`.

## Optional trading-experience feedback

POST `/.netlify/functions/experience`. Required fields: supported `symbol`, `forecast_date`, `usefulness` (1–5), `followed_forecast` (boolean), `execution_quality` (coarse category), `self_reported_result` (coarse category), `slippage_band` (coarse category), and explicit `consent: true`.

The endpoint rejects unknown fields, including names, emails, account IDs, free text, exact trade sizes, exact entry/exit prices and broker credentials. It returns a UUID receipt. POST `/.netlify/functions/withdraw-experience` with `{"receipt":"<uuid>"}` deletes the feedback. Keep receipts private.

Self-reported trade outcomes are experience signals only. They are never used as market truth or as direct model labels. Aggregated reports suppress cohorts smaller than 30.

## Database and secrets

Apply `migrations/001_global_learning.sql` and `migrations/002_experience_feedback.sql` in order. Netlify requires `DATABASE_URL` and `CONTRIBUTION_RATE_SECRET`, scoped to deploy previews first. GitHub Actions uses `GLOBAL_LEARNING_DATABASE_URL` for maintenance and aggregate reporting. Use a dedicated Neon database, pooled TLS connections, and least-privilege roles. Never put credentials in Git or chat.

Forecast contributions expire after 365 days; experience feedback expires after 180 days. Hosting infrastructure may still process standard connection metadata. Withdrawal cannot guarantee unlearning from previously released aggregate models.
