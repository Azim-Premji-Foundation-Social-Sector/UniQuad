# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

# See every venue type, as Venue Booking's get_venue_query lets them see every venue
UNRESTRICTED_ROLES = {"System Manager", "Administrator"}


class VenueType(Document):
	pass


def allowed_venue_types(user: str | None = None) -> list[str]:
	"""Venue Types the user may book, by name: a type with no Allowed Roles is open to everyone,
	otherwise the user needs one of its roles."""
	types = frappe.get_all("Venue Type", pluck="name", order_by="name asc", ignore_permissions=True)
	roles = set(frappe.get_roles(user or frappe.session.user))
	if roles & UNRESTRICTED_ROLES:
		return types
	restricted = _roles_by_type()
	return [t for t in types if t not in restricted or restricted[t] & roles]


@frappe.whitelist(methods=["GET", "POST"])
def venue_type_query(
	doctype: str, txt: str, searchfield: str, start: int, page_len: int, filters: dict | str | None = None
) -> list[list[str]]:
	"""Link-field search for Venue Type that lists only the types the user may book."""
	txt = (txt or "").lower()
	matches = [[t] for t in allowed_venue_types() if txt in t.lower()]
	start = int(start or 0)
	return matches[start : start + int(page_len or 20)]


def _roles_by_type() -> dict[str, set[str]]:
	restricted = {}
	for row in frappe.get_all(
		"Venue Allowed Role",
		filters={"parenttype": "Venue Type"},
		fields=["parent", "role"],
		ignore_permissions=True,
	):
		restricted.setdefault(row.parent, set()).add(row.role)
	return restricted
