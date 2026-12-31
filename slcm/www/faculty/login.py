from urllib.parse import quote

import frappe

no_cache = 1


def get_context(context):
	# Old faculty login URL, kept so bookmarks and links still work: the sign-in page is now
	# /faculty (the unified sign-in on the Faculty & Student tab, and the installable app's start).
	args = frappe.local.request.args
	redirect_to = args.get("redirect-to") or args.get("redirect_to") or args.get("redirect") or args.get("next") or ""
	error = args.get("error", "")

	target = "/faculty"
	params = []
	if redirect_to:
		params.append(f"redirect-to={quote(redirect_to, safe='')}")
	if error:
		params.append(f"error={quote(error, safe='')}")
	if params:
		target += "?" + "&".join(params)

	frappe.local.flags.redirect_location = target
	raise frappe.Redirect
