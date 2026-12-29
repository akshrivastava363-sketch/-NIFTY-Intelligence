from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error
from sklearn.ensemble import RandomForestRegressor,ExtraTreesRegressor,HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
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
            try:
                model=CalibratedClassifierCV(estimator=clone(est),method="sigmoid",
                    cv=TimeSeriesSplit(n_splits=3))
            except TypeError:
                model=CalibratedClassifierCV(base_estimator=clone(est),method="sigmoid",
                    cv=TimeSeriesSplit(n_splits=3))
            model.fit(X.iloc[train_i],y.iloc[train_i])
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

def regression_candidates(seed):
    return {
      "ridge":Pipeline([("impute",SimpleImputer(strategy="median")),("scale",StandardScaler()),("model",Ridge(alpha=10.0))]),
      "random_forest_regressor":Pipeline([("impute",SimpleImputer(strategy="median")),
        ("model",RandomForestRegressor(n_estimators=300,max_depth=5,min_samples_leaf=8,
          max_features="sqrt",random_state=seed,n_jobs=-1))]),
      "extra_trees_regressor":Pipeline([("impute",SimpleImputer(strategy="median")),
        ("model",ExtraTreesRegressor(n_estimators=300,max_depth=6,min_samples_leaf=8,
          max_features="sqrt",random_state=seed,n_jobs=-1))]),
      "hist_gradient_boosting_regressor":Pipeline([("impute",SimpleImputer(strategy="median")),
        ("model",HistGradientBoostingRegressor(max_iter=140,learning_rate=.04,max_leaf_nodes=7,
          l2_regularization=2.0,random_state=seed))])}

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
    # A separate regression model estimates the daily close-to-close return.
    # It is selected on chronological out-of-fold MAE, never on in-sample fit.
    return_target=(close/base-1.0).astype(float)
    reg_scores={}; reg_oof={}
    for reg_name,reg_est in regression_candidates(cfg["model"]["random_state"]).items():
        preds=[]; actuals=[]
        for train_i,test_i in TimeSeriesSplit(n_splits=6).split(X):
            if len(train_i)<300: continue
            reg=clone(reg_est).fit(X.iloc[train_i],return_target.iloc[train_i])
            preds.extend(reg.predict(X.iloc[test_i]).tolist())
            actuals.extend(return_target.iloc[test_i].tolist())
        if preds:
            mae=float(mean_absolute_error(actuals,preds))
            reg_scores[reg_name]=mae
            reg_oof[reg_name]={"predictions":preds,"actuals":actuals}
    if not reg_scores: raise RuntimeError("No return-regression model produced OOF predictions")
    reg_winner=min(reg_scores,key=reg_scores.get)
    regressor=clone(regression_candidates(cfg["model"]["random_state"])[reg_winner]).fit(X,return_target)
    residuals=np.abs(np.asarray(reg_oof[reg_winner]["actuals"])-np.asarray(reg_oof[reg_winner]["predictions"]))
    interval_return=float(np.quantile(residuals,float(cfg["model"]["prediction_interval"])))
    folder=Path(cfg["storage"]["artifact_dir"]); folder.mkdir(parents=True,exist_ok=True)
    artifact={"model":calibrated,"model_name":winner,"features":list(X.columns),
      "threshold":cutoff["threshold"],"regressor":regressor,"regression_model":reg_winner,"interval_return":interval_return,
      "trained_through":str(X.index.max().date()),"flat_band_pct":cfg["model"]["flat_band_pct"]}
    joblib.dump(artifact,folder/"nifty_model.joblib")
    report={"selected_model":winner,"models":reports,"abstention":cutoff,
      "regression":{"selected_model":reg_winner,"walk_forward_mae_return":reg_scores[reg_winner],
        "walk_forward_mae_points_approx":reg_scores[reg_winner]*float(base.iloc[-1])},
      "price_interval":{"coverage_target":cfg["model"]["prediction_interval"],
        "absolute_return_error_quantile":interval_return,"method":"out-of-fold empirical absolute return errors"},
      "training":{"rows":len(X),"start":str(X.index.min().date()),"end":str(X.index.max().date()),
        "class_counts":y.value_counts().to_dict()},
      "limitations":["Yahoo Finance is not a guaranteed point-in-time feed.",
        "Daily history cannot reconstruct all historical pre-market information sets.",
        "Historical validation is not a guarantee of future performance."]}
    (folder/"evaluation.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report
