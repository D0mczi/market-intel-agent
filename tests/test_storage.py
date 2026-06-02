"""Test storage behavior used by the portfolio demo flow."""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import settings  # noqa: E402
from src.storage import database as db  # noqa: E402
from src.storage.models import MarketNote  # noqa: E402


def reset_db_engine():
    db._engine = None
    db._SessionLocal = None


def test_init_db_creates_sqlite_parent_directory(tmp_path):
    original_url = settings.database_url
    db_file = tmp_path / "nested" / "market_intel.db"
    settings.database_url = f"sqlite:///{db_file}"
    reset_db_engine()

    try:
        db.init_db()
        assert db_file.exists()
    finally:
        settings.database_url = original_url
        reset_db_engine()


def test_update_note_status_can_persist_reviewer_edits(tmp_path):
    original_url = settings.database_url
    db_file = tmp_path / "market_intel.db"
    settings.database_url = f"sqlite:///{db_file}"
    reset_db_engine()

    try:
        db.init_db()
        note = MarketNote(
            note_date="2026-06-01",
            note_type="daily",
            markets=["DE"],
            content="Original draft",
        )
        with db.get_session() as session:
            note_id = db.save_note(session, note)
            db.update_note_status(
                session,
                note_id,
                "approved",
                reviewer="analyst",
                notes="Edited for publication",
                content="Reviewed draft",
            )
            row = session.query(db.NoteRow).filter_by(id=note_id).one()
            row_data = (
                row.status,
                row.content,
                row.reviewer_notes,
                row.reviewed_by,
            )

        assert row_data == (
            "approved",
            "Reviewed draft",
            "Edited for publication",
            "analyst",
        )
    finally:
        settings.database_url = original_url
        reset_db_engine()
