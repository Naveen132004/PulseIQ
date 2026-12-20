import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.integrations.storage import get_storage

pytestmark = pytest.mark.integration

PDF = b"%PDF-1.7 synthetic test report"
ENTRIES = {
    "conditions": {"name": "Asthma", "status": "active", "notes": "since childhood"},
    "surgeries": {"name": "Appendectomy", "performed_on": "2015-03-02"},
    "allergies": {"substance": "Peanuts", "severity": "severe", "reaction": "Hives"},
    "medications": {"name": "Salbutamol", "dosage": "As prescribed"},
    "symptoms": {"name": "Cough", "severity": 2, "onset_at": "2026-12-01T08:00:00+05:30"},
    "emergency-contacts": {
        "name": "Asha",
        "relationship_label": "Sister",
        "phone": "+91 98765 43210",
    },
}


def upload(person, content=PDF, name="blood test.pdf", **fields):
    data = {"title": "Blood test", "category": "lab", "report_date": "2026-11-02"} | fields
    return person.call("POST", "/patient/records", data=data, files={"file": (name, content)})


def test_profile_update_and_age(patient):
    body = {
        "full_name": "New Name",
        "date_of_birth": "2000-01-01",
        "height_cm": 172.5,
        "weight_kg": 68,
        "blood_group": "O+",
    }
    assert patient.call("PUT", "/patient/profile", json=body).status_code == 200
    saved = patient.call("GET", "/patient/profile").json()
    assert saved["height_cm"] == 172.5
    assert saved["age"] >= 26
    body["height_cm"] = 1.72  # metres by mistake
    assert patient.call("PUT", "/patient/profile", json=body).status_code == 422


@pytest.mark.parametrize("kind", ENTRIES)
def test_entries_can_be_managed_only_by_their_owner(patient, other, kind):
    created = patient.call("POST", f"/patient/{kind}", json=ENTRIES[kind])
    assert created.status_code == 201, created.text
    item = f"/patient/{kind}/{created.json()['id']}"

    assert other.call("GET", f"/patient/{kind}").json() == []
    assert other.call("PUT", item, json=ENTRIES[kind]).status_code == 404
    assert other.call("DELETE", item).status_code == 404

    assert patient.call("PUT", item, json=ENTRIES[kind]).status_code == 200
    assert len(patient.call("GET", f"/patient/{kind}").json()) == 1
    assert patient.call("DELETE", item).status_code == 204
    assert patient.call("GET", f"/patient/{kind}").json() == []


@pytest.mark.parametrize(
    ("kind", "change"),
    [
        ("symptoms", {"severity": 9}),
        ("symptoms", {"onset_at": "2099-01-01T00:00:00Z"}),
        ("conditions", {"diagnosed_on": "2099-01-01"}),
        ("medications", {"start_date": "2026-02-01", "end_date": "2026-01-01"}),
        ("emergency-contacts", {"phone": "call me"}),
        ("allergies", {"substance": ""}),
    ],
)
def test_entries_are_validated(patient, kind, change):
    response = patient.call("POST", f"/patient/{kind}", json=ENTRIES[kind] | change)
    assert response.status_code == 422


def test_sensitive_fields_are_encrypted_in_the_database(patient, db):
    patient.call("POST", "/patient/emergency-contacts", json=ENTRIES["emergency-contacts"])
    stored = db.scalar(text("SELECT phone FROM emergency_contacts ORDER BY created_at DESC"))
    assert b"98765" not in bytes(stored)


def test_report_upload_open_and_delete(patient, other, db):
    created = upload(patient, name="../../etc/<blood> test.exe")
    assert created.status_code == 201, created.text
    report = created.json()
    assert report["filename"] == "blood test.pdf"
    path = f"/patient/records/{report['id']}"

    opened = patient.call("GET", f"{path}/content")
    assert opened.content == PDF
    assert opened.headers["content-type"] == "application/pdf"
    assert opened.headers["content-disposition"].startswith("attachment")

    key = db.scalar(
        text("SELECT storage_key FROM medical_reports WHERE id = :i"), {"i": report["id"]}
    )
    target = {"Bucket": get_settings().s3_bucket, "Key": key}
    assert PDF not in get_storage().get_object(**target)["Body"].read()

    assert other.call("GET", f"{path}/content").status_code == 404
    assert other.call("DELETE", path).status_code == 404

    assert patient.call("DELETE", path).status_code == 204
    assert patient.call("GET", f"{path}/content").status_code == 404
    with pytest.raises(get_storage().exceptions.NoSuchKey):
        get_storage().get_object(**target)


def test_upload_checks_the_file_itself(patient):
    html = upload(patient, content=b"<script>alert(1)</script>", name="report.pdf")
    assert html.status_code == 415
    assert upload(patient, content=b"").status_code == 415
    assert upload(patient, content=PDF + b"0" * (15 * 1024 * 1024)).status_code == 413


def test_report_search_filter_and_paging(patient, other):
    upload(other, title="Blood test of someone else")
    for day in range(1, 6):
        upload(patient, title=f"Blood test {day}", report_date=f"2026-11-0{day}")
    upload(patient, title="Chest scan", category="imaging", description="100% clear")

    def titles(query):
        return [
            r["title"] for r in patient.call("GET", f"/patient/records?{query}").json()["items"]
        ]

    assert len(titles("q=blood")) == 5
    assert titles("category=imaging") == ["Chest scan"]
    assert titles("q=100%25") == ["Chest scan"]  # % is text, not a wildcard

    seen, cursor = [], ""
    while cursor is not None:
        page = patient.call("GET", f"/patient/records?limit=4&cursor={cursor}").json()
        seen += [r["id"] for r in page["items"]]
        cursor = page["next_cursor"]
    assert len(seen) == len(set(seen)) == 6


def test_blank_and_oversized_optional_text(patient):
    blank = ENTRIES["conditions"] | {"notes": "   "}
    assert patient.call("POST", "/patient/conditions", json=blank).json()["notes"] is None
    long = ENTRIES["conditions"] | {"notes": "x" * 2001}
    assert patient.call("POST", "/patient/conditions", json=long).status_code == 422
