# Cloudflare deployment and Neon connection

The dashboard uses Cloudflare Workers Static Assets. GitHub Actions remains the research/data-generation and staging deployment system. Neon PostgreSQL stores anonymous global-learning data.

## Neon staging roles

The staging branch already has both migrations applied. Two least-privilege roles have been created:
- `nifty_worker`: runtime CRUD access for the four Worker API routes.
- `nifty_maintenance`: CRUD access for GitHub's scheduled instrument sync, retention, outcome verification and reporting jobs.

Use the staging branch only. Do not use the Neon owner role for either service.

## 1. Create the Cloudflare Hyperdrive configuration

In Cloudflare Dashboard:
1. Open **Workers & Pages → Hyperdrive → Create configuration**.
2. Name it `nifty-intelligence-staging-neon`.
3. Database type: PostgreSQL.
4. Host: copy the **direct/unpooled** host from the Neon staging connection details (do not append `-pooler`; Hyperdrive provides its own connection pooling).
5. Port: `5432`.
6. Database: `neondb`.
7. User: `nifty_worker`.
8. Password: use the password shown for that role in Neon's staging connection details. If it is not available, reset only the `nifty_worker` role password in the Neon staging branch, then copy the newly generated connection details.
9. TLS/SSL: required.
10. Disable Hyperdrive query caching for this transactional database.
11. Create the configuration and copy its Hyperdrive ID.

Do not paste the connection string or password into GitHub, source code, PR comments or this chat.

After creation, send me **only the non-secret Hyperdrive ID**. I can then add the `HYPERDRIVE` binding to `wrangler.jsonc` and update the PR. No database password is needed in chat.

## 2. Add the Worker secret in Cloudflare

Open **Workers & Pages → nifty-intelligence-staging → Settings → Variables and Secrets → Add**:
- Type: Secret
- Name: `CONTRIBUTION_RATE_SECRET`
- Value: generate a cryptographically random secret of at least 32 bytes (for example, 64 random hexadecimal characters using a password manager or secure generator).

Save it as a secret, not a plaintext variable. Do not reuse the Neon password.

## 3. Add GitHub Actions secrets and variable

Open the repository:
[GitHub repository Actions secrets and variables](https://github.com/akshrivastava363-sketch/-NIFTY-Intelligence/settings/secrets/actions)

Under **Repository secrets**, add:

| Name | Value |
| --- | --- |
| `CLOUDFLARE_API_TOKEN` | A Cloudflare API token with the minimum permissions needed to deploy Workers (Workers Scripts: Edit; Account Settings: Read if requested by Wrangler). Restrict it to the relevant account. |
| `GLOBAL_LEARNING_DATABASE_URL` | The Neon staging connection string for role `nifty_maintenance`, database `neondb`. Use the direct/unpooled URL for the scheduled GitHub maintenance jobs. |

Under **Repository variables**, add:

| Name | Value |
| --- | --- |
| `CLOUDFLARE_ACCOUNT_ID` | Your Cloudflare account ID. This is an identifier, not a secret. |

Use the **staging** Neon branch for `GLOBAL_LEARNING_DATABASE_URL`. Do not use the production branch or owner credentials.

## 4. Deployment and verification

Once the Hyperdrive ID is added to the Worker config and the three GitHub values plus Worker secret are set:
1. Run **Actions → Cloudflare staging deployment → Run workflow** on branch `cloudflare-migration`.
2. Check the workflow completes successfully and the Worker is available on its staging `.workers.dev` URL.
3. Run database-backed integration tests for all four API routes: `/api/contribute`, `/api/withdraw`, `/api/experience`, and `/api/withdraw-experience`.
4. Verify rate limiting, receipt withdrawal, instrument validation and database permissions.
5. Keep public intake disabled until these tests pass.

## GitHub workflows

- `daily-forecast.yml` runs research, data generation, market history/news publishing and staging learning-maintenance jobs.
- `cloudflare-deploy.yml` deploys the staging Worker on relevant changes or manual dispatch.
- Production deployment and DNS cutover are not configured.

## Security and operational notes

- Hyperdrive uses its own connection pool, so configure it with Neon's direct/unpooled endpoint rather than double-pooling through Neon's PgBouncer.
- The Worker uses `CF-Connecting-IP` only to compute a keyed HMAC rate-limit token; it does not persist raw IP addresses.
- User-submitted forecasts are not ground truth. Self-reported trading experience is a separate descriptive signal.
- Keep the existing Netlify site intact until staging has been verified and a separate production cutover is approved.
- No production deployment, DNS change, domain cutover, or Netlify deletion is part of this setup.
