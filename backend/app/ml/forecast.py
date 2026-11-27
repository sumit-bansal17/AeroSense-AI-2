"""Flight-disjoint evaluation of direct, fixed-horizon forecasts."""
import json
from pathlib import Path
from threading import Lock
from uuid import uuid4

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy import select
from xgboost import XGBRegressor

from ..database.store import ROOT, Session, TrainedModel
from ..services.telemetry import TARGETS, records

INTERVAL = 10
HORIZONS = (5, 15, 30, 60)
ALGORITHMS = ("linear", "forest", "xgboost")
MODEL_ROOT = ROOT / "models" / "trained"
METRICS_PATH = ROOT / "models" / "metrics.json"
FIT_LOCK = Lock()


def grid(frame):
    frame = frame.copy()
    frame["timestamp"] = pd.to_datetime(frame.timestamp, utc=True, format="mixed")
    frame = frame.sort_values("timestamp").set_index("timestamp")
    # Right-labeled bins exclude observations later than their feature time.
    frame = frame[[*TARGETS, "humidity", "altitude"]].astype(float)
    if frame.empty:
        raise ValueError("No telemetry for forecast")
    if frame.index[-1] - frame.index[0] > pd.Timedelta(days=3):
        raise ValueError("Forecasting supports flights up to three days")
    return frame.resample(f"{INTERVAL}s", label="right", closed="right", origin="start").last()


def features(frame, target):
    history = frame.ffill(limit=12)
    result = pd.DataFrame(index=frame.index)
    for name in history:
        result[f"{name}_at_origin"] = history[name]
    for lag in (1, 2, 3, 5, 10):
        result[f"lag_{lag}"] = history[target].shift(lag)
    for window in (5, 15):
        past = history[target].shift().rolling(window, min_periods=window)
        result[f"mean_{window}"] = past.mean()
        result[f"std_{window}"] = past.std()
    hour = (frame.index.hour + frame.index.minute/60) * np.pi/12
    result["hour_sin"], result["hour_cos"] = np.sin(hour), np.cos(hour)
    result["elapsed_minutes"] = (frame.index-frame.index[0]).total_seconds()/60
    return result


def split_flights(frame):
    ids = frame.groupby("flight_id").timestamp.min().sort_values().index.tolist()
    if len(ids) < 5:
        raise ValueError("Training requires at least five independent flights")
    train, validation = int(.67*len(ids)), int(.83*len(ids))
    return ids[:train], ids[train:validation], ids[validation:]


def supervised(grids, flights, target, horizon):
    parts = []
    for flight in flights:
        values = grids[flight]
        x = features(values, target)
        x["observed"] = values[target].shift(-(horizon*60//INTERVAL))
        x["flight_id"] = flight
        parts.append(x.iloc[15:].dropna(subset=["observed", f"{target}_at_origin"]))
    return pd.concat(parts)


def estimator(algorithm):
    if algorithm == "linear":
        return make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                             StandardScaler(), LinearRegression())
    if algorithm == "forest":
        return make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                             RandomForestRegressor(n_estimators=24, max_depth=9, min_samples_leaf=8,
                                                   random_state=47017, n_jobs=2))
    return make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                         XGBRegressor(n_estimators=75, max_depth=4, learning_rate=.09,
                                      tree_method="hist", n_jobs=2, random_state=47017))


def scores(actual, predicted):
    mse = mean_squared_error(actual, predicted)
    return {"mae": float(mean_absolute_error(actual, predicted)), "mse": float(mse),
            "rmse": float(np.sqrt(mse)), "r2": float(r2_score(actual, predicted))}


def atomic_write(path, write):
    temporary = path.with_name(f"{path.name}.{uuid4().hex}.tmp")
    try:
        write(temporary)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def train(frame, targets=TARGETS, horizons=HORIZONS, algorithms=ALGORITHMS):
    with FIT_LOCK:
        return _train(frame, targets, horizons, algorithms)


def _train(frame, targets, horizons, algorithms):
    splits = split_flights(frame)
    grids = {key: grid(group) for key, group in frame.groupby("flight_id")}
    MODEL_ROOT.mkdir(parents=True, exist_ok=True)
    output = []
    for target in targets:
        for horizon in horizons:
            parts = [supervised(grids, split, target, horizon) for split in splits]
            if any(len(part) < 2 for part in parts):
                raise ValueError(f"Insufficient observed {target} values for {horizon}-minute evaluation")
            x_train, x_val, x_test = [part.drop(columns=["observed", "flight_id"]) for part in parts]
            y_train, y_val, y_test = [part.observed for part in parts]
            baseline = {"validation": scores(y_val, x_val[f"{target}_at_origin"]),
                        "test": scores(y_test, x_test[f"{target}_at_origin"])}
            for algorithm in algorithms:
                pipeline = estimator(algorithm).fit(x_train, y_train)
                predicted = pipeline.predict(x_test)
                model = pipeline.steps[-1][1]
                importance = model.feature_importances_ if hasattr(model, "feature_importances_") else np.abs(model.coef_)
                fraction = importance / max(float(importance.sum()), 1e-12)
                first = parts[2].flight_id == splits[2][0]
                points = pd.DataFrame({"timestamp": (x_test.index + pd.Timedelta(minutes=horizon)).astype(str),
                                       "actual": y_test.to_numpy(), "predicted": predicted})[first.to_numpy()]
                model_id = f"{target}-{horizon}-{algorithm}"
                version = uuid4().hex
                summary = dict(id=model_id, target=target, horizon=horizon, algorithm=algorithm, version=version,
                               validation=scores(y_val, pipeline.predict(x_val)), test=scores(y_test, predicted),
                               baseline=baseline, sample_counts=[len(part) for part in parts],
                               splits=dict(zip(("train", "validation", "test"), splits)),
                               importance=dict(sorted(zip(x_train.columns, map(float, fraction)), key=lambda p: -p[1])),
                               held_out_flight=splits[2][0], evaluation=records(points.iloc[::5]))
                atomic_write(MODEL_ROOT / f"{model_id}-{version}.joblib",
                             lambda path: joblib.dump(pipeline, path, compress=3))
                output.append(summary)
    with Session.begin() as db:
        for summary in output:
            db.merge(TrainedModel(id=summary["id"], summary=summary))
        db.flush()
        all_results = [item.summary for item in db.scalars(select(TrainedModel).order_by(TrainedModel.id))]
    atomic_write(METRICS_PATH, lambda path: path.write_text(json.dumps(all_results, indent=2)))
    return output


def forecast(frame, summary):
    history = grid(frame)
    target = summary["target"]
    if history[target].tail(16).count() < 11:
        raise ValueError("At least 11 recent target readings on the 10-second grid are required")
    origin = history.index[-1]
    x = features(history, target).iloc[[-1]]
    path = MODEL_ROOT / f"{summary['id']}-{summary['version']}.joblib"
    pipeline = joblib.load(path)
    value = float(pipeline.predict(x)[0])
    return {"origin": origin.isoformat(), "timestamp": (origin+pd.Timedelta(minutes=summary["horizon"])).isoformat(),
            "predicted": value, "persistence": float(x[f"{target}_at_origin"].iloc[0]),
            "model": summary["id"], "model_version": summary["version"],
            "target": target, "horizon": summary["horizon"]}
