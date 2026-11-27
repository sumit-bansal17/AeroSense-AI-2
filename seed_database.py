import argparse
import json

import pandas as pd
from sqlalchemy import func, select

from backend.app.database.store import ROOT, Flight, Session, TrainedModel, initialize
from backend.app.services.missions import ingest
from generate_dataset import generate


def seed(train_initial=True):
    data = ROOT / "data"
    if not (data / "dataset_metadata.json").exists():
        generate()
    initialize()
    metadata = json.loads((data / "dataset_metadata.json").read_text())
    inserted = 0
    for item in metadata["flights"]:
        identifier = item["flight_id"]
        filename = f"{identifier}.csv"
        with Session.begin() as db:
            if db.get(Flight, identifier):
                continue
            ingest(db, (data/"raw"/filename).read_bytes(), filename, item["mission"], item["location"],
                   synthetic=True, flight_id=identifier)
            inserted += 1
    print(f"Seeded {inserted} new flights")
    if train_initial:
        from backend.app.ml.forecast import train
        with Session() as db:
            count = db.scalar(select(func.count()).select_from(TrainedModel))
        if count < 60:
            source = pd.read_csv(data / "processed" / "combined_dataset.csv")
            models = train(source)
            from backend.app.ml.plots import render_all
            render_all(source, models)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-training", action="store_true")
    seed(not parser.parse_args().skip_training)
