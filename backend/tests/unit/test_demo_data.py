"""The demo's sample readings: made up, labelled, repeatable, and in a format the importer reads."""

import io
from datetime import UTC, date, datetime

from app.services import apple_health
from demo import seed


def test_the_sample_export_is_labelled_repeatable_and_importable():
    content = seed.health_export(date(2026, 12, 20))
    assert content == seed.health_export(date(2026, 12, 20))
    text = content.decode()
    assert text.count("HKQuantityTypeIdentifierRestingHeartRate") == seed.DAYS
    assert text.count('sourceName="') == text.count(f'sourceName="{seed.SOURCE}"')
    assert "sample" in seed.SOURCE.lower()
    assert "2026-12-20" not in text  # nothing is made up for a day that isn't over
    reader = apple_health.Reader(datetime(2026, 12, 20, 12, tzinfo=UTC))
    stored = sum(len(batch) for batch in reader.read(io.BytesIO(content)))
    assert (stored, reader.unsupported, sum(reader.rejected.values())) == (reader.seen, 0, 0)


def test_every_sample_account_uses_a_reserved_address():
    for email in (seed.PATIENT, seed.DOCTOR, seed.HOSPITAL, seed.ADMIN):
        assert email.endswith(".example")
