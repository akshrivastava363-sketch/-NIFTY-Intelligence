# Cloudflare deployment and Neon connection

The dashboard is deployed as a Cloudflare Worker with Workers Static Assets. GitHub remains the source repository and runs the research/data-generation workflows.

## Deployment mapping

| Previous Netlify setting | Cloudflare replacement |
| --- | --- |
| Publish directory `site/` | Workers Static Assets directory `./site` in `wrangler.jsonc` |
| Static build command | No separate frontend build; GitHub Actions generates the data and Wrangler publishes `site/` |
| `netlify.toml` response headers | `site/_headers` |
| `/data/*` 60-second cache | `site/_headers` cache rule |
| Netlify Functions | `worker/index.js` routes under `/api/*` |
| Netlify `DATABASE_URL` | Cloudflare Hyperdrive binding `HYPERDRIVE` |
| Netlify `CONTRIBUTION_RATE_SECRET` | Cloudflare Worker secret with the same name |
| Netlify deploy contexts | Separate staging Worker; production deployment remains a later, explicit release step |

## Owner setup required

1. In Cloudflare, create a Hyperdrive configuration pointing to the dedicated Neon PostgreSQL database. Use Neon's pooled connection string and TLS. Do not put the connection string in GitHub, source code, or chat.
2. Add the resulting Hyperdrive ID to the `hyperdrive` binding in `wrangler.jsonc`, with binding name `HYPERDRIVE`. Until that binding exists, the four API routes deliberately return a service-unavailable response; the static dashboard can still be deployed.
3. Create a Worker secret named `CONTRIBUTION_RATE_SECRET` for the Worker `nifty-intelligence-staging`. Use a cryptographically random value of at least 32 bytes. Do not expose it in GitHub or browser code.
4. In GitHub repository Settings → Secrets and variables → Actions, add:
   - Secret: `CLOUDFLARE_API_TOKEN`, scoped to Workers Scripts: Edit (and the minimum account permission required by Wrangler).
   - Variable: `CLOUDFLARE_ACCOUNT_ID`, set to the Cloudflare account ID.
5. Run the **Cloudflare staging deployment** workflow. It deploys only the staging Worker; it does not change production.
6. After Hyperdrive and the Worker secret are configured, run database-backed integration tests for all four API routes before enabling public contribution forms.

## GitHub workflows

- `daily-forecast.yml` continues generating forecasts, market history and news, then commits the generated static files to GitHub.
- `cloudflare-deploy.yml` publishes staging when relevant files change on `cloudflare-migration`, or when manually dispatched.
- Production deployment is intentionally not configured in this migration branch.

## Security and operational notes

- Neon remains the PostgreSQL provider; Cloudflare Hyperdrive provides the Worker-to-Neon connection pool.
- The Worker reads the Cloudflare-provided `CF-Connecting-IP` header only to compute an HMAC rate-limit token. It does not persist raw IP addresses.
- No credentials are stored in this repository. The prior Netlify environment-variable listing was empty, so there were no configured values to transfer.
- The anonymous contribution and experience-feedback safeguards remain in place. Self-reported trading experience is not market ground truth.
- Keep public intake disabled until the Neon migrations, Hyperdrive binding, Worker secret and staging integration tests are complete.
- No production deployment, DNS change, domain cutover, or deletion of the existing Netlify site is performed by this branch.
