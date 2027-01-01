"""Places outside PulseIQ. They are only ever shown apart from the registered ones."""

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.integrations import places
from app.schemas.care import OutsideIn, OutsidePlace, OutsidePlaces, Town
from app.services import claims
from app.services.directory import distance_km

OFF = AppError(404, "not_configured", "Looking up places outside PulseIQ isn't set up here.")
SILENT = AppError(
    503, "places_unavailable", "The map service isn't answering right now. Try again in a minute."
)


def near(db: Session, here: OutsideIn) -> OutsidePlaces:
    if not places.configured():
        raise OFF
    db.commit()  # gives the connection back: the map may take many seconds
    try:
        found = places.near(here.kind, here.latitude, here.longitude, here.radius_km)
    except places.PlacesUnavailable as exc:
        raise SILENT from exc
    position = (here.latitude, here.longitude)
    words = (here.q or "").lower().split()
    owners = claims.owners(db, [place["ref"] for place in found])
    listed = []
    for place in found:
        if here.specialization and here.specialization not in place["specializations"]:
            continue
        if not all(word in f"{place['name']} {place['address']}".lower() for word in words):
            continue
        away = distance_km(position, (place["latitude"], place["longitude"]))
        hospital_id, doctor_id = owners.get(place["ref"], (None, None))
        listed.append(
            OutsidePlace(
                **place, distance_km=round(away, 1), hospital_id=hospital_id, doctor_id=doctor_id
            )
        )
    listed.sort(key=lambda place: place.distance_km)
    return OutsidePlaces(places=listed[: places.MAX_PLACES], credit=places.CREDIT)


def towns(db: Session, name: str) -> list[Town]:
    if not places.can_find_towns():
        raise OFF
    db.commit()
    try:
        return [Town(**town) for town in places.towns(" ".join(name.split()))]
    except places.PlacesUnavailable as exc:
        raise SILENT from exc
