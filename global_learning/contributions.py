"""Validation and robust aggregation for voluntary anonymous forecasts.

Raw contributions are evidence, never ground truth. They must be matched to
independently verified market outcomes before any training use.
"""
from __future__ import annotations
from datetime import date, datetime, timezone, timedelta
import math
import re
from statistics import median
from typing import Any

SYMBOL_RE = re.compile(r"^[A-Z0-9^._=-]{1,32}$")
MARKET_RE = re.compile(r"^[A-Za-z0-9 .&'-]{2,48}$")
CURRENCIES = {"USD", "INR", "GBP", "EUR", "JPY", "HKD", "CNY", "KRW", "AUD", "CHF", "CAD", "SGD"}
DIRECTIONS = ("DOWN", "FLAT", "UP")
ALLOWED_FIELDS = {"symbol", "market", "currency", "forecast_date", "horizon", "reference_close", "predicted_close", "range_low", "range_high", "probabilities", "consent"}

class ContributionError(ValueError):
    """A contribution is invalid or fails a safety rule."""

def normalize_contribution(payload: dict[str, Any], *, instrument: dict[str, str] | None = None, today: date | None = None) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ContributionError("A JSON object is required.")
    if set(payload) - ALLOWED_FIELDS:
        raise ContributionError("Unexpected fields are not accepted; personal information must not be submitted.")
    if payload.get("consent") is not True:
        raise ContributionError("Explicit consent is required.")
    symbol = str(payload.get("symbol", "")).strip().upper()
    market = str(payload.get("market", "")).strip()
    currency = str(payload.get("currency", "")).strip().upper()
    if not SYMBOL_RE.fullmatch(symbol) or not MARKET_RE.fullmatch(market) or currency not in CURRENCIES:
        raise ContributionError("Instrument, market or currency is invalid.")
    if instrument and (symbol != instrument.get("symbol") or market != instrument.get("market") or currency != instrument.get("currency")):
        raise ContributionError("Instrument metadata does not match the supported market universe.")
    horizon = payload.get("horizon", "next_session")
    if horizon != "next_session":
        raise ContributionError("Only next-session forecasts are currently accepted.")
    try:
        forecast_day = date.fromisoformat(str(payload.get("forecast_date", "")))
    except (TypeError, ValueError):
        raise ContributionError("Forecast date must use YYYY-MM-DD.") from None
    today = today or datetime.now(timezone.utc).date()
    if forecast_day < today - timedelta(days=7) or forecast_day > today + timedelta(days=1):
        raise ContributionError("Forecast date is outside the accepted submission window.")
    def positive(name: str) -> float:
        try: value = float(payload[name])
        except (KeyError, TypeError, ValueError): raise ContributionError(f"{name} must be a number.") from None
        if not math.isfinite(value) or value <= 0 or value > 1e15:
            raise ContributionError(f"{name} must be a finite positive number.")
        return value
    reference, predicted = positive("reference_close"), positive("predicted_close")
    low, high = positive("range_low"), positive("range_high")
    if not low <= predicted <= high or high / low > 1.5:
        raise ContributionError("The predicted close must lie inside a plausible positive range.")
    probs = payload.get("probabilities")
    if not isinstance(probs, dict) or set(probs) != set(DIRECTIONS):
        raise ContributionError("Provide DOWN, FLAT and UP probabilities.")
    try: values = {k: float(probs[k]) for k in DIRECTIONS}
    except (TypeError, ValueError): raise ContributionError("Probabilities must be numeric.") from None
    if any(not math.isfinite(v) or v < 0 or v > 1 for v in values.values()) or abs(sum(values.values()) - 1.0) > 0.02:
        raise ContributionError("Probabilities must be between zero and one and sum to 1.0 (±0.02).")
    total = sum(values.values())
    values = {k: v / total for k, v in values.items()}
    return {"symbol": symbol, "market": market, "currency": currency,
        "forecast_date": forecast_day.isoformat(), "horizon": horizon,
        "reference_close": reference, "predicted_close": predicted,
        "range_low": low, "range_high": high, "probabilities": values,
        "consent": True}

def aggregate_consensus(rows: list[dict[str, Any]], *, minimum_contributions: int = 20) -> dict[str, Any] | None:
    """Return a robust cohort feature only after the minimum cohort is reached.

    This function deliberately does not call consensus a truth label. It uses
    medians to reduce outlier influence and exposes cohort size for audit.
    """
    if len(rows) < minimum_contributions:
        return None
    symbols = {r["symbol"] for r in rows}; dates = {r["forecast_date"] for r in rows}
    if len(symbols) != 1 or len(dates) != 1:
        raise ContributionError("Consensus rows must describe one instrument and forecast date.")
    return {"symbol": next(iter(symbols)), "forecast_date": next(iter(dates)),
        "contribution_count": len(rows),
        "median_predicted_return": median(r["predicted_close"] / r["reference_close"] - 1 for r in rows),
        "median_probabilities": {k: median(r["probabilities"][k] for r in rows) for k in DIRECTIONS},
        "use_as_training_feature_only": True,
        "requires_verified_market_outcome": True}
