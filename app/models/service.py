from sqlalchemy import BigInteger, Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

# Same keys as CATEGORIES in app/osm.py, plus manual-only ones.
SERVICE_CATEGORIES = (
    "food_and_drinks", "shops", "cash", "parking_and_cars", "pharmacy",
    "wifi", "lounge", "family", "luggage_storage", "taxi", "transfer", "info",
)


class Service(TimestampMixin, Base):
    """A place or facility at an airport: cafe, ATM, car rental, Wi-Fi, lounge...

    Rows from OpenStreetMap have osm_type + osm_id (re-import updates them);
    manual rows (from the CSV) have them empty and are never overwritten by OSM.
    """

    __tablename__ = "services"
    __table_args__ = (UniqueConstraint("osm_type", "osm_id", name="uq_services_osm"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    airport_iata: Mapped[str] = mapped_column(
        ForeignKey("airports.iata", ondelete="CASCADE"), index=True
    )
    category: Mapped[str] = mapped_column(String(32), index=True)
    subtype: Mapped[str | None] = mapped_column(String(64))  # cafe, atm, car_rental...
    name: Mapped[str] = mapped_column(String(160))
    location: Mapped[str | None] = mapped_column(String(255))  # "1st floor, airside, near gate A2"
    opening_hours: Mapped[str | None] = mapped_column(String(255))  # OSM format: Mo-Fr 07:30-16:30
    phone: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[str | None] = mapped_column(Text)
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    osm_type: Mapped[str | None] = mapped_column(String(16))  # node / way / relation
    osm_id: Mapped[int | None] = mapped_column(BigInteger)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), index=True)

    airport: Mapped["Airport"] = relationship(back_populates="services")  # noqa: F821
    source: Mapped["Source"] = relationship()  # noqa: F821
