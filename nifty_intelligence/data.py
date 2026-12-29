from datetime import date, timedelta
from pathlib import Path
import logging
import pandas as pd
import yfinance as yf

LOG = logging.getLogger(__name__)

def normalise(frame, symbol):
    if frame is None or frame.empty:
        raise RuntimeError(f"No data returned for {symbol}")
    if isinstance(frame.columns, pd.MultiIndex):
        frame.columns = frame.columns.get_level_values(0)
    frame.columns = [str(c).title().replace(" ", "_") for c in frame.columns]
    missing = {"Open", "High", "Low", "Close"} - set(frame.columns)
    if missing:
        raise RuntimeError(f"{symbol} missing columns: {sorted(missing)}")
    frame.index = pd.to_datetime(frame.index).tz_localize(None).normalize()
    frame = frame[~frame.index.duplicated(keep="last")].sort_index()
    for c in ("Open", "High", "Low", "Close", "Volume"):
        if c in frame:
            frame[c] = pd.to_numeric(frame[c], errors="coerce")
    return frame

def download_history(symbols, start, end=None):
    end = end or (date.today() + timedelta(days=1)).isoformat()
    out = {}
    for name, symbol in symbols.items():
        LOG.info("Downloading %s (%s)", name, symbol)
        raw = yf.download(symbol, start=start, end=end, auto_adjust=False, progress=False, threads=False)
        out[name] = normalise(raw, symbol)
    return out

def collect_to_disk(cfg, start=None):
    folder = Path(cfg["storage"]["data_dir"])
    folder.mkdir(parents=True, exist_ok=True)
    frames = download_history(cfg["data"]["symbols"], start or cfg["data"]["start_date"])
    manifest = {}
    for name, frame in frames.items():
        path = folder / f"{name}.csv"
        frame.to_csv(path, index_label="Date")
        manifest[name] = {"rows": len(frame), "first_date": str(frame.index.min().date()),
                          "last_date": str(frame.index.max().date()), "file": str(path)}
    return manifest

def load_cached(cfg):
    folder = Path(cfg["storage"]["data_dir"])
    out = {}
    for name in cfg["data"]["symbols"]:
        path = folder / f"{name}.csv"
        if not path.exists():
            raise FileNotFoundError(f"Missing {path}; run collect first")
        frame = pd.read_csv(path, parse_dates=["Date"], index_col="Date")
        frame.index = pd.DatetimeIndex(frame.index).tz_localize(None).normalize()
        out[name] = frame.sort_index()
    return out
