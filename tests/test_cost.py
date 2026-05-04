import warnings
import pytest
import yaml


def test_cost_known_model():
    """TC-08: Cost computed correctly for known model."""
    from agenttrace.cost import compute_cost
    cost = compute_cost("claude-sonnet-4-20250514", 1_000, 500)
    # (1000/1_000_000 * 3.00) + (500/1_000_000 * 15.00) = 0.003 + 0.0075
    assert abs(cost - 0.0105) < 1e-9


def test_cost_unknown_model():
    """TC-09: Unknown model returns 0.0 with a warning."""
    from agenttrace.cost import compute_cost
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        cost = compute_cost("some-future-model-v9", 1_000, 500)
    assert cost == 0.0
    assert len(w) == 1
    assert "some-future-model-v9" in str(w[0].message)


def test_custom_price_map(tmp_path):
    """TC-10: load_prices() overrides built-in PRICES when passed to compute_cost."""
    from agenttrace.cost import compute_cost, load_prices
    cfg = tmp_path / "config.yaml"
    cfg.write_text(yaml.dump({
        "prices": {"claude-sonnet-4-20250514": {"input": 5.0, "output": 15.0}}
    }))
    custom = load_prices(str(cfg))
    cost = compute_cost("claude-sonnet-4-20250514", 1_000_000, 0, prices=custom)
    assert abs(cost - 5.0) < 1e-9
