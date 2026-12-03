"""Interview holds: 2 weeks, a mock release-warning mail near the end, and repeatable re-booking.

Synthetic demo data and the in-memory store only; time is moved by passing `now`.
"""

from datetime import timedelta

from app import orchestrator
from app.ports import get_ports
from app.staffing_store import get_staffing_store, utcnow

from test_staffing_api import _new_candidate, emp  # noqa: F401 - fixture


def _book(client, token, employee_key):
    _, cid = _new_candidate(client, token, employee_key, project="P-HOLD")
    r = client.post(f"/api/staffing/candidates/{cid}/actions/interview", json={"launch_token": token})
    assert r.status_code == 200, r.text
    return cid, r.json()


def _hold(cid):
    return get_staffing_store().get_active_interview(cid)


def test_booking_holds_for_two_weeks(client, token, emp):
    cid, res = _book(client, token, emp[0])
    left = _hold(cid).expires_at - utcnow()
    assert timedelta(days=13, hours=23) < left <= timedelta(days=14)
    cand = next(c for c in client.get("/api/staffing/candidates?project_id=P-HOLD").json()["candidates"] if c["id"] == cid)
    assert cand["interview_expires_at"] and cand["interview_release_soon"] is False


def test_warning_mail_sent_once_near_the_end(client, token, emp):
    cid, _ = _book(client, token, emp[0])
    store, ports = get_staffing_store(), get_ports()
    end = _hold(cid).expires_at
    before = len(orchestrator.SENT_RELEASE_WARNINGS)

    assert orchestrator.send_release_warnings(store, ports, 2, now=end - timedelta(days=5)) == 0
    assert orchestrator.send_release_warnings(store, ports, 2, now=end - timedelta(days=1)) == 1
    assert orchestrator.send_release_warnings(store, ports, 2, now=end - timedelta(hours=5)) == 0  # not twice
    mail = orchestrator.SENT_RELEASE_WARNINGS[before]
    assert mail["candidate_id"] == cid and "re-book" in mail["body"].lower()
    actions = [e["action"] for e in client.get("/api/staffing/audit").json()["events"]]
    assert "interview_release_warning" in actions


def test_rebook_extends_and_can_repeat_until_selected(client, token, emp):
    cid, _ = _book(client, token, emp[0])
    store, ports = get_staffing_store(), get_ports()

    why = "Panel interviewer is on leave this week; interview moved to next Tuesday."

    # Opening the dialog gets a complete template with project, resource and a default reason.
    end_before = _hold(cid).expires_at
    pv = client.post(f"/api/staffing/candidates/{cid}/rebook-interview/preview", json={"launch_token": token})
    assert pv.status_code == 200, pv.text
    tpl = pv.json()["email"]
    cand = store.get_candidate(cid)
    assert tpl["to"] == "resource-manager@example.com" and "extension" in tpl["subject"]
    assert "P-HOLD" in tpl["body"] and cand.employee_key.upper() in tpl["body"].upper()
    assert "Why the booking needs to be extended" in tpl["body"] and "could not be completed" in tpl["body"]
    assert _hold(cid).expires_at == end_before  # preview changes nothing
    cur = next(l for l in tpl["body"].splitlines() if "Current booking end" in l).split(":", 1)[1].strip()
    new = next(l for l in tpl["body"].splitlines() if "New booking end" in l).split(":", 1)[1].strip()
    assert cur == end_before.strftime("%d %b %Y")
    assert new == (end_before + timedelta(days=14)).strftime("%d %b %Y") and new != cur
    assert pv.json()["new_expires_at"] == (end_before + timedelta(days=14)).isoformat()

    # Sending the template as is works.
    r = client.post(f"/api/staffing/candidates/{cid}/rebook-interview", json={"launch_token": token})
    assert r.status_code == 200, r.text
    assert "will be replaced by the email service" in r.json()["message"]
    # 2 more weeks on top of the current end, not 2 weeks from today.
    assert _hold(cid).expires_at == end_before + timedelta(days=14)

    # The lead's edits are what is sent.
    edited = tpl["body"].replace("could not be completed", "is not done yet") + 2 * chr(10) + why
    r = client.post(
        f"/api/staffing/candidates/{cid}/rebook-interview",
        json={"launch_token": token, "to": "rm@example.com", "cc": "bu@example.com", "subject": "Please extend", "body": edited},
    )
    assert r.status_code == 200, r.text
    sent = r.json()["email"]
    assert sent == {"to": "rm@example.com", "cc": "bu@example.com", "subject": "Please extend", "body": edited.rstrip()}
    assert any(m.get("kind") == "rebook_justification" and m["body"] == edited.rstrip() for m in orchestrator.SENT_RELEASE_WARNINGS)
    events = [e for e in client.get("/api/staffing/audit").json()["events"] if e["action"] == "interview_rebooked"]
    assert events and events[0]["details"]["email"]["subject"] == "Please extend"

    # The template counts extensions; an empty body is refused.
    pv = client.post(f"/api/staffing/candidates/{cid}/rebook-interview/preview", json={"launch_token": token})
    assert "3th" not in pv.json()["email"]["body"] and "extension of this booking" in pv.json()["email"]["body"]
    r = client.post(f"/api/staffing/candidates/{cid}/rebook-interview", json={"launch_token": token, "body": "  "})
    assert r.status_code == 400

    # The window rule still works when switched on.
    end = _hold(cid).expires_at
    assert not orchestrator.rebook_interview(store, store.get_candidate(cid), 14, now=end - timedelta(days=4), window_days=3)["ok"]

    # Re-book near the end of each period, three periods in a row.
    for _ in range(3):
        end = _hold(cid).expires_at
        at = end - timedelta(days=1)
        assert orchestrator.send_release_warnings(store, ports, 3, now=at) == 1  # one mail per period
        res = orchestrator.rebook_interview(store, store.get_candidate(cid), 14, now=at, window_days=3)
        assert res["ok"]
        assert _hold(cid).expires_at == end + timedelta(days=14)
        # The old end date passes without expiring the booking.
        assert orchestrator.expire_interviews(store, now=end + timedelta(minutes=1), ports=ports) == 0
        assert store.get_candidate(cid).status == "Interview Booked"

    # Once selected (interview passed), re-booking is no longer offered.
    client.post(f"/api/staffing/candidates/{cid}/interview-outcome", json={"outcome": "pass", "launch_token": token})
    r = client.post(
        f"/api/staffing/candidates/{cid}/rebook-interview", json={"launch_token": token, "justification": why}
    )
    assert r.status_code == 409


def test_hold_expires_without_rebooking(client, token, emp):
    cid, _ = _book(client, token, emp[0])
    store = get_staffing_store()
    end = _hold(cid).expires_at
    assert orchestrator.expire_interviews(store, now=end + timedelta(seconds=1), ports=get_ports()) == 1
    assert store.get_candidate(cid).status == "Expired"
