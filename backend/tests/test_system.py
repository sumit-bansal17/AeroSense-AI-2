from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import func, select

API = "/api/v1"


def test_seed_dashboard_and_filters(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    summary = client.get(API + "/analytics/summary").json()
    assert summary["flights"] == 36
    assert summary["readings"] == 36000
    assert summary["distance_km"] > 0 and summary["alerts"] > 0 and summary["hotspots"] > 0
    results = client.get(API + "/flights", params={"location": "Peenya", "q": "patrol", "limit": 2}).json()
    assert len(results["items"]) == 2 and results["total"] > 2
    assert "mq135" in client.get(API + "/analytics/sensors").json()


def test_ingest_validate_export_and_delete(client):
    malformed = Path("data/raw/malformed.csv").read_bytes()
    assert client.post(API + "/flights/preview", files={"file": ("bad.csv", malformed)}).status_code == 422
    assert client.post(API + "/flights/upload", files={"file": ("bad.csv", malformed)}).status_code == 422
    mixed = b"flight_id,timestamp,latitude,longitude,mq4\na,2025-01-01T00:00:00Z,12,77,80\nb,2025-01-01T00:00:10Z,12,77,90\n"
    assert client.post(API + "/flights/preview", files={"file": ("mixed.csv", mixed)}).status_code == 422
    payload = b"timestamp,Lat,Lng,MQ-135,Temp\n2025-01-01T00:00:20Z,12,77,450,25\n2025-01-01T00:00:00Z,12,77,120,22\n2025-01-01T00:00:00Z,12,77,200,44\n2025-01-01T00:01:00Z,99,88,300,27\n"
    files = {"file": ("../mission.csv", payload)}
    preview = client.post(API + "/flights/preview", files=files).json()
    assert preview["valid_rows"] == 2 and preview["filename"] == "mission.csv"
    result = client.post(API + "/flights/upload", files=files, data={"name": "CSV test"})
    assert result.status_code == 201
    identifier = result.json()["id"]
    path = API + "/flights/" + identifier
    assert client.post(API + "/flights/preview", files=files).json()["duplicate"] == identifier
    assert client.post(API + "/flights/upload", files=files).status_code == 409
    assert client.get(path).json()["statistics"]["temperature"]["mean"] == 23.5
    assert client.get(path + "/readings", params={"limit": 1, "offset": 1}).json()["items"][0]["elapsed_seconds"] == 20
    assert "mq135" in client.get(f"{API}/reports/flight/{identifier}/csv").text
    assert client.get(f"{API}/reports/flight/{identifier}/pdf").content.startswith(b"%PDF")
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    from backend.app.database.store import Alert, SensorReading, Session
    with Session() as db:
        for model in (Alert, SensorReading):
            assert db.scalar(select(func.count()).where(model.flight_id == identifier)) == 0


@pytest.mark.parametrize("mode", ["actual", "relative"])
def test_comparison_and_map(client, mode):
    params = [("ids", "flight_001"), ("ids", "flight_002"), ("sensor", "mq135"), ("mode", mode)]
    response = client.get(API + "/analytics/combined", params=params)
    assert response.status_code == 200
    data = response.json()
    assert data["mode"] == mode and len(data["series"]) == 2
    assert all(s["points"][0]["elapsed_seconds"] == 0 for s in data["series"])
    assert data["correlation"]["temperature"]["temperature"] == 1
    empty = client.get(API + "/analytics/combined", params=params + [("start", "2031-01-01T00:00Z")])
    assert empty.status_code == 200 and not empty.json()["series"][0]["points"]
    routes = client.get(API + "/gps/combined", params=params[:3]).json()
    assert len(routes) == 2 and all(g["route"][0]["elapsed_seconds"] == 0 for g in routes)
    assert all(-90 <= row["latitude"] <= 90 for g in routes for row in g["route"])


def test_thresholds_and_reports(client):
    assert client.get(API + "/alerts/configs").status_code == 200
    path = API + "/alerts/configs/mq135"
    assert client.put(path, json={"warning": 150, "critical": 100}).status_code == 422
    assert client.put(path, json={"warning": 95, "critical": 125}).status_code == 200
    for level in ("normal", "warning", "critical"):
        options = {"level": level, "sensor": "mq135", "limit": 5}
        rows = client.get(API + "/alerts/recent", params=options).json()["items"]
        assert rows and all(row["level"] == level for row in rows)
    for kind in ("environment", "models"):
        response = client.get(f"{API}/reports/{kind}/pdf")
        assert response.content.startswith(b"%PDF")


def test_train_and_forecast_every_horizon(client):
    assert client.get(API + "/ml/models").status_code == 200
    for horizon in (5, 15, 30, 60):
        settings = {"target": "mq135", "horizon": horizon}
        response = client.post(API + "/ml/train", json={**settings, "algorithm": "all" if horizon == 5 else "linear"})
        assert response.status_code == 200, response.text
        models = client.get(API + "/ml/models", params=settings).json()
        assert len(models) == (3 if horizon == 5 else 1)
        for model in models:
            splits = list(map(set, model["splits"].values()))
            assert sum(map(len, splits)) == len(set.union(*splits)) == 36
            assert model["test"]["mse"] >= 0 and model["baseline"]["test"]["mae"] >= 0
        response = client.post(API + "/ml/predict", json={**settings, "flight_id": "flight_036"})
        assert response.status_code == 201, response.text
        prediction = response.json()
        assert (pd.Timestamp(prediction["timestamp"]) - pd.Timestamp(prediction["origin"])).total_seconds() == horizon*60
        csv = client.get(f"{API}/reports/predictions/{prediction['id']}/csv")
        assert csv.status_code == 200 and "persistence" in csv.text
        saved = client.get(API + "/ml/predictions", params={"flight_id": "flight_036"}).json()
        assert prediction["id"] in {item["id"] for item in saved}
    assert client.get(API + "/reports/models/pdf").content.startswith(b"%PDF")


def test_features_preserve_forecast_origin():
    from backend.app.ml.forecast import features, grid, split_flights, supervised
    frame = pd.read_csv("data/processed/combined_dataset.csv")
    train, validation, test = split_flights(frame)
    assert (len(train), len(validation), len(test)) == (24, 5, 7)
    grid_values = grid(frame[frame.flight_id == train[0]])
    index = grid_values.index[120]
    x = features(grid_values, "mq135")
    changed = grid_values.copy()
    changed.iloc[121:] = 999
    pd.testing.assert_series_equal(x.loc[index], features(changed, "mq135").loc[index])
    supervised_data = supervised({train[0]: grid_values}, [train[0]], "mq135", 5)
    assert supervised_data.loc[index, "observed"] == grid_values.mq135.iloc[150]
    assert x.loc[index, "lag_10"] == grid_values.mq135.ffill().iloc[110]
