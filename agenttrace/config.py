import os
import yaml

_DEFAULT_CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "config.yaml")


def load_config(config_path: str = None) -> dict:
    path = config_path or _DEFAULT_CONFIG_PATH
    with open(path) as f:
        return yaml.safe_load(f)
