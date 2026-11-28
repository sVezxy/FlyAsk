"""Helpers shared by all tools."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

from langchain_core.documents import Document

from app.config import AIRPORT_TZ

# Returned when a tool has nothing reliable. The agent must then say it doesn't know.
NO_DATA = 'NO_RELEVANT_DATA'


def now_local() -> datetime:
    """Current time at the airport (not the server)."""
    return datetime.now(ZoneInfo(AIRPORT_TZ))


def format_hits(hits: list[tuple[Document, float]]) -> str:
    """Search hits -> text for the model. Every passage starts with its [source-id]."""
    if not hits:
        return NO_DATA
    return '\n\n'.join(
        f"[{doc.metadata['id']}] (updated {doc.metadata['updated']}) {doc.page_content}"
        for doc, _ in hits
    )


def is_holiday(day: date) -> bool:
    """Is `day` a public holiday in Slovakia? (needed for timetables and opening hours)

    TODO: load the 2026 list once (Nager.Date: https://date.nager.at/api/v3/PublicHolidays/2026/SK,
    or save it to data/raw/holidays_sk.json) and check `day` against it.
    """
    return False
