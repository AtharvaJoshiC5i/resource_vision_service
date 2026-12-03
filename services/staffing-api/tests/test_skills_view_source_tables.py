"""source_tables mode reads skills from dbo.vw_RV_EmployeeSkillsForDashboard.

No database: the view read is replaced with synthetic rows, so nothing touches Azure.
"""

from datetime import date, timedelta

from app.ports import stubs
from app.ports.azure_data import AzureSkillsProvider
from app.rv import skills as rv_skills
from app.services.skill_training import annotate_ticks
from rv_availability.staffing.skill_compare import skill_match_ticks

SYNTHETIC_VIEW_ROWS = [
    {"employee_code": "E001", "skill_name": "Python", "skill_level": "Expert"},
    {"employee_code": "e002 ", "skill_name": "Python", "skill_level": "Foundational"},
    {"employee_code": "E003", "skill_name": "Python", "skill_level": None},
    {"employee_code": "E003", "skill_name": "SQL", "skill_level": "Applied"},
]


def _load_synthetic(monkeypatch):
    monkeypatch.setattr(rv_skills, "_load", lambda: rv_skills._rows_to_snapshot(SYNTHETIC_VIEW_ROWS))
    rv_skills._state["snapshot"] = None
    rv_skills._state["checked"] = 0.0


def test_source_tables_mode_uses_the_skills_view(monkeypatch):
    monkeypatch.setenv("RV_DATA_SOURCE", "source_tables")
    monkeypatch.setenv("RV_DATA_MODE", "source_tables")
    from app.config import get_settings

    get_settings.cache_clear()
    stubs.reset_ports_cache()
    try:
        assert isinstance(stubs.get_ports().skills.inner, AzureSkillsProvider)
    finally:
        get_settings.cache_clear()
        stubs.reset_ports_cache()


def test_view_rows_drive_the_training_rule(monkeypatch):
    _load_synthetic(monkeypatch)
    provider = AzureSkillsProvider()
    rows = provider.get_skills(["E001", "E002", "E003"])
    by_emp: dict[str, dict[str, str | None]] = {}
    for r in rows:
        by_emp.setdefault(r["employee_code"], {})[r["skill_name"].casefold()] = r["current_level"]

    order = ("Foundational", "Applied", "Advanced", "Expert")
    need = [("Python", "Expert")]
    totals = {}
    for code, skills in by_emp.items():
        ticks = skill_match_ticks(skills, need, order)
        totals[code] = annotate_ticks(ticks, order, (15, 15, 15))

    assert totals["E001"] == 0  # already Expert
    assert totals["E002"] == 45  # Foundational -> Expert, three 15-day steps
    assert totals["E003"] is None  # level not documented in the view: no known path

    available_10_days = 8  # 10 days to start, 85% training
    kept = {c for c, t in totals.items() if t is not None and t <= available_10_days}
    assert kept == {"E001"}

    opts = provider.get_options()
    assert opts["available"] and "Python" in opts["skills"]
    assert rv_skills.NOT_DOCUMENTED not in opts["levels"]
    rv_skills._state["snapshot"] = None
