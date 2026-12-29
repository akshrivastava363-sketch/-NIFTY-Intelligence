"""Verify submitted forecasts against the first completed daily close after forecast_date.

Yahoo Finance is the project's existing free convenience source, not an exchange-authoritative
feed. Outcomes are labelled with that source and are never inferred from contributors.
"""
from __future__ import annotations

from datetime import date, timedelta
import os
import sys

FLAT_BAND = 0.001  # 0.10% around the contributor's reference close


def classify_direction(reference_close: float, actual_close: float, flat_band: float = FLAT_BAND) -> str:
    if reference_close <= 0 or actual_close <= 0 or not 0 <= flat_band < 1:
        raise ValueError("Prices must be positive and flat_band must be in [0, 1).")
    if actual_close > reference_close * (1 + flat_band):
        return "UP"
    if actual_close < reference_close * (1 - flat_band):
        return "DOWN"
    return "FLAT"


def main() -> int:
    dsn = os.getenv("GLOBAL_LEARNING_DATABASE_URL") or os.getenv("DATABASE_URL")
    if not dsn:
        print("Global-learning database not configured; outcome verification skipped.")
        return 0
    try:
        import psycopg
        import yfinance as yf
    except ImportError:
        print("psycopg and yfinance are required for outcome verification.", file=sys.stderr)
        return 1

    # A forecast is eligible only after its forecast date has passed. The first
    # subsequent completed bar is the next-session outcome; no same-day bar is used.
    with psycopg.connect(dsn, connect_timeout=8) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT c.contribution_id, c.symbol, c.forecast_date, c.reference_close,
                       c.predicted_close, c.range_low, c.range_high
                FROM global_market_contributions c
                LEFT JOIN global_market_contribution_outcomes o USING (contribution_id)
                WHERE o.contribution_id IS NULL AND c.forecast_date < CURRENT_DATE
                ORDER BY c.forecast_date, c.symbol
                LIMIT 2000
            """)
            pending = cur.fetchall()

    verified = skipped = 0
    for contribution_id, symbol, forecast_date, reference, predicted, low, high in pending:
        try:
            frame = yf.download(
                symbol,
                start=(forecast_date + timedelta(days=1)).isoformat(),
                end=(date.today() + timedelta(days=1)).isoformat(),
                auto_adjust=False,
                progress=False,
                threads=False,
            )
            if frame is None or frame.empty:
                skipped += 1
                continue
            # yfinance may return a one-symbol MultiIndex frame.
            if hasattr(frame.columns, "nlevels") and frame.columns.nlevels > 1:
                frame.columns = frame.columns.get_level_values(0)
            frame = frame.dropna(subset=["Close"]).sort_index()
            if frame.empty:
                skipped += 1
                continue
            actual_date = frame.index[0].date()
            actual_close = float(frame.iloc[0]["Close"])
            direction = classify_direction(float(reference), actual_close)
            total_range = bool(float(low) <= actual_close <= float(high))
            absolute_error_pct = abs(actual_close - float(predicted)) / actual_close
            with psycopg.connect(dsn, connect_timeout=8) as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO global_market_contribution_outcomes
                          (contribution_id, actual_date, actual_close, actual_direction,
                           absolute_error_pct, range_hit, outcome_source)
                        VALUES (%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (contribution_id) DO NOTHING
                    """, (contribution_id, actual_date, actual_close, direction,
                          absolute_error_pct, total_range, "Yahoo Finance via yfinance; unlicensed convenience data"))
            verified += 1
        except Exception as exc:
            # One unavailable symbol must not prevent other instruments being checked.
            print(f"Outcome verification skipped for {symbol}: {type(exc).__name__}", file=sys.stderr)
            skipped += 1

    print(f"Outcome verification complete: {verified} recorded, {skipped} skipped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
