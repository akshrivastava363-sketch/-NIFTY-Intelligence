import numpy as np
import pandas as pd

FEATURES = ["nifty_ret_1","nifty_ret_2","nifty_ret_5","nifty_ret_10","nifty_range_pct",
"nifty_gap_pct","nifty_close_location","nifty_volatility_5","nifty_volatility_20",
"nifty_volume_change","vix_level","vix_change_1","vix_change_5","sp500_ret",
"nasdaq_ret","dow_ret","crude_ret","usdinr_ret","weekday","month"]

def series(frames,key,field="Close"):
    return pd.to_numeric(frames[key][field],errors="coerce").dropna()

def feature_frame(frames, index):
    n=frames["nifty"].sort_index()
    close=pd.to_numeric(n["Close"],errors="coerce")
    high=pd.to_numeric(n["High"],errors="coerce")
    low=pd.to_numeric(n["Low"],errors="coerce")
    op=pd.to_numeric(n["Open"],errors="coerce")
    volume=pd.to_numeric(n.get("Volume",pd.Series(index=n.index,dtype=float)),errors="coerce")
    prev=close.shift(1); ret=close.pct_change()
    X=pd.DataFrame(index=n.index)
    X["nifty_ret_1"]=ret.shift(1); X["nifty_ret_2"]=close.pct_change(2).shift(1)
    X["nifty_ret_5"]=close.pct_change(5).shift(1); X["nifty_ret_10"]=close.pct_change(10).shift(1)
    X["nifty_range_pct"]=((high-low)/prev).shift(1); X["nifty_gap_pct"]=(op/prev-1).shift(1)
    X["nifty_close_location"]=((close-low)/(high-low).replace(0,np.nan)).shift(1)
    X["nifty_volatility_5"]=ret.rolling(5).std().shift(1)
    X["nifty_volatility_20"]=ret.rolling(20).std().shift(1)
    X["nifty_volume_change"]=volume.pct_change().shift(1).replace([np.inf,-np.inf],np.nan).fillna(0.0)
    vix=series(frames,"india_vix")
    X["vix_level"]=vix.reindex(n.index).ffill().shift(1)
    X["vix_change_1"]=vix.pct_change().reindex(n.index).ffill().shift(1)
    X["vix_change_5"]=vix.pct_change(5).reindex(n.index).ffill().shift(1)
    for key,col in [("sp500","sp500_ret"),("nasdaq","nasdaq_ret"),("dow","dow_ret"),
                    ("crude","crude_ret"),("usdinr","usdinr_ret")]:
        r=series(frames,key).pct_change()
        X[col]=r.reindex(n.index-pd.Timedelta(days=1),method="ffill").to_numpy()
    X["weekday"]=X.index.dayofweek; X["month"]=X.index.month
    return X.reindex(index=index,columns=FEATURES)

def build_dataset(frames,flat_band_pct):
    n=frames["nifty"].sort_index()
    X=feature_frame(frames,n.index)
    close=pd.to_numeric(n["Close"],errors="coerce")
    base=close.shift(1)
    change=close/base-1
    y=pd.Series(np.select([change>flat_band_pct,change < -flat_band_pct],
        ["UP","DOWN"],default="FLAT"),index=n.index,name="target")
    valid=X.notna().all(axis=1)&change.notna()&base.notna()
    return X.loc[valid].astype(float),y.loc[valid],close.loc[valid],base.loc[valid]

def latest_feature_row(frames,flat_band_pct):
    n=frames["nifty"].sort_index()
    last=pd.Timestamp(n.index.max()).normalize()
    # Add a synthetic next calendar row. Feature engineering shifts completed Indian
    # bars by one, so the synthetic row receives the most recent completed session.
    next_day=last+pd.offsets.BDay(1)
    extended={k:v.copy() for k,v in frames.items()}
    blank=pd.DataFrame([{c:np.nan for c in n.columns}],index=[next_day])
    extended["nifty"]=pd.concat([n,blank]).sort_index()
    X=feature_frame(extended,pd.DatetimeIndex([next_day]))
    if X.isna().any(axis=None):
        missing=list(X.columns[X.isna().any()])
        raise RuntimeError(f"Missing required pre-market features: {missing}")
    base=float(pd.to_numeric(n["Close"],errors="coerce").dropna().iloc[-1])
    return X.astype(float),base,last
