import numpy as np
from nifty_intelligence.validation import brier,abstention

def test_brier_nonnegative():
    p=np.array([[.8,.1,.1],[.1,.2,.7]])
    assert brier(["DOWN","UP"],p,["DOWN","FLAT","UP"])>=0

def test_abstention_threshold_has_coverage():
    p=np.array([[.8,.1,.1],[.1,.1,.8],[.7,.2,.1],[.1,.2,.7],[.4,.2,.4]])
    y=np.array(["DOWN","UP","DOWN","UP","FLAT"])
    r=abstention(y,p,["DOWN","FLAT","UP"],.25,.4)
    assert r["threshold"]>=.4 and r["coverage"]>=.25
