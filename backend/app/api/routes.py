import logging
from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Annotated, Literal
from uuid import uuid4

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DatabaseSession

from ..database.store import Alert, AlertConfiguration, Flight, Prediction, SensorReading, Session, TrainedModel, serialize
from ..ml.forecast import ALGORITHMS, forecast, train
from ..schemas.requests import ForecastRequest, Thresholds, TrainRequest
from ..services.missions import decimate, frame_for, ingest, populate_alerts, statistics
from ..services.reports import attachment, make_pdf
from ..services.telemetry import RANGES, SENSORS, read_csv, records

router = APIRouter(prefix="/api/v1")
log = logging.getLogger("aerosense")
DISCLAIMER = "Educational demonstration thresholds. Gas response scores are not certified industrial safety measurements."


def session():
    with Session() as db:
        yield db


DB = Annotated[DatabaseSession, Depends(session)]
Limit = Annotated[int, Query(ge=1, le=1000)]
Offset = Annotated[int, Query(ge=0)]
Upload = Annotated[UploadFile, File()]
FlightIds = Annotated[list[str], Query(min_length=1, max_length=40)]


def find(db, model, key):
    result = db.get(model, key)
    if result is None:
        raise HTTPException(404, f"{model.__name__} not found")
    return result


def validate_sensor(sensor):
    if sensor not in SENSORS:
        raise HTTPException(422, "Unknown sensor")
    return sensor


def upload_bytes(file):
    filename = PurePosixPath((file.filename or "").replace(chr(92), "/")).name
    if not filename.lower().endswith(".csv") or len(filename) > 255:
        raise HTTPException(422, "Choose a CSV file with a valid filename")
    content = file.file.read(12 * 1024**2 + 1)
    if len(content) > 12 * 1024**2:
        raise HTTPException(413, "CSV exceeds the 12 MiB limit")
    return content, filename


@router.post("/flights/preview")
def preview(file: Upload, db: DB):
    from hashlib import sha256
    content, filename = upload_bytes(file)
    try:
        frame = read_csv(content)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    existing = db.scalar(select(Flight.id).where(Flight.sha256 == sha256(content).hexdigest()))
    return {"filename": filename, "duplicate": existing, "valid_rows": len(frame),
            "outliers": int(frame.outlier.sum()), "preview": records(frame.head(8))}


@router.post("/flights/upload", status_code=201)
def upload(file: Upload, db: DB, name: Annotated[str, Form(max_length=150)] = "",
           location: Annotated[str, Form(max_length=150)] = "",
           synthetic: Annotated[bool, Form()] = False):
    content, filename = upload_bytes(file)
    try:
        with db.begin():
            flight = ingest(db, content, filename, name.strip() or filename[:-4][:150],
                            location.strip() or "Unspecified", synthetic=synthetic)
        log.info("Imported flight %s with %s readings", flight.id, flight.count)
        return serialize(flight)
    except (FileExistsError, IntegrityError) as exc:
        raise HTTPException(409, "This CSV was already imported") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/flights")
def flights(db: DB, q: Annotated[str, Query(max_length=150)] = "",
            location: Annotated[str, Query(max_length=150)] = "",
            limit: Limit = 50, offset: Offset = 0):
    filters = []
    if q:
        filters.append(Flight.name.icontains(q, autoescape=True) | Flight.location.icontains(q, autoescape=True))
    if location:
        filters.append(Flight.location == location)
    query = select(Flight).where(*filters).order_by(Flight.started_at.desc(), Flight.id)
    items = db.scalars(query.limit(limit).offset(offset))
    return {"items": [serialize(row) for row in items],
            "total": db.scalar(select(func.count()).select_from(Flight).where(*filters))}


@router.get("/flights/{flight_id}")
def flight_details(flight_id: str, db: DB):
    flight = find(db, Flight, flight_id)
    return {**serialize(flight), "statistics": statistics(frame_for(db, flight_id), SENSORS)}


@router.delete("/flights/{flight_id}", status_code=204)
def delete_flight(flight_id: str, db: DB):
    with db.begin():
        db.delete(find(db, Flight, flight_id))
    return Response(status_code=204)


@router.get("/flights/{flight_id}/readings")
def readings(flight_id: str, db: DB, limit: Limit = 200, offset: Offset = 0):
    flight = find(db, Flight, flight_id)
    rows = db.scalars(select(SensorReading).where(SensorReading.flight_id == flight_id)
                      .order_by(SensorReading.timestamp).limit(limit).offset(offset))
    return {"total": flight.count, "items": [serialize(row) for row in rows]}


