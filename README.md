# NIFTY Intelligence

Pre-market NIFTY 50 research backend. It emits calibrated UP/DOWN/FLAT probabilities, an abstain-or-predict decision, and an empirical closing-price interval.

## Run locally
Python 3.11 recommended.
1. Create and activate a virtual environment.
2. Install dependencies: pip install -r requirements.txt
3. Copy .env.example to .env.
4. Download history: python -m nifty_intelligence.cli collect
5. Train and validate: python -m nifty_intelligence.cli train
6. Generate a forecast: python -m nifty_intelligence.cli predict

Use --force with predict only for controlled testing. Normal forecasts are rejected after the configured cutoff.

## Method and safeguards
Default cutoff: 08:50 Asia/Kolkata. Features for Indian session D use completed NIFTY/India VIX observations no later than the previous Indian session and overseas/FX/commodity daily closes no later than D-1. Same-day NIFTY close, India VIX close, FII/DII closing data, and post-cutoff values are not features.

Targets are UP, DOWN, or FLAT, where FLAT is a configurable return band. Candidate models are Logistic Regression, Random Forest, Extra Trees, and HistGradientBoosting. Selection uses chronological expanding-window out-of-fold predictions, balanced accuracy, and Brier score. Confidence-based abstention and price-error intervals are estimated from out-of-fold data.

## Data caveat
The default adapter uses Yahoo Finance via yfinance: ^NSEI, ^INDIAVIX, ^GSPC, ^IXIC, ^DJI, CL=F, and INR=X. This is a free convenience source, not a licensed exchange feed. It can be delayed, revised, incomplete, rate-limited, or unavailable. A dependable production deployment should use a licensed broker/exchange feed with point-in-time timestamps. FII/DII, GIFT NIFTY, derivatives/OI/PCR, breadth, and sector data are not fabricated or assumed available.

## Validation
Training writes artifacts/evaluation.json with fold dates, sample counts, accuracy, balanced accuracy, macro-F1, Brier score, log loss, abstention coverage, and interval diagnostics. No accuracy is claimed before a real run. Historical metrics do not guarantee future performance. Include costs and slippage before assessing a strategy.

## Automation
GitHub Actions runs weekdays at 03:00 UTC (08:30 IST; forecast cutoff 08:50) and can be manually triggered. Scheduled jobs can be delayed; the prediction command checks local time and source freshness. The workflow uploads forecast/report artifacts and does not place trades.

## Commands
- collect [--start YYYY-MM-DD]
- train
- predict [--force]
- evaluate --date YYYY-MM-DD

Forecasts are saved to predictions/. Evaluation is separate and requires a completed daily close. No trading or order placement is implemented.

## Netlify dashboard
The responsive dashboard is published from the `site/` directory. Netlify build configuration is in `netlify.toml`. Connect this public GitHub repository to the Netlify project `nifty-intelligence-zs8l` with:
- Production branch: `main`
- Build command: `echo "Publishing NIFTY Intelligence dashboard"`
- Publish directory: `site`

After a successful daily forecast, GitHub Actions writes the latest forecast to `site/data/latest.json` and the out-of-fold training report to `site/data/evaluation.json`, then pushes the update. That push triggers the Netlify production deploy when Git continuous deployment is connected. The first dashboard visit will show an awaiting-data state until the first complete live run publishes these files.

The Netlify site is a static dashboard; Python model training and forecasting remain in GitHub Actions. Netlify does not execute the Python model. No broker integration, order placement, or trading is enabled.
