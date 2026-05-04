import warnings
from agenttrace.config import load_config

_cfg = load_config()
PRICES: dict[str, dict[str, float]] = _cfg.get("prices", {})


def load_prices(config_path: str) -> dict[str, dict[str, float]]:
    cfg = load_config(config_path)
    return cfg.get("prices", {})


def compute_cost(model: str, tokens_in: int, tokens_out: int,
                 prices: dict = None) -> float:
    p = prices if prices is not None else PRICES
    if model not in p:
        warnings.warn(f"Unknown model '{model}' — cost set to 0.0", stacklevel=2)
        return 0.0
    rates = p[model]
    return round(
        (tokens_in / 1_000_000) * rates["input"] +
        (tokens_out / 1_000_000) * rates["output"],
        9,
    )
