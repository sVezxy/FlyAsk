from sqlalchemy import BigInteger, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class TransportRoute(TimestampMixin, Base):
    """A public transport line from the airport to the city centre (from OpenStreetMap).

    All rows of an airport are replaced on every successful sync; created_at = when fetched.
    """

    __tablename__ = "transport_routes"

    id: Mapped[int] = mapped_column(primary_key=True)
    airport_iata: Mapped[str] = mapped_column(
        ForeignKey("airports.iata", ondelete="CASCADE"), index=True
    )
    mode: Mapped[str] = mapped_column(String(16))  # bus, trolleybus, tram, subway, light_rail
    ref: Mapped[str | None] = mapped_column(String(32))  # line number: 23, VAB2
    name: Mapped[str | None] = mapped_column(String(255))
    destination: Mapped[str | None] = mapped_column(String(160))  # final stop of the line
    operator: Mapped[str | None] = mapped_column(String(160))
    exit_stop: Mapped[str | None] = mapped_column(String(160))  # stop closest to the centre
    exit_km: Mapped[float] = mapped_column(Float)  # that stop -> city centre
    stops: Mapped[int] = mapped_column(Integer)  # stops from the airport to exit_stop
    duration: Mapped[str | None] = mapped_column(String(16))  # OSM "duration" tag, if any
    osm_id: Mapped[int] = mapped_column(BigInteger)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), index=True)

    source: Mapped["Source"] = relationship()  # noqa: F821
