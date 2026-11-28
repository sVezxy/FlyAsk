from datetime import date

from sqlalchemy import Date, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class Source(TimestampMixin, Base):
    """Where a fact comes from. Every service/rule points here, so every answer has a source."""

    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    url: Mapped[str] = mapped_column(String(500), unique=True)
    license: Mapped[str | None] = mapped_column(String(120))
    checked_at: Mapped[date] = mapped_column(Date)  # when a human/script last verified it
