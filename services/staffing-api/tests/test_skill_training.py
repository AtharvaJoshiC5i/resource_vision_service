"""Training-time rule for the pool: synthetic demo data only."""

from datetime import date, timedelta

from app.services.skill_training import days_to_upgrade, training_days_available

from conftest import MONTHS, _search

ORDER = ("Foundational", "Applied", "Advanced", "Expert")
STEPS = (15, 15, 15)


def test_days_to_upgrade():
    assert days_to_upgrade("Foundational", "Applied", ORDER, STEPS) == 15
    assert days_to_upgrade("Foundational", "Expert", ORDER, STEPS) == 45
    assert days_to_upgrade("applied", "Advanced", ORDER, STEPS) == 15
    assert days_to_upgrade("Expert", "Applied", ORDER, STEPS) == 0
    assert days_to_upgrade("Advanced", "Advanced", ORDER, STEPS) == 0
    assert days_to_upgrade(None, "Applied", ORDER, STEPS) is None
    assert days_to_upgrade("Not documented", "Applied", ORDER, STEPS) is None
    assert days_to_upgrade("Practitioner", "Applied", ORDER, STEPS) is None
    assert days_to_upgrade("Foundational", "Expert", ORDER, (10, 20, 5)) == 35


def test_training_days_available_uses_training_share():
    today = date(2027, 1, 1)
    assert training_days_available("2027-01-21", 1.0, today) == 20
    assert training_days_available("2027-01-21", 0.85, today) == 17
    assert training_days_available("2026-12-01", 0.85, today) == 0
    assert training_days_available(None, 0.85, today) is None


def _pool(client, token, start, skills, mode="all"):
    end = (date.fromisoformat(start) + timedelta(days=180)).isoformat()
    return _search(
        client, token, start_date=start, end_date=end, required_skills=skills, skill_match_filter=mode
    )


def test_short_window_drops_employees_who_cannot_reach_expert(client, token):
    soon = (date.today() + timedelta(days=10)).isoformat()
    data = _pool(client, token, soon, [{"name": "Python", "level": "Expert"}])
    assert data["meta"]["excluded_not_trainable"] > 0
    for e in data["employees"]:
        tick = e["skill_ticks"][0]
        # 10 days (8 after buffer) is not enough for even one 15-day step.
        assert tick["current_level"].casefold() == "expert", tick
        assert e["training_days_needed"] == 0


def test_long_window_keeps_trainable_employees(client, token):
    later = (date.today() + timedelta(days=200)).isoformat()
    data = _pool(client, token, later, [{"name": "Python", "level": "Expert"}])
    assert data["meta"]["training_days_available"] >= 45
    levels = {e["skill_ticks"][0]["current_level"].casefold() for e in data["employees"]}
    assert "foundational" in levels or "applied" in levels
    for e in data["employees"]:
        assert e["training_days_needed"] is not None
        assert e["training_days_needed"] <= data["meta"]["training_days_available"]


def test_upgrade_days_are_configurable(client, token, monkeypatch):
    monkeypatch.setenv("SKILL_UPGRADE_DAYS", "1,1,1")
    from app.config import get_settings

    get_settings.cache_clear()
    soon = (date.today() + timedelta(days=10)).isoformat()
    data = _pool(client, token, soon, [{"name": "Python", "level": "Expert"}])
    assert data["meta"]["skill_upgrade_days"] == [1, 1, 1]
    assert any(e["training_days_needed"] for e in data["employees"])
    get_settings.cache_clear()


def test_no_required_skills_means_no_training_filter(client, token):
    data = _search(client, token, month_hours=MONTHS)
    assert data["meta"]["excluded_not_trainable"] == 0
    assert data["meta"]["training_days_available"] is None
