"""Generate reproducible synthetic flight CSVs and a separately cleaned dataset."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from backend.app.services.telemetry import clean, RANGES

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
INTERVAL = 10
SCENARIOS = [
    ("Residential", "Indiranagar", 12.9784, 77.6408, 26),
    ("Industrial", "Peenya", 13.0279, 77.5191, 70),
    ("Heavy traffic", "Silk Board", 12.9178, 77.6238, 59),
    ("Agricultural", "Hesaraghatta", 13.1415, 77.4741, 34),
    ("Urban park", "Cubbon Park", 12.9763, 77.5929, 17),
]


def generate():
    rng = np.random.default_rng(47017)
    for directory in ("raw", "processed"):
        (DATA / directory).mkdir(parents=True, exist_ok=True)
    frames, metadata = [], []
    for i in range(36):
        scenario, location, lat, lon, base = SCENARIOS[i % len(SCENARIOS)]
        duty, hour = (("Morning", 7), ("Afternoon", 13), ("Evening", 18))[(i // 5) % 3]
        flight_id = f"flight_{i+1:03}"
        start = pd.Timestamp("2025-06-01", tz="UTC") + pd.Timedelta(days=i, hours=hour-5, minutes=-30)
        t = np.arange(1000) * INTERVAL
        phase = t / t[-1]
        angle = phase * (6 + i % 3) * np.pi
        ramp = np.minimum(1, np.minimum(t, t[-1]-t) / 220)
        radius = (.0021 + .0006*np.sin(angle/3)) * ramp
        latitude = lat + radius*np.sin(angle)
        longitude = lon + radius*np.cos(angle)*1.5
        altitude = ramp * (70 + 13*np.sin(angle/2) + i % 12)
        temp = 24 + (hour == 13)*6 + (hour == 18)*2 + rng.normal(0, 1.8) + 2*np.sin(phase*3+i) - altitude*.006
        humidity = 87 - temp*1.12 + 2*np.cos(angle/3)
        plume_lon = lon + .002 * rng.choice([-1, 1])
        plume = (32 + 90*(i%4 == 1))*np.exp(-((longitude-plume_lon)**2+(latitude-lat-.001)**2)/.0000015)
        drift = 13*np.sin(angle/2.3+i) + 6*np.cos(angle+i)
        common = base + plume + drift + .8*(humidity-55) + rng.normal(0, 2.7, t.size)
        values = dict(latitude=latitude, longitude=longitude, altitude=altitude,
                      temperature=temp+rng.normal(0,.18,t.size), humidity=humidity+rng.normal(0,.4,t.size),
                      mq4=30 + common*(1.1+.35*(i%5==3)),
                      mq7=18 + common*(.8+.4*(i%5==2)) + rng.normal(0,3,t.size),
                      mq135=26 + 1.4*common, mq2=22+1.25*common+rng.normal(0,3,t.size),
                      pressure=1010-altitude*.105+np.sin(angle/4), iaq=28+1.45*common,
                      eco2=440+4.5*common, bvoc=.45+.035*common,
                      object_temperature=temp+3+plume*.07, battery_level=100-phase*(68+i%10))
        frame = pd.DataFrame({k: np.clip(v,*RANGES[k]).round(6) for k,v in values.items()})
        frame.insert(0, "flight_id", flight_id)
        frame.insert(1, "timestamp", start + pd.to_timedelta(t, unit="s"))
        frame.insert(2, "elapsed_seconds", t)
        for sensor in ("mq4", "mq7", "mq135", "mq2", "temperature", "humidity"):
            frame.loc[rng.choice(t.size, 5, replace=False), sensor] = np.nan
        frame.loc[rng.choice(t.size, 2, replace=False), "mq135"] += 95
        frame.to_csv(DATA / "raw" / f"{flight_id}.csv", index=False)
        frames.append(clean(frame))
        metadata.append(dict(flight_id=flight_id, mission=f"{location} {duty.lower()} patrol",
                             location=location, scenario=scenario, duty=duty, start=start.isoformat(),
                             duration_seconds=int(t[-1]), simulated_pollution_event=i%4==1,
                             conditions={"temperature_c": round(float(temp.mean()), 2),
                                         "humidity_percent": round(float(humidity.mean()), 2)}))
    pd.concat(frames, ignore_index=True).to_csv(DATA / "processed" / "combined_dataset.csv", index=False)
    (DATA / "raw" / "malformed.csv").write_text("timestamp,latitude,longitude,mq4\ninvalid,99,320,bad\n")
    (DATA / "dataset_metadata.json").write_text(json.dumps(
        dict(synthetic=True, seed=47017, sampling_seconds=INTERVAL, records=36000, flights=metadata), indent=2))
    print("Generated 36,000 synthetic readings across 36 flights")


if __name__ == "__main__":
    generate()
