"""Portal links for notifications. A link is always a path inside the portal it belongs to, so a
notification can never send someone to another site or another portal."""

import re
from urllib.parse import urlencode, urlsplit

import frappe
from frappe import _

from slcm.notifications.constants import PORTAL_KEYS

_SAFE_PATH = re.compile(r"^[A-Za-z0-9_\-/]*$")


def portal_route(portal: str) -> str:
	"""/parent-portal, /faculty-portal, /student-portal (from slcm.utils.portal_access)."""
	from slcm.utils.portal_access import PORTALS

	if portal not in PORTAL_KEYS:
		frappe.throw(_("Unknown portal: {0}").format(portal))
	return next(p["route"] for p in PORTALS if p["key"] == portal)


def build_link(portal: str, path: str | None = "", params: dict | None = None) -> str:
	"""Link to `path` inside the portal, e.g. build_link("parent", "attendance", {"ward": "STU-1"})
	-> "/parent-portal/attendance?ward=STU-1". `path` may also start with the portal route.
	Raises ValidationError for anything that isn't a plain path."""
	base = portal_route(portal)
	path = (path or "").strip()
	if path == base or path.startswith(base + "/"):
		path = path[len(base) :]
	path = path.strip("/")
	if not _SAFE_PATH.match(path) or ".." in path or "//" in path:
		frappe.throw(_("A notification can only link to a page inside the portal."), frappe.ValidationError)
	link = f"{base}/{path}" if path else base
	clean = {k: v for k, v in (params or {}).items() if v not in (None, "")}
	return f"{link}?{urlencode(clean)}" if clean else link


def safe_link(portal: str, link: str | None) -> str:
	"""`link` when it is a same-site path inside the portal, else the portal's home page."""
	base = portal_route(portal)
	link = (link or "").strip()
	try:
		parts = urlsplit(link)
	except ValueError:
		return base
	if parts.scheme or parts.netloc or "\\" in link or "//" in parts.path or ".." in parts.path:
		return base
	if not (parts.path == base or parts.path.startswith(base + "/")):
		return base
	return link


def with_notification_id(link: str, name: str) -> str:
	"""Add ?n=<Notification Log> so the opened page can mark it read."""
	return f"{link}{'&' if '?' in link else '?'}{urlencode({'n': name})}"
