import pandas as pd

from backend.app.database.store import ROOT, initialize
from backend.app.ml.forecast import train
from backend.app.ml.plots import render_all

if __name__ == "__main__":
    initialize()
    data = pd.read_csv(ROOT / "data" / "processed" / "combined_dataset.csv")
    models = train(data)
    render_all(data, models)
    print(f"Evaluated {len(models)} model configurations against persistence")