@router.get("/analytics/summary")
def dashboard(db: DB):
    total, count, distance = db.execute(select(func.count(Flight.id), func.sum(Flight.count),
                                                func.sum(Flight.distance_km))).one()
    sensors = ("temperature", "humidity", "iaq", "mq4", "mq7", "mq135", "mq2")
    averages = dict(zip(sensors, db.execute(select(*(func.avg(getattr(SensorReading, k)) for k in sensors))).one()))
    day = func.substr(SensorReading.timestamp, 1, 10)
    trend = db.execute(select(day.label("day"), *(func.avg(getattr(SensorReading, k)).label(k) for k in sensors))
                       .group_by(day).order_by(day.desc()).limit(30)).mappings().all()[::-1]
    recent = db.scalars(select(Flight).order_by(Flight.started_at.desc()).limit(5))
    alerts = db.scalar(select(func.count(Alert.id)))
    hotspots = db.scalar(select(func.count()).select_from(
        select(Alert.flight_id, Alert.timestamp).where(Alert.level == "critical").distinct().subquery()))
    return dict(flights=total, readings=count or 0, distance_km=distance or 0, averages=averages,
                alerts=alerts, hotspots=hotspots, models=db.scalar(select(func.count(TrainedModel.id))),
                trend=[dict(row) for row in trend], recent=[serialize(row) for row in recent])


@router.get("/analytics/sensors")
def sensors():
    return {key: RANGES[key] for key in SENSORS}


def utc(value):
    return pd.Timestamp(value if value.tzinfo else value.replace(tzinfo=timezone.utc)).tz_convert("UTC")


@router.get("/analytics/combined")
def analytics(db: DB, ids: FlightIds, sensor: str = "mq135",
              mode: Literal["actual", "relative"] = "relative",
              start: datetime | None = None, end: datetime | None = None):
    validate_sensor(sensor)
    if start and end and utc(start) > utc(end):
        raise HTTPException(422, "Start must be before end")
    all_frames, series = [], []
    for key in dict.fromkeys(ids):
        flight = find(db, Flight, key)
        frame = frame_for(db, key)
        times = pd.to_datetime(frame.timestamp, utc=True, format="mixed")
        if start:
            frame = frame[times >= utc(start)]
        if end:
            frame = frame[times <= utc(end)]
        all_frames.append(frame)
        sampled = decimate(frame[["timestamp", "elapsed_seconds", sensor]], 350).rename(columns={sensor: "value"})
        series.append({"id": key, "name": flight.name, "points": records(sampled)})
    combined = pd.concat(all_frames)
    correlation = combined[list(SENSORS)].apply(pd.to_numeric).corr().round(3)
    return {"mode": mode, "series": series, "statistics": statistics(combined, SENSORS),
            "correlation": dict(zip(correlation.index, records(correlation)))}


@router.get("/gps/combined")
def routes(db: DB, ids: FlightIds, sensor: str = "mq135"):
    validate_sensor(sensor)
    keys = list(dict.fromkeys(ids))
    flights = {flight.id: flight for flight in db.scalars(select(Flight).where(Flight.id.in_(keys)))}
    for key in keys:
        if key not in flights:
            find(db, Flight, key)
    config = db.get(AlertConfiguration, sensor)
    column = getattr(SensorReading, sensor)
    rows = db.execute(select(SensorReading.flight_id, SensorReading.timestamp,
                             SensorReading.latitude, SensorReading.longitude,
                             column.label(sensor))
                      .where(SensorReading.flight_id.in_(keys))
                      .order_by(SensorReading.flight_id, SensorReading.timestamp)).mappings().all()
    frame = pd.DataFrame.from_records([dict(row) for row in rows],
                                      columns=["flight_id", "timestamp", "latitude", "longitude", sensor])
    grouped = {key: group.drop(columns="flight_id") for key, group in frame.groupby("flight_id", sort=False)}
    result = []
    for key in keys:
        flight = flights[key]
        mission = grouped.get(key, pd.DataFrame(columns=["timestamp", "latitude", "longitude", sensor]))
        hotspots = mission[mission[sensor] >= config.warning].copy() if config else mission.iloc[:0].copy()
        hotspots["level"] = ["critical" if v >= config.critical else "warning" for v in hotspots[sensor]]
        route = decimate(mission[["timestamp", "latitude", "longitude", sensor]], 180)
        result.append({"id": key, "name": flight.name, "route": records(route),
                       "hotspots": records(hotspots.nlargest(20, sensor))})
    return result


@router.get("/alerts/configs")
def configs(db: DB):
    return [serialize(config) for config in db.scalars(select(AlertConfiguration).order_by(AlertConfiguration.sensor))]


@router.put("/alerts/configs/{sensor}")
def update_config(sensor: str, payload: Thresholds, db: DB):
    validate_sensor(sensor)
    low, high = RANGES[sensor]
    if not low <= payload.warning < payload.critical <= high:
        raise HTTPException(422, f"Set increasing thresholds within {low} to {high}")
    with db.begin():
        config = db.merge(AlertConfiguration(sensor=sensor, **payload.model_dump()))
        db.flush()
        db.execute(delete(Alert).where(Alert.sensor == sensor))
        populate_alerts(db, config)
    return serialize(config)


