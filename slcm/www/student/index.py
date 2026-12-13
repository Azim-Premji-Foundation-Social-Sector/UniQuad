"""/student: the Student Portal app's front door. Signed-in users go to the portal, everyone else
to the sign-in page /student/login (keeping redirect-to and error)."""

from urllib.parse import urlencode

import frappe

no_cache = 1
sitemap = 0


def get_context(context):
	if frappe.session.user != "Guest":
		frappe.local.flags.redirect_location = "/student-portal"
	else:
		args = frappe.local.request.args
		query = {k: args.get(k) for k in ("redirect-to", "error", "tab") if args.get(k)}
		frappe.local.flags.redirect_location = "/student/login" + ("?" + urlencode(query) if query else "")
	raise frappe.Redirect(302)
