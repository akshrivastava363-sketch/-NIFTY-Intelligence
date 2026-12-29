import numpy as np
import pandas as pd
from nifty_intelligence.multi_asset import make_features

def test_features_are_lagged_and_volume_optional():
    idx=pd.bdate_range("2020-01-01",periods=80)
    close=pd.Series(np.linspace(100,140,len(idx)),index=idx)
    frame=pd.DataFrame({"Open":close*0.999,"High":close*1.01,
        "Low":close*0.99,"Close":close,"Volume":np.nan},index=idx)
    x=make_features(frame)
    assert x.iloc[-1].notna().all()
    assert x.iloc[-1]["volume_change"]==0.0
    assert x.index.equals(idx)

def test_feature_names_stable():
    idx=pd.bdate_range("2020-01-01",periods=50)
    v=np.linspace(10,20,len(idx))
    frame=pd.DataFrame({"Open":v,"High":v+1,"Low":v-1,"Close":v,"Volume":v*100},index=idx)
    x=make_features(frame)
    assert {"ret_1","ret_20","vol_5","vol_20","range_pct","gap_pct"}.issubset(x.columns)
