import os
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from .schemas import DonationProfile, Prediction

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "predictions.sqlite3"


class PredictionStore:
    def __init__(self) -> None:
        self.path = Path(os.environ.get("DONOR_DB_PATH", DEFAULT_DB))

    @contextmanager
    def connection(self):
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS predictions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recency INTEGER NOT NULL CHECK (recency BETWEEN 0 AND 74),
                    frequency INTEGER NOT NULL CHECK (frequency BETWEEN 1 AND 50),
                    history INTEGER NOT NULL CHECK (history BETWEEN 2 AND 98),
                    probability REAL NOT NULL CHECK (probability BETWEEN 0 AND 1),
                    predicted_class INTEGER NOT NULL CHECK (predicted_class IN (0, 1)),
                    created_at TEXT NOT NULL,
                    CHECK (recency <= history)
                )
            """)

    def create(
        self, profile: DonationProfile, probability: float, predicted_class: Literal[0, 1]
    ) -> Prediction:
        created_at = datetime.now(UTC)
        with self.connection() as connection:
            cursor = connection.execute("""
                INSERT INTO predictions (
                    recency, frequency, history, probability, predicted_class, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                profile.recency, profile.frequency, profile.history,
                probability, predicted_class, created_at.isoformat(),
            ))
        return Prediction(
            id=cursor.lastrowid,
            profile=profile,
            probability=probability,
            predicted_class=predicted_class,
            created_at=created_at,
        )

    def list(self, limit: int, offset: int) -> list[Prediction]:
        with self.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM predictions ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)
            ).fetchall()
        return [self.from_row(row) for row in rows]

    def get(self, prediction_id: int) -> Prediction | None:
        with self.connection() as connection:
            row = connection.execute(
                "SELECT * FROM predictions WHERE id = ?", (prediction_id,)
            ).fetchone()
        return self.from_row(row) if row is not None else None

    def delete(self, prediction_id: int) -> bool:
        with self.connection() as connection:
            cursor = connection.execute(
                "DELETE FROM predictions WHERE id = ?", (prediction_id,)
            )
            return cursor.rowcount == 1

    @staticmethod
    def from_row(row: sqlite3.Row) -> Prediction:
        return Prediction(
            id=row["id"],
            profile=DonationProfile(
                recency=row["recency"], frequency=row["frequency"], history=row["history"]
            ),
            probability=row["probability"],
            predicted_class=row["predicted_class"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )
