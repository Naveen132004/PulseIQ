"""Hospitals, clinics and doctors outside PulseIQ, from OpenStreetMap servers.

Off unless PLACES_URL (an Overpass server) is set. GEOCODE_URL (a Nominatim server) turns a town's
name into a position. The website never talks to those servers itself, so a visitor's address isn't
passed on. Their position is rounded to about a kilometre before it is sent.
"""

import json
import re
import time
from collections.abc import Callable
from typing import Any, Literal

import httpx
import redis
import structlog

from app.core.config import get_settings
from app.core.rate_limit import get_redis
from app.schemas.accounts import Specialization

log = structlog.get_logger()

CREDIT = "© OpenStreetMap contributors"
KEEP_SECONDS = 24 * 3600
TIMEOUT_SECONDS = 20
MAX_PLACES = 60
AGENT = {"User-Agent": "hospital-finder/1.0"}

Place = dict[str, Any]
Kind = Literal["hospital", "doctor"]
WANTED: dict[Kind, str] = {
    "hospital": '["amenity"="hospital"]',
    "doctor": '["amenity"~"^(clinic|doctors)$"]',
}
# The map's own words for a speciality, and ours.
SPECIALITIES = {
    "general": Specialization.GENERAL,
    "internal": Specialization.GENERAL,
    "cardiology": Specialization.CARDIOLOGY,
    "dermatology": Specialization.DERMATOLOGY,
    "endocrinology": Specialization.ENDOCRINOLOGY,
    "diabetology": Specialization.ENDOCRINOLOGY,
    "gynaecology": Specialization.GYNAECOLOGY,
    "obstetrics": Specialization.GYNAECOLOGY,
    "neurology": Specialization.NEUROLOGY,
    "orthopaedics": Specialization.ORTHOPAEDICS,
    "orthopedics": Specialization.ORTHOPAEDICS,
    "paediatrics": Specialization.PAEDIATRICS,
    "pediatrics": Specialization.PAEDIATRICS,
    "psychiatry": Specialization.PSYCHIATRY,
    "pulmonology": Specialization.PULMONOLOGY,
}


class PlacesUnavailable(Exception):
    """The outside service is off, busy or not answering."""


def configured() -> bool:
    return get_settings().places_url is not None


def can_find_towns() -> bool:
    return configured() and get_settings().geocode_url is not None


def _kept(key: str, ask: Callable[[], Any]) -> Any:
    """The answer from the last day, or a new one. Only public map data goes in here."""
    try:
        if kept := get_redis().get(key):
            return json.loads(kept)
    except redis.RedisError:
        log.warning("places_cache_unavailable")
    try:
        found = ask()
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        log.warning("places_failed", error_type=type(exc).__name__)
        raise PlacesUnavailable from exc
    try:
        get_redis().set(key, json.dumps(found), ex=KEEP_SECONDS)
    except redis.RedisError:
        log.warning("places_cache_unavailable")
    return found


def _ask_map(query: str) -> list[Place]:
    url = get_settings().places_url
    if url is None:
        raise PlacesUnavailable
    query = f"[out:json][timeout:{TIMEOUT_SECONDS - 5}];{query}"
    answer = httpx.post(url, data={"data": query}, headers=AGENT, timeout=TIMEOUT_SECONDS)
    answer.raise_for_status()
    return [place for item in answer.json()["elements"] if (place := _place(item))]


def near(kind: Kind, latitude: float, longitude: float, radius_km: int) -> list[Place]:
    about = (round(latitude, 2), round(longitude, 2))
    around = f"around:{radius_km * 1000},{about[0]},{about[1]}"
    query = f'nwr{WANTED[kind]}["name"]({around});out center tags {MAX_PLACES * 5};'
    key = f"places:{kind}:{about[0]}:{about[1]}:{radius_km}"
    found: list[Place] = _kept(key, lambda: _ask_map(query))
    return found


def one(ref: str) -> Place | None:
    """A single place by the map's own ID, such as node/123."""
    if not re.fullmatch(r"(node|way|relation)/[0-9]{1,15}", ref):
        return None
    kind, number = ref.split("/")
    found: list[Place] = _kept(
        f"places:ref:{ref}", lambda: _ask_map(f"{kind}({number});out center tags;")
    )
    return next((place for place in found if place["kind"] is not None), None)


def towns(name: str) -> list[Place]:
    """Up to five places in India with this name."""
    url = get_settings().geocode_url
    if url is None:
        raise PlacesUnavailable

    def ask() -> list[Place]:
        # The public server allows one question a second for everyone together.
        for _ in range(5):
            if get_redis().set("places:geocode-turn", 1, nx=True, px=1100):
                break
            time.sleep(0.5)
        else:
            raise ValueError("busy")
        params: dict[str, str | int] = {
            "q": name, "format": "jsonv2", "limit": 5, "countrycodes": "in",
        }  # fmt: skip
        answer = httpx.get(url, params=params, headers=AGENT, timeout=TIMEOUT_SECONDS)
        answer.raise_for_status()
        return [
            {
                "name": str(item["display_name"])[:200],
                "latitude": float(item["lat"]),
                "longitude": float(item["lon"]),
            }
            for item in answer.json()
        ]

    found: list[Place] = _kept(f"places:town:{name.lower()}", ask)
    return found


def _web(tags: dict[str, Any], *names: str) -> str | None:
    for name in names:
        address = tags.get(name)
        if isinstance(address, str) and re.fullmatch(r"https?://[^\s<>\"]{3,290}", address):
            return address
    return None


def _place(item: dict[str, Any]) -> Place | None:
    """Anyone can edit the map, so each field is checked and shortened before it is shown."""
    tags = item.get("tags", {})
    spot = item if "lat" in item else item.get("center", {})
    if not isinstance(tags.get("name"), str) or "lat" not in spot or "lon" not in spot:
        return None
    street = " ".join(filter(None, (tags.get("addr:housenumber"), tags.get("addr:street"))))
    parts = (tags.get("addr:full") or street, tags.get("addr:suburb"), tags.get("addr:city"))
    written = re.split(r"[;,]", str(tags.get("healthcare:speciality") or "").lower())
    kinds = {"hospital": "hospital", "clinic": "clinic", "doctors": "doctor"}
    return {
        "ref": f"{item.get('type', 'node')}/{item.get('id', 0)}",
        "kind": kinds.get(str(tags.get("amenity"))),
        "name": tags["name"][:150],
        "address": ", ".join(filter(None, parts))[:300] or None,
        "phone": str(tags.get("phone") or tags.get("contact:phone") or "")[:40] or None,
        "website": _web(tags, "website", "contact:website"),
        "booking_url": _web(tags, "website:booking", "reservation:website"),
        "opening_hours": str(tags.get("opening_hours") or "")[:120] or None,
        "emergency": tags.get("emergency") == "yes",
        "specializations": sorted(
            {SPECIALITIES[w] for p in written if (w := p.strip()) in SPECIALITIES}
        ),
        "latitude": float(spot["lat"]),
        "longitude": float(spot["lon"]),
    }
