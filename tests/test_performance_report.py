from global_learning.performance_report import experience_summary, summarise

def test_verified_outcomes_are_hidden_for_small_cohorts():
    assert summarise([{"directional_correct": True} for _ in range(29)]) == {"sample_count": 29, "publishable": False}

def test_verified_outcomes_are_aggregated_for_sufficient_cohort():
    rows = [{"directional_correct": True, "absolute_error_pct": .01, "range_hit": True} for _ in range(30)]
    result = summarise(rows)
    assert result["publishable"] is True
    assert result["directional_accuracy"] == 1.0
    assert result["range_hit_rate"] == 1.0

def test_experience_feedback_is_separate_and_aggregated():
    rows = [{"usefulness": 4, "followed_forecast": True, "execution_quality": "good", "self_reported_result": "positive"} for _ in range(30)]
    result = experience_summary(rows)
    assert result["mean_usefulness"] == 4.0
    assert result["follow_rate"] == 1.0
    assert result["self_reported_result_counts"]["positive"] == 30
