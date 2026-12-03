"""Email draft that justifies re-booking an interview hold (mock: recorded, never delivered)."""

from __future__ import annotations

from datetime import datetime

from app.services.capability_group import fill_filters_from_employee

DEFAULT_REASON = (
    "The interview could not be completed within the current booking period because the interview "
    "panel's schedule did not allow it. The resource is still the preferred fit for this role, so the "
    "booking is being extended to complete the interview before a final selection is made."
)


def _first(filters: dict, key: str) -> str:
    raw = (filters or {}).get(key)
    if isinstance(raw, list):
        raw = raw[0] if raw else ""
    return str(raw or "").strip()


def _ordinal(n: int) -> str:
    words = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth"}
    if n in words:
        return words[n]
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _when(value: datetime) -> str:
    return value.strftime("%d %b %Y")


def build_rebook_email(
    *,
    candidate,
    demand,
    employee,
    current_end: datetime,
    new_end: datetime,
    hold_days: int,
    times_rebooked: int,
    justification: str,
    to: str,
    cc: str | None = None,
    project_lead_name: str | None = None,
) -> dict:
    name = employee.name if employee else candidate.employee_key
    code = employee.code if employee else candidate.employee_key
    filters, _ = fill_filters_from_employee(
        {k: v for k, v in ((demand.filters_json if demand else None) or {}).items() if not str(k).startswith("_")},
        employee,
    )
    primary = _first(filters, "primary_capability") or "Any"
    secondary = _first(filters, "secondary_capability") or "Any"
    project = demand.project_id if demand else "-"
    reason = justification.strip() or DEFAULT_REASON
    period = _ordinal(times_rebooked + 1)
    sign = project_lead_name.strip() if project_lead_name and project_lead_name.strip() else "Project Lead"

    subject = f"[Resource Vision] Interview booking extension · {name} ({code}) · {project}"
    body = "\n".join(
        [
            "Hello,",
            "",
            f"I am extending the interview booking for {name} ({code}) on project {project} "
            f"for another {hold_days} days. This is the {period} extension of this booking.",
            "",
            "Booking details",
            f"  Resource:            {name} ({code})",
            f"  Project:             {project}",
            f"  Capability:          {primary} / {secondary}",
            f"  Current booking end: {_when(current_end)}",
            f"  New booking end:     {_when(new_end)}",
            "",
            "Why the booking needs to be extended",
            *[f"  {line}" for line in reason.splitlines()],
            "",
            "Without this extension the resource would be released automatically when the current "
            "booking ends, and the interview would have to be booked again from the start. The resource "
            "is not reserved and no hours are taken until the interview is passed and the allocation is confirmed.",
            "",
            "Regards,",
            sign,
        ]
    )
    return {"to": to, "cc": cc or "", "subject": subject, "body": body}
