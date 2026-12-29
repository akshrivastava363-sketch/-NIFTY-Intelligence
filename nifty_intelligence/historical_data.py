"""Publish five years of daily OHLCV plus requested weekly/monthly/yearly views."""
from __future__ import annotations
from datetime import date, timedelta
import json, logging
from pathlib import Path
import re, time
import requests
import yfinance as yf
import pandas as pd
from .universe import ASSETS

LOG=logging.getLogger(__name__)
OUT=Path("site/data/history")
NEWS=Path("site/data/news")
USER_AGENT="MarketIntelligenceResearch/1.0 (public educational project)"

def safe_symbol(symbol):
    return re.sub(r"[^A-Za-z0-9_.-]","_",symbol)

def fetch_prices(asset, today=None):
    today=today or date.today()
    start=today-timedelta(days=365*5+8)
    frame=yf.download(asset["symbol"],start=start.isoformat(),end=(today+timedelta(days=1)).isoformat(),
                      auto_adjust=False,actions=True,progress=False,threads=False)
    if frame is None or frame.empty: raise RuntimeError("No price history returned")
    if isinstance(frame.columns,pd.MultiIndex): frame.columns=frame.columns.get_level_values(0)
    frame.index=pd.to_datetime(frame.index).tz_localize(None).normalize()
    frame=frame[~frame.index.duplicated(keep="last")].sort_index()
    cols=[c for c in ("Open","High","Low","Close","Adj Close","Volume","Dividends","Stock Splits") if c in frame]
    frame=frame[cols].dropna(subset=["Close"])
    frame=frame.loc[frame.index >= pd.Timestamp(start)]
    return frame

def serialise(frame):
    out=[]
    for idx,row in frame.iterrows():
        item={"date":idx.date().isoformat()}
        for c,v in row.items():
            if pd.notna(v): item[c.lower().replace(" ","_")]=float(v)
        out.append(item)
    return out

def aggregates(frame, rule):
    if frame.empty:return []
    agg=frame.resample(rule).agg({"Open":"first","High":"max","Low":"min","Close":"last","Volume":"sum"}).dropna(subset=["Close"])
    return serialise(agg)

def fetch_news(asset, limit=12):
    # GDELT is a public global news index. It is contextual metadata, not a verified causal signal.
    terms='"'+asset["name"].replace('"',"")+'"'
    if asset.get("symbol") and not asset["symbol"].startswith("^"):
        terms += " OR "+asset["symbol"].replace(".NS","").replace(".L","")
    params={"query":terms,"mode":"ArtList","format":"json","sort":"HybridRel","maxrecords":limit,"timespan":"30d"}
    try:
        response=requests.get("https://api.gdeltproject.org/api/v2/doc/doc",params=params,timeout=18,
                              headers={"User-Agent":USER_AGENT})
        response.raise_for_status()
        articles=response.json().get("articles",[])
    except Exception as exc:
        LOG.warning("News unavailable for %s: %s",asset["symbol"],type(exc).__name__)
        articles=[]
    clean=[]
    for a in articles:
        url=a.get("url")
        if not url or not str(url).startswith("http"):continue
        clean.append({"title":str(a.get("title",""))[:300],"url":url,
          "source":str(a.get("domain",""))[:120],"published":a.get("seendate"),
          "language":a.get("language"),"country":a.get("sourcecountry")})
    return clean

def run():
    OUT.mkdir(parents=True,exist_ok=True);NEWS.mkdir(parents=True,exist_ok=True)
    today=date.today(); success=0; failures=[]
    for asset in ASSETS:
        symbol=asset["symbol"]; key=safe_symbol(symbol)
        try:
            frame=fetch_prices(asset,today)
            payload={"symbol":symbol,"name":asset["name"],"market":asset["market"],
              "currency":asset["currency"],"source":"Yahoo Finance via yfinance; unofficial, may be delayed or incomplete",
              "updated_at":pd.Timestamp.now(tz="UTC").isoformat(),"daily":serialise(frame),
              "weekly_last_2_months":aggregates(frame.loc[frame.index >= pd.Timestamp(today-timedelta(days=62))],"W-FRI"),
              "monthly_last_6_months":aggregates(frame.loc[frame.index >= pd.Timestamp(today-timedelta(days=184))],"M"),
              "yearly_last_5_years":aggregates(frame,"Y")}
            (OUT/(key+".json")).write_text(json.dumps(payload,separators=(",",":")),encoding="utf-8")
            news={"symbol":symbol,"name":asset["name"],"market":asset["market"],
              "generated_at":pd.Timestamp.now(tz="UTC").isoformat(),"provider":"GDELT DOC API",
              "disclaimer":"News matching is approximate and may include irrelevant articles; headlines are not verified facts or causal signals.",
              "articles":fetch_news(asset)}
            (NEWS/(key+".json")).write_text(json.dumps(news,separators=(",",":")),encoding="utf-8")
            success+=1
            time.sleep(1.0)  # Respect the public news-index service cadence
        except Exception as exc:
            failures.append({"symbol":symbol,"error":type(exc).__name__})
            LOG.warning("History export failed for %s: %s",symbol,type(exc).__name__)
    manifest={"generated_at":pd.Timestamp.now(tz="UTC").isoformat(),"configured":len(ASSETS),
      "published":success,"failed":failures,"history_years":5,
      "views":{"weekly_last_2_months":"W-FRI","monthly_last_6_months":"ME","yearly_last_5_years":"YE"},
      "price_source":"Yahoo Finance via yfinance; unofficial convenience data"}
    (Path("site/data/history_manifest.json")).write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps({"published":success,"configured":len(ASSETS),"failed":len(failures)}))
    return 0 if success else 1

if __name__=="__main__":
    raise SystemExit(run())
