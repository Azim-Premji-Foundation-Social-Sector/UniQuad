"""One gate for every Faculty Portal API (frontend/src/faculty_portal and the Grades APIs).

`require_faculty()`:
  1. refuses Guests,
  2. requires the Faculty Portal role (Roles & Permissions > Portals,
     slcm.utils.portal_access); portal_access.guard covers only the page URLs,
  3. resolves the signed-in user's Faculty record (slcm.faculty_portal.identity.get_faculty_name),
  4. for a write (`write=True`), refuses an administrator's preview: a System Manager without a
     Faculty record sees the first active faculty member's portal read-only, and nothing is
     ever saved in that person's name.
"""

import frappe
from frappe import _

from slcm.faculty_portal.view_as import viewed_faculty
from slcm.faculty_portal.identity import get_faculty_name, is_admin_preview
from slcm.utils.portal_access import require_portal_access

PREVIEW_READ_ONLY = "This is an admin preview of the Faculty Portal: saving is turned off. Link a Faculty record to your account to use the portal as yourself."


def require_faculty(write: bool = False) -> str:
	"""The signed-in user's Faculty name (str), or raise."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Please sign in again."), frappe.AuthenticationError)
	# View as Faculty: a desk user who may edit the Faculty, without the portal role
	if not viewed_faculty():
		require_portal_access("faculty")
	faculty = get_faculty_name()
	if not faculty:
		frappe.throw(
			_("No faculty record is linked to your account. Please contact the administrator."),
			frappe.PermissionError,
		)
	if write and is_admin_preview():
		frappe.throw(_(PREVIEW_READ_ONLY), frappe.PermissionError)
	return faculty


def require_write():
	"""For write endpoints that resolve the faculty themselves: refuse an admin preview."""
	if is_admin_preview():
		frappe.throw(_(PREVIEW_READ_ONLY), frappe.PermissionError)


def viewable_file_url(url):
	"""`url` when the signed-in user may open it (a public file, or a private one they may
	download), else "" — a faculty member's photo is often a private file they can't read,
	which only gave a broken image and a 403 in the console."""
	if not url:
		return ""
	if not url.startswith("/private/"):
		return url
	name = frappe.db.get_value("File", {"file_url": url}, "name")
	if not name:
		return ""
	try:
		return url if frappe.get_doc("File", name).is_downloadable() else ""
	except Exception:
		return ""
