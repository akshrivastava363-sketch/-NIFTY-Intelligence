from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier,ExtraTreesClassifier,HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import TimeSeriesSplit
from .validation import metrics,abstention

CLASSES=["DOWN","FLAT","UP"]

def candidates(seed):
    return {
      "logistic_regression":Pipeline([("impute",SimpleImputer(strategy="median")),("scale",StandardScaler()),
        ("model",LogisticRegression(max_iter=2000,class_weight="balanced",C=.3))]),
      "random_forest":Pipeline([("impute",SimpleImputer(strategy="median")),
        ("model",RandomForestClassifier(n_estimators=300,max_depth=5,min_samples_leaf=8,
          max_features="sqrt",class_weight="balanced_subsample",random_state=seed,n_jobs=-1))]),
      "extra_trees":Pipeline([("impute",SimpleImputer(strategy="median")),
        ("model",ExtraTreesClassifier(n_estimators=300,max_depth=6,min_samples_leaf=8,
          max_features="sqrt",class_weight="balanced",random_state=seed,n_jobs=-1))]),
      "hist_gradient_boosting":Pipeline([("impute",SimpleImputer(strategy="median")),
        ("model",HistGradientBoostingClassifier(max_iter=140,learning_rate=.04,max_leaf_nodes=7,
          l2_regularization=2.0,random_state=seed))])}

def walk_forward(X,y,close,base):
    results={}
    for name,est in candidates(42).items():
        rows=[]
        for train_i,test_i in TimeSeriesSplit(n_splits=6).split(X):
            if len(train_i)<300: continue
            model=clone(est).fit(X.iloc[train_i],y.iloc[train_i])
            raw=model.predict_proba(X.iloc[test_i]); cls=list(model.classes_)
            p=np.zeros((len(test_i),3))
            for j,c in enumerate(CLASSES):
                if c in cls: p[:,j]=raw[:,cls.index(c)]
            for k,i in enumerate(test_i):
                rows.append({"date":X.index[i],"actual":y.iloc[i],"p_down":p[k,0],
                  "p_flat":p[k,1],"p_up":p[k,2],"actual_close":float(close.iloc[i]),
                  "base_close":float(base.iloc[i])})
        results[name]=pd.DataFrame(rows)
    return results

def train_and_save(X,y,close,base,cfg):
    minimum=int(cfg["model"]["min_train_rows"])
    if len(X)<minimum: raise RuntimeError(f"Need {minimum} rows; only {len(X)} available")
    oof=walk_forward(X,y,close,base); reports={}; scores={}
    for name,frame in oof.items():
        if frame.empty or frame.actual.nunique()<2: continue
        p=frame[["p_down","p_flat","p_up"]].to_numpy()
        m=metrics(frame.actual.to_numpy(),p,CLASSES)
        reports[name]={"metrics":m,"first_oof_date":str(frame.date.iloc[0].date()),
                       "last_oof_date":str(frame.date.iloc[-1].date())}
        scores[name]=(m["balanced_accuracy"],-m["brier"])
    if not scores: raise RuntimeError("No model produced usable out-of-sample predictions")
    winner=max(scores,key=scores.get); chosen=oof[winner]
    p=chosen[["p_down","p_flat","p_up"]].to_numpy()
    cutoff=abstention(chosen.actual.to_numpy(),p,CLASSES,
      cfg["model"]["min_coverage"],cfg["model"]["confidence_floor"])
    estimator=candidates(cfg["model"]["random_state"])[winner]
    try:
        calibrated=CalibratedClassifierCV(estimator=estimator,method="sigmoid",cv=TimeSeriesSplit(n_splits=4))
    except TypeError:
        calibrated=CalibratedClassifierCV(base_estimator=estimator,method="sigmoid",cv=TimeSeriesSplit(n_splits=4))
    calibrated.fit(X,y)
    errors=[]
    for r in chosen.itertuples():
        expected=(float(r.p_up)-float(r.p_down))*.0035
        errors.append(abs(float(r.actual_close)-float(r.base_close)*(1+expected)))
    interval=float(np.quantile(errors,float(cfg["model"]["prediction_interval"])))
    folder=Path(cfg["storage"]["artifact_dir"]); folder.mkdir(parents=True,exist_ok=True)
    artifact={"model":calibrated,"model_name":winner,"features":list(X.columns),
      "threshold":cutoff["threshold"],"interval_error":interval,
      "trained_through":str(X.index.max().date()),"flat_band_pct":cfg["model"]["flat_band_pct"]}
    joblib.dump(artifact,folder/"nifty_model.joblib")
    report={"selected_model":winner,"models":reports,"abstention":cutoff,
      "price_interval":{"coverage_target":cfg["model"]["prediction_interval"],
        "absolute_error_quantile_points":interval,"method":"out-of-fold empirical absolute errors"},
      "training":{"rows":len(X),"start":str(X.index.min().date()),"end":str(X.index.max().date()),
        "class_counts":y.value_counts().to_dict()},
      "limitations":["Yahoo Finance is not a guaranteed point-in-time feed.",
        "Daily history cannot reconstruct all historical pre-market information sets.",
        "Historical validation is not a guarantee of future performance."]}
    (folder/"evaluation.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report
