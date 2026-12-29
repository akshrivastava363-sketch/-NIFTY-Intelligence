import pandas as pd

from nifty_intelligence.multi_asset import evaluate_pending, calibration_for, history_summary


def test_prediction_is_evaluated_against_first_later_completed_session():
    frame = pd.DataFrame(
        {"Close": [100.0, 102.0, 103.0]},
        index=pd.to_datetime(["2025-01-02", "2025-01-03", "2025-01-06"]),
    )
    records = [{
        "forecast_date": "2025-01-02",
        "symbol": "TEST",
        "reference_close": 100.0,
        "predicted_close": 101.0,
        "range_low": 100.5,
        "range_high": 101.5,
        "decision": "UP",
        "probabilities": {"UP": 0.7, "FLAT": 0.2, "DOWN": 0.1},
        "raw_predicted_return": 0.01,
        "outcome": None,
    }]
    evaluate_pending(records, {"TEST": frame})
    outcome = records[0]["outcome"]
    assert outcome["actual_date"] == "2025-01-03"
    assert outcome["actual_close"] == 102.0
    assert outcome["actual_direction"] == "UP"
    assert outcome["directional_correct"] is True
    assert outcome["signal_correct"] is True
    assert outcome["range_hit"] is False
    assert round(outcome["absolute_error_pct"], 4) == 0.01


def test_pending_forecast_is_not_scored_without_a_later_bar():
    frame = pd.DataFrame({"Close": [100.0]}, index=pd.to_datetime(["2025-01-02"]))
    records = [{
        "forecast_date": "2025-01-02", "symbol": "TEST",
        "reference_close": 100.0, "predicted_close": 101.0,
        "range_low": 99.0, "range_high": 102.0,
        "decision": "UP", "probabilities": {"UP": 0.7, "FLAT": 0.2, "DOWN": 0.1},
        "outcome": None,
    }]
    evaluate_pending(records, {"TEST": frame})
    assert records[0]["outcome"] is None


def test_calibration_uses_completed_residuals_only():
    records = [
        {"symbol": "TEST", "raw_predicted_return": 0.01,
         "outcome": {"actual_return": 0.02}},
        {"symbol": "TEST", "raw_predicted_return": 0.02,
         "outcome": None},
    ]
    result = calibration_for(records, "TEST")
    assert result["observations"] == 1
    assert abs(result["mean_return_residual"] - 0.01) < 1e-12


def test_history_summary_separates_direction_and_price_error():
    records = [{
        "symbol": "TEST",
        "outcome": {
            "directional_correct": True, "signal_correct": None,
            "absolute_error_pct": 0.005, "range_hit": True, "brier_score": 0.1,
        },
    }]
    summary = history_summary(records)
    assert summary["overall"]["evaluated"] == 1
    assert summary["overall"]["directional_accuracy"] == 1.0
    assert summary["overall"]["signal_accuracy"] is None
    assert summary["overall"]["range_hit_rate"] == 1.0
