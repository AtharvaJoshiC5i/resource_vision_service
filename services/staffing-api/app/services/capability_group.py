"""Primary + secondary capability pairing for Project Track resource sections.

Selections whose launch filters share the same primary and secondary capability belong to one
section. Other filters (department, location, country, grade) never affect the key.
"""

from __future__ import annotations

from typing import Any


def _first(filters: dict[str, Any], key: str) -> str:
    raw = filters.get(key)
    if isinstance(raw, list):
        raw = raw[0] if raw else ""
    return str(raw or "").strip().casefold()


def capability_group_key_from_filters(filters: dict[str, Any] | None) -> str:
    filters = filters or {}
    return f"{_first(filters, 'primary_capability')}|{_first(filters, 'secondary_capability')}"


# Filter key -> attribute on the selected employee (rv_availability Employee).
FILTER_ATTRIBUTES = {
    "primary_capability": "primary_capability",
    "secondary_capability": "secondary_capability",
    "department": "department",
    "location": "location",
    "country": "country",
    "grade": "grade",
}


def fill_filters_from_employee(filters: dict[str, Any] | None, employee) -> tuple[dict[str, Any], list[str]]:
    """Filters the lead left empty take the selected employee's own values.

    A selection made with no capability chosen is then listed under the person's real primary and
    secondary capability instead of "Any". Filters the lead did set are never changed.
    Returns the filled filters and the keys that were taken from the employee.
    """
    out = dict(filters or {})
    inferred: list[str] = []
    if employee is None:
        return out, inferred
    for key, attr in FILTER_ATTRIBUTES.items():
        if _first(out, key):
            continue
        value = str(getattr(employee, attr, "") or "").strip()
        if value:
            out[key] = [value]
            inferred.append(key)
    return out, inferred
