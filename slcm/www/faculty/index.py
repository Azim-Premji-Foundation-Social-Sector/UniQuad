"""/faculty: the Faculty Portal app's front door, and its start page once installed (PWA).

It is the unified sign-in page (www/login.py, same tabs and rules) opened on the
Faculty & Student tab, plus the app manifest, so faculty get the "Install Faculty Portal"
popup here. A signed-in user is sent straight on to their portal (login.py's landing rules).
The installed app's scope is "/faculty", which covers both this page and /faculty-portal.
"""

import frappe

from slcm.faculty_portal.pwa import head_tags
from slcm.utils.login_page import TAB_FACULTY_STUDENT, install_prompt_enabled
from slcm.www import login as login_page

no_cache = 1
sitemap = 0


def get_context(context):
	# The Faculty & Student tab unless ?tab= asks for another one (read by login.get_context)
	frappe.local.flags.default_login_tab = TAB_FACULTY_STUDENT
	login_page.get_context(context)  # raises Redirect for a signed-in user
	context.pwa = head_tags()
	# Tells the login app to offer the install popup (frontend/src/login/App.vue)
	context.config["pwa"] = {
		"key": "faculty",
		"app_name": context.pwa["app_name"],
		"icon": f"{context.pwa['icon_dir']}/icon-192.png",
		"blurb": "your classes, attendance and grades in one tap.",
		"enabled": install_prompt_enabled("faculty"),
	}
	return context
