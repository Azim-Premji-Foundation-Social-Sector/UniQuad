"""Developer-site helpers for the CLAT browser checks (slcm/tests/clat/ui).

	bench --site <site> execute slcm.tests.clat.session.make_portal_token --kwargs "{'admit_card_number': '<admit>'}"

The token goes in the portal tab's sessionStorage (key clat_portal_session). The candidate must
have set a portal password once (first login). For the staff app use
slcm.tests.student_portal.session.make_sid (a `sid` cookie). Developer-mode sites only.
"""

import frappe
from frappe import _


def make_portal_token(admit_card_number: str) -> str:
	"""A CLAT portal session (4 hours) for the candidate's current record."""
	from slcm.admission.clat import portal

	if not frappe.conf.developer_mode:
		frappe.throw(_("Only on a developer-mode site."))
	current = portal._current(portal._records(portal._clean_admit(admit_card_number)))
	if not current or not current.portal_password_set_on:
		frappe.throw(_("This candidate has not set a portal password yet (first login)."))
	return portal._start_session(current.name)["token"]
