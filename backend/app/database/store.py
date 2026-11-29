import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import JSON, Boolean, Float, ForeignKey, Index, Integer, String, UniqueConstraint, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env")
(ROOT / "data").mkdir(exist_ok=True)
URL = os.getenv("DATABASE_URL", f"sqlite:///{(ROOT / 'data' / 'aerosense.sqlite3').as_posix()}")
if URL.startswith("postgres://"):
    URL = "postgresql+psycopg://" + URL.removeprefix("postgres://")
elif URL.startswith("postgresql://"):
    URL = "postgresql+psycopg://" + URL.removeprefix("postgresql://")
engine = create_engine(URL, connect_args={"check_same_thread": False} if URL.startswith("sqlite") else {})
if URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def sqlite_settings(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=10000")


class Base(DeclarativeBase):
    pass


class Flight(Base):
    __tablename__ = "flights"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    location: Mapped[str] = mapped_column(String(150), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    started_at: Mapped[str] = mapped_column(String(40), index=True)
    duration_seconds: Mapped[float]
    distance_km: Mapped[float]
    count: Mapped[int]
    synthetic: Mapped[bool] = mapped_column(Boolean, default=False)


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (UniqueConstraint("flight_id", "timestamp"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    flight_id: Mapped[str] = mapped_column(ForeignKey("flights.id", ondelete="CASCADE"))
    timestamp: Mapped[str] = mapped_column(String(40))
    elapsed_seconds: Mapped[float]
    latitude: Mapped[float]
    longitude: Mapped[float]
    altitude: Mapped[float | None]
    mq4: Mapped[float | None]
    mq7: Mapped[float | None]
    mq135: Mapped[float | None]
    mq2: Mapped[float | None]
    temperature: Mapped[float | None]
    humidity: Mapped[float | None]
    pressure: Mapped[float | None]
    iaq: Mapped[float | None]
    eco2: Mapped[float | None]
    bvoc: Mapped[float | None]
    object_temperature: Mapped[float | None]
    battery_level: Mapped[float | None]
    outlier: Mapped[bool]


class TrainedModel(Base):
    __tablename__ = "trained_models"
    id: Mapped[str] = mapped_column(String(70), primary_key=True)
    summary: Mapped[dict] = mapped_column(JSON)


class Prediction(Base):
    __tablename__ = "predictions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    flight_id: Mapped[str] = mapped_column(ForeignKey("flights.id", ondelete="CASCADE"), index=True)
    result: Mapped[dict] = mapped_column(JSON)


class AlertConfiguration(Base):
    __tablename__ = "alert_configurations"
    sensor: Mapped[str] = mapped_column(String(30), primary_key=True)
    warning: Mapped[float]
    critical: Mapped[float]


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (Index("alert_flight_timestamp", "flight_id", "timestamp"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    flight_id: Mapped[str] = mapped_column(ForeignKey("flights.id", ondelete="CASCADE"))
    sensor: Mapped[str] = mapped_column(String(30), index=True)
    timestamp: Mapped[str] = mapped_column(String(40), index=True)
    level: Mapped[str] = mapped_column(String(12))
    value: Mapped[float]
    latitude: Mapped[float]
    longitude: Mapped[float]


Session = sessionmaker(engine, expire_on_commit=False)
DEFAULTS = {"mq4": (120, 180), "mq7": (100, 145), "mq135": (140, 205),
            "mq2": (130, 190), "iaq": (140, 210), "temperature": (33, 38)}


def initialize():
    Base.metadata.create_all(engine)
    with Session.begin() as db:
        for sensor, (warning, critical) in DEFAULTS.items():
            if not db.get(AlertConfiguration, sensor):
                db.add(AlertConfiguration(sensor=sensor, warning=warning, critical=critical))


def serialize(row):
    return {c.key: getattr(row, c.key) for c in row.__table__.columns}
