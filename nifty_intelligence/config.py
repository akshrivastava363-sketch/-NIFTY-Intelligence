from pathlib import Path
import os
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]

def load_config():
    load_dotenv(ROOT / ".env")
    with (ROOT / "config.yaml").open(encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["data"]["start_date"] = os.getenv("NIFTY_START_DATE", cfg["data"]["start_date"])
    cfg["data"]["timezone"] = os.getenv("MARKET_TIMEZONE", cfg["data"]["timezone"])
    cfg["data"]["cutoff"] = os.getenv("MARKET_CUTOFF", cfg["data"]["cutoff"])
    cfg["data"]["max_age_days"] = int(os.getenv("MAX_DATA_AGE_DAYS", cfg["data"]["max_age_days"]))
    for key, env, cast in [
        ("flat_band_pct", "FLAT_BAND_PCT", float), ("min_train_rows", "MIN_TRAIN_ROWS", int),
        ("min_coverage", "MIN_COVERAGE", float), ("confidence_floor", "CONFIDENCE_FLOOR", float),
        ("prediction_interval", "PREDICTION_INTERVAL", float)]:
        cfg["model"][key] = cast(os.getenv(env, cfg["model"][key]))
    for key in ("data_dir", "artifact_dir", "prediction_dir"):
        cfg["storage"][key] = str(ROOT / cfg["storage"][key])
    return cfg
