"""Loads config.yaml and the private keys in .env."""
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
CONFIG = yaml.safe_load((ROOT / "config.yaml").read_text())


def path(relative):
    """Turn a path from config.yaml into a full path."""
    return ROOT / relative
