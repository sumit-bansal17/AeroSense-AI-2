from typing import Literal

from pydantic import BaseModel, FiniteFloat


class ModelOptions(BaseModel):
    target: Literal["mq4", "mq7", "mq135", "mq2", "temperature"]
    horizon: Literal[5, 15, 30, 60]


class TrainRequest(ModelOptions):
    algorithm: Literal["all", "linear", "forest", "xgboost"] = "all"


class ForecastRequest(ModelOptions):
    flight_id: str
    algorithm: Literal["best", "linear", "forest", "xgboost"] = "best"


class Thresholds(BaseModel):
    warning: FiniteFloat
    critical: FiniteFloat
