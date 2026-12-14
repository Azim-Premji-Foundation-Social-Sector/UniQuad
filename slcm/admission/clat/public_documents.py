# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Public documents of the CLAT portal (FAQs, brochure, fee structure, Admission Notification …).

Listed on the portal's login page to anyone and under Helpdesk → Useful links after login:
- the rows of CLAT Admission Settings → Portal documents that have *Show on portal* ticked;
- the Admission Notification (PDF) of every Active round.

The list never carries a file path. A file is fetched by its id ("doc:<row>" / "round:<round>"),
which is checked against the same rules again, so a hidden row, a Draft or Closed round, or any
other file of the site cannot be fetched through here.
"""

import os

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint

SETTINGS = "CLAT Admission Settings"
ROUND = "CLAT Admission Round"
LEVELS = ("All", "UG", "PG")
MAX_ID_LENGTH = 200


def _level(level: str | None) -> str | None:
	if level in (None, "", "All"):
		return None
	if level not in LEVELS:
		frappe.throw(_("Choose UG or PG."))
	return level


def _for(row_level: str | None, level: str | None) -> bool:
	return not level or not row_level or row_level == "All" or row_level == level


def _notification_title(round_name: str) -> str:
	return _("Admission Notification – {0}").format(round_name)  # noqa: RUF001 (an en dash, on purpose)


def _file_type(url: str) -> str:
	ext = os.path.splitext((url or "").split("?", 1)[0])[1].lower().lstrip(".")
	return ext[:6] if ext.isalnum() else ""


def _shown_rows():
	settings = frappe.get_cached_doc(SETTINGS)
	return [
		r for r in settings.get("portal_documents") or [] if cint(r.show_on_portal) and r.file and r.title
	]


def _active_notifications():
	# internal lookup: only the public fields of Active rounds that have a notification
	return frappe.get_all(
		ROUND,
		filters={"status": "Active", "notification": ["is", "set"]},
		fields=["name", "notification", "notification_date", "programme_level"],
		order_by="notification_date desc, creation desc",
	)


def _level_labels() -> dict:
	"""UG / PG as candidates know them: the names of that level's enabled programmes."""
	labels = {}
	# internal lookup of public programme names
	for p in frappe.get_all(
		"CLAT Programme",
		filters={"enabled": 1},
		fields=["name", "programme_name", "programme_level"],
		order_by="creation asc",
	):
		labels.setdefault(p.programme_level, []).append(p.programme_name or p.name)
	return {lvl: " / ".join(names) for lvl, names in labels.items()}


def public_documents(level: str | None = None) -> list[dict]:
	"""What the portal lists: [{id, title, description, level, level_label, date, file_type}], no
	file paths."""
	level = _level(level)
	out = [
		{
			"id": f"round:{r.name}",
			"title": _notification_title(r.name),
			"description": "",
			"level": r.programme_level or "All",
			"date": r.notification_date,
			"file_type": _file_type(r.notification),
		}
		for r in _active_notifications()
		if _for(r.programme_level, level)
	]
	rows = sorted(_shown_rows(), key=lambda r: (cint(r.sort_order), r.idx))
	out += [
		{
			"id": f"doc:{r.name}",
			"title": r.title,
			"description": r.description or "",
			"level": r.programme_level or "All",
			"date": None,
			"file_type": _file_type(r.file),
		}
		for r in rows
		if _for(r.programme_level, level)
	]
	labels = _level_labels()
	for d in out:
		d["level_label"] = labels.get(d["level"], d["level"]) if d["level"] != "All" else ""
	return out


def _not_found():
	frappe.throw(_("This document is not available."), frappe.DoesNotExistError)


def _resolve(id: str) -> tuple[str, str, str, str]:
	"""(file_url, title, attached_to_doctype, attached_to_name) of a listed document, else not found."""
	if not isinstance(id, str) or not id or len(id) > MAX_ID_LENGTH or ":" not in id:
		_not_found()
	kind, key = id.split(":", 1)
	if kind == "doc":
		row = next((r for r in _shown_rows() if r.name == key), None)
		if row:
			return row.file, row.title, SETTINGS, SETTINGS
	elif kind == "round":
		r = next((r for r in _active_notifications() if r.name == key), None)
		if r:
			return r.notification, _notification_title(r.name), ROUND, r.name
	_not_found()


def _safe_filename(title: str, url: str) -> str:
	import re

	base = re.sub(r"[^\w\- ()]+", "_", title or "").strip(" ._")[:80] or "document"
	ext = _file_type(url)
	return f"{base}.{ext}" if ext else base


# public by design: the portal login page lists these for anyone
@frappe.whitelist(allow_guest=True, methods=["GET"])  # nosemgrep
@rate_limit(limit=60, seconds=60)
def list_public_documents(level: str | None = None) -> list[dict]:
	return public_documents(level)


# public by design; the id is checked against the listed documents in _resolve
@frappe.whitelist(allow_guest=True, methods=["GET"])  # nosemgrep
@rate_limit(limit=30, seconds=60)
def download_public_document(id: str):
	url, title, doctype, name = _resolve(id)
	if url.startswith(("http://", "https://")):
		# a web link typed into the Attach field: send the browser there
		frappe.local.response["type"] = "redirect"
		frappe.local.response["location"] = url
		return
	if not url.startswith(("/files/", "/private/files/")):
		_not_found()
	# the File of that url, preferably the one attached to the record that lists it
	files = frappe.get_all(
		"File",
		filters={"file_url": url, "is_folder": 0},
		fields=["name", "attached_to_doctype", "attached_to_name"],
		order_by="creation desc",
	)
	if not files:
		_not_found()
	f = next((x for x in files if x.attached_to_doctype == doctype and x.attached_to_name == name), files[0])
	try:
		content = frappe.get_doc("File", f.name).get_content()
	except Exception:
		frappe.log_error(f"Portal document {id}: {url} could not be read", "CLAT portal documents")
		_not_found()
	frappe.local.response.filename = _safe_filename(title, url)
	frappe.local.response.filecontent = content
	frappe.local.response.type = "download"
	frappe.local.response.display_content_as = "attachment"
