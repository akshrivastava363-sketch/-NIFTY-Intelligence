"""Aggregate only independently verified outcomes and coarse experience feedback."""
from __future__ import annotations
import json
import os
from pathlib import Path
import sys

MIN_COHORT = 30

def summarise(rows):
    """Summarise verified outcome rows; return no metrics for undersized cohorts."""
    n = len(rows)
    if n < MIN_COHORT:
        return {"sample_count": n, "publishable": False}
    return {
        "sample_count": n, "publishable": True,
        "directional_accuracy": sum(bool(r["directional_correct"]) for r in rows) / n,
        "mean_absolute_error_pct": sum(float(r["absolute_error_pct"]) for r in rows) / n,
        "range_hit_rate": sum(bool(r["range_hit"]) for r in rows) / n,
    }

def experience_summary(rows):
    """Self-reported experience is descriptive only and never joins the ground-truth set."""
    n = len(rows)
    if n < MIN_COHORT:
        return {"sample_count": n, "publishable": False}
    return {
        "sample_count": n, "publishable": True,
        "mean_usefulness": sum(int(r["usefulness"]) for r in rows) / n,
        "follow_rate": sum(bool(r["followed_forecast"]) for r in rows) / n,
        "execution_quality_counts": {k: sum(r["execution_quality"] == k for r in rows)
          for k in ("good", "acceptable", "poor", "not_executed", "not_applicable")},
        "self_reported_result_counts": {k: sum(r["self_reported_result"] == k for r in rows)
          for k in ("positive", "neutral", "negative", "not_shared")},
    }

def main():
    dsn = os.getenv("GLOBAL_LEARNING_DATABASE_URL") or os.getenv("DATABASE_URL")
    if not dsn:
        print("Global-learning database not configured; report skipped.")
        return 0
    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError:
        print("psycopg is required.", file=sys.stderr)
        return 1
    with psycopg.connect(dsn, connect_timeout=8, row_factory=dict_row) as conn:
        outcomes = conn.execute("""
          SELECT c.symbol,c.market,o.actual_direction,o.absolute_error_pct,o.range_hit,
                 (o.actual_direction = CASE WHEN c.probability_up >= c.probability_down AND c.probability_up >= c.probability_flat THEN 'UP'
                   WHEN c.probability_down >= c.probability_flat THEN 'DOWN' ELSE 'FLAT' END) AS directional_correct
          FROM global_market_contributions c JOIN global_market_contribution_outcomes o USING(contribution_id)
          WHERE c.retention_until > now() AND o.outcome_source NOT ILIKE '%unlicensed%'
          ORDER BY o.actual_date DESC
        """).fetchall()
        feedback = conn.execute("""
          SELECT usefulness,followed_forecast,execution_quality,self_reported_result
          FROM global_trade_experience_feedback WHERE retention_until > now()
          ORDER BY created_at DESC
        """).fetchall()
    by_market = {}
    by_symbol = {}
    for key_fn, target in ((lambda r:r["market"],by_market),(lambda r:r["symbol"],by_symbol)):
        for row in outcomes: target.setdefault(key_fn(row), []).append(row)
    report = {
      "generated_from": "independently recorded outcomes and separate anonymous experience aggregates",
      "ground_truth_source_policy": "unlicensed convenience-source outcomes excluded from publishable performance",
      "overall_verified": summarise(outcomes),
      "by_market_verified": {k:summarise(v) for k,v in sorted(by_market.items())},
      "by_instrument_verified": {k:summarise(v) for k,v in sorted(by_symbol.items())},
      "experience_feedback": experience_summary(feedback),
      "promotion_authorized": False,
      "note": "This report is monitoring evidence only. It does not train or promote models; candidate and incumbent must be evaluated on a sealed, identical, authoritative test set."
    }
    path = Path("site/data/learning_report.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(f"Learning report written: {len(outcomes)} verified outcome rows; {len(feedback)} experience rows.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
