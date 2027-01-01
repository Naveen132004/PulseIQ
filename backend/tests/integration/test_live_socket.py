"""The WebSocket that tells an open page to ask again. It carries no health value."""

import threading
import time

import pytest
from sqlalchemy import text
from starlette.websockets import WebSocketDisconnect

from app.core.rate_limit import limit
from app.services import live
from tests.integration.conftest import Person

pytestmark = pytest.mark.integration
PATH = "/api/v1/patient/live/socket"


def token(person: Person) -> str:
    return person.headers["Authorization"].removeprefix("Bearer ")


def patient_id(person: Person, db):
    query = (
        "SELECT p.id FROM patient_profiles p JOIN users u ON u.id = p.user_id WHERE u.email = :e"
    )
    return db.scalar(text(query), {"e": person.email})


def refused(person: Person, first_message: str) -> int:
    with person.client.websocket_connect(PATH) as socket:
        socket.send_text(first_message)
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
    return closed.value.code


def test_changes_close_together_are_told_once_with_a_rising_number(patient, other, db):
    mine, theirs = patient_id(patient, db), patient_id(other, db)
    with patient.client.websocket_connect(PATH) as socket:
        socket.send_text(token(patient))
        ready = socket.receive_json()
        assert ready["type"] == "ready"
        for who in (theirs, mine, mine, mine):
            live.announce(who)
        told = socket.receive_json()
        assert told == {"type": "changed", "number": ready["number"] + 3}
        # Nothing else is waiting: the next message is the next change.
        threading.Thread(target=lambda: (time.sleep(0.1), live.announce(mine))).start()
        assert socket.receive_json()["number"] == ready["number"] + 4


def test_a_page_that_was_away_can_see_that_it_missed_something(patient, db):
    def number() -> int:
        with patient.client.websocket_connect(PATH) as socket:
            socket.send_text(token(patient))
            return socket.receive_json()["number"]

    before = number()
    live.announce(patient_id(patient, db))
    assert number() == before + 1


def test_saving_a_reading_reaches_the_open_page(patient):
    with patient.client.websocket_connect(PATH) as socket:
        socket.send_text(token(patient))
        assert socket.receive_json()["type"] == "ready"
        body = {"metric": "weight", "value": 61.5, "at": "2026-12-31T08:00:00+05:30"}
        saved = patient.call("POST", "/patient/health/readings", json=body)
        assert saved.status_code == 201, saved.text
        assert set(socket.receive_json()) == {"type", "number"}


def test_only_a_logged_in_patient_is_let_in(patient, doctor, new_patient):
    assert refused(patient, "not a token") == 4401
    assert refused(doctor, token(doctor)) == 4401
    unconfirmed = new_patient(confirmed=False)
    assert refused(unconfirmed, token(unconfirmed)) == 4401


def test_another_website_cannot_open_it(patient):
    def opens(origin: str) -> bool:
        try:
            with patient.client.websocket_connect(PATH, headers={"Origin": origin}) as socket:
                socket.send_text(token(patient))
                return socket.receive_json()["type"] == "ready"
        except WebSocketDisconnect:
            return False

    assert opens("http://testserver")
    assert opens("http://localhost:5173")
    assert not opens("https://evil.example")


def test_reconnecting_too_often_is_slowed_down(patient, db):
    subject = str(patient_id(patient, db))
    for _ in range(30):
        limit("live-events", subject, 30)
    assert refused(patient, token(patient)) == 4429
