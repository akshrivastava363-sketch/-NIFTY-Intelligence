import numpy as np
import pandas as pd
from nifty_intelligence.features import build_dataset,latest_feature_row

def frame(idx,base):
    x=base+np.arange(len(idx),dtype=float)
    return pd.DataFrame({"Open":x,"High":x+2,"Low":x-2,"Close":x+1,"Volume":x*100},index=idx)

def make_frames():
    idx=pd.bdate_range("2021-01-01",periods=90)
    frames={"nifty":frame(idx,100),"india_vix":frame(idx,20)}
    for k in ["sp500","nasdaq","dow","crude","usdinr"]: frames[k]=frame(idx,200)
    return frames

def test_dataset_targets_and_order():
    X,y,close,base=build_dataset(make_frames(),.001)
    assert len(X)>20
    assert X.index.is_monotonic_increasing
    assert set(y.unique()).issubset({"UP","DOWN","FLAT"})
    assert (close>base).all()

def test_latest_row_is_one_row_and_complete():
    X,base,last=latest_feature_row(make_frames(),.001)
    assert len(X)==1
    assert X.notna().all(axis=None)
    assert base>0
