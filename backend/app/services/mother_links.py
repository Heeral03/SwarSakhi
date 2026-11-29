"""The small steps that link babies and pregnancies to a mother's profile.

The callers check ownership, hold the write lock, and commit.
"""

from datetime import date, datetime

from sqlmodel import Session, select

from app.models import Household, Mother, Pregnancy
from app.services import audit
from app.services.names import Lang, mother_village, person, same_name


def hers(session: Session, asha_id: int, mother_id: int) -> Mother | None:
    mother = session.get(Mother, mother_id)
    return mother if mother is not None and mother.asha_id == asha_id else None


def same_named(session: Session, asha_id: int, name: str) -> list[Mother]:
    query = select(Mother).where(Mother.asha_id == asha_id).order_by(Mother.id)
    return [m for m in session.exec(query) if same_name(m.name) == same_name(name)]


def create(
    session: Session, asha_id: int, name: str, village: str, *,
    names: tuple[str | None, str | None] = (None, None),
    villages: tuple[str | None, str | None] = (None, None),
) -> Mother:
    """`names` and `villages` are (Hindi, English) spellings, where they were typed."""
    mother = Mother(
        asha_id=asha_id, name=name, village=village,
        name_hi=names[0], name_en=names[1], village_hi=villages[0], village_en=villages[1],
    )
    session.add(mother)
    session.flush()
    return mother


def active_pregnancy(session: Session, mother_id: int) -> Pregnancy | None:
    query = select(Pregnancy).where(Pregnancy.mother_id == mother_id, Pregnancy.delivery_date == None)  # noqa: E711
    return session.exec(query).first()


def brief(session: Session, mother: Mother, lang: Lang = "hi") -> dict:
    """Enough to tell two women with one name apart."""
    babies = session.exec(select(Household).where(Household.mother_id == mother.id)).all()
    return {
        "id": mother.id, "name": mother.name, "village": mother.village, "baby_count": len(babies),
        "display_name": person(mother, lang), "display_village": mother_village(mother, lang),
        "pregnant": active_pregnancy(session, mother.id) is not None,
    }


def deliver(
    session: Session, pregnancy: Pregnancy, on: date, place: str, now: datetime, household_id: int | None = None
) -> None:
    pregnancy.delivery_date, pregnancy.delivery_place = on, place
    session.add(pregnancy)
    audit.log(
        session, None, "delivery_recorded",
        {"pregnancy_id": pregnancy.id, "mother_id": pregnancy.mother_id, "delivery_date": on.isoformat(),
         "delivery_place": place, "time": now.isoformat()},
        asha_id=pregnancy.asha_id, household_id=household_id,
    )
