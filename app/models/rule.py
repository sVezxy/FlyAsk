from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

RULE_KINDS = ("rule", "passenger_right")
RULE_SCOPES = ("eu", "country", "airport")
RULE_VERDICTS = ("allowed", "forbidden", "declare", "limited")


class Rule(TimestampMixin, Base):
    """A rule or passenger right that applies to the whole EU, one country or one airport."""

    __tablename__ = "rules"
    __table_args__ = (
        CheckConstraint(f"kind IN {RULE_KINDS}", name="ck_rules_kind"),
        CheckConstraint(f"verdict IS NULL OR verdict IN {RULE_VERDICTS}", name="ck_rules_verdict"),
        # scope decides which link is filled: eu -> none, country -> country, airport -> airport
        CheckConstraint(
            "(scope = 'eu' AND country_code IS NULL AND airport_iata IS NULL)"
            " OR (scope = 'country' AND country_code IS NOT NULL AND airport_iata IS NULL)"
            " OR (scope = 'airport' AND airport_iata IS NOT NULL AND country_code IS NULL)",
            name="ck_rules_scope",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True)  # eu-cash-10000 (id from the CSV)
    kind: Mapped[str] = mapped_column(String(32), default="rule")
    scope: Mapped[str] = mapped_column(String(16), index=True)
    country_code: Mapped[str | None] = mapped_column(ForeignKey("countries.code"), index=True)
    airport_iata: Mapped[str | None] = mapped_column(
        ForeignKey("airports.iata", ondelete="CASCADE"), index=True
    )
    category: Mapped[str] = mapped_column(String(32), index=True)  # liquids, cash, delay...
    title: Mapped[str] = mapped_column(String(255))
    text: Mapped[str] = mapped_column(Text)
    verdict: Mapped[str | None] = mapped_column(String(16))
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), index=True)

    source: Mapped["Source"] = relationship()  # noqa: F821
