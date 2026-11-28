from sqlalchemy import Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Airport(Base):
    __tablename__ = "airports"

    iata: Mapped[str] = mapped_column(String(3), primary_key=True)  # KSC (avionio, URLs)
    icao: Mapped[str] = mapped_column(String(4), unique=True)  # LZKZ (OpenStreetMap)
    name: Mapped[str] = mapped_column(String(120))
    city: Mapped[str] = mapped_column(String(80))
    country_code: Mapped[str] = mapped_column(ForeignKey("countries.code"), index=True)
    timezone: Mapped[str] = mapped_column(String(64))  # Europe/Bratislava
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)

    country: Mapped["Country"] = relationship(back_populates="airports")  # noqa: F821
    services: Mapped[list["Service"]] = relationship(  # noqa: F821
        back_populates="airport", cascade="all, delete-orphan"
    )
