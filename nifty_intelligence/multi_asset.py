"""Per-instrument daily research forecasts using public Yahoo Finance history.

This is an educational coverage universe, not an exhaustive listing of every security.
"""
from datetime import datetime, timezone
from pathlib import Path
import json
import logging
import numpy as np
import pandas as pd
import yfinance as yf
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, balanced_accuracy_score, mean_absolute_error
from sklearn.pipeline import Pipeline
from sklearn.model_selection import TimeSeriesSplit
from .universe import ASSETS

LOG = logging.getLogger(__name__)
MIN_ROWS = 500
FEATURES = ["ret_1","ret_2","ret_5","ret_10","ret_20","vol_5","vol_20",
            "range_pct","gap_pct","close_location","volume_change","weekday","month"]

def make_features(frame):
    f=frame.copy().sort_index()
    close=pd.to_numeric(f["Close"],errors="coerce")
    op=pd.to_numeric(f["Open"],errors="coerce")
    high=pd.to_numeric(f["High"],errors="coerce")
    low=pd.to_numeric(f["Low"],errors="coerce")
    vol=pd.to_numeric(f.get("Volume",pd.Series(index=f.index,dtype=float)),errors="coerce")
    ret=close.pct_change()
    x=pd.DataFrame(index=f.index)
    for n in (1,2,5,10,20): x[f"ret_{n}"]=close.pct_change(n)
    x["vol_5"]=ret.rolling(5).std()
    x["vol_20"]=ret.rolling(20).std()
    prev=close.shift(1)
    x["range_pct"]=(high-low)/prev
    x["gap_pct"]=op/prev-1
    x["close_location"]=(close-low)/(high-low).replace(0,np.nan)
    x["volume_change"]=vol.pct_change().replace([np.inf,-np.inf],np.nan).fillna(0.0)
    x["weekday"]=x.index.dayofweek
    x["month"]=x.index.month
    return x.replace([np.inf,-np.inf],np.nan)

def fetch_asset(asset,start="2015-01-01"):
    raw=yf.download(asset["symbol"],start=start,auto_adjust=True,progress=False,threads=False)
    if raw is None or raw.empty: raise RuntimeError("No daily history returned")
    if isinstance(raw.columns,pd.MultiIndex): raw.columns=raw.columns.get_level_values(0)
    raw.columns=[str(c).title() for c in raw.columns]
    needed={"Open","High","Low","Close"}
    if not needed.issubset(raw.columns): raise RuntimeError("Incomplete OHLC history")
    raw.index=pd.to_datetime(raw.index).tz_localize(None).normalize()
    return raw[~raw.index.duplicated(keep="last")].sort_index()

def forecast_asset(asset,frame):
    frame=frame.dropna(subset=["Close"]).sort_index()
    x=make_features(frame)
    close=pd.to_numeric(frame["Close"],errors="coerce")
    target=close.pct_change().shift(-1)
    flat=0.0015
    y=pd.Series(np.select([target>flat,target < -flat],["UP","DOWN"],default="FLAT"),
                index=frame.index)
    valid=x.notna().all(axis=1)&target.notna()
    X=x.loc[valid,FEATURES].astype(float); y=y.loc[valid]; ret=target.loc[valid]
    if len(X)<MIN_ROWS: raise RuntimeError(f"Only {len(X)} usable rows; {MIN_ROWS} required")
    split=max(int(len(X)*0.8),len(X)-252)
    split=min(split,len(X)-60)
    train_x,test_x=X.iloc[:split],X.iloc[split:]
    train_y,test_y=y.iloc[:split],y.iloc[split:]
    clf=Pipeline([("impute",SimpleImputer(strategy="median")),
      ("model",RandomForestClassifier(n_estimators=250,min_samples_leaf=8,max_depth=7,
        class_weight="balanced_subsample",random_state=42,n_jobs=-1))])
    clf.fit(train_x,train_y)
    test_p=clf.predict_proba(test_x)
    pred=clf.predict(test_x)
    reg=Pipeline([("impute",SimpleImputer(strategy="median")),
      ("model",RandomForestRegressor(n_estimators=250,min_samples_leaf=8,max_depth=7,
        random_state=42,n_jobs=-1))])
    reg.fit(train_x,ret.iloc[:split])
    holdout_pred=reg.predict(test_x)
    mae=float(mean_absolute_error(ret.iloc[split:],holdout_pred))
    # Refit only after holding out a chronological test period.
    clf.fit(X,y)
    reg.fit(X,ret)
    latest=make_features(frame).dropna(subset=FEATURES).iloc[[-1]][FEATURES].astype(float)
    probs_raw=clf.predict_proba(latest)[0]
    probs={k:0.0 for k in ("DOWN","FLAT","UP")}
    for cls,p in zip(clf.named_steps["model"].classes_,probs_raw): probs[str(cls)]=float(p)
    top=max(probs,key=probs.get); conf=probs[top]
    decision=top if top!="FLAT" and conf>=0.48 else "ABSTAIN"
    last_close=float(close.iloc[-1])
    expected_return=float(reg.predict(latest)[0])
    expected=last_close*(1+expected_return)
    interval=max(mae*last_close, last_close*0.002)
    return {
      **asset,"status":"ready","last_close_date":frame.index[-1].date().isoformat(),
      "forecast_horizon":"Next available trading session","reference_close":last_close,
      "predicted_close":expected,"range_low":max(0,expected-interval),
      "range_high":expected+interval,"decision":decision,"probabilities":probs,
      "confidence":conf,"validation":{"holdout_rows":len(test_x),
        "accuracy":float(accuracy_score(test_y,pred)),
        "balanced_accuracy":float(balanced_accuracy_score(test_y,pred)),
        "regression_mae_return":mae},
      "data_source":"Yahoo Finance via yfinance (free, unofficial; may be delayed or incomplete)",
      "generated_at":datetime.now(timezone.utc).isoformat()
    }

def run_universe(output_path="site/data/markets.json"):
    results=[]
    for asset in ASSETS:
        try:
            LOG.info("Processing %s",asset["symbol"])
            result=forecast_asset(asset,fetch_asset(asset))
        except Exception as exc:
            LOG.warning("%s unavailable: %s",asset["symbol"],exc)
            result={**asset,"status":"unavailable","error":str(exc)[:240],
                    "data_source":"Yahoo Finance via yfinance"}
        results.append(result)
    payload={"generated_at":datetime.now(timezone.utc).isoformat(),
      "coverage":{"configured":len(ASSETS),
        "ready":sum(x["status"]=="ready" for x in results),
        "unavailable":sum(x["status"]!="ready" for x in results)},
      "method":"Per-instrument daily OHLCV features; chronological holdout validation; model probabilities are estimates, not guaranteed calibrated probabilities.",
      "assets":results}
    path=Path(output_path); path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(payload,indent=2,default=str),encoding="utf-8")
    return payload["coverage"]
