"""Export the latest model evaluation as a tidy, dependency-free CSV."""
import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def export(destination):
    results = json.loads((ROOT / "models" / "metrics.json").read_text(encoding="utf-8"))
    grouped = {}
    for result in results:
        grouped.setdefault((result["target"], result["horizon"]), []).append(result)
    with destination.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["target", "horizon_minutes", "algorithm", "validation_selected",
                         "split", "mae", "mse", "rmse", "r2"])
        for (target, horizon), models in sorted(grouped.items()):
            winner = min(models, key=lambda model: model["validation"]["rmse"])
            rows = [(model["algorithm"], model is winner, model) for model in models]
            rows.append(("persistence", False, winner["baseline"]))
            for algorithm, selected, metrics in rows:
                for split in ("validation", "test"):
                    writer.writerow([target, horizon, algorithm, selected, split,
                                     *(metrics[split][key] for key in ("mae", "mse", "rmse", "r2"))])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    export(parser.parse_args().destination)
