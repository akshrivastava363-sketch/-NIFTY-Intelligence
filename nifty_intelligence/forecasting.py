from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import joblib
import pandas as pd
from .features import latest_feature_row
from .storage import save_prediction

def check_cutoff(cfg):
    tz=ZoneInfo(cfg["data"]["timezone"]); now=datetime.now(tz)
    hh,mm=map(int,cfg["data"]["cutoff"].split(":"))
    if (now.hour,now.minute)>(hh,mm):
        raise RuntimeError(f"Forecast cutoff {cfg['data']['cutoff']} has passed; refusing late forecast")
    return now

def create_forecast(frames,cfg,force=False):
    now=datetime.now(ZoneInfo(cfg["data"]["timezone"])) if force else check_cutoff(cfg)
    latest=pd.Timestamp(frames["nifty"].index.max()).date()
    age=(now.date()-latest).days
    if age>int(cfg["data"]["max_age_days"]):
        raise RuntimeError(f"NIFTY feed stale: latest completed bar {latest}, {age} days old")
    for name in cfg["data"]["symbols"]:
        if name not in frames or frames[name].empty: raise RuntimeError(f"Required feed missing: {name}")
    artifact_path=Path(cfg["storage"]["artifact_dir"])/"nifty_model.joblib"
    if not artifact_path.exists(): raise FileNotFoundError("Train the model before forecasting")
    artifact=joblib.load(artifact_path)
    X,base,source=latest_feature_row(frames,artifact["flat_band_pct"])
    X=X.reindex(columns=artifact["features"])
    raw=artifact["model"].predict_proba(X)[0]
    probs={c:0.0 for c in ["DOWN","FLAT","UP"]}
    for i,c in enumerate(artifact["model"].classes_): probs[c]=float(raw[i])
    best=max(probs,key=probs.get); confidence=probs[best]
    decision=best if confidence>=float(artifact["threshold"]) and best!="FLAT" else "ABSTAIN"
    expected_return=float(artifact["regressor"].predict(X)[0])
    point=base*(1+expected_return); err=base*float(artifact["interval_return"])
    payload={"forecast_date":X.index[0].date().isoformat(),"generated_at":now.isoformat(),
      "cutoff":cfg["data"]["cutoff"],"timezone":cfg["data"]["timezone"],"decision":decision,
      "reason":"confidence_threshold_met" if decision!="ABSTAIN" else
        ("flat_class_most_probable" if best=="FLAT" else "confidence_below_threshold"),
      "probabilities":probs,"confidence":confidence,"required_confidence":float(artifact["threshold"]),
      "reference_nifty_close":base,"predicted_close_median":point,
      "prediction_interval":{"level":cfg["model"]["prediction_interval"],
        "lower":max(0.0,point-err),"upper":point+err,"half_width_points":err},
      "source_data":{"latest_nifty_bar":str(latest),"latest_completed_session":str(source.date()),
        "feature_snapshot":X.iloc[0].to_dict()},
      "model":{"classifier":artifact["model_name"],"regressor":artifact["regression_model"],"trained_through":artifact["trained_through"]},
      "disclaimer":"Probabilistic research output, not investment advice or a guaranteed signal."}
    saved=save_prediction(cfg,payload); payload["saved_to"]=str(saved)
    return payload
