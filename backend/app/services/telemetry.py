import io
import re

import numpy as np
import pandas as pd

RANGES = {
    "latitude": (-90, 90), "longitude": (-180, 180), "altitude": (-500, 9000),
    "mq4": (0, 1000), "mq7": (0, 1000), "mq135": (0, 1000), "mq2": (0, 1000),
    "temperature": (-40, 80), "humidity": (0, 100), "pressure": (300, 1200),
    "iaq": (0, 500), "eco2": (350, 10000), "bvoc": (0, 60),
    "object_temperature": (-70, 200), "battery_level": (0, 100),
}
TARGETS = ("mq4", "mq7", "mq135", "mq2", "temperature")
SENSORS = tuple(k for k in RANGES if k not in ("latitude", "longitude"))
ALIASES = {"datetime": "timestamp", "time": "timestamp", "utctime": "timestamp",
           "lat": "latitude", "lon": "longitude", "lng": "longitude",
           "temp": "temperature", "tempc": "temperature", "gpslat": "latitude",
           "gpslon": "longitude", "methane": "mq4", "ch4": "mq4", "co": "mq7",
           "carbonmonoxide": "mq7"}
ALIASES.update({re.sub(r"[^a-z0-9]", "", k): k
                for k in (*RANGES, "flight_id", "timestamp", "elapsed_seconds")})


def clean(raw):
    frame = raw.rename(columns=lambda k: ALIASES.get(re.sub(r"[^a-z0-9]", "", str(k).lower()), k)).copy()
    if frame.columns.duplicated().any():
        raise ValueError("CSV contains duplicate mapped columns")
    if "flight_id" in frame and frame.flight_id.nunique() > 1:
        raise ValueError("Upload one flight per CSV")
    required = {"timestamp", "latitude", "longitude"}
    if not required.issubset(frame) or not set(SENSORS).intersection(frame):
        raise ValueError("CSV requires timestamp, latitude, longitude, and at least one sensor")
    frame["timestamp"] = pd.to_datetime(frame.timestamp, utc=True, errors="coerce", format="mixed")
    for k, (lo, hi) in RANGES.items():
        series = pd.to_numeric(frame[k], errors="coerce") if k in frame else pd.Series(np.nan, index=frame.index)
        frame[k] = series.where(series.between(lo, hi))
    frame = (frame.dropna(subset=list(required)).sort_values("timestamp", kind="stable")
             .drop_duplicates("timestamp").reset_index(drop=True))
    if frame.empty or not frame[list(SENSORS)].notna().any().any():
        raise ValueError("CSV has no valid telemetry")
    frame["elapsed_seconds"] = (frame.timestamp - frame.timestamp.iloc[0]).dt.total_seconds()
    # Past-only robust deviation flags preserve short pollution events for review.
    med = frame[list(TARGETS)].shift().rolling(31, min_periods=12).median()
    deviation = (frame[list(TARGETS)] - med).abs()
    scale = deviation.shift().rolling(31, min_periods=12).median().clip(lower=2)
    frame["outlier"] = deviation.gt(scale * 12).any(axis=1)
    return frame


def read_csv(content):
    try:
        return clean(pd.read_csv(io.BytesIO(content), encoding="utf-8-sig"))
    except (UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise ValueError("CSV must be readable UTF-8 with a valid header") from exc


def records(frame):
    return frame.astype(object).where(pd.notna(frame), None).to_dict("records")


def distance_km(frame):
    lat, lon = (np.radians(frame[k].to_numpy()) for k in ("latitude", "longitude"))
    a = np.sin(np.diff(lat)/2)**2 + np.cos(lat[1:])*np.cos(lat[:-1])*np.sin(np.diff(lon)/2)**2
    return float(12742 * np.arcsin(np.sqrt(a.clip(0, 1))).sum())
