"""Learning record storage using JSON files."""

import json
import logging
from datetime import date, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class RecordStore:
    """Manages learning records stored as daily JSON files."""

    def __init__(self, records_dir: Path):
        self.records_dir = Path(records_dir)
        self.records_dir.mkdir(parents=True, exist_ok=True)

    def _today_key(self) -> str:
        return date.today().isoformat()

    def _file_path(self, date_key: str) -> Path:
        return self.records_dir / f"{date_key}.json"

    def save_session(self, session: dict) -> None:
        """Append a learning session to today's record file.

        Args:
            session: Dict with keys: start_time, end_time, subject, mode,
                     conversation (list of {role, content}), test_score, notes.
        """
        date_key = self._today_key()
        file_path = self._file_path(date_key)

        record = {"date": date_key, "sessions": []}
        if file_path.exists():
            try:
                record = json.loads(file_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                pass

        record.setdefault("sessions", []).append(session)
        file_path.write_text(
            json.dumps(record, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info("Saved session to %s", file_path)

    def get_records(self, limit: int = 30) -> list[dict]:
        """Get summary of recent learning records.

        Args:
            limit: Max number of recent records to return.

        Returns:
            List of record summaries, newest first.
        """
        files = sorted(self.records_dir.glob("*.json"), reverse=True)
        summaries = []

        for f in files[:limit]:
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                date_key = f.stem
                sessions = data.get("sessions", [])
                total_minutes = sum(
                    self._duration_minutes(s) for s in sessions
                )
                subjects = list({s.get("subject", "综合") for s in sessions})
                summaries.append({
                    "date": date_key,
                    "sessions_count": len(sessions),
                    "total_minutes": total_minutes,
                    "subjects": subjects,
                })
            except (json.JSONDecodeError, OSError):
                pass

        return summaries

    def get_record(self, date_key: str) -> dict | None:
        """Get the full learning record for a specific date."""
        file_path = self._file_path(date_key)
        if not file_path.exists():
            return None
        try:
            return json.loads(file_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None

    @staticmethod
    def _duration_minutes(session: dict) -> int:
        start = session.get("start_time", "")
        end = session.get("end_time", "")
        try:
            fmt = "%H:%M"
            s = datetime.strptime(start, fmt)
            e = datetime.strptime(end, fmt)
            delta = (e - s).total_seconds() / 60
            return max(0, int(delta))
        except (ValueError, TypeError):
            return 0

    def save_test_result(self, subject: str, score: int,
                         strengths: list[str], weaknesses: list[str],
                         recommendations: str) -> None:
        """Save a test result to today's record."""
        self.save_session({
            "start_time": datetime.now().strftime("%H:%M"),
            "end_time": datetime.now().strftime("%H:%M"),
            "subject": subject,
            "mode": "level_test",
            "conversation": [],
            "test_score": score,
            "test_strengths": strengths,
            "test_weaknesses": weaknesses,
            "test_recommendations": recommendations,
        })
