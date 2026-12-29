from datetime import date
import pandas as pd
from nifty_intelligence.historical_data import aggregates, safe_symbol

def test_safe_symbol():
    assert safe_symbol("^NIFTY 50") == "_NIFTY_50"

def test_aggregates_weekly_and_yearly():
    idx=pd.date_range("2025-01-01",periods=10,freq="D")
    frame=pd.DataFrame({"Open":range(10),"High":range(1,11),"Low":range(10),
      "Close":range(1,11),"Volume":[100]*10},index=idx)
    weekly=aggregates(frame,"W-FRI")
    yearly=aggregates(frame,"YE")
    assert len(weekly)>=2
    assert len(yearly)==1
    assert yearly[0]["close"]==10.0
