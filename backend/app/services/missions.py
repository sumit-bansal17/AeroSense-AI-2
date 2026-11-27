from hashlib import sha256
from uuid import uuid4

import pandas as pd
from sqlalchemy import case, insert, literal, select

from ..database.store import Alert, AlertConfiguration, Flight, SensorReading
from .telemetry import RANGES, distance_km, read_csv, records


def iso(timestamp):
    return timestamp.isoformat(timespec="microseconds").replace("+00:00", "Z")


def frame_for(db, flight_id):
    rows = db.execute(select(SensorReading.__table__).where(SensorReading.flight_id == flight_id)
                      .order_by(SensorReading.timestamp)).mappings().all()
    return pd.DataFrame([dict(row) for row in rows], columns=SensorReading.__table__.columns.keys())


def ingest(db, content, filename, name, location, *, synthetic=False, flight_id=None, frame=None):
    digest = sha256(content).hexdigest()
    if db.scalar(select(Flight.id).where(Flight.sha256 == digest)):
        raise FileExistsError("This CSV was already imported")
    frame = read_csv(content) if frame is None else frame
    flight = Flight(id=flight_id or str(uuid4()), sha256=digest,
                    filename=filename, name=name, location=location, synthetic=synthetic,
                    started_at=iso(frame.timestamp.iloc[0]), duration_seconds=float(frame.elapsed_seconds.iloc[-1]),
                    count=len(frame), distance_km=distance_km(frame))
    db.add(flight)
    db.flush()
    values = frame[[*RANGES, "timestamp", "elapsed_seconds", "outlier"]].copy()
    values["timestamp"] = values.timestamp.map(iso)
    values["flight_id"] = flight.id
    db.execute(insert(SensorReading).execution_options(render_nulls=True), records(values))
    for config in db.scalars(select(AlertConfiguration)):
        populate_alerts(db, config, flight.id)
    return flight


def populate_alerts(db, config, flight_id=None):
    sensor = getattr(SensorReading, config.sensor)
    query = select(SensorReading.flight_id, literal(config.sensor), SensorReading.timestamp,
                   case((sensor >= config.critical, "critical"), else_="warning"),
                   sensor, SensorReading.latitude, SensorReading.longitude).where(sensor >= config.warning)
    if flight_id:
        query = query.where(SensorReading.flight_id == flight_id)
    db.execute(insert(Alert).from_select(
        ["flight_id", "sensor", "timestamp", "level", "value", "latitude", "longitude"], query))


def statistics(frame, sensors):
    return {sensor: {"min": float(series.min()), "max": float(series.max()),
                     "mean": float(series.mean()), "count": int(series.size)}
            for sensor in sensors if not (series := frame[sensor].dropna()).empty}


def decimate(frame, limit):
    if len(frame) <= limit:
        return frame
    return frame.iloc[[i*(len(frame)-1)//(limit-1) for i in range(limit)]]
