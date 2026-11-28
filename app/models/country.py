from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Country(Base):
    __tablename__ = "countries"

    code: Mapped[str] = mapped_column(String(2), primary_key=True)  # ISO 3166-1 alpha-2: SK
    name: Mapped[str] = mapped_column(String(80))
    in_eu: Mapped[bool] = mapped_column(Boolean, default=True)
    in_schengen: Mapped[bool] = mapped_column(Boolean, default=True)
    currency: Mapped[str] = mapped_column(String(3))  # ISO 4217: EUR

    airports: Mapped[list["Airport"]] = relationship(back_populates="country")  # noqa: F821