@router.get("/alerts/recent")
def recent_alerts(db: DB, limit: Limit = 100, offset: Offset = 0,
                  level: Literal["normal", "warning", "critical"] | None = None, sensor: str = "mq135"):
    if level == "normal":
        column = getattr(SensorReading, validate_sensor(sensor))
        config = db.get(AlertConfiguration, sensor)
        if not config:
            return {"items": [], "disclaimer": DISCLAIMER}
        query = select(SensorReading, Flight.name).join(Flight).where(column < config.warning)
        rows = db.execute(query.order_by(SensorReading.timestamp.desc(), SensorReading.id.desc()).limit(limit).offset(offset))
        items = [dict(serialize(row), sensor=sensor, value=getattr(row, sensor), level="normal", flight=name)
                 for row, name in rows]
    else:
        query = select(Alert, Flight.name).join(Flight)
        if level:
            query = query.where(Alert.level == level)
        rows = db.execute(query.order_by(Alert.timestamp.desc(), Alert.id.desc()).limit(limit).offset(offset))
        items = [dict(serialize(row), flight=name) for row, name in rows]
    return {"items": items, "disclaimer": DISCLAIMER}


@router.get("/ml/models")
def models(db: DB, target: str | None = None, horizon: int | None = None):
    found = [item.summary for item in db.scalars(select(TrainedModel))]
    matching = [m for m in found if (target is None or target == m["target"]) and
                (horizon is None or horizon == m["horizon"])]
    return sorted(matching, key=lambda m: (m["target"], m["horizon"], m["validation"]["rmse"], m["algorithm"]))


@router.post("/ml/train")
def train_api(payload: TrainRequest, db: DB):
    ids = db.scalars(select(Flight.id).where(Flight.synthetic.is_(True))).all()
    if not ids:
        raise HTTPException(422, "Seed the synthetic training flights first")
    frame = pd.concat([frame_for(db, key) for key in ids], ignore_index=True)
    db.close()
    chosen = ALGORITHMS if payload.algorithm == "all" else (payload.algorithm,)
    try:
        return train(frame, (payload.target,), (payload.horizon,), chosen)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/ml/predict", status_code=201)
def predict(payload: ForecastRequest, db: DB):
    find(db, Flight, payload.flight_id)
    candidates = models(db, payload.target, payload.horizon)
    chosen = next((m for m in candidates if payload.algorithm in ("best", m["algorithm"])), None)
    if chosen is None:
        raise HTTPException(409, "Train this model before forecasting")
    try:
        result = forecast(frame_for(db, payload.flight_id), chosen)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(409, "Model artifact is missing. Retrain this model.") from exc
    identifier = str(uuid4())
    db.add(Prediction(id=identifier, flight_id=payload.flight_id, result=result))
    db.commit()
    return dict(result, id=identifier)


@router.get("/ml/predictions")
def predictions(db: DB, flight_id: str | None = None, limit: Limit = 50, offset: Offset = 0):
    query = select(Prediction, Flight.name).join(Flight)
    if flight_id:
        find(db, Flight, flight_id)
        query = query.where(Prediction.flight_id == flight_id)
    rows = db.execute(query.order_by(Prediction.result["origin"].as_string().desc(), Prediction.id)
                      .limit(limit).offset(offset))
    return [{"id": item.id, "flight_id": item.flight_id, "flight": name, **item.result}
            for item, name in rows]


@router.get("/reports/predictions/{identifier}/csv")
def prediction_csv(identifier: str, db: DB):
    item = find(db, Prediction, identifier)
    return attachment(pd.DataFrame([dict(item.result, flight_id=item.flight_id)]).to_csv(index=False),
                      f"{identifier}.csv", "text/csv")


@router.get("/reports/flight/{flight_id}/csv")
def report_csv(flight_id: str, db: DB):
    find(db, Flight, flight_id)
    return attachment(frame_for(db, flight_id).drop(columns=["id"]).to_csv(index=False),
                      f"{flight_id}.csv", "text/csv")


@router.get("/reports/flight/{flight_id}/pdf")
def flight_pdf(flight_id: str, db: DB):
    flight = find(db, Flight, flight_id)
    frame = frame_for(db, flight_id)
    events = db.scalars(select(Alert).where(Alert.flight_id == flight_id)
                        .order_by(Alert.level, Alert.timestamp.desc()).limit(18)).all()
    return attachment(make_pdf("Mission report", [(flight.name, frame)], events, models(db), serialize(flight)),
                      f"{flight_id}.pdf", "application/pdf")


@router.get("/reports/{kind}/pdf")
def combined_pdf(kind: Literal["environment", "models"], db: DB):
    summaries = models(db)
    if kind == "models":
        content = make_pdf("Model performance", [], [], summaries)
    else:
        recent = db.scalars(select(Flight).order_by(Flight.started_at.desc()).limit(5)).all()
        frames = [(item.name, frame_for(db, item.id)) for item in recent]
        ids = [item.id for item in recent]
        events = db.scalars(select(Alert).where(Alert.flight_id.in_(ids))
                            .order_by(Alert.timestamp.desc()).limit(18)).all()
        content = make_pdf("Environmental analysis · five latest missions", frames, events, summaries)
    return attachment(content, f"{kind}.pdf", "application/pdf")
