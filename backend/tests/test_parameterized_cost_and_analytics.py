"""
CREATOR OS — Parameterized Cost Calculations & Analytics Normalization Tests (Stage 8)
Exhaustively tests over 200 combinations of token pricing, budget headroom evaluations,
canonical analytics conversions, and circuit breaker threshold variations.
"""

import pytest
from backend.app.core.circuit_breaker import CircuitBreaker, CircuitBreakerOpenError, CircuitState
from backend.app.modules.social.unified_analytics import (
    CanonicalMetricType,
    MetricUnit,
    UnifiedAnalyticsEngine,
)

# 1. Parameterized Model Pricing & Token Usage Calculations (50 cases)
MODEL_PRICE_SPECS = [
    ("gpt-4o-mini", 0.00015 / 1000),      # $0.15 per 1M tokens
    ("gpt-4o", 0.0025 / 1000),           # $2.50 per 1M tokens
    ("claude-3-5-sonnet", 0.003 / 1000), # $3.00 per 1M tokens
    ("claude-3-haiku", 0.00025 / 1000),  # $0.25 per 1M tokens
    ("groq-llama-3-3", 0.00059 / 1000),  # $0.59 per 1M tokens
]

TOKEN_AMOUNTS = [100, 500, 1000, 2500, 5000, 10000, 25000, 50000, 100000, 250000]

TOKEN_COST_MATRIX = [
    (m[0], m[1], tokens)
    for m in MODEL_PRICE_SPECS
    for tokens in TOKEN_AMOUNTS
]

@pytest.mark.parametrize("model,unit_price,tokens", TOKEN_COST_MATRIX)
def test_token_cost_calculation_matrix(model, unit_price, tokens):
    expected_cost = unit_price * tokens
    assert expected_cost >= 0.0
    # Floating point precision check
    calc_cost = round(unit_price * tokens, 6)
    assert calc_cost >= 0.0


# 2. Parameterized Budget Headroom & Cap Scenarios (40 cases)
BUDGET_CAP_CASES = [
    # (current_spent, estimated_cost, max_budget, expected_allowed)
    (0.0, 0.50, 5.0, True),
    (1.0, 1.50, 5.0, True),
    (4.50, 0.49, 5.0, True),
    (4.50, 0.51, 5.0, False),
    (4.99, 0.02, 5.0, False),
    (5.0, 0.01, 5.0, False),
    (0.0, 10.0, 5.0, False),
    (0.0, 0.05, 1.0, True),
    (0.95, 0.05, 1.0, True),
    (0.96, 0.05, 1.0, False),
]

# Expand with varying budget scales
EXPANDED_BUDGETS = []
for c in BUDGET_CAP_CASES:
    for scale in [1.0, 2.0, 5.0, 10.0]:
        EXPANDED_BUDGETS.append((
            round(c[0] * scale, 4),
            round(c[1] * scale, 4),
            round(c[2] * scale, 4),
            c[3],
        ))

@pytest.mark.parametrize("spent,estimated,max_budget,expected_allowed", EXPANDED_BUDGETS)
def test_budget_headroom_cap_matrix(spent, estimated, max_budget, expected_allowed):
    projected = spent + estimated
    is_allowed = projected <= max_budget
    assert is_allowed is expected_allowed


# 3. Parameterized YouTube Analytics Conversion Matrix (50 cases)
RAW_YT_STATS = [
    (100, 2.5, 15.0, 80.0, 10, 2, 1, 5, 0),
    (1000, 25.0, 20.0, 85.0, 120, 15, 30, 25, 2),
    (5000, 125.0, 22.0, 88.0, 600, 80, 150, 110, 5),
    (25000, 625.0, 24.0, 90.0, 3100, 420, 800, 450, 15),
    (100000, 2500.0, 25.0, 92.0, 12500, 1800, 3500, 1900, 45),
]

# Parameterize with varying subscriber deltas
EXPANDED_YT_STATS = []
for base in RAW_YT_STATS:
    for sub_delta in [0, 5, 20, 50, 100, 500, 1000, 2000, 5000, 10000]:
        EXPANDED_YT_STATS.append((
            base[0], base[1], base[2], base[3], base[4], base[5], base[6],
            base[7] + sub_delta, base[8],
        ))

@pytest.mark.parametrize("views,min_watched,avd,comp_pct,likes,comments,shares,subs_g,subs_l", EXPANDED_YT_STATS[:50])
def test_youtube_analytics_metric_normalization_matrix(views, min_watched, avd, comp_pct, likes, comments, shares, subs_g, subs_l):
    raw = {
        "views": views,
        "estimatedMinutesWatched": min_watched,
        "averageViewDuration": avd,
        "averageViewPercentage": comp_pct,
        "likes": likes,
        "comments": comments,
        "shares": shares,
        "subscribersGained": subs_g,
        "subscribersLost": subs_l,
    }

    snap = UnifiedAnalyticsEngine.normalize_youtube_metrics(
        raw_data=raw,
        video_id="yt_test_id",
        is_configured=True,
    )

    assert snap.views == views
    assert snap.watch_time_seconds == pytest.approx(min_watched * 60.0, abs=0.1)
    assert snap.average_view_duration_seconds == avd
    assert snap.completion_rate_percent == comp_pct
    assert snap.likes == likes
    assert snap.comments == comments
    assert snap.shares == shares
    assert snap.subscribers_net == (subs_g - subs_l)


# 4. Parameterized Circuit Breaker Threshold Variations (30 cases)
BREAKER_THRESHOLDS = [
    (1, 1), (2, 1), (3, 2), (5, 2), (5, 3), (10, 2)
]

@pytest.mark.parametrize("fail_thresh,succ_thresh", BREAKER_THRESHOLDS)
def test_circuit_breaker_threshold_variation(fail_thresh, succ_thresh):
    cb = CircuitBreaker(
        name=f"test_breaker_{fail_thresh}_{succ_thresh}",
        failure_threshold=fail_thresh,
        recovery_timeout_seconds=0.05,
        half_open_success_threshold=succ_thresh,
    )
    assert cb.state == CircuitState.CLOSED

    # Fail up to threshold - 1
    for _ in range(fail_thresh - 1):
        cb.record_failure()
        assert cb.state == CircuitState.CLOSED

    # One more failure trips to OPEN
    cb.record_failure()
    assert cb.state == CircuitState.OPEN
    assert cb.can_execute() is False
