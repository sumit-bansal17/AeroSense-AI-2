import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt

from ..database.store import ROOT
from ..services.telemetry import SENSORS


def render_all(data, models):
    path = ROOT / "reports" / "evaluation"
    path.mkdir(parents=True, exist_ok=True)

    def save(fig, name):
        fig.tight_layout()
        fig.savefig(path / f"{name}.png", dpi=140)
        plt.close(fig)

    for target in sorted({m["target"] for m in models}):
        entries = [m for m in models if m["target"] == target]
        best = min((m for m in entries if m["horizon"] == 5), key=lambda m: m["validation"]["rmse"])
        observed = [p["actual"] for p in best["evaluation"]]
        predicted = [p["predicted"] for p in best["evaluation"]]
        fig, ax = plt.subplots()
        ax.plot(observed, label="Observed")
        ax.plot(predicted, label="Forecast")
        ax.set(title=f"{target.upper()} held-out flight, 5 minutes", xlabel="Evaluation point")
        ax.legend()
        save(fig, f"{target}-actual-vs-predicted")
        fig, ax = plt.subplots()
        ax.scatter(predicted, [a-b for a,b in zip(observed, predicted)], s=9)
        ax.axhline(0, color="gray")
        ax.set(xlabel="Prediction", ylabel="Observation minus prediction")
        save(fig, f"{target}-residuals")
        fig, ax = plt.subplots()
        ranked = list(best["importance"].items())[:10][::-1]
        ax.barh([p[0] for p in ranked], [p[1] for p in ranked])
        ax.set(xlabel="Normalized importance")
        save(fig, f"{target}-importance")
        fig, ax = plt.subplots()
        metric = [m for m in entries if m["horizon"] == 5]
        ax.bar([m["algorithm"] for m in metric]+["persistence"],
               [m["test"]["rmse"] for m in metric]+[best["baseline"]["test"]["rmse"]])
        ax.set(ylabel="Held-out RMSE", title=f"{target.upper()} 5-minute model comparison")
        save(fig, f"{target}-model-comparison")
        fig, ax = plt.subplots()
        for algorithm in sorted({m["algorithm"] for m in entries}):
            group = sorted((m for m in entries if m["algorithm"] == algorithm), key=lambda m: m["horizon"])
            ax.plot([m["horizon"] for m in group], [m["test"]["rmse"] for m in group], "o-", label=algorithm)
        ax.plot([m["horizon"] for m in group], [m["baseline"]["test"]["rmse"] for m in group], "o--", label="persistence")
        ax.set(xlabel="Forecast minutes", ylabel="Held-out RMSE")
        ax.legend()
        save(fig, f"{target}-horizon-performance")
    correlation = data[list(SENSORS)].corr()
    fig, ax = plt.subplots(figsize=(9, 8))
    colors = ax.imshow(correlation, vmin=-1, vmax=1, cmap="coolwarm")
    ax.set_xticks(range(len(SENSORS)), SENSORS, rotation=55, ha="right")
    ax.set_yticks(range(len(SENSORS)), SENSORS)
    fig.colorbar(colors, ax=ax, label="Pearson r")
    save(fig, "correlation")
