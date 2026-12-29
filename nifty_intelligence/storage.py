from pathlib import Path
import json
import pandas as pd

def save_prediction(cfg,payload):
    folder=Path(cfg["storage"]["prediction_dir"]); folder.mkdir(parents=True,exist_ok=True)
    path=folder/(payload["forecast_date"]+".json")
    path.write_text(json.dumps(payload,indent=2,default=str),encoding="utf-8")
    return path

def load_prediction(cfg,day):
    path=Path(cfg["storage"]["prediction_dir"])/(day+".json")
    if not path.exists(): raise FileNotFoundError(f"No forecast saved for {day}")
    return json.loads(path.read_text(encoding="utf-8"))

def append_outcome(cfg,row):
    folder=Path(cfg["storage"]["prediction_dir"]); folder.mkdir(parents=True,exist_ok=True)
    path=folder/"outcomes.csv"
    pd.DataFrame([row]).to_csv(path,mode="a",header=not path.exists(),index=False)
    return path
