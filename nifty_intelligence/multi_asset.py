"""Per-instrument daily research forecasts and an auditable prediction ledger."""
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
from .universe import ASSETS

LOG = logging.getLogger(__name__)
MIN_ROWS = 500
FLAT_BAND = 0.0015
HISTORY_SCHEMA_VERSION = 1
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

def forecast_asset(asset,frame,calibration=None):
    frame=frame.dropna(subset=["Close"]).sort_index()
    x=make_features(frame)
    close=pd.to_numeric(frame["Close"],errors="coerce")
    target=close.pct_change().shift(-1)
    y=pd.Series(np.select([target>FLAT_BAND,target < -FLAT_BAND],["UP","DOWN"],default="FLAT"),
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
    pred=clf.predict(test_x)
    reg=Pipeline([("impute",SimpleImputer(strategy="median")),
      ("model",RandomForestRegressor(n_estimators=250,min_samples_leaf=8,max_depth=7,
        random_state=42,n_jobs=-1))])
    reg.fit(train_x,ret.iloc[:split])
    holdout_pred=reg.predict(test_x)
    mae=float(mean_absolute_error(ret.iloc[split:],holdout_pred))
    # Refit on all available historical rows on every scheduled run.
    clf.fit(X,y)
    reg.fit(X,ret)
    latest=make_features(frame).dropna(subset=FEATURES).iloc[[-1]][FEATURES].astype(float)
    probs_raw=clf.predict_proba(latest)[0]
    probs={k:0.0 for k in ("DOWN","FLAT","UP")}
    for cls,p in zip(clf.named_steps["model"].classes_,probs_raw): probs[str(cls)]=float(p)
    top=max(probs,key=probs.get); conf=probs[top]
    decision=top if top!="FLAT" and conf>=0.48 else "ABSTAIN"
    last_close=float(close.iloc[-1])
    raw_return=float(reg.predict(latest)[0])
    calibration=calibration or {}
    count=int(calibration.get("observations",0))
    bias=float(calibration.get("mean_return_residual",0.0)) if count>=5 else 0.0
    # Residual calibration uses only forecasts whose target session has already closed.
    bias=float(np.clip(bias,-0.03,0.03))
    expected_return=float(np.clip(raw_return+bias,-0.5,0.5))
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
      "calibration":{"method":"Rolling mean return-residual correction",
        "observations":count,"applied_return_bias":bias,"minimum_observations":5},
      "raw_predicted_return":raw_return,"calibrated_predicted_return":expected_return,
      "data_source":"Yahoo Finance via yfinance (free, unofficial; may be delayed or incomplete)",
      "generated_at":datetime.now(timezone.utc).isoformat()
    }

def load_history(path):
    p=Path(path)
    if not p.exists(): return {"schema_version":1,"records":[]}
    try:
        data=json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data,dict) and isinstance(data.get("records"),list): return data
    except (OSError,ValueError):
        LOG.exception("Could not read prediction history; refusing to overwrite corrupt ledger")
        raise
    raise RuntimeError("Prediction history has an unsupported format; refusing to overwrite it")

def evaluate_pending(records,frames_by_symbol):
    """Evaluate each forecast against the first completed daily bar after its forecast date."""
    for row in records:
        if row.get("outcome") is not None: continue
        frame=frames_by_symbol.get(row.get("symbol"))
        if frame is None or frame.empty: continue
        later=frame.loc[frame.index.date > pd.Timestamp(row["forecast_date"]).date()]
        if later.empty: continue
        actual_date=later.index[0]
        actual_close=float(later.iloc[0]["Close"])
        reference=float(row["reference_close"])
        actual_return=actual_close/reference-1.0
        actual_direction="UP" if actual_return>FLAT_BAND else ("DOWN" if actual_return < -FLAT_BAND else "FLAT")
        predicted_return=float(row["predicted_close"])/reference-1.0
        probabilities=row.get("probabilities",{})
        probability_direction=max(("DOWN","FLAT","UP"),key=lambda k:float(probabilities.get(k,0.0)))
        decision=row.get("decision","ABSTAIN")
        low=float(row["range_low"]); high=float(row["range_high"])
        row["outcome"]={
          "actual_date":actual_date.date().isoformat(),"actual_close":actual_close,
          "actual_return":actual_return,"actual_direction":actual_direction,
          "directional_correct":probability_direction==actual_direction,
          "signal_correct":(decision==actual_direction) if decision!="ABSTAIN" else None,
          "absolute_error":abs(float(row["predicted_close"])-actual_close),
          "absolute_error_pct":abs(float(row["predicted_close"])-actual_close)/reference,
          "range_hit":low<=actual_close<=high,
          "brier_score":sum((float(probabilities.get(k,0.0))-(1.0 if k==actual_direction else 0.0))**2 for k in ("DOWN","FLAT","UP"))/3.0
        }
    return records

