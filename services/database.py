from contextlib import nullcontext
from functools import wraps
from datetime import datetime
from pathlib import Path
import json
import os
import sqlite3
from typing import Any
from uuid import uuid4

from tools.schemas import InvestigationReport


DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / "data" / "annraksha.sqlite3"


class DatabaseAccessError(Exception):
    """Raised when a requested record does not belong to the farmer."""


class DatabaseUnavailableError(Exception):
    """Sanitized failure from the configured persistent backend."""


def _scoped_operation(method):
    @wraps(method)
    def scoped(self, *args, **kwargs):
        with self._operation():
            return method(self, *args, **kwargs)
    return scoped


class Database:
    backend = "sqlite"

    def _operation(self):
        return nullcontext()

    def _begin_write(self):
        self.connection.execute("BEGIN")

    def __init__(self, db_path: str | Path | None = None) -> None:
        configured_path = db_path or os.getenv("ANNRAKSHA_DB_PATH")
        self.db_path = Path(configured_path) if configured_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(
            str(self.db_path),
            check_same_thread=False,
        )
        self.connection.row_factory = sqlite3.Row
        self._initialize()

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "Database":
        return self

    def __exit__(self, *args) -> None:
        self.close()

    def _initialize(self) -> None:
        self.connection.executescript(
            """
            PRAGMA foreign_keys = ON;

            CREATE TABLE IF NOT EXISTS farmers (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                picture TEXT,
                phone TEXT,
                language TEXT NOT NULL DEFAULT 'en',
                district TEXT,
                state TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS fields (
                id TEXT PRIMARY KEY,
                farmer_id TEXT NOT NULL,
                name TEXT NOT NULL,
                crop TEXT NOT NULL,
                location TEXT,
                area TEXT,
                season TEXT,
                growing_season TEXT,
                details TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (farmer_id) REFERENCES farmers(id)
            );

            CREATE TABLE IF NOT EXISTS investigations (
                id TEXT PRIMARY KEY,
                farmer_id TEXT NOT NULL,
                field_id TEXT NOT NULL,
                crop TEXT NOT NULL,
                problem_description TEXT NOT NULL,
                symptom_progression TEXT,
                affected_parts TEXT NOT NULL,
                fertilizer_history TEXT,
                irrigation_information TEXT,
                additional_context TEXT,
                language TEXT NOT NULL,
                status TEXT NOT NULL,
                report_json TEXT,
                retrieved_evidence_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (farmer_id) REFERENCES farmers(id),
                FOREIGN KEY (field_id) REFERENCES fields(id)
            );

            CREATE TABLE IF NOT EXISTS investigation_images (
                id TEXT PRIMARY KEY,
                investigation_id TEXT NOT NULL,
                farmer_id TEXT NOT NULL,
                original_name TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                image_data BLOB NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (investigation_id) REFERENCES investigations(id),
                FOREIGN KEY (farmer_id) REFERENCES farmers(id)
            );

            CREATE INDEX IF NOT EXISTS idx_fields_farmer
                ON fields(farmer_id);
            CREATE INDEX IF NOT EXISTS idx_investigations_farmer
                ON investigations(farmer_id, created_at);
            CREATE INDEX IF NOT EXISTS idx_investigations_field
                ON investigations(field_id, created_at);
            CREATE INDEX IF NOT EXISTS idx_images_investigation
                ON investigation_images(investigation_id);
            """
        )
        self.connection.commit()

    @staticmethod
    def _now() -> str:
        return datetime.now().isoformat(timespec="seconds")

    @_scoped_operation
    def ensure_farmer(self, user: dict[str, Any]) -> dict[str, Any]:
        now = self._now()
        farmer_id = str(user["id"])
        email = str(user.get("email") or "")
        name = str(user.get("name") or email or "Farmer")
        picture = user.get("picture")

        self.connection.execute(
            """
            INSERT INTO farmers (
                id, email, name, picture, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                email = excluded.email,
                picture = excluded.picture,
                updated_at = excluded.updated_at
            """,
            (farmer_id, email, name, picture, now, now),
        )
        self.connection.commit()
        return self.get_farmer(farmer_id)

    @_scoped_operation
    def get_farmer(self, farmer_id: str) -> dict[str, Any]:
        row = self.connection.execute(
            "SELECT * FROM farmers WHERE id = ?",
            (farmer_id,),
        ).fetchone()
        if row is None:
            raise DatabaseAccessError("Farmer profile was not found.")
        return dict(row)

    @_scoped_operation
    def update_farmer(
        self,
        farmer_id: str,
        *,
        name: str,
        phone: str,
        language: str,
        district: str,
        state: str,
    ) -> dict[str, Any]:
        self.get_farmer(farmer_id)
        self.connection.execute(
            """
            UPDATE farmers SET
                name = ?, phone = ?, language = ?, district = ?, state = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                name.strip(),
                phone.strip(),
                language,
                district.strip(),
                state.strip(),
                self._now(),
                farmer_id,
            ),
        )
        self.connection.commit()
        return self.get_farmer(farmer_id)

    @_scoped_operation
    def create_field(
        self,
        farmer_id: str,
        *,
        name: str,
        crop: str,
        location: str,
        area: str,
        season: str,
        growing_season: str,
        details: str,
    ) -> dict[str, Any]:
        self.get_farmer(farmer_id)
        field_id = f"FIELD-{uuid4().hex[:10].upper()}"
        self.connection.execute(
            """
            INSERT INTO fields (
                id, farmer_id, name, crop, location, area, season,
                growing_season, details, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                field_id,
                farmer_id,
                name.strip(),
                crop,
                location.strip(),
                area.strip(),
                season,
                growing_season.strip(),
                details.strip(),
                self._now(),
            ),
        )
        self.connection.commit()
        return self.get_field(farmer_id, field_id)

    @_scoped_operation
    def get_field(self, farmer_id: str, field_id: str) -> dict[str, Any]:
        row = self.connection.execute(
            "SELECT * FROM fields WHERE id = ? AND farmer_id = ?",
            (field_id, farmer_id),
        ).fetchone()
        if row is None:
            raise DatabaseAccessError(
                "Crop/field record was not found for this farmer."
            )
        return dict(row)

    @_scoped_operation
    def list_fields(self, farmer_id: str) -> list[dict[str, Any]]:
        self.get_farmer(farmer_id)
        rows = self.connection.execute(
            """
            SELECT * FROM fields
            WHERE farmer_id = ?
            ORDER BY created_at DESC
            """,
            (farmer_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    @_scoped_operation
    def create_investigation(
        self,
        *,
        farmer_id: str,
        field_id: str,
        crop: str,
        problem_description: str,
        symptom_progression: str,
        affected_parts: tuple[str, ...],
        fertilizer_history: str,
        irrigation_information: str,
        additional_context: str,
        language: str,
        report: InvestigationReport,
        image_records: list[tuple[str, str, bytes]],
        request_id: str | None = None,
    ) -> dict[str, Any]:
        self.get_farmer(farmer_id)
        self.get_field(farmer_id, field_id)
        # Stable key for a UI save retry after an ambiguous network/commit failure.
        if request_id is not None:
            from uuid import UUID
            investigation_id = f"ANN-{UUID(request_id).hex.upper()}"
        else:
            investigation_id = f"ANN-{uuid4().hex[:12].upper()}"
        now = self._now()

        try:
            self._begin_write()
            inserted = self.connection.execute(
                """
                INSERT INTO investigations (
                    id, farmer_id, field_id, crop, problem_description,
                    symptom_progression, affected_parts, fertilizer_history,
                    irrigation_information, additional_context, language,
                    status, report_json, retrieved_evidence_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO NOTHING
                """,
                (
                    investigation_id,
                    farmer_id,
                    field_id,
                    crop,
                    problem_description.strip(),
                    symptom_progression.strip(),
                    json.dumps(list(affected_parts)),
                    fertilizer_history.strip(),
                    irrigation_information.strip(),
                    additional_context.strip(),
                    language,
                    "Completed — investigation report available",
                    report.model_dump_json(),
                    json.dumps([
                        item.model_dump()
                        for item in report.retrieved_evidence
                    ]),
                    now,
                    now,
                ),
            )

            if inserted.rowcount == 0:
                # Same request may already have committed. Never return another
                # farmer's case or overwrite an existing completed report.
                existing = self.get_investigation(farmer_id, investigation_id)
                if existing["field_id"] != field_id or existing["crop"] != crop:
                    raise DatabaseAccessError("Save request does not match the existing case.")
                self.connection.commit()
                return existing

            for original_name, mime_type, image_data in image_records:
                self.connection.execute(
                    """
                    INSERT INTO investigation_images (
                        id, investigation_id, farmer_id, original_name,
                        mime_type, size_bytes, image_data, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        f"IMG-{uuid4().hex[:12].upper()}",
                        investigation_id,
                        farmer_id,
                        original_name,
                        mime_type,
                        len(image_data),
                        bytes(image_data),
                        now,
                    ),
                )
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise

        return self.get_investigation(farmer_id, investigation_id)

    @_scoped_operation
    def get_investigation(
        self,
        farmer_id: str,
        investigation_id: str,
    ) -> dict[str, Any]:
        row = self.connection.execute(
            """
            SELECT * FROM investigations
            WHERE id = ? AND farmer_id = ?
            """,
            (investigation_id, farmer_id),
        ).fetchone()
        if row is None:
            raise DatabaseAccessError(
                "Investigation was not found for this farmer."
            )
        result = dict(row)
        result["affected_parts"] = json.loads(result["affected_parts"])
        result["report"] = (
            InvestigationReport.model_validate_json(result["report_json"])
            if result["report_json"]
            else None
        )
        result["retrieved_evidence"] = (
            json.loads(result["retrieved_evidence_json"])
            if result["retrieved_evidence_json"]
            else []
        )
        return result

    @_scoped_operation
    def list_investigations(self, farmer_id: str) -> list[dict[str, Any]]:
        self.get_farmer(farmer_id)
        rows = self.connection.execute(
            """
            SELECT * FROM investigations
            WHERE farmer_id = ?
            ORDER BY created_at DESC
            """,
            (farmer_id,),
        ).fetchall()
        return [
            self.get_investigation(farmer_id, row["id"])
            for row in rows
        ]

    @_scoped_operation
    def list_field_investigations(
        self,
        farmer_id: str,
        field_id: str,
    ) -> list[dict[str, Any]]:
        self.get_field(farmer_id, field_id)
        rows = self.connection.execute(
            """
            SELECT * FROM investigations
            WHERE farmer_id = ? AND field_id = ?
            ORDER BY created_at ASC
            """,
            (farmer_id, field_id),
        ).fetchall()
        return [
            self.get_investigation(farmer_id, row["id"])
            for row in rows
        ]

    @_scoped_operation
    def get_investigation_images(
        self,
        farmer_id: str,
        investigation_id: str,
    ) -> list[dict[str, Any]]:
        self.get_investigation(farmer_id, investigation_id)
        rows = self.connection.execute(
            """
            SELECT id, original_name, mime_type, size_bytes, image_data, created_at
            FROM investigation_images
            WHERE investigation_id = ? AND farmer_id = ?
            ORDER BY created_at
            """,
            (investigation_id, farmer_id),
        ).fetchall()
        return [dict(row) for row in rows]
