"""How long it takes to train an employee up to the required skill levels.

Levels rank Foundational < Applied < Advanced < Expert (SKILL_LEVEL_ORDER). Each step up takes a
configurable number of days (SKILL_UPGRADE_DAYS, one value per step, default 15,15,15). The days
an employee can spend training are the days from today to the project start, split into training
and buffer the same way the Knowledge Benchmarking request is (TRAINING_RATIO). Anyone who cannot
reach every required level in that time is not recommended.
"""

from __future__ import annotations

from datetime import date

from rv_availability.staffing.skill_compare import is_ranked, level_index

from app.training_split import split_training_buffer

NOT_DOCUMENTED = "not documented"


def days_to_upgrade(
    current: str | None,
    required: str,
    order: tuple[str, ...],
    step_days: tuple[int, ...],
) -> int | None:
    """Days to go from `current` to `required`; 0 when already there; None when not trainable.

    Not trainable: no recorded level, or a level outside the configured order that does not
    equal the required text (it cannot be ranked, so there is no known training path).
    """
    if current is None or current.strip().casefold() in ("", NOT_DOCUMENTED):
        return None
    if not (is_ranked(current, order) and is_ranked(required, order)):
        return 0 if current.strip().casefold() == required.strip().casefold() else None
    cur = level_index(current, order)
    req = level_index(required, order)
    if cur >= req:  # type: ignore[operator]
        return 0
    steps = step_days[cur:req]  # type: ignore[misc]
    if len(steps) < req - cur:  # type: ignore[operator]
        return None  # a step without a configured duration
    return sum(steps)


def annotate_ticks(ticks: list[dict], order: tuple[str, ...], step_days: tuple[int, ...]) -> int | None:
    """Add `training_days` to each skill tick; return the total, or None if any skill is not trainable.

    Skills are trained one after another, so the total is the sum over skills.
    """
    total = 0
    trainable = True
    for t in ticks:
        days = days_to_upgrade(t.get("current_level"), t["required_level"], order, step_days)
        t["training_days"] = days
        if days is None:
            trainable = False
        else:
            total += days
    return total if trainable else None


def training_days_available(start_date: str | None, ratio: float, today: date) -> int | None:
    """Training days between today and the project start (buffer excluded); None without a start."""
    if not start_date:
        return None
    try:
        start = date.fromisoformat(str(start_date)[:10])
    except ValueError:
        return None
    days = max(0, (start - today).days)
    return split_training_buffer(days, ratio)[0]