def calibration_for(records,symbol):
    done=[r for r in records if r.get("symbol")==symbol and r.get("outcome")
          and r.get("raw_predicted_return") is not None]
    recent=done[-60:]
    residuals=[float(r["outcome"]["actual_return"])-float(r["raw_predicted_return"]) for r in recent]
    return {"observations":len(residuals),
            "mean_return_residual":float(np.mean(residuals)) if residuals else 0.0}

def history_summary(records):
    done=[r for r in records if r.get("outcome")]
    def metrics(rows):
        n=len(rows)
        if not n: return {"evaluated":0,"directional_accuracy":None,"signal_accuracy":None,
            "mean_absolute_error_pct":None,"range_hit_rate":None,"mean_brier_score":None}
        signals=[r for r in rows if r["outcome"].get("signal_correct") is not None]
        return {"evaluated":n,
          "directional_accuracy":float(np.mean([r["outcome"]["directional_correct"] for r in rows])),
          "signal_accuracy":float(np.mean([r["outcome"]["signal_correct"] for r in signals])) if signals else None,
          "mean_absolute_error_pct":float(np.mean([r["outcome"]["absolute_error_pct"] for r in rows])),
          "range_hit_rate":float(np.mean([r["outcome"]["range_hit"] for r in rows])),
          "mean_brier_score":float(np.mean([r["outcome"]["brier_score"] for r in rows]))}
    by_symbol={}
    for symbol in sorted({r["symbol"] for r in records}):
        by_symbol[symbol]=metrics([r for r in done if r["symbol"]==symbol])
    return {"overall":metrics(done),"by_symbol":by_symbol,
      "pending":sum(1 for r in records if not r.get("outcome")),
      "forecast_records":len(records)}

def run_universe(output_path="site/data/markets.json",history_path="site/data/prediction_history.json"):
    history=load_history(history_path)
    records=history["records"]
    frames_by_symbol={}
    for asset in ASSETS:
        try:
            LOG.info("Downloading history for %s",asset["symbol"])
            frames_by_symbol[asset["symbol"]]=fetch_asset(asset)
        except Exception as exc:
            LOG.warning("%s unavailable: %s",asset["symbol"],exc)
    # Score matured forecasts before computing the new forecast's residual calibration.
    evaluate_pending(records,frames_by_symbol)
    results=[]
    for asset in ASSETS:
        try:
            frame=frames_by_symbol.get(asset["symbol"])
            if frame is None: raise RuntimeError("No daily history returned")
            cal=calibration_for(records,asset["symbol"])
            result=forecast_asset(asset,frame,cal)
        except Exception as exc:
            LOG.warning("%s unavailable: %s",asset["symbol"],exc)
            result={**asset,"status":"unavailable","error":str(exc)[:240],
                    "data_source":"Yahoo Finance via yfinance"}
        results.append(result)
    now=datetime.now(timezone.utc).isoformat()
    # One immutable forecast per instrument per reference-close date.
    known={(r.get("symbol"),r.get("forecast_date")) for r in records}
    for result in results:
        if result.get("status")!="ready": continue
        key=(result["symbol"],result["last_close_date"])
        if key in known: continue
        records.append({
          "forecast_date":result["last_close_date"],"generated_at":result["generated_at"],
          "symbol":result["symbol"],"name":result["name"],"market":result["market"],
          "category":result["category"],"currency":result["currency"],
          "reference_close":result["reference_close"],"predicted_close":result["predicted_close"],
          "range_low":result["range_low"],"range_high":result["range_high"],
          "decision":result["decision"],"probabilities":result["probabilities"],
          "confidence":result["confidence"],"raw_predicted_return":result["raw_predicted_return"],
          "calibrated_predicted_return":result["calibrated_predicted_return"],
          "calibration":result["calibration"],"outcome":None
        })
    records.sort(key=lambda r:(r["forecast_date"],r["symbol"]))
    history={"schema_version":HISTORY_SCHEMA_VERSION,"updated_at":now,"method":
      "Each forecast is stored against its reference-close date and evaluated against the first later completed daily bar. Refit uses available historical OHLC data each run; return-bias recalibration uses completed prior forecast residuals only.",
      "summary":history_summary(records),"records":records}
    hp=Path(history_path); hp.parent.mkdir(parents=True,exist_ok=True)
    hp.write_text(json.dumps(history,indent=2,default=str),encoding="utf-8")
    payload={"generated_at":now,
      "coverage":{"configured":len(ASSETS),"ready":sum(x["status"]=="ready" for x in results),
        "unavailable":sum(x["status"]!="ready" for x in results)},
      "method":"Per-instrument daily OHLCV features; chronological holdout validation; daily model refit and residual-based return recalibration from completed historical forecasts only.",
      "assets":results}
    path=Path(output_path); path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(payload,indent=2,default=str),encoding="utf-8")
    return payload["coverage"]
