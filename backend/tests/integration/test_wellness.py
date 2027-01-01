"""Goals, macronutrients, and suggestions that respect allergies and doctors' limits."""

from datetime import UTC, datetime, timedelta

import pytest

from tests.integration.conftest import Person

pytestmark = pytest.mark.integration


def log(person: Person, days_ago: int, **fields) -> dict:
    at = (datetime.now(UTC) - timedelta(days=days_ago)).isoformat()
    answer = person.call("POST", "/patient/lifestyle", json=fields | {"at": at})
    assert answer.status_code == 201, answer.text
    return answer.json()


def few_days(person: Person) -> None:
    for day in (1, 2, 3):
        log(person, day, kind="water", amount=500)
        log(person, day, kind="activity", label="Walking", detail="light", amount=5)
        log(person, day, kind="sleep", detail="2", amount=300)
        log(person, day, kind="meal", label="Rice", detail="lunch", protein_g=10)


def choose(person: Person, **fields) -> dict:
    answer = person.call("PUT", "/patient/wellness", json=fields)
    assert answer.status_code == 200, answer.text
    return answer.json()


def suggested(person: Person) -> tuple[dict[str, dict], str]:
    found = person.call("GET", "/patient/wellness/suggestions").json()
    return {item["kind"]: item for item in found["items"]}, " ".join(found["left_out"])


def add(person: Person, what: str, **fields) -> None:
    assert person.call("POST", f"/patient/{what}", json=fields).status_code == 201


def test_goals_are_kept_and_shown_with_the_day(patient, other):
    assert patient.call("GET", "/patient/wellness").json()["calories"] is None
    chosen = choose(patient, calories=1900, protein_g=70, water_ml=2500, diet="vegetarian")
    choose(patient, **chosen)  # saving the same again changes nothing
    log(patient, 0, kind="meal", label="Idli", detail="breakfast", amount=300, protein_g=8.5)
    log(patient, 0, kind="meal", label="Tea", detail="snack", carbs_g=12, fat_g=3)
    today = patient.call("GET", "/patient/lifestyle").json()
    assert (today["water_goal_ml"], today["goals"]["protein_g"]) == (2500, 70)
    totals = today["totals"]
    assert (totals["protein_g"], totals["carbs_g"], totals["fat_g"]) == (8.5, 12, 3)
    assert other.call("GET", "/patient/wellness").json()["calories"] is None
    for wrong in ({"calories": 600}, {"sleep_minutes": 100}, {"diet": "keto"}):
        assert patient.call("PUT", "/patient/wellness", json=wrong).status_code == 422


def test_nothing_is_suggested_from_too_little(patient):
    log(patient, 1, kind="water", amount=250)
    assert suggested(patient) == ({}, "")


def test_suggestions_show_the_numbers_behind_them(patient):
    few_days(patient)
    choose(patient, protein_g=60)
    items, left_out = suggested(patient)
    assert set(items) == {"water", "activity", "sleep", "food"}
    assert "500 ml a day on 3" in items["water"]["because"]
    assert "15 active minutes" in items["activity"]["because"]
    assert "dal" in items["food"]["text"]
    assert left_out == ""
    choose(patient, suggestions=False)
    answer = patient.call("GET", "/patient/wellness/suggestions").json()
    assert answer == {"on": False, "items": [], "left_out": []}


def test_allergies_and_diet_decide_the_food_examples(patient):
    few_days(patient)
    add(patient, "allergies", substance="Milk")
    add(patient, "allergies", substance="Penicillin")
    choose(patient, protein_g=60, diet="vegetarian")
    text = suggested(patient)[0]["food"]["text"]
    assert "dal" in text
    assert all(food not in text for food in ("curd", "egg", "fish", "chicken"))
    # "Catfish" isn't a known word, and must not be taken for a cat or a fish.
    add(patient, "allergies", substance="Catfish")
    items, left_out = suggested(patient)
    assert items["food"]["text"] == "Choose foods you know are safe for you."
    assert "Catfish" in left_out


def test_a_meal_that_names_an_allergen_is_pointed_out(patient):
    add(patient, "allergies", substance="Peanuts")
    log(patient, 0, kind="meal", label="Groundnut chutney", detail="snack")
    log(patient, 0, kind="meal", label="Plain rice", detail="lunch")
    notes = patient.call("GET", "/patient/lifestyle").json()["allergy_notes"]
    assert len(notes) == 1
    assert "Groundnut chutney" in notes[0]


def test_what_a_doctor_limited_is_left_alone(patient):
    few_days(patient)
    choose(patient, protein_g=60, limited_by_doctor=["fluids", "exercise", "food"])
    items, left_out = suggested(patient)
    assert set(items) == {"sleep"}
    assert all(word in left_out for word in ("Water", "Activity", "Food"))
    assert patient.call("GET", "/patient/lifestyle").json()["water_goal_ml"] is None


def test_with_a_health_condition_only_own_goals_count(patient):
    few_days(patient)
    add(patient, "conditions", name="Kidney disease")
    items, left_out = suggested(patient)
    assert set(items) == {"sleep"}
    assert "health condition" in left_out
    assert patient.call("GET", "/patient/lifestyle").json()["water_goal_ml"] is None
    choose(patient, water_ml=1500, protein_g=60)
    items, _ = suggested(patient)
    assert "1,500 ml" in items["water"]["because"]
    assert "dal" not in items["food"]["text"]


def test_no_exercise_is_suggested_to_someone_unwell(patient):
    few_days(patient)
    add(patient, "symptoms", name="Chest pain", severity=5, onset_at=datetime.now(UTC).isoformat())
    items, left_out = suggested(patient)
    assert "activity" not in items
    assert "strong symptom" in left_out
