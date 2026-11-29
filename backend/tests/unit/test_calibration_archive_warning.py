import asyncio
import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import create_engine, text

from backend.app.api.routes import archives


@pytest.mark.parametrize(
    "rows, expected",
    [
        ([("auto_cali_for_user_param.gcode", True)], False),
        ([("Cube.3mf", True)], True),
        (
            [
                ("auto_cali_for_user_param.gcode", True),
                ("Cube.3mf", True),
            ],
            True,
        ),
        (
            [
                ("auto_cali_for_user_param.gcode", True),
                ("Cube.3mf", False),
            ],
            False,
        ),
        ([("user_model.gcode", True)], True),
    ],
)
def test_calibration_warning_filter(monkeypatch, rows, expected):
    monkeypatch.setattr(
        archives, "archive_scope_clause", lambda scope: None
    )

    engine = create_engine("sqlite://")

    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE print_archives (
                filename TEXT NOT NULL,
                created_at DATETIME,
                deleted_at DATETIME,
                extra_data JSON
            )
        """))

        for filename, missing in rows:
            conn.execute(
                text("""
                    INSERT INTO print_archives
                    (filename, created_at, extra_data)
                    VALUES (:name, :created, :extra)
                """),
                {
                    "name": filename,
                    "created": datetime.now(timezone.utc)
                        .replace(tzinfo=None).isoformat(sep=" "),
                    "extra": json.dumps({
                        "no_3mf_available": missing
                    }),
                },
            )

        db = AsyncMock()
        db.execute.side_effect = conn.execute

        result = asyncio.run(
            archives.no_3mf_warning(
                db=db,
                auth_result=(None, True),
                printer_scope=None,
            )
        )

        assert result["has_fallback"] is expected

    engine.dispose()
