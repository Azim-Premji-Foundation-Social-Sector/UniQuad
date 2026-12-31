"""Actions on many Time Table sessions at once: delete, cancel, reschedule.

Used by Delete Sessions on the Time Table page and by the Institutional
Calendar check. Each session goes through the method its own Edit dialog uses
(class_time_table.py), so the rules stay in one place. The browser sends a few
sessions per call and shows the progress between calls. A session that fails
is rolled back and reported; the others go on.
"""

import json
import re

import frappe
from frappe import _
from frappe.utils import getdate, strip_html

from slcm.slcm.doctype.classes.class_time_table import (
	_marked,
	cancel_class_session,
	check_class_time_table_update,
	delete_class_time_table,
	update_class_time_table,
)

# Sessions one call takes; the browser sends the rest in later calls
MAX_BATCH = 25


@frappe.whitelist(methods=["POST"])
def apply_session_actions(actions: str | list) -> list[dict]:
	"""Carry out [{name, action, date, reason}, ...]; action is delete,
	cancel (needs reason) or reschedule (needs date, same time). Returns
	[{name, ok, message}, ...] in the same order."""
	return [_apply(frappe._dict(a)) for a in _batch(actions)]


@frappe.whitelist(methods=["POST"])
def check_reschedule(items: str | list) -> list[dict]:
	"""Dry run of reschedule for [{name, date}, ...]: whether each session can
	move to its date at the same time. Returns [{name, date, ok, status, note}]
	where status is ok, faculty_warn (moves, with a warning), holiday, venue
	or error."""
	return [_check(frappe._dict(i)) for i in _batch(items)]


def _batch(items):
	items = json.loads(items) if isinstance(items, str) else items
	if not isinstance(items, list):
		frappe.throw(_("Send a list of sessions."))
	if len(items) > MAX_BATCH:
		frappe.throw(_("Send at most {0} sessions in one call.").format(MAX_BATCH))
	return items


def _apply(item):
	try:
		ACTIONS.get(item.action, _unknown)(item)
		# Each session is its own unit: the rollback of a later failing one
		# must not undo the sessions already done (delete and reschedule
		# commit the same way in class_time_table.py).
		frappe.db.commit()  # nosemgrep
		return {"name": item.name, "ok": True, "message": ""}
	except Exception as e:
		frappe.db.rollback()
		return {"name": item.name, "ok": False, "message": _error_text(e)}
	finally:
		frappe.clear_messages()


def _delete(item):
	delete_class_time_table(item.name, "this")


def _cancel(item):
	cancel_class_session(item.name, item.reason)


def _reschedule(item):
	_check_move(item)
	update_class_time_table(item.name, {"schedule_date": str(getdate(item.date))}, "this")


def _unknown(item):
	frappe.throw(_("Choose Delete, Cancel or Reschedule."))


ACTIONS = {"delete": _delete, "cancel": _cancel, "reschedule": _reschedule}


def _check(item):
	try:
		_check_move(item)
		summary = check_class_time_table_update(item.name, {"schedule_date": str(getdate(item.date))}, "this")
		row = (summary.get("rows") or [{}])[0]
		problems = [_plain(e) for e in summary.get("errors") or []]
		problems += [
			_("Class Participation week {0} ({1}) would fall outside the schedule.").format(
				w["idx"], w["dates"]
			)
			for w in summary.get("cp_outside") or []
		]
		status = row.get("status") or "ok"
		note = row.get("note") or ""
		if problems and status in ("ok", "faculty_warn"):
			status, note = "error", " ".join(problems)
		return {"name": item.name, "date": item.date, "ok": not problems, "status": status, "note": note}
	except Exception as e:
		return {"name": item.name, "date": item.date, "ok": False, "status": "error", "note": _error_text(e)}
	finally:
		frappe.clear_messages()


def _check_move(item):
	"""A move needs a new date, and the session must still be open."""
	if not item.date:
		frappe.throw(_("Choose the new date."))
	tt = frappe.db.get_value("Time Table", item.name, ["schedule_date", "is_cancelled"], as_dict=True)
	if not tt:
		frappe.throw(_("Time Table {0} no longer exists.").format(item.name), frappe.DoesNotExistError)
	if tt.is_cancelled:
		frappe.throw(_("This session is cancelled and cannot be rescheduled."))
	if getdate(item.date) == getdate(tt.schedule_date):
		frappe.throw(_("Choose a date other than the session's own date."))
	if _marked([item.name]):
		frappe.throw(_("Attendance is marked for this session, so it cannot be rescheduled."))


def _error_text(e):
	"""The message to show for a failed session. Unexpected errors are logged."""
	if not isinstance(e, frappe.ValidationError | frappe.PermissionError | frappe.DoesNotExistError):
		frappe.log_error(title="Time Table batch action failed")
		return _("Something went wrong. The error is logged.")
	return _plain(str(e)) or _("Could not change this session.")


def _plain(text):
	return strip_html(re.sub(r"<br\s*/?>", " ", text or "")).strip()
