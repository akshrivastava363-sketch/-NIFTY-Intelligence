from datetime import date
import pytest
from global_learning.contributions import ContributionError, normalize_contribution, aggregate_consensus
from global_learning.model_gate import evaluate_candidate

BASE = {"symbol":"AAPL","market":"United States","currency":"USD","forecast_date":"2026-12-29","horizon":"next_session","reference_close":100,"predicted_close":102,"range_low":99,"range_high":104,"probabilities":{"DOWN":0.2,"FLAT":0.3,"UP":0.5},"consent":True}
INSTRUMENT = {"symbol":"AAPL","market":"United States","currency":"USD"}

def test_contribution_is_normalized_without_identity_fields():
    row=normalize_contribution(BASE,instrument=INSTRUMENT,today=date(2026,12,29))
    assert row["symbol"]=="AAPL" and row["consent"] is True
    assert "email" not in row and "name" not in row and "ip" not in row
    assert sum(row["probabilities"].values())==pytest.approx(1.0)

def test_contribution_rejects_personal_or_unexpected_fields():
    with pytest.raises(ContributionError): normalize_contribution({**BASE,"email":"user@example.com"},today=date(2026,12,29))

def test_contribution_requires_explicit_consent():
    with pytest.raises(ContributionError): normalize_contribution({**BASE,"consent":False},today=date(2026,12,29))

def test_contribution_rejects_invalid_probability_distribution():
    with pytest.raises(ContributionError): normalize_contribution({**BASE,"probabilities":{"DOWN":0.8,"FLAT":0.8,"UP":0.8}},today=date(2026,12,29))

def test_consensus_requires_minimum_cohort_and_is_feature_only():
    rows=[normalize_contribution(BASE,instrument=INSTRUMENT,today=date(2026,12,29)) for _ in range(20)]
    assert aggregate_consensus(rows,minimum_contributions=20)["use_as_training_feature_only"] is True
    assert aggregate_consensus(rows[:19],minimum_contributions=20) is None

def test_candidate_model_requires_same_sealed_test_set_and_passes_quality_gates():
    incumbent={"candidate_version":"v1","evaluation_protocol":"walk-forward-v1","test_set_id":"sealed-2026q4","sample_count":300,"metrics":{"directional_accuracy":0.55,"mean_absolute_error":0.02,"brier_score":0.19},"regional_metrics":{"India":{"sample_count":100,"directional_accuracy":0.54,"mean_absolute_error":0.02}}}
    candidate={**incumbent,"candidate_version":"v2","leakage_checks_passed":True,"data_integrity_passed":True,"metrics":{"directional_accuracy":0.57,"mean_absolute_error":0.0201,"brier_score":0.19},"regional_metrics":{"India":{"sample_count":100,"directional_accuracy":0.55,"mean_absolute_error":0.0201}}}
    assert evaluate_candidate(candidate,incumbent)["approved"] is True
    candidate["test_set_id"]="different"
    assert evaluate_candidate(candidate,incumbent)["approved"] is False

def test_candidate_rejected_for_regional_regression():
    incumbent={"candidate_version":"v1","evaluation_protocol":"wf","test_set_id":"sealed","sample_count":300,"metrics":{"directional_accuracy":0.55,"mean_absolute_error":0.02,"brier_score":0.19},"regional_metrics":{"India":{"sample_count":100,"directional_accuracy":0.55,"mean_absolute_error":0.02}}}
    candidate={**incumbent,"candidate_version":"v2","leakage_checks_passed":True,"data_integrity_passed":True,"metrics":{"directional_accuracy":0.57,"mean_absolute_error":0.02,"brier_score":0.19},"regional_metrics":{"India":{"sample_count":100,"directional_accuracy":0.50,"mean_absolute_error":0.02}}}
    assert evaluate_candidate(candidate,incumbent)["approved"] is False


def test_candidate_rejected_when_regional_sample_is_too_small():
    incumbent={"candidate_version":"v1","evaluation_protocol":"wf","test_set_id":"sealed","sample_count":300,"metrics":{"directional_accuracy":0.55,"mean_absolute_error":0.02,"brier_score":0.19},"regional_metrics":{"India":{"sample_count":100,"directional_accuracy":0.55,"mean_absolute_error":0.02}}}
    candidate={**incumbent,"candidate_version":"v2","leakage_checks_passed":True,"data_integrity_passed":True,"metrics":{"directional_accuracy":0.57,"mean_absolute_error":0.02,"brier_score":0.19},"regional_metrics":{"India":{"sample_count":20,"directional_accuracy":0.56,"mean_absolute_error":0.02}}}
    assert evaluate_candidate(candidate,incumbent)["approved"] is False
