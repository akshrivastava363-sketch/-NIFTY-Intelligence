import argparse
import json
import logging
import pandas as pd
from .config import load_config
from .data import collect_to_disk,load_cached
from .features import build_dataset
from .modeling import train_and_save
from .forecasting import create_forecast
from .storage import load_prediction,append_outcome\nfrom .multi_asset import run_universe

def main():
    parser=argparse.ArgumentParser(prog="nifty-intelligence")
    sub=parser.add_subparsers(dest="command",required=True)
    c=sub.add_parser("collect"); c.add_argument("--start")
    sub.add_parser("train")
    p=sub.add_parser("predict"); p.add_argument("--force",action="store_true")
    e=sub.add_parser("evaluate"); e.add_argument("--date",required=True)\n    sub.add_parser("markets")
    args=parser.parse_args(); logging.basicConfig(level=logging.INFO)
    cfg=load_config()
    if args.command=="markets":\n        print(json.dumps(run_universe(),indent=2))\n    elif args.command=="collect":
        print(json.dumps(collect_to_disk(cfg,args.start),indent=2))
    elif args.command=="train":
        frames=load_cached(cfg); X,y,close,base=build_dataset(frames,cfg["model"]["flat_band_pct"])
        print(json.dumps(train_and_save(X,y,close,base,cfg),indent=2))
    elif args.command=="predict":
        print(json.dumps(create_forecast(load_cached(cfg),cfg,args.force),indent=2))
    elif args.command=="evaluate":
        payload=load_prediction(cfg,args.date); frames=load_cached(cfg); d=pd.Timestamp(args.date)
        if d not in frames["nifty"].index: raise RuntimeError("No completed NIFTY close for requested date")
        actual=float(frames["nifty"].loc[d,"Close"]); base=float(payload["reference_nifty_close"])
        band=cfg["model"]["flat_band_pct"]
        actual_dir="UP" if actual>base*(1+band) else ("DOWN" if actual<base*(1-band) else "FLAT")
        row={"date":args.date,"decision":payload["decision"],"actual":actual_dir,
          "correct":payload["decision"]==actual_dir if payload["decision"]!="ABSTAIN" else None,
          "predicted_close":payload["predicted_close_median"],"actual_close":actual,
          "absolute_error_points":abs(payload["predicted_close_median"]-actual)}
        append_outcome(cfg,row); print(json.dumps(row,indent=2))

if __name__=="__main__": main()
