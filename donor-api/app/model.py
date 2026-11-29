import json
from pathlib import Path
from typing import Literal

from .schemas import DonationProfile, ModelInfo

_MODEL = json.loads(Path(__file__).with_name("model.json").read_text(encoding="utf-8"))
MODEL_INFO = ModelInfo(
    name=_MODEL["name"],
    source=_MODEL["source"],
    threshold=_MODEL["threshold"],
    target="Сдача крови в марте 2007 года",
)


def predict(profile: DonationProfile) -> tuple[float, Literal[0, 1]]:
    values = profile.model_dump()
    standardized = [
        (values[feature] - stats["mean"]) / stats["sd"]
        for feature, stats in zip(_MODEL["features"], _MODEL["profiles"], strict=True)
    ]
    eta = _MODEL["intercept"] + sum(
        beta * z for beta, z in zip(_MODEL["coefficients"], standardized, strict=True)
    )
    tail = 1 - 1 / (2 * (1 - eta)) if eta <= 0 else 1 / (2 * (1 + eta))
    probability = 1 - tail ** _MODEL["lambda"]
    return probability, 1 if probability > MODEL_INFO.threshold else 0
