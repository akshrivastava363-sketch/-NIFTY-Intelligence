"""Strict, deterministic promotion gates for candidate forecasting models."""
from __future__ import annotations
from typing import Any

REQUIRED_METRICS = ("directional_accuracy", "mean_absolute_error", "brier_score")

def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if 0.0 <= number <= 1.0 else None

def evaluate_candidate(
    candidate: dict[str, Any],
    incumbent: dict[str, Any],
    *,
    min_samples: int = 250,
    min_region_samples: int = 50,
    min_direction_gain: float = 0.005,
    max_mae_regression: float = 0.02,
    max_brier_regression: float = 0.02,
) -> dict[str, Any]:
    """Approve only comparable, sufficiently sampled candidates with no material regressions.

    The trusted evaluation runner supplies these metrics. Public submissions are
    never allowed to call this gate or write to the model registry.
    """
    reasons: list[str] = []
    if not candidate.get("candidate_version") or not incumbent.get("candidate_version"):
        reasons.append("Both model versions are required.")
    elif candidate.get("candidate_version") == incumbent.get("candidate_version"):
        reasons.append("Candidate and incumbent versions must differ.")
    if not candidate.get("evaluation_protocol") or candidate.get("evaluation_protocol") != incumbent.get("evaluation_protocol"):
        reasons.append("Candidate and incumbent must use the same named evaluation protocol.")
    if not candidate.get("test_set_id") or candidate.get("test_set_id") != incumbent.get("test_set_id"):
        reasons.append("Candidate and incumbent must be evaluated on the same sealed test set.")
    if candidate.get("leakage_checks_passed") is not True:
        reasons.append("Candidate leakage checks have not passed.")
    if candidate.get("data_integrity_passed") is not True:
        reasons.append("Candidate data-integrity checks have not passed.")

    try:
        candidate_n, incumbent_n = int(candidate.get("sample_count", 0)), int(incumbent.get("sample_count", -1))
    except (TypeError, ValueError):
        candidate_n, incumbent_n = 0, -1
    if candidate_n < min_samples or candidate_n != incumbent_n:
        reasons.append(f"Both models must use the same test sample count, with at least {min_samples} observations.")

    cm = candidate.get("metrics") if isinstance(candidate.get("metrics"), dict) else {}
    im = incumbent.get("metrics") if isinstance(incumbent.get("metrics"), dict) else {}
    metric_values: dict[str, tuple[float, float]] = {}
    for key in REQUIRED_METRICS:
        cv, iv = _number(cm.get(key)), _number(im.get(key))
        if cv is None or iv is None:
            reasons.append(f"Missing or invalid metric: {key}.")
        else:
            metric_values[key] = (cv, iv)
    if "directional_accuracy" in metric_values:
        cv, iv = metric_values["directional_accuracy"]
        if cv < iv + min_direction_gain:
            reasons.append("Directional accuracy did not improve by the required margin.")
    if "mean_absolute_error" in metric_values:
        cv, iv = metric_values["mean_absolute_error"]
        if cv > iv * (1 + max_mae_regression):
            reasons.append("Mean absolute price error regressed beyond tolerance.")
    if "brier_score" in metric_values:
        cv, iv = metric_values["brier_score"]
        if cv > iv * (1 + max_brier_regression):
            reasons.append("Probability calibration regressed beyond tolerance.")

    candidate_regions = candidate.get("regional_metrics") if isinstance(candidate.get("regional_metrics"), dict) else {}
    incumbent_regions = incumbent.get("regional_metrics") if isinstance(incumbent.get("regional_metrics"), dict) else {}
    if not candidate_regions or set(candidate_regions) != set(incumbent_regions):
        reasons.append("Matching regional evaluation metrics are required.")
    else:
        for region, metrics in candidate_regions.items():
            old = incumbent_regions.get(region)
            if not isinstance(metrics, dict) or not isinstance(old, dict):
                reasons.append(f"Regional metrics are missing or invalid: {region}.")
                continue
            try:
                new_n, old_n = int(metrics.get("sample_count", 0)), int(old.get("sample_count", -1))
            except (TypeError, ValueError):
                new_n, old_n = 0, -1
            if new_n < min_region_samples or new_n != old_n:
                reasons.append(f"Regional sample count is insufficient or incomparable: {region}.")
            new_dir, old_dir = _number(metrics.get("directional_accuracy")), _number(old.get("directional_accuracy"))
            new_mae, old_mae = _number(metrics.get("mean_absolute_error")), _number(old.get("mean_absolute_error"))
            if None in (new_dir, old_dir, new_mae, old_mae):
                reasons.append(f"Regional metrics are missing or outside valid bounds: {region}.")
                continue
            if new_mae > old_mae * (1 + max_mae_regression):
                reasons.append(f"Regional price-error regression exceeds tolerance: {region}.")
            if new_dir < old_dir - 0.02:
                reasons.append(f"Regional directional accuracy regression exceeds 2 percentage points: {region}.")

    return {
        "approved": not reasons,
        "status": "approved" if not reasons else "rejected",
        "candidate_version": candidate.get("candidate_version"),
        "incumbent_version": incumbent.get("candidate_version"),
        "reasons": reasons,
        "checks": {
            "same_test_set": bool(candidate.get("test_set_id") and candidate.get("test_set_id") == incumbent.get("test_set_id")),
            "leakage_checks_passed": candidate.get("leakage_checks_passed") is True,
            "data_integrity_passed": candidate.get("data_integrity_passed") is True,
            "minimum_samples": min_samples,
            "minimum_regional_samples": min_region_samples,
            "regional_specialisation_checked": bool(candidate_regions),
        },
    }
