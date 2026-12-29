# Market Intelligence

Free educational market research covering a curated starter universe of Indian and international stocks and market indices. The dashboard is static on Netlify; Python data collection and modelling run in GitHub Actions.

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

Netlify publishes the `site/` directory using `netlify.toml`. GitHub Actions generates `site/data/markets.json` alongside the original NIFTY forecast and evaluation files. Once GitHub continuous deployment is connected to the Netlify project, a successful data commit triggers a fresh static deployment.

## Safety and interpretation

This project is for general market understanding and education. It is not investment advice, a trading strategy, a guarantee or a recommendation to buy/sell/hold. It does not place trades. Validate any decision independently and account for fees, taxes, slippage, liquidity and risk.
