# Market Intelligence

Free educational market research covering a curated starter universe of Indian and international stocks and market indices. The dashboard is served by Cloudflare Workers Static Assets; Python data collection and modelling run in GitHub Actions.

## Coverage

The starter universe is configured in `nifty_intelligence/universe.py`. It currently includes Indian broad/sector indices and selected liquid NSE companies; major US indices and selected large-cap companies; selected UK, German, French and Eurozone indices/companies; and selected Japan, Hong Kong, China, Korea and Australia indices/companies.

This is **not every listed company or every exchange**. Free public data does not provide a dependable, unlimited, comprehensive global securities master. The universe is explicit and can be expanded by adding a Yahoo Finance symbol and its market metadata. Instruments whose data is missing, stale, unsupported or insufficient are marked unavailable; no prediction is fabricated.

## Forecast methodology

Each instrument is processed independently using its own daily adjusted OHLCV history. Features include trailing returns, realised volatility, daily range, opening gap, close location, volume change and calendar features. A Random Forest classifier estimates DOWN / FLAT / UP probabilities, while a separate regressor estimates next-session return and an empirical range.

The most recent chronological holdout period is kept out of model fitting for the displayed accuracy and error metrics. The model is then refit on all available history to produce the next-available-session estimate. A directional label is shown only when the top estimated class is UP or DOWN and its estimated probability meets the confidence threshold; otherwise it abstains. Probabilities are model estimates, not guaranteed calibrated probabilities. Holdout accuracy is historical and does not imply future performance.

## Free data limitations

The multi-market scanner uses Yahoo Finance through the community `yfinance` Python package. This is a free convenience source, not a licensed exchange feed. Symbols, history, timestamps, corporate-action adjustments and availability can vary; feeds may be delayed, incomplete, revised, rate-limited or unavailable. It should not be treated as an exchange-authoritative quote service. The application makes no paid-data API calls and has no broker/order integration.

The daily GitHub Actions workflow runs around 08:30 India time on weekdays. Since exchanges have different time zones and holidays, each instrument forecast uses its latest available daily bar and is labelled as a next-available-session estimate; it is not guaranteed to be pre-market for every exchange. Check the displayed last-close date before interpreting a result.

## Run locally

Python 3.11 recommended.

```bash
pip install -r requirements.txt
python -m nifty_intelligence.cli markets
```

The multi-market command writes `site/data/markets.json`. The original NIFTY 50-specific research pipeline remains available:

```bash
python -m nifty_intelligence.cli collect
python -m nifty_intelligence.cli train
python -m nifty_intelligence.cli predict
```

## Dashboard deployment

Cloudflare Workers publishes the `site/` directory using `wrangler.jsonc`; response headers are defined in `site/_headers`. GitHub Actions generates `site/data/markets.json` alongside the original NIFTY forecast and evaluation files. The Cloudflare staging workflow publishes relevant changes from the `cloudflare-migration` branch.

## Safety and interpretation

This project is for general market understanding and education. It is not investment advice, a trading strategy, a guarantee or a recommendation to buy/sell/hold. It does not place trades. Validate any decision independently and account for fees, taxes, slippage, liquidity and risk.


## Worldwide collaborative learning foundation (in development)

The global-learning work is being developed on the separate branch `global-learning-foundation`; it is not yet part of the production website. The first milestone adds:

- An anonymous forecast contribution form and Cloudflare Worker API endpoint.
- A PostgreSQL schema for supported instruments, contributions, independently recorded outcomes, model versions, audit events and short-lived abuse throttles.
- Strict contribution validation; submissions contain no name, email, account ID, free text or brokerage credentials.
- Receipt-based withdrawal from future learning use.
- Robust cohort aggregation that is explicitly a feature only, never a ground-truth label.
- A deterministic model-promotion gate requiring a sealed shared test set, leakage and data-integrity checks, minimum sample count, global metric improvement and regional regression limits.
- A universe synchronisation script for the supported instruments.

### Provisioning required before public intake works

1. Provision a dedicated PostgreSQL database and apply `migrations/001_global_learning.sql`.
2. Configure a Cloudflare Hyperdrive binding named `HYPERDRIVE` for Neon and a Worker secret `CONTRIBUTION_RATE_SECRET` (a long random secret). Do not expose either in browser code or Git.
3. Configure GitHub Actions secret `GLOBAL_LEARNING_DATABASE_URL` for supported-instrument synchronisation.
4. Deploy the Cloudflare staging Worker and verify intake, rate limiting and receipt-based withdrawal in a staging environment before production.

Until those steps are completed, the public contribution form is not operational. The database is not provisioned by these code changes, and no user contributions are being collected.

### Learning and privacy boundaries

Anonymous contribution records do not contain personal identity fields. Cloudflare infrastructure may still process ordinary connection metadata; the endpoint uses a keyed, short-lived HMAC of the request IP for abuse throttling and does not persist the raw IP. A receipt UUID lets a contributor delete a submission from future use. Data already incorporated into a released aggregate model cannot necessarily be unlearned.

User forecasts are never treated as market truth. They may only become cohort features after minimum-cohort and quality checks, and they must be matched against separately verified market outcomes before any supervised-learning use. Model promotion is automatic only after the deterministic gate passes; failed candidates remain rejected and the incumbent remains active. Regional performance is evaluated independently.

Anonymous contribution records have a default 365-day retention period; a daily cleanup job deletes expired contributions and expired rate-limit tokens. The retention period can be changed in the database migration after a privacy and operational review.

### Outcome verification milestone

The scheduled workflow now runs `global_learning.verify_outcomes` against eligible contributions after their forecast date. It matches each forecast to the first available subsequent completed daily close from Yahoo Finance, records the actual close, direction, absolute percentage error and range-hit result, and records the data source with the outcome. Verification is idempotent and unavailable symbols are skipped rather than assigned fabricated outcomes.

Yahoo Finance via yfinance is a free convenience source, not an exchange-authoritative or licensed market feed. These outcomes are therefore source-labelled and should not be used for model promotion until the market-data source has been independently cross-checked and approved. The verifier is an outcome-recording milestone, not a global/regional model-training or deployment pipeline.

### Remaining owner and engineering gates

- Provision Neon, apply the migrations, configure Cloudflare Hyperdrive and Worker secrets using `global_learning/CLOUDFLARE_SETUP.md`.
- Run staging integration tests for contribution, withdrawal, rate limiting, instrument sync, retention and outcome verification.
- Select and approve a licensed or otherwise suitably authoritative cross-market outcome source.
- Build the trusted global/regional training and sealed-test evaluation runner, including model artifact storage, reproducibility, audit logging and rollback.
- Complete security review and human review before enabling public intake or any production model release.
