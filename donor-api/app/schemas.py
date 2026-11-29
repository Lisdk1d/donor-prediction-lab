from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DonationProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recency: int = Field(strict=True, ge=0, le=74, description="Месяцев с последней донации")
    frequency: int = Field(strict=True, ge=1, le=50, description="Число донаций")
    history: int = Field(strict=True, ge=2, le=98, description="Месяцев с первой донации")

    @model_validator(mode="after")
    def check_months(self) -> Self:
        if self.recency > self.history:
            raise ValueError("recency не может быть больше history")
        return self


class Prediction(BaseModel):
    id: int = Field(gt=0)
    profile: DonationProfile
    probability: float = Field(ge=0, le=1, description="Вероятность класса 1")
    predicted_class: Literal[0, 1] = Field(description="1 — сдача крови в марте 2007 года")
    created_at: datetime = Field(description="Время расчёта в UTC")


class ModelInfo(BaseModel):
    name: str
    source: str
    threshold: float = Field(ge=0, le=1)
    target: str


class NotFound(BaseModel):
    detail: str
